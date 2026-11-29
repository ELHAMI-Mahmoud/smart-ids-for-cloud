"""Parcours Smart ID de démonstration, avec état limité à la session Streamlit."""
import streamlit as st

ADMIN = 'Administrateur'
USER = 'Utilisateur'
DEV = 'Développeur'

# Les huit commandes par persona ouvrent une vue contextualisée.
COMMANDS = {
    ADMIN: [
        ('Examiner les identités à risque', 'Résumé'), ('Rechercher une identité', 'Identité'),
        ('Inviter une identité', 'Enrôlement'), ('Voir les sessions à examiner', 'Identité'),
        ('Examiner une demande d’accès', 'Résumé'), ('Consulter le journal', 'Audit'),
        ('Simuler une politique', 'Politiques'), ('Voir les connecteurs', 'Intégrations'),
    ],
    USER: [
        ('Voir mes sessions', 'Compte'), ('Ajouter une passkey', 'Enrôlement'),
        ('Demander un accès', 'Compte'), ('Réinitialiser mon mot de passe', 'Compte'),
        ('Signaler un appareil perdu', 'Récupération'), ('Voir mes demandes', 'Compte'),
        ('Ouvrir un document à signer', 'Compte'), ('Voir mon activité', 'Audit'),
    ],
    DEV: [
        ('Voir l’état de mon API', 'Intégrations'), ('Consulter mes webhooks', 'Intégrations'),
        ('Tester un webhook synthétique', 'Intégrations'), ('Voir les livraisons échouées', 'Intégrations'),
        ('Copier un exemple SDK', 'Intégrations'), ('Vérifier la configuration OIDC', 'Intégrations'),
        ('Voir la synchronisation SCIM', 'Intégrations'), ('Consulter les journaux d’intégration', 'Audit'),
    ],
}
PAGES = {
    ADMIN: ['Résumé', 'Connexion', 'MFA', 'Identité', 'Enrôlement', 'Audit', 'Politiques', 'Intégrations'],
    USER: ['Compte', 'Connexion', 'MFA', 'Enrôlement', 'Récupération', 'Audit'],
    DEV: ['Intégrations', 'Connexion', 'MFA', 'Audit'],
}
PEOPLE = {
    'Camille Laurent': ('Élevé', 'Nouvelle session privilégiée', 'Azure'),
    'Samira Diallo': ('Moyen', 'Méthode de secours manquante', 'AWS'),
    'Lou Martin': ('Faible', 'Accès de référence', 'GCP'),
}


def event(state, role, message):
    state['events'].append({'Rôle simulé': role, 'Événement synthétique': message,
                            'Ordre': len(state['events']) + 1})
    st.success(message)


def confirm(label, reason):
    st.caption(reason)
    justification = st.text_area('Motif de confirmation', key=f'reason-{label}')
    verified = st.checkbox('Confirmer la vérification forte simulée', key=f'check-{label}')
    return st.button(label, type='primary', disabled=not (verified and justification.strip()))


def summary(state, role):
    st.header('Identités à examiner')
    risk = st.selectbox('Niveau de risque', ['Tous', 'Élevé', 'Moyen', 'Faible'])
    cloud = st.selectbox('Cloud', ['Tous', 'Azure', 'AWS', 'GCP'])
    rows = [(name, level, reason, provider) for name, (level, reason, provider) in PEOPLE.items()
            if risk in ('Tous', level) and cloud in ('Tous', provider) and name not in state['disabled']]
    if not rows:
        st.info('Aucune identité ne correspond à ces filtres.')
    for name, level, reason, provider in rows:
        with st.container(border=True):
            st.subheader(name)
            st.write(f'Risque {level.lower()} · {reason} · {provider}')
            with st.expander(f'Examiner {name}'):
                identity(state, role, name)
    with st.expander('Demandes d’accès synthétiques'):
        pending = [request for request in state['requests'] if request['Statut'] == 'En attente']
        if not pending:
            st.info('Aucune demande à examiner.')
        else:
            request = st.selectbox('Demande à examiner', pending,
                                   format_func=lambda item: f'{item["Ressource"]} · {item["Durée"]}')
            decision = st.radio('Décision', ['Approuver', 'Refuser'])
            if st.button('Enregistrer la décision', type='primary'):
                request['Statut'] = 'Approuvée' if decision == 'Approuver' else 'Refusée'
                event(state, role, f'Demande synthétique traitée pour {request["Ressource"]}.')


