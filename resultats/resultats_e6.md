# Mesure E6 : temps de calcul

Rôles du laboratoire avant : 128 ; après ajout de 2000 comptes de connexion (3 appartenances chacun, vers 200 groupes reliés en chaîne et héritant du rôle guichet) : 2328. Les comptes ajoutés sont des comptes de test ; la mesure est annulée (ROLLBACK).

| Vue | Durée | Résultat |
|---|---|---|
| v_expositions | 2.1 s | 23710 lignes, 2070 paires (compte, table) |
| v_chemins | 0.4 s | 82943 chemins énumérés |
