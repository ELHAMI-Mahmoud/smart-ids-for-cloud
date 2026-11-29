"""Adaptation locale des trois blocs de Paper_Laaouimir, sur données synthétiques."""
import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.ensemble import ExtraTreesClassifier, GradientBoostingClassifier, RandomForestClassifier
from sklearn.model_selection import TimeSeriesSplit
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

from smart_ids.anomaly import BASE_FEATURES, SEED, aggregate, evaluation_windows, generate_dataset
from smart_ids.anomaly import metrics, select_threshold, split_windows
from smart_ids.pipeline import ROOT

BLOCKS = {'ml': 'Stacking ML', 'cnn': 'CNN temporel', 'ae': 'Autoencodeur'}
STEP_SECONDS = 30
STEPS = 300 // STEP_SECONDS


def temporal_features(flows, windows):
    """Dix intervalles de 30 s par hôte, avec le nombre et les octets des lignes sortantes."""
    timestamps = pd.to_datetime(flows.timestamp, utc=True)
    window = timestamps.dt.floor('5min')
    outbound = flows.direction.eq('outbound')
    grouped = flows.loc[outbound].assign(
        window=window, host=flows.src_ip,
        step=((timestamps - window).dt.total_seconds() // STEP_SECONDS).astype(int),
    ).groupby(['window', 'host', 'step']).bytes.agg(['size', 'sum'])
    index = pd.MultiIndex.from_frame(
        windows[['window', 'host']].loc[windows.index.repeat(STEPS)].assign(
            step=np.tile(np.arange(STEPS), len(windows))))
    return np.log1p(grouped.reindex(index, fill_value=0).to_numpy(dtype=float)
                    .reshape(len(windows), STEPS, 2))


class TemporalCNN:
    """Convolution entraînable, ReLU, moyenne temporelle et sortie logistique."""

    filters = 8

    def fit(self, sequences, labels):
        self.scaler = StandardScaler().fit(sequences.reshape(-1, 2))
        patches = self.patches(sequences)
        labels = np.asarray(labels)
        rng = np.random.default_rng(SEED)
        initial = rng.normal(0, 0.1, 8 * self.filters + 1)

        def objective(parameters):
            hidden, pooled, logits, output = self.forward(patches, parameters)
            residual = (expit(logits) - labels) / len(labels)
            back = residual[:, None, None] * output * (hidden > 0) / hidden.shape[1]
            gradients = np.concatenate((
                np.einsum('ntp,ntf->pf', patches, back).ravel(),
                back.sum(axis=(0, 1)), pooled.T @ residual, [residual.sum()],
            ))
            penalty = 0.001
            loss = np.mean(np.logaddexp(0, logits) - labels * logits)
            return loss + penalty * (parameters @ parameters), gradients + 2 * penalty * parameters

        result = minimize(objective, initial, jac=True, method='L-BFGS-B',
                          options={'maxiter': 300})
        if not np.isfinite(result.fun):
            raise ValueError('Optimisation du CNN impossible.')
        self.parameters = result.x
        return self

    def patches(self, sequences):
        scaled = self.scaler.transform(sequences.reshape(-1, 2)).reshape(sequences.shape)
        patches = sliding_window_view(scaled, 3, axis=1)
        return patches.reshape(len(scaled), STEPS - 2, 6)

    def forward(self, patches, parameters):
        weights, bias, output, intercept = np.split(
            parameters, [6 * self.filters, 7 * self.filters, 8 * self.filters])
        hidden = np.maximum(0, patches @ weights.reshape(6, self.filters) + bias)
        pooled = hidden.mean(axis=1)
        return hidden, pooled, pooled @ output + intercept[0], output

    def score(self, sequences):
        return expit(self.forward(self.patches(sequences), self.parameters)[2])


def stacking_scores(train, labels, inputs):
    base = [
        DecisionTreeClassifier(max_depth=4, random_state=SEED),
        RandomForestClassifier(n_estimators=60, max_depth=5, random_state=SEED),
        ExtraTreesClassifier(n_estimators=60, max_depth=5, random_state=SEED),
        GradientBoostingClassifier(n_estimators=60, max_depth=2, random_state=SEED),
    ]
    predictions, targets = [], []
    for past, future in TimeSeriesSplit(n_splits=4).split(train):
        predictions.append(np.column_stack([
            model.fit(train[past], labels[past]).predict_proba(train[future])[:, 1]
            for model in base
        ]))
        targets.append(labels[future])
    meta = GradientBoostingClassifier(n_estimators=40, max_depth=2, random_state=SEED)
    meta.fit(np.vstack(predictions), np.concatenate(targets))
    scores = np.column_stack([
        model.fit(train, labels).predict_proba(inputs)[:, 1] for model in base
    ])
    return meta.predict_proba(scores)[:, 1]


def reconstruction_scores(train_normal, inputs):
    scaler = StandardScaler().fit(train_normal)
    normal = scaler.transform(train_normal)
    model = MLPRegressor(hidden_layer_sizes=(8, 2, 8), activation='tanh',
                         solver='lbfgs', max_iter=1500, tol=3e-4, random_state=SEED)
    model.fit(normal, normal)
    vectors = scaler.transform(inputs)
    return np.mean((vectors - model.predict(vectors)) ** 2, axis=1)


def run_experiment(blocks=tuple(BLOCKS), *, observations=None):
    """Entraînement synthétique, seuils de validation et inférence optionnelle."""
    if not blocks or len(set(blocks)) != len(blocks) or set(blocks) - BLOCKS.keys():
        raise ValueError('Sélectionner un ou plusieurs blocs distincts.')
    flows = generate_dataset(seed=120, supervised_train=True)
    # Les variantes « subtle » du test sont absentes des deux ensembles de développement.
    flows = flows.loc[~flows.scenario.eq('validation:subtle')].copy()
    # Répartir les observations synthétiques dans les cinq minutes de chaque instance.
    rng = np.random.default_rng(SEED)
    flows['timestamp'] = flows.timestamp.dt.floor('5min') + pd.to_timedelta(
        rng.integers(0, 300, len(flows)), unit='s')
    windows = evaluation_windows(flows)
    parts = split_windows(windows, normal_only=False)
    train = parts['train'].index
    validation = parts['validation'].index
    labels = windows.label.to_numpy()
    output = windows.copy() if observations is None else aggregate(observations)
    inputs = windows if observations is None else pd.concat([windows, output], ignore_index=True)
    values = np.log1p(inputs[BASE_FEATURES].to_numpy(dtype=float))
    thresholds = {}
    for block in blocks:
        if block == 'ml':
            scores = stacking_scores(values[train], labels[train], values)
        elif block == 'cnn':
            if observations is None:
                sequences = temporal_features(flows, windows)
            else:
                sequences = np.concatenate([temporal_features(flows, windows),
                                            temporal_features(observations, output)])
            scores = TemporalCNN().fit(sequences[train], labels[train]).score(sequences)
        else:
            scores = reconstruction_scores(values[train[labels[train] == 0]], values)
        thresholds[block] = select_threshold(scores[validation], labels[validation])
        output[f'{block}_score'] = scores[-len(output):]
        output[f'{block}_alert'] = output[f'{block}_score'] >= thresholds[block]
    output['combined_alert'] = output[[f'{block}_alert' for block in blocks]].any(axis=1)
    reports = []
    if observations is None:
        output['synthetic'] = True
        for split in ['validation', 'test']:
            part = output.loc[parts[split].index]
            for block in [*blocks, 'combined']:
                reports.append(dict(split=split, detector=block, synthetic=True,
                                    **metrics(part.label, part[f'{block}_alert'])))
    return output, pd.DataFrame(reports), thresholds


def main():
    windows, reports, thresholds = run_experiment()
    destination = ROOT / 'reports'
    destination.mkdir(exist_ok=True)
    windows.to_csv(destination / 'synthetic_research_windows.csv', index=False)
    reports.to_csv(destination / 'synthetic_research_metrics.csv', index=False)
    print('EXPÉRIENCE SYNTHÉTIQUE · Test exploratoire')
    print('Seuils de validation', thresholds)
    print(reports.to_string(index=False))


if __name__ == '__main__':
    main()