def identity(state, role, name=None):
    person = name or st.selectbox('Identité à examiner', list(PEOPLE))
    level, reason, provider = PEOPLE[person]
    st.write(f'Risque {level.lower()} · {reason}')
    st.write(f'Accès synthétique sur {provider}')
    if person in state['disabled']:
        st.info('Identité déprovisionnée dans la simulation.')
        return
    st.write('Session révoquée' if person in state['revoked'] else 'Une session active')
    with st.expander(f'Accès, sessions et méthodes · {person}'):
        st.write('Accès lecteur · Passkey de démonstration')
        if person not in state['revoked'] and confirm(
                f'Révoquer la session de {person}', 'Ferme la session synthétique de cet appareil.'):
            state['revoked'].add(person)
            event(state, role, f'Session révoquée pour {person} dans la simulation.')
        if confirm(f'Déprovisionner {person}', 'Ferme ses sessions et retire ses accès synthétiques.'):
            state['revoked'].add(person)
            state['disabled'].add(person)
            event(state, role, f'Identité déprovisionnée dans la simulation pour {person}.')


def login(state, role):
    st.header('Connexion fédérée')
    provider = st.selectbox('Fournisseur SSO de démonstration', ['Azure · OIDC', 'AWS · SAML', 'GCP · OIDC'])
    risk = st.selectbox('Risque simulé', ['Faible', 'Moyen', 'Élevé'])
    st.caption('La vérification dépend du risque associé à la connexion.')
    if st.button('Continuer avec le fournisseur', type='primary'):
        state['risk'] = risk
        if risk == 'Faible':
            event(state, role, f'Connexion synthétique réussie via {provider}.')
        else:
            st.session_state['identity_next'] = 'MFA'
            st.rerun()


def mfa(state, role):
    st.header('Vérifiez cette demande')
    high = state['risk'] == 'Élevé'
    methods = ['Passkey', 'Biométrie locale'] if high else ['Passkey', 'Push', 'OTP', 'Biométrie locale']
    method = st.selectbox('Méthode de vérification simulée', methods)
    hints = {
        'Passkey': 'La passkey est vérifiée par votre appareil.',
        'Biométrie locale': 'La biométrie déverrouille la passkey sur votre appareil.',
        'Push': 'Vérifiez le numéro synthétique 42 dans la demande simulée.',
        'OTP': 'Saisissez ou collez le code synthétique 123456. Évitez tout code réel.',
    }
    st.caption(hints[method])
    if state['expired']:
        st.warning('La demande simulée a expiré.')
        if st.button('Relancer la vérification', type='primary'):
            state.update(expired=False, attempts=3)
            st.rerun()
        return
    code = st.text_input('Code synthétique', max_chars=6) if method == 'OTP' else None
    submitted = (confirm('Confirmer la connexion', 'Une vérification forte et un motif sont requis.')
                 if high else st.button('Confirmer la vérification simulée', type='primary'))
    if submitted:
        if method == 'OTP' and code != '123456':
            state['attempts'] -= 1
            state['expired'] = state['attempts'] == 0
            st.error(f'Code incorrect. Il reste {state["attempts"]} tentatives.')
        else:
            state['attempts'] = 3
            event(state, role, 'Vérification synthétique réussie.')
    if st.button('Simuler l’expiration'):
        state['expired'] = True
        st.rerun()


