# Mesure E5 : angles morts (palier P2, un cas à la fois, annulé après chaque cas)

| N° | Cas | Lecture réelle | Détecteur (structure) | Référence native | Attendu dans la feuille de route |
|---|---|---|---|---|---|
| 1 | Appartenance INHERIT FALSE, SET TRUE | oui | rien | non | oui / rien |
| 2 | Vue appartenant au propriétaire de la table | oui | rien | non | oui / rien |
| 3 | pg_read_all_data sans RLS | oui | rien | oui | oui / rien |
| 4 | GRANT sur une colonne | oui | rien | non | oui / rien |
| 5 | Fonction qui cite la table sans son schéma | oui | rien | non | oui / rien |
| 6 | Fonction qui appelle une autre fonction | oui | rien | non | oui / rien |
| 7 | Fonction exécutable par PUBLIC par défaut (X2b) | oui | rien | non | oui / rien (déjà déclaré : X2b) |
| 8 | Héritage du propriétaire, table sans aucun GRANT | oui | rien | oui | oui / rien |
| 9 | RLS non forcée, fonction d'un autre propriétaire (fausse alerte attendue) | non | alerte | non | non / alerte |
| 10 | GRANT hérité sans USAGE sur le schéma (fausse alerte attendue) | non | alerte | oui | non / alerte |

La référence native est calculée avec 11_reference_native.sql (appliqué automatiquement).
