-- 05 : I4 : lors d'une migration, FORCE ROW LEVEL SECURITY est retiré de la table d'audit (RLS reste activée)
ALTER TABLE export_aml.compte_aud NO FORCE ROW LEVEL SECURITY;
