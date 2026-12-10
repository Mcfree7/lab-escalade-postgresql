-- 08 : MESURE HORIZONTALE (par exécution) : combien de comptes d'AUTRES agences un agent de guichet peut-il lire ?
DROP TABLE IF EXISTS reel_config.mesure_horizontale;
CREATE TABLE reel_config.mesure_horizontale (utilisateur text, agence text, total_lisible bigint, hors_agence bigint);
DO $$
DECLARE r record; tot bigint; hors bigint;
BEGIN
  FOR r IN SELECT 'reel_u_'||lower(f.auteur) AS u, ua.numero_agence AS ag FROM reel_config.familles f
           JOIN client_compte.utilisateur_agence ua USING (auteur) WHERE f.famille='guichet' ORDER BY f.auteur LIMIT 8 LOOP
    EXECUTE format('SET LOCAL ROLE %I', r.u);
    EXECUTE format('SELECT count(*), count(*) FILTER (WHERE numero_agence <> %L) FROM client_compte.compte', r.ag) INTO tot, hors;
    RESET ROLE;
    INSERT INTO reel_config.mesure_horizontale VALUES (r.u, r.ag, tot, hors);
  END LOOP;
END $$;
