-- 11 : RÉFÉRENCE NATIVE (mesure E1). Ne modifie PAS le détecteur (06) : ajoute seulement deux vues de comparaison.
--  v_native               : paires (compte, table sensible) pour lesquelles PostgreSQL répond « oui » à
--                           has_table_privilege(compte, table, 'SELECT') (droits directs et hérités ; ne voit ni la RLS ni les fonctions)
--  v_native_moins_declare : v_native privée des paires que la famille du compte a LÉGITIMEMENT le droit de lire (reel_config.legitime)
CREATE OR REPLACE VIEW reel_config.v_native AS
SELECT r.rolname::text AS utilisateur, t.table_name AS table_sensible
FROM pg_roles r CROSS JOIN reel_config.tables_sensibles t
WHERE r.rolname LIKE 'reel\_u\_%' AND NOT r.rolsuper AND has_table_privilege(r.oid, t.table_name, 'SELECT');

CREATE OR REPLACE VIEW reel_config.v_native_moins_declare AS
SELECT n.utilisateur, n.table_sensible
FROM reel_config.v_native n
JOIN reel_config.familles f ON 'reel_u_' || lower(f.auteur) = n.utilisateur
WHERE NOT EXISTS (SELECT 1 FROM reel_config.legitime l WHERE l.famille = f.famille AND l.table_name = n.table_sensible);
