# Mesures complémentaires (décembre 2026) : mode d'emploi

Ces scripts répondent à la feuille de route technique. **Aucun ne modifie le détecteur (06_detecteur.sql).**
Ils ont été testés sur un extrait SYNTHÉTIQUE : leurs chiffres ne sont pas des résultats. Seuls ceux de VOTRE laboratoire comptent.

| Fichier | Rôle |
|---|---|
| `11_reference_native.sql` | deux vues : `v_native` (has_table_privilege) et `v_native_moins_declare` |
| `mesure_e1.py` | E1 : lecture à plat / has_table_privilege / moins droits déclarés / structure, sur P2, P3, P3+I4 |
| `mesure_e2_e3.py` | E2 : sensibilité de I5 au seuil θ et au bruit (100 graines) ; E3 : ablation des méthodes de référence ; `verifier` contrôle les étiquettes |
| `mesure_e5_e6.py` | E5 : dix angles morts ; E6 : temps de calcul avec 2 000 comptes ajoutés |
| `comportement.py` | seul changement : `evenements()` accepte `bruit_compte` et `bruit_audit` (valeurs par défaut inchangées : 5 % et 3 %) |

## Lancer (dans la VM, comme pour lab.py)

    source ~/venv_memoire/bin/activate
    export PGHOST=localhost PGPORT=5432 PGUSER=postgres PGDATABASE=lab_reel
    read -s -p "Mot de passe postgres : " PGPASSWORD; export PGPASSWORD; echo
    python3 mesure_e1.py                      # ~ 1 min ; écrit resultats_e1.md
    python3 mesure_e2_e3.py verifier          # DOIT afficher « VÉRIFICATION RÉUSSIE » avant E2 et E3
    python3 mesure_e2_e3.py e2 --graines 100  # quelques minutes ; écrit resultats_e2.md
    python3 mesure_e2_e3.py e3 --graines 10   # écrit resultats_e3.md
    python3 mesure_e5_e6.py e5                # écrit resultats_e5.md
    python3 mesure_e5_e6.py e6 --roles 2000   # écrit resultats_e6.md

Base de TEST dédiée uniquement (jamais `sgdf`) : les scripts créent et annulent des rôles `reel_*`.
Pour mesurer sur le contenu réel, charger l'extrait avec `lab.py charger` comme d'habitude, puis lancer ces scripts.

## Limites à connaître
- E2 et E3 ne rejouent pas les requêtes : au palier P2, l'étiquette de chaque abus est connue d'avance. `verifier` le démontre en exécutant réellement deux journaux et en comparant (0 étiquette différente attendue).
- E3 : Isolation Forest est lancé avec `contamination = 0.01` (choix du script, à citer tel quel dans le mémoire).
- E6 : la forme du graphe ajouté (200 groupes en chaîne, 3 appartenances par compte) est un choix du script ; citez-la avec le résultat.
- E5 : le cas 8 (héritage du propriétaire) est vu par `has_table_privilege`, pas par le détecteur.
