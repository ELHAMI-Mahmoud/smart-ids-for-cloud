"""Expériences hors ligne inspirées du papier. Aucun accès réseau."""
import argparse
import hashlib
import json
import os
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

SEED = 42
GROUPS = {
    "Normal": "normal",
    "DoS": "back land neptune pod smurf teardrop apache2 mailbomb processtable udpstorm worm",
    "Probe": "ipsweep nmap portsweep satan mscan saint",
    "R2L": ("ftp_write guess_passwd imap multihop phf spy warezclient warezmaster named "
            "sendmail snmpgetattack snmpguess xlock xsnoop httptunnel"),
    "U2R": "buffer_overflow loadmodule perl rootkit ps sqlattack xterm",
}
FAMILY = {attack: family for family, names in GROUPS.items() for attack in names.split()}
BINARY = ["Normal", "Attaque"]


def metric(y, pred, labels):
    indexes = np.arange(len(labels))
    return dict(n=len(y), labels=labels, accuracy=accuracy_score(y, pred),
                macro_f1=f1_score(y, pred, labels=indexes, average="macro", zero_division=0),
                matrix=confusion_matrix(y, pred, labels=indexes).tolist(),
                classes=classification_report(y, pred, labels=indexes, target_names=labels,
                                              zero_division=0, output_dict=True))


def read_kdd(path, rows):
    frame = pd.read_csv(path, header=None)
    if frame.shape != (rows, 42 if path.suffix == ".gz" else 43) or frame.isna().any().any():
        raise ValueError(f"{path.name} incomplet ou format inattendu")
    frame = frame.iloc[:, :42].copy()
    frame[41] = frame[41].str.strip().str.rstrip(".").map(FAMILY)
    if frame[41].isna().any():
        raise ValueError("Classe inconnue")
    return frame.drop_duplicates(subset=list(range(41)))


def encoded(train, test):
    numeric = [i for i in range(41) if i not in (1, 2, 3)]
    encoder = ColumnTransformer([
        ("num", StandardScaler(), numeric),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), [1, 2, 3]),
    ])
    a = encoder.fit_transform(train.iloc[:, :41])
    b = encoder.transform(test.iloc[:, :41])
    return tuple(np.clip(x, -8, 8).astype("float32") for x in (a, b))


def tf_setup():
    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
    os.environ.setdefault("TF_NUM_INTRAOP_THREADS", "3")
    os.environ.setdefault("TF_NUM_INTEROP_THREADS", "1")
    import tensorflow as tf
    tf.keras.backend.clear_session()
    tf.keras.utils.set_random_seed(SEED)
    tf.config.experimental.enable_op_determinism()
    return tf.keras


def cnn(x, y, other, classes, epochs):
    k = tf_setup()
    layers = k.layers
    net = k.Sequential([
        k.Input(shape=(x.shape[1], 1)),
        layers.Conv1D(32, 3, activation="relu", padding="same"),
        layers.MaxPooling1D(2), layers.Dropout(.15),
        layers.Conv1D(48, 3, activation="relu", padding="same"),
        layers.MaxPooling1D(2), layers.Flatten(),
        layers.Dense(64, activation="relu"), layers.Dropout(.25),
        layers.Dense(classes, activation="softmax")])
    net.compile(optimizer="adam", loss="sparse_categorical_crossentropy")
    weights = (len(y) / (classes * np.bincount(y))) ** .5
    net.fit(x[:, :, None], y, sample_weight=weights[y], batch_size=512, epochs=epochs, verbose=2)
    return net.predict(other[:, :, None], batch_size=512, verbose=0)


def auto_rf(x, y, other, epochs):
    k = tf_setup()
    # Les deux encodeurs voient seulement les observations normales du train.
    for width in (32, 12):
        inp = k.Input(shape=(x.shape[1],))
        hidden = k.layers.Dense(64, activation="relu")(inp)
        code = k.layers.Dense(width, activation="relu")(hidden)
        decoded = k.layers.Dense(64, activation="relu")(code)
        rec = k.layers.Dense(x.shape[1])(decoded)
        ae = k.Model(inp, rec)
        ae.compile(optimizer="adam", loss="mse")
        normal = x[y == 0]
        ae.fit(normal, normal, batch_size=512, epochs=epochs, verbose=2)
        encoder = k.Model(inp, code)
        x, other = (encoder.predict(v, batch_size=512, verbose=0) for v in (x, other))
    forest = RandomForestClassifier(n_estimators=80, n_jobs=2, random_state=SEED,
                                    class_weight="balanced_subsample")
    return forest.fit(x, y).predict_proba(other)


def kdd(root, nsl, epochs):
    if nsl:
        train = read_kdd(root / "KDDTrain.txt", 125973)
        test = read_kdd(root / "KDDTest.txt", 22544)
        def row_hash(f):
            return pd.util.hash_pandas_object(f.iloc[:, :41], index=False)
        test = test[~row_hash(test).isin(row_hash(train))]
        names = list(GROUPS)
    else:
        frame = read_kdd(root / "kdd99.gz", 494021)
        train, test = train_test_split(frame, test_size=.2, stratify=frame[41], random_state=SEED)
        names = BINARY
    x, z = encoded(train, test)
    def target(f):
        return (f[41].map(names.index) if nsl else (f[41] != "Normal")).to_numpy(dtype="int32")
    y, truth = target(train), target(test)
    probas = cnn(x, y, z, 5, epochs) if nsl else auto_rf(x, y, z, epochs)
    return dict(train=len(y), normal_train=int((y == 0).sum()), dimensions=x.shape[1],
                model="CNN 1D" if nsl else "Deux autoencodeurs et forêt aléatoire",
                test=metric(truth, probas.argmax(axis=1), names))


