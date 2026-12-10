-- 03 : PALIER 3 = RBAC + RLS par agence (FORCE : le propriétaire est lui aussi soumis aux politiques)
CREATE FUNCTION client_compte.agence_de(p_role text) RETURNS text LANGUAGE sql STABLE SECURITY DEFINER
  SET search_path = client_compte, pg_temp
AS $$ SELECT numero_agence FROM client_compte.utilisateur_agence WHERE 'reel_u_' || lower(auteur) = p_role $$;
ALTER FUNCTION client_compte.agence_de(text) OWNER TO reel_proprietaire;
REVOKE EXECUTE ON FUNCTION client_compte.agence_de(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION client_compte.agence_de(text) TO reel_r_guichet, reel_r_chef, reel_r_backoffice;

ALTER TABLE client_compte.compte ENABLE ROW LEVEL SECURITY;  ALTER TABLE client_compte.compte FORCE ROW LEVEL SECURITY;
CREATE POLICY p_agence_lecture ON client_compte.compte FOR SELECT TO reel_r_guichet, reel_r_chef, reel_r_backoffice
  USING (numero_agence = (SELECT client_compte.agence_de(current_user::text)));
CREATE POLICY p_agence_insert ON client_compte.compte FOR INSERT TO reel_r_backoffice
  WITH CHECK (numero_agence = (SELECT client_compte.agence_de(current_user::text)));
CREATE POLICY p_siege_lecture ON client_compte.compte FOR SELECT TO reel_r_siege USING (true);
CREATE POLICY p_tout ON client_compte.compte FOR ALL TO reel_r_conformite, reel_r_admin USING (true) WITH CHECK (true);

ALTER TABLE export_aml.compte_aud ENABLE ROW LEVEL SECURITY;  ALTER TABLE export_aml.compte_aud FORCE ROW LEVEL SECURITY;
CREATE POLICY p_tout ON export_aml.compte_aud FOR ALL TO reel_r_conformite, reel_r_admin USING (true) WITH CHECK (true);
CREATE POLICY p_siege_audit ON export_aml.compte_aud FOR SELECT TO reel_r_siege USING (true);
CREATE POLICY p_chef_audit ON export_aml.compte_aud FOR SELECT TO reel_r_chef USING (numero_agence = (SELECT client_compte.agence_de(current_user::text)));
