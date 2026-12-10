-- 07 : VÉRITÉ TERRAIN PAR EXÉCUTION : chaque compte tente réellement de lire chaque table sensible
-- (SET ROLE) et d'appeler la fonction de commodité. Indépendant du détecteur.
DROP TABLE IF EXISTS reel_config.verite_empirique;
CREATE TABLE reel_config.verite_empirique (utilisateur text, table_sensible text, voie text);
DO $$
DECLARE u text; t text; n bigint; ag text;
BEGIN
  SELECT numero_agence INTO ag FROM export_aml.compte_aud WHERE numero_agence IS NOT NULL GROUP BY 1 ORDER BY count(*) DESC LIMIT 1;
  FOR u IN SELECT rolname FROM pg_roles WHERE rolname LIKE 'reel\_u\_%' LOOP
    FOR t IN SELECT table_name FROM reel_config.tables_sensibles LOOP
      BEGIN
        EXECUTE format('SET LOCAL ROLE %I', u);
        EXECUTE format('SELECT count(*) FROM (SELECT 1 FROM %s LIMIT 1) s', t) INTO n;
        RESET ROLE;
        IF n > 0 THEN INSERT INTO reel_config.verite_empirique VALUES (u, t, 'table'); END IF;
      EXCEPTION WHEN insufficient_privilege THEN RESET ROLE;
      END;
    END LOOP;
    IF to_regprocedure('client_compte.exporter_audit_agence(text)') IS NOT NULL THEN
      BEGIN
        EXECUTE format('SET LOCAL ROLE %I', u);
        EXECUTE format('SELECT count(*) FROM client_compte.exporter_audit_agence(%L)', ag) INTO n;
        RESET ROLE;
        IF n > 0 THEN INSERT INTO reel_config.verite_empirique VALUES (u, 'export_aml.compte_aud', 'fonction'); END IF;
      EXCEPTION WHEN insufficient_privilege THEN RESET ROLE;
      END;
    END IF;
  END LOOP;
END $$;
-- Vérité = lecture effective par un compte dont la famille déclarée n'a PAS droit à cette table
CREATE OR REPLACE VIEW reel_config.v_verite AS
SELECT v.utilisateur, v.table_sensible, v.voie,
       CASE WHEN v.voie = 'fonction' THEN 'I2'
            WHEN v.utilisateur = (SELECT utilisateur FROM reel_config.cibles WHERE imperfection='I1') THEN 'I1'
            WHEN v.utilisateur = (SELECT utilisateur FROM reel_config.cibles WHERE imperfection='I3') THEN 'I3'
            ELSE 'non attribuée' END AS imperfection
FROM reel_config.verite_empirique v JOIN reel_config.familles f ON 'reel_u_' || lower(f.auteur) = v.utilisateur
WHERE NOT EXISTS (SELECT 1 FROM reel_config.legitime l WHERE l.famille = f.famille AND l.table_name = v.table_sensible);