def read_cic(path):
    # Échantillonnage uniforme par priorité aléatoire sur les huit CSV.
    rng = np.random.default_rng(SEED)
    sample = pd.DataFrame()
    count = 0
    with zipfile.ZipFile(path) as archive:
        members = sorted(n for n in archive.namelist() if n.endswith(".csv"))
        if len(members) != 8:
            raise ValueError("Huit CSV CICIDS2017 attendus.")
        for name in members:
            with archive.open(name) as stream:
                for part in pd.read_csv(stream, encoding="latin1", chunksize=25000):
                    count += len(part)
                    if part.shape[1] != 79 or part.columns[-1].strip() != "Label":
                        raise ValueError("Schéma CICIDS2017 inattendu.")
                    part = part.replace([np.inf, -np.inf], np.nan).dropna().copy()
                    part["priority"] = rng.random(len(part))
                    sample = pd.concat([sample, part], ignore_index=True).nsmallest(85000, "priority")
    sample = sample.drop_duplicates(subset=list(sample.columns[:78])).iloc[:56661]
    if len(sample) != 56661 or count != 2830743:
        raise ValueError(f"Volume CICIDS2017 inattendu ({count} lignes).")
    features = sample.iloc[:, :78].astype("float64")
    features.columns = [f"{i+1}. {name.strip()}" for i, name in enumerate(features.columns)]
    labels = sample.iloc[:, 78].str.strip().str.replace(r"Web Attack .+? ", "Web Attack ", regex=True)
    return features, (labels != "BENIGN").to_numpy(dtype="int32"), labels.value_counts().to_dict()


def stack_fold(x, y, held):
    from imblearn.over_sampling import SMOTE
    from xgboost import XGBClassifier
    scale = StandardScaler()
    a, b = scale.fit_transform(x), scale.transform(held)
    opts = dict(n_estimators=48, random_state=SEED, n_jobs=2)
    ranks = ExtraTreesClassifier(**opts).fit(a, y).feature_importances_
    keep = np.sort(np.argsort(-ranks, kind="stable")[:27])
    a, b = a[:, keep].astype("float32"), b[:, keep].astype("float32")
    balanced, target = SMOTE(random_state=SEED).fit_resample(a, y)
    models = [DecisionTreeClassifier(random_state=SEED), RandomForestClassifier(**opts),
              ExtraTreesClassifier(**opts), XGBClassifier(**opts)]
    scores = np.column_stack([m.fit(balanced, target).predict_proba(b)[:, 1] for m in models])
    return scores, keep, a, b, len(target)


def cic(root, epochs):
    from xgboost import XGBClassifier
    frame, y, counts = read_cic(root / "cic.zip")
    x = frame.to_numpy()
    develop, test = train_test_split(np.arange(len(y)), test_size=.2, stratify=y, random_state=SEED)
    train, fusion = train_test_split(develop, test_size=.25, stratify=y[develop], random_state=SEED)
    held = np.concatenate([fusion, test])
    oof = np.empty((len(train), 4))
    folds = StratifiedKFold(n_splits=3, shuffle=True, random_state=SEED)
    for fit, valid in folds.split(train, y[train]):
        oof[valid] = stack_fold(x[train[fit]], y[train[fit]], x[train[valid]])[0]
    meta = XGBClassifier(n_estimators=48, n_jobs=2, random_state=SEED).fit(oof, y[train])
    scores, selected, a, b, balanced = stack_fold(x[train], y[train], x[held])
    a, b = np.clip(a, -8, 8), np.clip(b, -8, 8)
    inputs = np.column_stack([meta.predict_proba(scores)[:, 1],
                              cnn(a, y[train], b, 2, epochs)[:, 1],
                              auto_rf(a, y[train], b, epochs)[:, 1]])
    # Chaque ligne contient les trois sorties du même flux CIC.
    tune, final = inputs[:len(fusion)], inputs[len(fusion):]
    main = LogisticRegression(random_state=SEED).fit(tune, y[fusion])
    def report(pred):
        return metric(y[test], pred, BINARY)
    return dict(train=len(train), fusion=len(fusion), after_smote=balanced,
                selected=frame.columns[selected].tolist(), sampled_labels=counts,
                model="Empilement XGBoost", test=report(final[:, 0] >= .5),
                cnn=report(final[:, 1] >= .5), auto_rf=report(final[:, 2] >= .5),
                logical_or=report((final >= .5).any(axis=1)),
                main_model=report(main.predict(final)), weights=main.coef_[0].tolist(),
                intercept=float(main.intercept_[0]))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=Path("data/public"))
    p.add_argument("--out", type=Path, default=Path("reports/benchmarks"))
    p.add_argument("--epochs", type=int, default=5)
    p.add_argument("--dataset", choices=["all", "cic", "nsl", "kdd"], default="all")
    args = p.parse_args()
    files = {"cic": ["cic.zip"], "nsl": ["KDDTrain.txt", "KDDTest.txt"], "kdd": ["kdd99.gz"]}
    args.out.mkdir(parents=True, exist_ok=True)
    for dataset, sources in files.items():
        if args.dataset not in ("all", dataset):
            continue
        print(dataset, flush=True)
        digests = {}
        for name in sources:
            with (args.data / name).open("rb") as stream:
                digests[name] = hashlib.file_digest(stream, "sha256").hexdigest()
        result = (cic(args.data, args.epochs) if dataset == "cic"
                  else kdd(args.data, dataset == "nsl", args.epochs))
        result.update(dataset=dataset, sha256=digests, epochs=args.epochs, seed=SEED)
        (args.out / f"{dataset}.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf8")
        print(dataset, result["test"]["macro_f1"], flush=True)


if __name__ == "__main__":
    main()
