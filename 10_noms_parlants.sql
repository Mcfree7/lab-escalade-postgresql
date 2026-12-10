-- 10 : NOMS PARLANTS pour la démonstration et les captures d'écran.
-- Ce ne sont PAS des noms réels : des étiquettes descriptives (famille + numéro d'ordre) posées sur les pseudonymes.
-- Les rôles PostgreSQL gardent leur pseudonyme (reel_u_kXXXX) ; seules ces vues l'affichent sous une forme lisible.
CREATE TABLE reel_config.alias (utilisateur text PRIMARY KEY, alias text NOT NULL UNIQUE);
INSERT INTO reel_config.alias
SELECT 'reel_u_' || lower(f.auteur),
       CASE WHEN c.imperfection = 'I1' THEN 'backoffice_migration'
            WHEN count(*) OVER (PARTITION BY f.famille) = 1 THEN f.famille
            ELSE f.famille || '_' || lpad(row_number() OVER (PARTITION BY f.famille ORDER BY f.auteur)::text, 2, '0') END
FROM reel_config.familles f
LEFT JOIN reel_config.cibles c ON c.utilisateur = 'reel_u_' || lower(f.auteur) AND c.imperfection = 'I1';
CREATE VIEW reel_config.v_noms AS
  SELECT a.alias, a.utilisateur AS pseudonyme, f.famille FROM reel_config.alias a
  JOIN reel_config.familles f ON 'reel_u_' || lower(f.auteur) = a.utilisateur;
-- Les mêmes résultats que v_expositions / v_verite, avec des noms lisibles
CREATE VIEW reel_config.v_expositions_noms AS
  SELECT a.alias AS utilisateur, e.table_sensible, e.vecteur, replace(e.chemin, e.utilisateur, a.alias) AS chemin
  FROM reel_config.v_expositions e JOIN reel_config.alias a ON a.utilisateur = e.utilisateur;
CREATE VIEW reel_config.v_verite_noms AS
  SELECT a.alias AS utilisateur, v.table_sensible, v.imperfection
  FROM reel_config.v_verite v JOIN reel_config.alias a ON a.utilisateur = v.utilisateur;
