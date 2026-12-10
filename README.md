# Laboratoire sur contenu RÉEL anonymisé (extrait BDT/SGDF) : paliers RBAC et RBAC + RLS

## Ce que fait ce paquet
1. Charge ton extrait anonymisé (`evenements_comptes.csv`, 539 115 événements ; `nodes.csv`/`edges.csv` conservés pour le constat du terrain).
2. Reconstruit des tables calquées sur le système réel : `export_aml.compte_aud` (événements), `client_compte.compte`
   (259 207 comptes), `client_compte.agence`, `client_compte.utilisateur_agence` (agence de chaque auteur, tirée de l'activité réelle).
3. Crée un compte de connexion par auteur pseudonymisé (`reel_u_k0007`...) et des rôles de famille.
4. **Palier 2** : RBAC seul. **Palier 3** : RBAC + RLS par agence, en mode FORCE.
5. Injecte 4 imperfections tracées : I1 héritage résiduel, I2 fonction SECURITY DEFINER de commodité, I3 affectation erronée,
   I4 FORCE ROW LEVEL SECURITY retiré de la table d'audit.
6. **Vérité terrain par exécution** : chaque compte tente réellement de lire les tables sensibles (SET ROLE). Indépendante du détecteur.
7. Compare le détecteur structurel (graphe, sensible à la RLS) à la lecture à plat, et MESURE l'effet de la RLS (combien de comptes
   d'autres agences un agent de guichet peut lire : palier 2 contre palier 3).

## IMPORTANT : ne jamais lancer ceci sur la base `sgdf`
Les rôles PostgreSQL sont globaux à l'instance : le script crée et supprime des rôles `reel_*`. Utilise une instance SÉPARÉE :

    # Option A : PostgreSQL local dans la VM Ubuntu
    sudo apt install -y postgresql
    sudo -u postgres psql -c "ALTER USER postgres PASSWORD 'CHOISIS_UN_MOT_DE_PASSE'"
    sudo -u postgres createdb lab_reel
    # Option B : second conteneur Docker (sur l'hôte) : docker run --name lab-pg -e POSTGRES_PASSWORD=... -p 5433:5432 -d postgres:16

## Lancer (environnement Python déjà prêt : psycopg2)
    source ~/venv_memoire/bin/activate
    cd lab_reel
    export PGHOST=localhost PGPORT=5432 PGUSER=postgres PGDATABASE=lab_reel
    read -s -p "Mot de passe postgres : " PGPASSWORD; export PGPASSWORD; echo
    python3 lab.py charger --events ~/sauvegarde_extrait/comportemental_export_sgdf --graphe ~/sauvegarde_extrait/graphe_export_sgdf_anonymise
    python3 lab.py comparer        # ~15 s : structure + vérité par exécution ; écrit resultats_lab_reel.md
    python3 comportement.py --graines 2 --train 60 --test 30   # couche comportementale + fusion, 5 à 15 min ; écrit resultats_comportement.md

## Lecture des résultats (ce que le DM verra)
- P2 (RBAC seul) : la RLS manque, donc un agent lit les comptes de toutes les agences (exposition horizontale) ; le graphe retrouve I1 et I2.
- P3 (RBAC + RLS forcée) : l'exposition horizontale tombe à 0 ; I2 cesse d'être exploitable (la RLS forcée protège la fonction de commodité) ;
  le détecteur ne la signale plus (pas de fausse alerte). I1 et I3 restent.
- P3 + I4 : FORCE retiré, I2 redevient exploitable ; le détecteur la retrouve et signale la table comme « risque latent ».
- I3 (rôle donné par erreur) reste invisible à la structure seule : c'est le rôle de la couche comportementale (étape suivante).

## Limites à assumer
- Contenu RÉEL (événements, comptes, agences) mais RBAC/RLS CONÇUS par nous : le système réel n'en a pas (0 exposition, 3 rôles).
- Familles de rôles = hypothèse par défaut (sans agence connue -> backoffice ; 10 % les plus actifs en modification -> chef ; reste -> guichet),
  à remplacer par le mapping réel groupes Keycloak -> familles dès que tu l'as (`reel_config.familles`, table à modifier avant `02_rbac_palier2.sql`).
- Seul SELECT est modélisé. Le droit PUBLIC n'est pas modélisé. La protection par RLS forcée est supposée avec des politiques restrictives
  (le détecteur ne lit pas la sémantique des politiques).
- Les chiffres du faux extrait de test ne sont pas des résultats : seuls ceux calculés sur TON extrait comptent.

## Couche comportementale (comportement.py)
Pour chaque configuration (P2, P3, P3+I4) et plusieurs graines : journal de requêtes EXÉCUTÉES sous l'identité de chaque compte, puis comparaison sur le
même jeu de test : lecture à plat, bayésien naïf (esprit Shebaro), forêt aléatoire + ACP (esprit Ronao & Cho), structure seule, fusion.
Étiquette par l'EFFET réel : un abus est une requête qui a effectivement renvoyé des lignes d'une table sensible à un compte non légitime ;
sinon c'est une tentative (hors métriques). Précision faible du comportement seul : les profils de rôles se recouvrent (chef hérite du guichet),
ce que Ronao & Cho observent aussi ; le niveau dépend de la définition des profils de requêtes (journal SIMULÉ) : à ne pas sur-interpréter.

## Version du 15/11/2026 (v2)
- Familles et droits issus du vrai Keycloak (16 groupes) : `reel_config.mapping_groupes`. Le rôle AML_ACCES (accès à export_aml.compte_aud) est porté par 7 groupes ;
  la légitimité de lecture est définie par `reel_config.legitime` (famille, table) et non plus par la seule famille conformité/admin.
- Nouvelle famille `siege` (Agent-Centrale, Siège). `chef` a un accès légitime à l'audit (son agence sous RLS). 
- **L'affectation des auteurs aux familles reste une hypothèse** (appartenances réelles indisponibles) : voir 01_contenu.sql.
- comportement.py : 10 graines par défaut ; le laboratoire n'est construit qu'une fois par palier ; deux variantes ajoutées (structure + lecture à plat ;
  structure + droits déclarés, référence) ; faux positifs de la fusion par famille.
- 13_membres_groupes_keycloak.py : utilitaire d'extraction des appartenances (sortie pseudonymisée) ; inutilisable ici (Keycloak local partiel).
- Commandes : `python3 lab.py comparer` puis `python3 comportement.py` (≈ 15 à 25 min).

## Version du 15/11/2026 (v3) : option B, abus avec droits légitimes (I5)
- **I5** : un chef (légitime sur l'audit de SON agence, AML_ACCES) lit l'audit d'une AUTRE agence, même gabarit de requête que son usage normal. Effective sans RLS (P2), neutralisée par la RLS (tentative sans effet en P3 et P3+I4). Étiquette par l'effet.
- **Variable contextuelle** `hors_agence` (la requête vise-t-elle une agence ou un compte d'une autre agence que celle du compte ?) et **profil contextuel** : un profil (famille, tables sensibles touchées, hors-agence) rare en période d'apprentissage (< --seuil, 0,5 % par défaut) est jugé inhabituel.
- **Bruit légitime** : 5 % des consultations de compte du guichet et du chef visent un compte d'une autre agence ; 3 % des lectures d'audit du chef visent une autre agence (revue ponctuelle).
- **Mesure au niveau des expositions** : parmi les paires (compte, table) lisibles à tort, combien sont couvertes ? Pour le comportement, une exposition n'est couverte que si un abus effectif a été signalé.
- Fusion = structure OU profil contextuel ; l'ancienne fusion (structure OU forêt aléatoire) est conservée sous « Fusion simple ».
- ATTENTION : le journal est SIMULÉ et les abus utilisent des gabarits absents des profils normaux ; le score du profil contextuel au niveau des événements est donc optimiste par construction. Il ne mesure pas une performance réelle ; seul un journal réel (pgAudit) le permettrait.

## Version du 15/11/2026 (v4) : démonstration
- `python3 lab.py etat --palier 2|3 [--i4]` laisse le laboratoire dans l'état voulu ; `09_demo_pgadmin.sql` contient les blocs de démonstration A à H (pgAdmin ou psql, connexion en superutilisateur).
- Vérifié sur données synthétiques : P2 = fuite par la fonction (I2) ; P3 = 0 ligne ; P3 + I4 = fuite de retour et risque latent signalé.

## Version du 15/11/2026 (v5) : noms parlants
- `10_noms_parlants.sql` (exécuté en dernier par `lab.py`) : table `reel_config.alias` et vues `v_noms`, `v_expositions_noms`, `v_verite_noms`. Les étiquettes (`guichet_01`, `backoffice_migration`, `stagiaire`, `chef_01`...) sont des noms descriptifs (famille + numéro), JAMAIS des noms réels. Les rôles gardent leur pseudonyme ; `SET ROLE` utilise le pseudonyme (colonne `pseudonyme` de `v_noms`).

## Contenu du dépôt
- `00_*.sql` à `10_*.sql` : reconstruction du laboratoire (contenu, RBAC palier 2, RLS palier 3, imperfections I1 à I4, détecteur en SQL récursif, vérité par exécution, démonstration pgAdmin).
- `lab.py` : chargement de l'extrait et comparaison structure / lecture à plat ; `comportement.py` : couche comportementale et fusion ; `graphiques.py` : figures ; `13_membres_groupes_keycloak.py` : export des groupes Keycloak (pseudonymisé).
- `resultats/` : sorties du laboratoire.

## Données : non incluses
Les extraits anonymisés (événements, nœuds, arêtes), l'export Keycloak pseudonymisé et la table de correspondance d'anonymisation ne sont **pas** dans ce dépôt (voir `.gitignore`). Ils proviennent d'un système réel et restent hors dépôt.

## Seconde expérience : configurations aléatoires (contenu synthétique)
Base de TEST dédiée ; les rôles `reel_*` sont recréés à chaque lancement.

    python3 lab_alea.py --graines 20 --sortie resultats/resultats_alea.txt   # 20 graines x 6 régimes (quelques minutes) ; écrit aussi resultats/resultats_alea.json
    python3 gen_tableaux_alea.py resultats/resultats_alea.json tableaux_alea.tex   # tableaux LaTeX et figure, sans aucune valeur saisie à la main

## Mesures complémentaires (décembre 2026)
Voir `README_mesures.md` : E1 (has_table_privilege), E2 (sensibilité de I5), E3 (ablation), E5 (angles morts), E6 (temps de calcul). Sorties dans `resultats/resultats_e*.md`.
