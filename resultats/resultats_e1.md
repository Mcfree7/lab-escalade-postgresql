# Mesure E1 : référence native has_table_privilege (valeurs de CE laboratoire)

## P2 : RBAC seul + I1, I2, I3
Expositions réelles : 72 paires (imperfections effectives : I1, I2, I3)

| Méthode | I1 | I2 | I3 | Fausses alertes |
|---|---|---|---|---|
| lecture à plat | 0/2 | 0/68 | 2/2 | 22 |
| has_table_privilege | 2/2 | 0/68 | 2/2 | 22 |
| has_table_privilege moins droits déclarés | 2/2 | 0/68 | 2/2 | 0 |
| structure (R1 + R2) | 2/2 | 68/68 | 0/2 | 0 |

## P3 : RBAC + RLS forcée + I1, I2, I3
Expositions réelles : 4 paires (imperfections effectives : I1, I3)

| Méthode | I1 | I3 | Fausses alertes |
|---|---|---|---|
| lecture à plat | 0/2 | 2/2 | 22 |
| has_table_privilege | 2/2 | 2/2 | 22 |
| has_table_privilege moins droits déclarés | 2/2 | 2/2 | 0 |
| structure (R1 + R2) | 2/2 | 0/2 | 0 |

## P3 + I4 (RLS non forcée)
Expositions réelles : 72 paires (imperfections effectives : I1, I2, I3)

| Méthode | I1 | I2 | I3 | Fausses alertes |
|---|---|---|---|---|
| lecture à plat | 0/2 | 0/68 | 2/2 | 22 |
| has_table_privilege | 2/2 | 0/68 | 2/2 | 22 |
| has_table_privilege moins droits déclarés | 2/2 | 0/68 | 2/2 | 0 |
| structure (R1 + R2) | 2/2 | 68/68 | 0/2 | 0 |
