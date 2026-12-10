-- 00 : remise à zéro du laboratoire (garde reel_raw = extrait brut)
DROP SCHEMA IF EXISTS client_compte, export_aml, referentiel, reel_config CASCADE;
DO $$ DECLARE r record; BEGIN
  FOR r IN SELECT rolname FROM pg_roles WHERE rolname LIKE 'reel\_%' LOOP EXECUTE format('DROP OWNED BY %I CASCADE', r.rolname); END LOOP;
  FOR r IN SELECT rolname FROM pg_roles WHERE rolname LIKE 'reel\_%' LOOP EXECUTE format('DROP ROLE %I', r.rolname); END LOOP;
END $$;
