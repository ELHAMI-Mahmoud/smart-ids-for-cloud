# Smart ID Cloud · Passage en production

Le mode **Smart ID · Prototype identité** présente les parcours avec des identités
synthétiques. Les actions modifient uniquement l’état de la session Streamlit.
**Smart IDS**, le détecteur de trafic, conserve son parcours propre. La validation
du détecteur et celle du service d’identité sont deux chantiers distincts.

## Informations et accès nécessaires

| Sujet | À fournir ou décider | Preuve attendue avant mise en production |
| --- | --- | --- |
| Produit et périmètre | Organisations, publics, cas d’usage, clouds réellement nécessaires, propriétaire du service et équipe d’astreinte | Périmètre pilote signé et critères d’arrêt définis |
| Fédération | Tenant Azure de préproduction, fournisseur d’identité, administrateur habilité, domaine et URI de retour, identités de test par rôle. Même liste pour AWS ou GCP si inclus | Tests SAML/OIDC, séparation des tenants, refus d’une session expirée et de droits hors périmètre |
| Provisioning | Annuaire de référence, mapping des attributs et groupes SCIM, règles de suspension, de départ et de réconciliation | Déprovisionnement vérifié jusqu’aux services cibles, avec traitement des échecs partiels |
| MFA et récupération | Politique par niveau de risque, domaine de production pour WebAuthn, méthodes et appareils autorisés, canal d’assistance et règles de preuve | Passkeys vérifiées côté serveur, tests d’expiration et de rejeu, essais de récupération et d’accessibilité |
| Signature | Prestataire PKI et environnement de test, périmètre eIDAS QES et PSD2 si applicable, profils de certificats, autorités responsables de la révocation et preuves de validation | Signature liée au document présenté, vérification du certificat, révocation testée, validation conformité sur le périmètre |
| Autorisations | Matrice rôles/actions/périmètres, approbateurs, politique d’urgence et séparation des fonctions | Autorisation serveur par action et objet, journal attribuable et tests inter-tenant |
| Infrastructure | Abonnement Azure, région et résidence, domaine, pipeline, coffre de secrets, stockage, sauvegardes, budget et objectifs de disponibilité | TLS, secrets injectés via coffre, restauration et rollback éprouvés, observabilité et alertes de service |
| Données et assurance | Politique de conservation et accès audit, contacts sécurité et protection des données, corpus de test autorisé | Revue des menaces, audit d’accessibilité clair/sombre, contrôle des traces et suppression, test de charge sur le volume attendu |

Donner les accès via le mécanisme d’habilitation de l’organisation et provisionner
les secrets dans le coffre. Commencer avec des accès limités à la préproduction.

Pour **Smart IDS**, fournir en plus des journaux Azure représentatifs, une vérité
terrain validée ou un processus de qualification, un budget de fausses alertes
et des seuils d’acceptation. Le pilote doit mesurer la couverture, les retards
de journalisation et les données exclues avant d’envisager une ingestion continue.

## Critères du pilote UX

Suivre le succès de connexion (> 95 %), le temps moyen (< 8 s), l’abandon à
l’enrôlement (< 10 %), le self-service (> 80 %), la complétion MFA (> 90 %)
et le NPS (> 40). Ventiler les résultats par appareil, méthode et niveau de
risque. Les résultats restent à établir sur un pilote réel.
