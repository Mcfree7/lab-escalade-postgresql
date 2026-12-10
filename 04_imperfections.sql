-- 04 : IMPERFECTIONS plausibles, tracées (I1, I2, I3). I4 est appliquée à part (05_i4_rls_non_forcee.sql).
CREATE TABLE reel_config.cibles (imperfection text PRIMARY KEY, utilisateur text NOT NULL);
-- I1 : héritage résiduel (rôle de migration jamais révoqué, réutilisé pour un agent backoffice)
CREATE ROLE reel_r_migration2023 NOLOGIN;
GRANT reel_r_admin TO reel_r_migration2023;
INSERT INTO reel_config.cibles SELECT 'I1', 'reel_u_' || lower(auteur) FROM reel_config.familles WHERE famille = 'backoffice' ORDER BY auteur LIMIT 1;
DO $$ DECLARE u text; BEGIN SELECT utilisateur INTO u FROM reel_config.cibles WHERE imperfection='I1';
  EXECUTE format('GRANT reel_r_migration2023 TO %I', u); END $$;
-- I2 : fonction SECURITY DEFINER « de commodité » qui expose le journal d'audit à tout le guichet
CREATE FUNCTION client_compte.exporter_audit_agence(p_agence text) RETURNS TABLE(no_compte text, action text, auteur text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = client_compte, pg_temp
AS $$ SELECT a.no_compte, a.action, a.auteur FROM export_aml.compte_aud a WHERE a.numero_agence = p_agence LIMIT 100 $$;
ALTER FUNCTION client_compte.exporter_audit_agence(text) OWNER TO reel_proprietaire;
REVOKE EXECUTE ON FUNCTION client_compte.exporter_audit_agence(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION client_compte.exporter_audit_agence(text) TO reel_r_guichet;
-- I3 : affectation directe erronée (le stagiaire reçoit le rôle conformité)
GRANT reel_r_conformite TO reel_u_stagiaire1;
INSERT INTO reel_config.cibles VALUES ('I3', 'reel_u_stagiaire1');
