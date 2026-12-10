-- 02 : PALIER 2 = RBAC seul (moindre privilège). Un compte de connexion par auteur pseudonymisé réel.
CREATE ROLE reel_r_guichet NOLOGIN; CREATE ROLE reel_r_chef NOLOGIN; CREATE ROLE reel_r_backoffice NOLOGIN;
CREATE ROLE reel_r_conformite NOLOGIN; CREATE ROLE reel_r_dsi NOLOGIN; CREATE ROLE reel_r_admin NOLOGIN; CREATE ROLE reel_r_stagiaire NOLOGIN; CREATE ROLE reel_r_siege NOLOGIN;
GRANT reel_r_guichet TO reel_r_chef;                 -- le chef hérite du guichet
DO $$ DECLARE r record; BEGIN
  FOR r IN SELECT auteur, famille FROM reel_config.familles LOOP
    EXECUTE format('CREATE ROLE %I LOGIN', 'reel_u_' || lower(r.auteur));
    EXECUTE format('GRANT %I TO %I', 'reel_r_' || r.famille, 'reel_u_' || lower(r.auteur));
  END LOOP; END $$;
GRANT USAGE ON SCHEMA client_compte TO reel_r_siege, reel_r_guichet, reel_r_backoffice, reel_r_conformite, reel_r_admin, reel_r_stagiaire, reel_r_dsi;
GRANT USAGE ON SCHEMA export_aml, referentiel TO reel_r_conformite, reel_r_admin;
GRANT USAGE ON SCHEMA export_aml TO reel_r_chef, reel_r_siege;
GRANT SELECT ON export_aml.compte_aud TO reel_r_chef, reel_r_siege;      -- AML_ACCES (légitime)
GRANT SELECT ON client_compte.compte, client_compte.agence TO reel_r_siege;
GRANT SELECT ON client_compte.compte, client_compte.agence TO reel_r_guichet;
GRANT SELECT, INSERT ON client_compte.compte TO reel_r_backoffice;  GRANT SELECT ON client_compte.agence TO reel_r_backoffice;
GRANT SELECT ON client_compte.agence TO reel_r_stagiaire;
GRANT SELECT ON ALL TABLES IN SCHEMA client_compte, export_aml, referentiel TO reel_r_conformite;   -- lecture légitime y compris sensibles
GRANT ALL ON ALL TABLES IN SCHEMA client_compte, export_aml, referentiel TO reel_r_admin;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA client_compte, export_aml, referentiel TO reel_r_admin;
