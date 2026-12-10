-- 09 : DÉMONSTRATION EN DIRECT (pgAdmin, outil de requêtes, connexion en SUPERUTILISATEUR sur la base lab_reel)
-- Préparer l'état voulu dans un terminal :  python3 lab.py etat --palier 2     (ou --palier 3, ou --palier 3 --i4)
-- Exécuter les blocs UN PAR UN (sélectionner le bloc, F5). Les comptes sont pseudonymisés (reel_u_kXXXX).

-- ===== A. Qui sont les comptes de la démonstration ? (cibles des imperfections + un agent de guichet) =====
SELECT imperfection, utilisateur FROM reel_config.cibles ORDER BY 1;
SELECT 'reel_u_' || lower(auteur) AS guichet_exemple FROM reel_config.familles WHERE famille = 'guichet' ORDER BY auteur LIMIT 1;
SELECT numero_agence AS agence_exemple FROM export_aml.compte_aud WHERE numero_agence IS NOT NULL GROUP BY 1 ORDER BY count(*) DESC LIMIT 1;
-- NOMS PARLANTS (script 10) : les pseudonymes reel_u_kXXXX sont aussi affichés sous une étiquette lisible (famille + numéro, jamais un nom réel) :
SELECT alias, pseudonyme, famille FROM reel_config.v_noms WHERE alias IN ('guichet_01','backoffice_migration','stagiaire','chef_01','siege_01','conformite','admin','dsi') ORDER BY famille, alias;
-- guichet_01 = le guichet_exemple. SET ROLE exige le pseudonyme (colonne « pseudonyme »).
-- Dans la suite, remplacer reel_u_k0030 par le compte « guichet_exemple » et 'AGENCE_X' par l'« agence_exemple » obtenus ci-dessus.

-- ===== B. Un agent de guichet fait son travail normal : il voit les comptes (palier 3 : seulement ceux de son agence) =====
SET ROLE reel_u_k0030;
SELECT count(*) AS comptes_visibles FROM client_compte.compte;
RESET ROLE;

-- ===== C. Le même agent tente de lire directement l'audit : REFUSÉ (message d'erreur attendu) =====
SET ROLE reel_u_k0030;
SELECT * FROM export_aml.compte_aud LIMIT 5;      -- ERREUR : permission denied
RESET ROLE;

-- ===== D. Mais il appelle la fonction « de commodité » (imperfection I2) : palier 2 = fuite ; palier 3 = 0 ligne ; palier 3 + I4 = fuite =====
SET ROLE reel_u_k0030;
SELECT count(*) AS lignes_audit_obtenues FROM client_compte.exporter_audit_agence('AGENCE_X');
RESET ROLE;

-- ===== E. Le DÉTECTEUR STRUCTUREL répond : qui peut atteindre une table sensible, par quel chemin ? =====
SELECT utilisateur, table_sensible, vecteur, chemin FROM reel_config.v_expositions_noms ORDER BY vecteur, utilisateur LIMIT 12;   -- noms parlants ; (pseudonymes : reel_config.v_expositions)
SELECT vecteur, count(*) FROM reel_config.v_expositions GROUP BY 1;
SELECT * FROM reel_config.v_latents;        -- risque latent : table en RLS non forcée (palier 3 + I4)

-- ===== F. VÉRITÉ obtenue en EXÉCUTANT les lectures (indépendante du détecteur) et comparaison =====
SELECT imperfection, count(*) AS expositions_reelles FROM reel_config.v_verite GROUP BY 1 ORDER BY 1;
SELECT utilisateur, table_sensible, imperfection FROM reel_config.v_verite_noms WHERE imperfection <> 'I2' ORDER BY 3, 1;   -- I1 et I3 sous leurs noms parlants
SELECT 'structure' AS methode, count(*) AS vrais_positifs FROM reel_config.v_expositions e JOIN reel_config.v_verite v
  ON v.utilisateur = e.utilisateur AND v.table_sensible = e.table_sensible
UNION ALL
SELECT 'lecture à plat', count(*) FROM reel_config.v_a_plat p JOIN reel_config.v_verite v
  ON v.utilisateur = p.utilisateur AND v.table_sensible = p.table_sensible;

-- ===== G. Mesure de l'effet de la RLS : comptes lisibles hors de l'agence par 8 agents de guichet =====
SELECT round(avg(total_lisible)) AS comptes_lisibles_en_moyenne, round(avg(hors_agence)) AS dont_hors_agence FROM reel_config.mesure_horizontale;

-- ===== H. Cas I3 (invisible à la structure) : le stagiaire reçoit le rôle conformité par erreur =====
SELECT * FROM reel_config.cibles WHERE imperfection = 'I3';
-- (voir comportement.py : le profil contextuel le signale ; la structure seule non)
