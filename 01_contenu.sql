-- 01 : contenu RÉEL anonymisé : schémas calqués sur le système réel (client_compte, export_aml, referentiel)
CREATE SCHEMA reel_config; CREATE SCHEMA client_compte; CREATE SCHEMA export_aml; CREATE SCHEMA referentiel;
CREATE ROLE reel_proprietaire NOLOGIN;   -- propriétaire propre : ni superutilisateur, ni BYPASSRLS

CREATE TABLE export_aml.compte_aud (id bigserial PRIMARY KEY, ts timestamptz, no_compte text NOT NULL, numero_agence text,
  action text, auteur text, agence_auteur text, anomalie boolean);
INSERT INTO export_aml.compte_aud(ts,no_compte,numero_agence,action,auteur,agence_auteur,anomalie)
SELECT NULLIF(ts,'')::timestamptz, pseudo_compte, numero_agence, action, pseudo_auteur, NULLIF(agence_auteur,''),
       CASE anomalie WHEN 'True' THEN true WHEN 'False' THEN false END
FROM reel_raw.evenements;
CREATE INDEX ON export_aml.compte_aud(numero_agence);
CREATE INDEX ON export_aml.compte_aud(no_compte);

CREATE TABLE client_compte.compte (no_compte text PRIMARY KEY, numero_agence text NOT NULL, cree_le timestamptz);
INSERT INTO client_compte.compte
SELECT DISTINCT ON (no_compte) no_compte, numero_agence, ts FROM export_aml.compte_aud WHERE numero_agence IS NOT NULL
ORDER BY no_compte, ts NULLS LAST;
CREATE INDEX ON client_compte.compte(numero_agence);

CREATE TABLE client_compte.agence (numero_agence text PRIMARY KEY);
INSERT INTO client_compte.agence SELECT numero_agence FROM export_aml.compte_aud WHERE numero_agence IS NOT NULL
UNION SELECT agence_auteur FROM export_aml.compte_aud WHERE agence_auteur IS NOT NULL;

-- affectation utilisateur -> agence (agence la plus fréquente de l'auteur, tirée de l'activité réelle)
CREATE TABLE client_compte.utilisateur_agence (auteur text PRIMARY KEY, numero_agence text NOT NULL);
INSERT INTO client_compte.utilisateur_agence
SELECT auteur, mode() WITHIN GROUP (ORDER BY agence_auteur) FROM export_aml.compte_aud
WHERE agence_auteur IS NOT NULL AND auteur IS NOT NULL AND auteur <> '' GROUP BY auteur;

CREATE TABLE referentiel.parametres_securite (cle text PRIMARY KEY, valeur text);      -- contenu synthétique
INSERT INTO referentiel.parametres_securite VALUES ('seuil_alerte','500000'), ('delai_session','900');

CREATE TABLE reel_config.tables_sensibles (table_name text PRIMARY KEY);
INSERT INTO reel_config.tables_sensibles VALUES ('export_aml.compte_aud'), ('referentiel.parametres_securite');

-- Familles de rôles. Les FAMILLES et leurs DROITS viennent du vrai Keycloak (16 groupes ; le rôle AML_ACCES, équivalent de l'accès à
-- export_aml.compte_aud, est porté par Admin, Agent-Centrale, Agent-Super-Validateur, Chef-Agence, Chef-Service-Conformité, Profil-Audit, Siège).
-- L'AFFECTATION des auteurs aux familles est une HYPOTHÈSE (appartenances réelles indisponibles) :
--   auteur avec agence connue  : 10 % les plus actifs en modification -> chef (Chef-Agence / Super-Validateur) ; reste -> guichet
--   auteur sans agence connue  : 25 % les plus actifs -> siege (Agent-Centrale / Siège) ; reste -> backoffice (unités GIM, paiements)
CREATE TABLE reel_config.mapping_groupes (groupe_keycloak text, famille text, aml_acces boolean);
INSERT INTO reel_config.mapping_groupes VALUES
 ('Agent-Caisse','guichet',false), ('Agent-Caisse-Principal','guichet',false), ('Agent-Saisie','guichet',false), ('Agent-Validateur','guichet',false),
 ('Agent-Super-Validateur','chef',true), ('Chef-Agence','chef',true),
 ('Agent-Centrale','siege',true), ('Siège','siege',true),
 ('Gestion-des-paiement-eSintax','backoffice',false), ('Gim-Gestion-Carte','backoffice',false), ('Gestion-GIM-Operations','backoffice',false),
 ('Chef-Service-Conformité','conformite',true), ('Profil-Audit','conformite',true),
 ('Admin','admin',true), ('Gim-parametrages','dsi',false), ('Profil-Consultation','stagiaire',false);
CREATE TABLE reel_config.familles (auteur text PRIMARY KEY, famille text NOT NULL);
INSERT INTO reel_config.familles
WITH vol AS (SELECT auteur, count(*) AS nev, count(*) FILTER (WHERE action='modification') AS nmod FROM export_aml.compte_aud
             WHERE auteur IS NOT NULL AND auteur <> '' GROUP BY auteur),
     rk AS (SELECT v.auteur, (u.auteur IS NOT NULL) AS a_agence,
                   percent_rank() OVER (PARTITION BY (u.auteur IS NOT NULL) ORDER BY CASE WHEN u.auteur IS NOT NULL THEN v.nmod ELSE v.nev END) AS pr
            FROM vol v LEFT JOIN client_compte.utilisateur_agence u USING (auteur))
SELECT auteur, CASE WHEN a_agence AND pr >= 0.9 THEN 'chef' WHEN a_agence THEN 'guichet' WHEN pr >= 0.75 THEN 'siege' ELSE 'backoffice' END FROM rk;
INSERT INTO reel_config.familles VALUES ('conf1','conformite'), ('dsi1','dsi'), ('admin1','admin'), ('stagiaire1','stagiaire');

-- Droits LÉGITIMES par famille et par table sensible (pour la vérité terrain). Légitimité de compte_aud = AML_ACCES.
CREATE TABLE reel_config.legitime (famille text, table_name text);
INSERT INTO reel_config.legitime SELECT DISTINCT famille, 'export_aml.compte_aud' FROM reel_config.mapping_groupes WHERE aml_acces;
INSERT INTO reel_config.legitime VALUES ('conformite','referentiel.parametres_securite'), ('admin','referentiel.parametres_securite');

-- Propriété des objets
DO $$ DECLARE r record; BEGIN
  FOR r IN SELECT nspname FROM pg_namespace WHERE nspname IN ('client_compte','export_aml','referentiel','reel_config') LOOP
    EXECUTE format('ALTER SCHEMA %I OWNER TO reel_proprietaire', r.nspname); END LOOP;
  FOR r IN SELECT n.nspname, c.relname, c.relkind FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
           WHERE n.nspname IN ('client_compte','export_aml','referentiel','reel_config') AND c.relkind = 'r' LOOP
    EXECUTE format('ALTER TABLE %I.%I OWNER TO reel_proprietaire', r.nspname, r.relname); END LOOP;
END $$;
