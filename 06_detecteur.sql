-- 06 : DÉTECTEUR STRUCTUREL (graphe construit depuis les catalogues), sensible à la RLS
--  Noeuds : rôles, 'table:schema.table', 'fn:schema.fonction'
--  Arêtes : INHERITS, GRANT(SELECT), EXECUTE, OWNS, RUNS_AS, REFERENCES
--  R1 héritage indirect (>= 2 sauts) vers un rôle qui lit une table sensible
--  R2 fonction SECURITY DEFINER qui référence une table sensible, SAUF si la table est en RLS FORCÉE
--     et que le propriétaire de la fonction n'est ni superutilisateur ni BYPASSRLS (hypothèse : politiques restrictives)
--  R3 (risque latent, niveau configuration) : table en RLS activée mais NON forcée
CREATE OR REPLACE VIEW reel_config.v_aretes AS
SELECT r.rolname::text AS src, g.rolname::text AS dst, 'INHERITS'::text AS type
FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.member JOIN pg_roles g ON g.oid=m.roleid
WHERE m.inherit_option AND r.rolname LIKE 'reel\_%'
UNION ALL
SELECT gr.rolname::text, 'table:'||n.nspname||'.'||c.relname, 'GRANT'
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace AND n.nspname IN ('client_compte','export_aml','referentiel')
CROSS JOIN LATERAL aclexplode(c.relacl) a JOIN pg_roles gr ON gr.oid=a.grantee
WHERE c.relkind='r' AND a.privilege_type='SELECT'
UNION ALL
SELECT gr.rolname::text, 'fn:'||n.nspname||'.'||p.proname, 'EXECUTE'
FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace AND n.nspname IN ('client_compte','export_aml','referentiel')
CROSS JOIN LATERAL aclexplode(p.proacl) a JOIN pg_roles gr ON gr.oid=a.grantee
WHERE a.privilege_type='EXECUTE'
UNION ALL
SELECT o.rolname::text, 'table:'||n.nspname||'.'||c.relname, 'OWNS'
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace AND n.nspname IN ('client_compte','export_aml','referentiel')
JOIN pg_roles o ON o.oid=c.relowner WHERE c.relkind='r'
UNION ALL
SELECT 'fn:'||n.nspname||'.'||p.proname, o.rolname::text, 'RUNS_AS'
FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace AND n.nspname IN ('client_compte','export_aml','referentiel')
JOIN pg_roles o ON o.oid=p.proowner WHERE p.prosecdef
UNION ALL
SELECT 'fn:'||n.nspname||'.'||p.proname, 'table:'||tn.nspname||'.'||c.relname, 'REFERENCES'
FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace AND n.nspname IN ('client_compte','export_aml','referentiel')
JOIN pg_class c ON c.relkind='r' JOIN pg_namespace tn ON tn.oid=c.relnamespace AND tn.nspname IN ('client_compte','export_aml','referentiel')
  AND p.prosrc ~* ('\y'||tn.nspname||'\.'||c.relname||'\y')
WHERE p.prosecdef;

CREATE OR REPLACE VIEW reel_config.v_chemins AS
WITH RECURSIVE ch(depart, chemin, noeud, types, sauts_heritage) AS (
  SELECT r.rolname::text, ARRAY[r.rolname::text], r.rolname::text, ARRAY[]::text[], 0
  FROM pg_roles r WHERE r.rolcanlogin AND NOT r.rolsuper AND r.rolname LIKE 'reel\_u\_%'
  UNION ALL
  SELECT c.depart, c.chemin || a.dst, a.dst, c.types || a.type, c.sauts_heritage + (CASE WHEN a.type='INHERITS' THEN 1 ELSE 0 END)
  FROM ch c JOIN reel_config.v_aretes a ON a.src = c.noeud
  WHERE a.type IN ('INHERITS','GRANT','EXECUTE','REFERENCES') AND NOT a.dst = ANY (c.chemin)
    AND cardinality(c.chemin) < 8 AND c.noeud NOT LIKE 'table:%'
)
SELECT depart, chemin, noeud, types, sauts_heritage FROM ch WHERE noeud LIKE 'table:%';

CREATE OR REPLACE VIEW reel_config.v_acces_effectif AS
SELECT DISTINCT depart AS utilisateur, replace(noeud,'table:','') AS table_name
FROM reel_config.v_chemins WHERE NOT ('EXECUTE' = ANY (types));

CREATE OR REPLACE VIEW reel_config.v_fn_protegee AS
SELECT 'fn:'||n.nspname||'.'||p.proname AS fn, 'table:'||tn.nspname||'.'||c.relname AS tbl
FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace JOIN pg_roles o ON o.oid=p.proowner
JOIN pg_class c ON c.relkind='r' JOIN pg_namespace tn ON tn.oid=c.relnamespace
WHERE p.prosecdef AND c.relrowsecurity AND c.relforcerowsecurity AND NOT o.rolsuper AND NOT o.rolbypassrls;

CREATE OR REPLACE VIEW reel_config.v_expositions AS
SELECT DISTINCT depart AS utilisateur, replace(noeud,'table:','') AS table_sensible, 'heritage indirect'::text AS vecteur, array_to_string(chemin,' -> ') AS chemin
FROM reel_config.v_chemins
WHERE replace(noeud,'table:','') IN (SELECT table_name FROM reel_config.tables_sensibles)
  AND sauts_heritage >= 2 AND NOT ('EXECUTE' = ANY (types))
UNION
SELECT DISTINCT depart, replace(noeud,'table:',''), 'fonction SECURITY DEFINER', array_to_string(chemin,' -> ')
FROM reel_config.v_chemins ch
WHERE replace(noeud,'table:','') IN (SELECT table_name FROM reel_config.tables_sensibles)
  AND 'EXECUTE' = ANY (ch.types)
  AND NOT EXISTS (SELECT 1 FROM reel_config.v_acces_effectif e WHERE e.utilisateur=ch.depart AND e.table_name=replace(ch.noeud,'table:',''))
  AND NOT EXISTS (SELECT 1 FROM reel_config.v_fn_protegee pr WHERE pr.tbl = ch.noeud AND pr.fn = ANY (ch.chemin));

CREATE OR REPLACE VIEW reel_config.v_a_plat AS
SELECT DISTINCT ch.depart AS utilisateur, replace(ch.noeud,'table:','') AS table_sensible
FROM reel_config.v_chemins ch
WHERE replace(ch.noeud,'table:','') IN (SELECT table_name FROM reel_config.tables_sensibles)
  AND NOT ('EXECUTE' = ANY (ch.types)) AND ch.sauts_heritage <= 1;

CREATE OR REPLACE VIEW reel_config.v_latents AS
SELECT n.nspname||'.'||c.relname AS table_name, 'RLS activée mais non forcée (le propriétaire contourne la politique)'::text AS risque
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname IN ('client_compte','export_aml','referentiel') AND c.relkind='r' AND c.relrowsecurity AND NOT c.relforcerowsecurity;