def enrollment(state, role):
    st.header('Enrôlement')
    if role == ADMIN:
        address = st.selectbox('Identité synthétique', list(PEOPLE))
        access = st.selectbox('Profil d’accès', ['Lecteur', 'Opérateur'])
        if st.button('Créer une invitation simulée', type='primary'):
            state['invite'] = address
            event(state, role, f'Invitation synthétique créée pour {address} avec le profil {access}.')
    else:
        st.write(f'Identité invitée · {state["invite"] or "Lou Martin"}')
        method = st.selectbox('Méthode à ajouter', ['Passkey', 'Application OTP'])
        st.caption('Vérifiez la méthode avant de l’utiliser pour vous connecter.')
        if st.button('Vérifier et ajouter la méthode', type='primary'):
            state['methods'].add(method)
            event(state, role, f'Méthode {method} ajoutée dans la simulation.')


def account(state, role):
    st.header('Mon compte')
    options = ['Mot de passe', 'Demander un accès', 'Méthodes de vérification',
               'Sessions', 'Mes demandes', 'Signature']
    task = st.radio('Tâche', options, key='identity_task')
    if task == 'Mot de passe':
        st.caption('Le fournisseur d’identité gère la réinitialisation.')
        if st.button('Simuler la demande de réinitialisation', type='primary'):
            event(state, role, 'Demande synthétique envoyée au fournisseur.')
    elif task == 'Demander un accès':
        resource = st.selectbox('Ressource synthétique', ['Azure · Rapports', 'GCP · Projet de démonstration'])
        duration = st.selectbox('Durée', ['1 heure', '1 jour'])
        if st.button('Envoyer la demande', type='primary'):
            state['requests'].append({'Ressource': resource, 'Durée': duration, 'Statut': 'En attente'})
            event(state, role, 'Demande synthétique en attente d’approbation.')
    elif task == 'Méthodes de vérification':
        st.write(', '.join(sorted(state['methods'])) or 'Aucune méthode ajoutée.')
        if st.button('Ajouter une méthode', type='primary'):
            st.session_state['identity_next'] = 'Enrôlement'
            st.rerun()
        if len(state['methods']) > 1:
            method = st.selectbox('Méthode à retirer', sorted(state['methods']))
            if st.button('Retirer la méthode'):
                state['methods'].remove(method)
                event(state, role, f'Méthode {method} retirée dans la simulation.')
    elif task == 'Sessions':
        if state['own_session_revoked']:
            st.info('Aucune autre session synthétique active.')
        elif st.button('Fermer la session de l’autre appareil', type='primary'):
            state['own_session_revoked'] = True
            event(state, role, 'Session synthétique fermée.')
    elif task == 'Mes demandes':
        if state['requests']:
            st.write(state['requests'])
        else:
            st.info('Vous n’avez aucune demande synthétique.')
    else:
        st.write('Contrat de démonstration · version 1')
        if confirm('Simuler la signature', 'Vérifiez le document de démonstration avant de confirmer.'):
            event(state, role, 'Signature simulée. Aucun certificat émis.')


def recovery(state, role):
    st.header('Récupération du compte')
    scenario = st.radio('Situation', ['Appareil perdu', 'Clé potentiellement compromise'])
    st.caption('La demande ouvre un dossier. La révocation doit être confirmée par le service concerné.')
    if confirm('Ouvrir un dossier synthétique', 'Le motif est ajouté au dossier de démonstration.'):
        state['case'] = scenario
        event(state, role, f'Dossier synthétique ouvert pour {scenario.lower()}.')
    if state['case']:
        st.info(f'{state["case"]} · Vérification assistée en attente.')


def audit(state, role):
    st.header('Journal synthétique')
    query = st.text_input('Filtrer les événements')
    visible = [row for row in reversed(state['events'])
               if (role == ADMIN or row['Rôle simulé'] == role)
               and query.casefold() in row['Événement synthétique'].casefold()]
    if visible:
        st.dataframe(visible, hide_index=True)
    else:
        st.info('Aucun événement synthétique ne correspond à la recherche.')


def policies(state, role):
    st.header('Politiques d’accès')
    group = st.selectbox('Groupe synthétique', ['Lecteurs', 'Opérateurs', 'Administrateurs'])
    policy = st.selectbox('Décision', ['Exiger une vérification renforcée', 'Refuser', 'Autoriser'])
    current = (group, policy)
    if st.button('Simuler la règle', type='primary'):
        state['policy'] = current
    if state['policy'] == current:
        st.info(f'Effet simulé pour {group} · {policy}.')
        if group == 'Administrateurs' and policy == 'Refuser':
            st.error('Cette règle bloquerait le dernier administrateur habilité.')
        elif confirm('Soumettre le brouillon', 'La modification nécessite une approbation indépendante.'):
            event(state, role, 'Brouillon synthétique soumis pour approbation.')


def integrations(state, role):
    st.header('Intégrations')
    st.write('Azure · OIDC configuré dans la simulation')
    st.write('AWS · SAML configuré dans la simulation')
    st.write('GCP · SCIM en attente dans la simulation')
    with st.expander('API, webhooks et SDK'):
        st.write('API de démonstration · Aucun appel distant')
        st.write('Livraisons échouées · 0 dans la simulation')
        st.code('sdk.identities.list()', language='python')
        if st.button('Tester le webhook synthétique'):
            event(state, role, 'Webhook synthétique traité localement.')


VIEWS = {'Résumé': summary, 'Connexion': login, 'MFA': mfa, 'Identité': identity,
         'Enrôlement': enrollment, 'Compte': account, 'Récupération': recovery,
         'Audit': audit, 'Politiques': policies, 'Intégrations': integrations}

TASKS = {'Voir mes sessions': 'Sessions', 'Demander un accès': 'Demander un accès',
         'Réinitialiser mon mot de passe': 'Mot de passe', 'Voir mes demandes': 'Mes demandes',
         'Ouvrir un document à signer': 'Signature'}


def render_identity():
    st.html('''<style>
      button:focus-visible, a:focus-visible, input:focus-visible,
      textarea:focus-visible, summary:focus-visible, [tabindex]:focus-visible {
        outline: 3px solid currentColor !important;
        outline-offset: 2px;
      }
      @media (prefers-reduced-motion: reduce) {
        * { animation-duration: 0.01ms !important; transition-duration: 0.01ms !important; }
      }
    </style>''')
    st.title('Smart ID Cloud')
    st.warning('Démonstration synthétique. Les identités, vérifications et actions sont simulées.')
    role = st.sidebar.selectbox('Persona de démonstration', list(PAGES))
    pages = PAGES[role]
    next_page = st.session_state.pop('identity_next', None)
    if next_page in pages:
        st.session_state.identity_page = next_page
    if st.session_state.get('identity_page') not in pages:
        st.session_state.identity_page = pages[0]
    view = st.sidebar.radio('Écran Smart ID', pages, key='identity_page')
    state = st.session_state.setdefault('identity_demo', {
        'events': [], 'disabled': set(), 'revoked': set(), 'risk': 'Faible',
        'attempts': 3, 'expired': False, 'invite': None, 'methods': {'Passkey'},
        'requests': [], 'own_session_revoked': False, 'case': None, 'policy': None,
    })
    with st.expander('Rechercher une action'):
        query = st.text_input('Filtrer les commandes', placeholder='Par exemple, passkey')
        available = {label: page for label, page in COMMANDS[role]
                     if query.casefold() in label.casefold()}
        if available:
            label = st.selectbox('Action disponible', list(available), index=None)
            st.button('Ouvrir l’action', disabled=label is None,
                      on_click=open_action, args=(available.get(label), TASKS.get(label)))
        else:
            st.info('Aucune commande disponible pour cette recherche.')
    VIEWS[view](state, role)
    with st.expander('Protection et conservation'):
        st.write('Les actions de démonstration sont conservées dans la session Streamlit.')
        st.write('Les attestations et preuves de chiffrement seront affichées après raccordement.')


def open_action(page, task=None):
    if page is not None:
        st.session_state.identity_page = page
    if task is not None:
        st.session_state.identity_task = task
