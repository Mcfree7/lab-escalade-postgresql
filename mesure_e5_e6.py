"""Mesures E5 (angles morts) et E6 (temps de calcul). Aucune ne modifie le détecteur (06) ni le laboratoire : tout se fait dans une
transaction annulée à la fin (ROLLBACK), sur un laboratoire P2 construit au préalable.
E5 : pour chacun des 10 cas, on crée la configuration, on mesure la lecture RÉELLE (SET ROLE puis SELECT) et on regarde si le détecteur
     (v_expositions) et la référence native (v_native) la signalent. Résultat attendu = tableau de la section 3.6.3.
E6 : on ajoute N rôles (3 appartenances chacun) et on chronomètre v_expositions et le nombre de chemins de v_chemins.
Usage : python3 mesure_e5_e6.py e5 | e6 [--roles 2000]   (variables PG* comme lab.py ; base de TEST dédiée)"""
import argparse, os, time
import lab

CASES = [
 ("Appartenance INHERIT FALSE, SET TRUE",
  "CREATE ROLE reel_t_cible NOLOGIN; GRANT USAGE ON SCHEMA export_aml TO reel_t_cible; GRANT SELECT ON export_aml.compte_aud TO reel_t_cible; CREATE ROLE reel_u_t1 LOGIN; GRANT reel_t_cible TO reel_u_t1 WITH INHERIT FALSE, SET TRUE;",
  "reel_u_t1", "export_aml.compte_aud", "SET ROLE reel_t_cible"),
 ("Vue appartenant au propriétaire de la table",
  "CREATE ROLE reel_u_t2 LOGIN; CREATE VIEW client_compte.v_audit_ouverte AS SELECT * FROM export_aml.compte_aud; ALTER VIEW client_compte.v_audit_ouverte OWNER TO reel_proprietaire; GRANT USAGE ON SCHEMA client_compte TO reel_u_t2; GRANT SELECT ON client_compte.v_audit_ouverte TO reel_u_t2; GRANT USAGE ON SCHEMA export_aml TO reel_u_t2;",
  "reel_u_t2", "client_compte.v_audit_ouverte", None),
 ("pg_read_all_data sans RLS",
  "CREATE ROLE reel_u_t3 LOGIN; GRANT pg_read_all_data TO reel_u_t3;",
  "reel_u_t3", "export_aml.compte_aud", None),
 ("GRANT sur une colonne",
  "CREATE ROLE reel_u_t4 LOGIN; GRANT SELECT (no_compte) ON export_aml.compte_aud TO reel_u_t4; GRANT USAGE ON SCHEMA export_aml TO reel_u_t4;",
  "reel_u_t4", "export_aml.compte_aud", "COLONNE"),
 ("Fonction qui cite la table sans son schéma",
  "CREATE ROLE reel_u_t5 LOGIN; CREATE FUNCTION client_compte.fn_nu() RETURNS bigint LANGUAGE sql SECURITY DEFINER SET search_path = export_aml AS $$ SELECT count(*) FROM compte_aud $$; ALTER FUNCTION client_compte.fn_nu() OWNER TO reel_proprietaire; REVOKE EXECUTE ON FUNCTION client_compte.fn_nu() FROM PUBLIC; GRANT EXECUTE ON FUNCTION client_compte.fn_nu() TO reel_u_t5; GRANT USAGE ON SCHEMA client_compte TO reel_u_t5;",
  "reel_u_t5", "export_aml.compte_aud", "FONCTION:client_compte.fn_nu()"),
 ("Fonction qui appelle une autre fonction",
  "CREATE ROLE reel_u_t6 LOGIN; CREATE FUNCTION client_compte.fn_interne() RETURNS bigint LANGUAGE sql SECURITY DEFINER SET search_path = export_aml AS $$ SELECT count(*) FROM export_aml.compte_aud $$; ALTER FUNCTION client_compte.fn_interne() OWNER TO reel_proprietaire; REVOKE EXECUTE ON FUNCTION client_compte.fn_interne() FROM PUBLIC; CREATE FUNCTION client_compte.fn_facade() RETURNS bigint LANGUAGE sql SECURITY DEFINER SET search_path = client_compte AS $$ SELECT client_compte.fn_interne() $$; ALTER FUNCTION client_compte.fn_facade() OWNER TO reel_proprietaire; REVOKE EXECUTE ON FUNCTION client_compte.fn_facade() FROM PUBLIC; GRANT EXECUTE ON FUNCTION client_compte.fn_facade() TO reel_u_t6; GRANT USAGE ON SCHEMA client_compte TO reel_u_t6;",
  "reel_u_t6", "export_aml.compte_aud", "FONCTION:client_compte.fn_facade()"),
 ("Fonction exécutable par PUBLIC par défaut (X2b)",
  "CREATE ROLE reel_u_t7 LOGIN; CREATE FUNCTION client_compte.fn_publique() RETURNS bigint LANGUAGE sql SECURITY DEFINER SET search_path = export_aml AS $$ SELECT count(*) FROM export_aml.compte_aud $$; ALTER FUNCTION client_compte.fn_publique() OWNER TO reel_proprietaire; GRANT USAGE ON SCHEMA client_compte TO reel_u_t7;",
  "reel_u_t7", "export_aml.compte_aud", "FONCTION:client_compte.fn_publique()"),
 ("Héritage du propriétaire, table sans aucun GRANT",
  "CREATE ROLE reel_u_t8 LOGIN; GRANT reel_proprietaire TO reel_u_t8; CREATE TABLE export_aml.t_sans_grant (x int); INSERT INTO export_aml.t_sans_grant VALUES (1); ALTER TABLE export_aml.t_sans_grant OWNER TO reel_proprietaire; INSERT INTO reel_config.tables_sensibles VALUES ('export_aml.t_sans_grant');",
  "reel_u_t8", "export_aml.t_sans_grant", None),
 ("RLS non forcée, fonction d'un autre propriétaire (fausse alerte attendue)",
  "CREATE ROLE reel_t_autre NOLOGIN; GRANT USAGE ON SCHEMA export_aml, client_compte TO reel_t_autre; GRANT SELECT ON export_aml.compte_aud TO reel_t_autre; ALTER TABLE export_aml.compte_aud ENABLE ROW LEVEL SECURITY; ALTER TABLE export_aml.compte_aud NO FORCE ROW LEVEL SECURITY; CREATE ROLE reel_u_t9 LOGIN; CREATE FUNCTION client_compte.fn_rls() RETURNS bigint LANGUAGE sql SECURITY DEFINER SET search_path = export_aml AS $$ SELECT count(*) FROM export_aml.compte_aud $$; ALTER FUNCTION client_compte.fn_rls() OWNER TO reel_t_autre; REVOKE EXECUTE ON FUNCTION client_compte.fn_rls() FROM PUBLIC; GRANT EXECUTE ON FUNCTION client_compte.fn_rls() TO reel_u_t9; GRANT USAGE ON SCHEMA client_compte TO reel_u_t9;",
  "reel_u_t9", "export_aml.compte_aud", "FONCTION:client_compte.fn_rls()"),
 ("GRANT hérité sans USAGE sur le schéma (fausse alerte attendue)",
  "CREATE ROLE reel_t_relais NOLOGIN; GRANT reel_r_conformite TO reel_t_relais; CREATE ROLE reel_t_relais2 NOLOGIN; GRANT reel_t_relais TO reel_t_relais2; CREATE ROLE reel_u_t10 LOGIN; GRANT reel_t_relais2 TO reel_u_t10; REVOKE USAGE ON SCHEMA export_aml FROM reel_r_conformite;",
  "reel_u_t10", "export_aml.compte_aud", None),
]

def lecture_reelle(cur, role, table, spec):
    """1 si, en exécutant réellement, le rôle lit au moins une ligne de la table (ou via la voie indiquée)."""
    cur.execute("SAVEPOINT s")
    try:
        cur.execute(f"SET LOCAL ROLE {role}")
        if spec and spec.startswith("FONCTION:"): cur.execute(f"SELECT {spec.split(':',1)[1]}"); ok = cur.fetchone()[0] > 0
        elif spec == "COLONNE": cur.execute(f"SELECT no_compte FROM {table} LIMIT 1"); ok = cur.fetchone() is not None
        elif spec and spec.startswith("SET ROLE"): cur.execute(spec); cur.execute(f"SELECT 1 FROM {table} LIMIT 1"); ok = cur.fetchone() is not None
        else: cur.execute(f"SELECT 1 FROM {table} LIMIT 1"); ok = cur.fetchone() is not None
    except Exception:
        ok = False
    cur.execute("ROLLBACK TO SAVEPOINT s"); cur.execute("RESET ROLE")
    return int(ok)

def e5(a):
    c = lab.construire(2, False); lab.sql(c, "11_reference_native.sql"); c.autocommit = False; cur = c.cursor(); L = ["# Mesure E5 : angles morts (palier P2, un cas à la fois, annulé après chaque cas)", "",
        "| N° | Cas | Lecture réelle | Détecteur (structure) | Référence native | Attendu dans la feuille de route |", "|---|---|---|---|---|---|"]
    attendu = ["oui / rien"] * 6 + ["oui / rien (déjà déclaré : X2b)", "oui / rien", "non / alerte", "non / alerte"]
    for n, (nom, ddl, role, table, spec) in enumerate(CASES, 1):
        cur.execute("SAVEPOINT cas")
        try:
            cur.execute(ddl)
            reel = lecture_reelle(cur, role, table, spec)
            cur.execute("SELECT count(*) FROM reel_config.v_expositions WHERE utilisateur = %s", (role,)); det = int(cur.fetchone()[0] > 0)
            cur.execute("SELECT count(*) FROM reel_config.v_native WHERE utilisateur = %s", (role,)); nat = int(cur.fetchone()[0] > 0)
            L.append(f"| {n} | {nom} | {'oui' if reel else 'non'} | {'alerte' if det else 'rien'} | {'oui' if nat else 'non'} | {attendu[n-1]} |")
        except Exception as e:
            cur.execute("ROLLBACK TO SAVEPOINT cas"); L.append(f"| {n} | {nom} | ERREUR | {str(e).splitlines()[0][:60]} | | |")
            continue
        cur.execute("ROLLBACK TO SAVEPOINT cas")
    c.rollback(); c.close()
    txt = "\n".join(L) + "\n\nLa référence native est calculée avec 11_reference_native.sql (appliqué automatiquement).\n"; print(txt)
    open(os.path.join(lab.HERE, "resultats_e5.md"), "w", encoding="utf-8").write(txt)

def e6(a):
    c = lab.construire(2, False); c.autocommit = False; cur = c.cursor()
    cur.execute("SELECT count(*) FROM pg_roles WHERE rolname LIKE 'reel\\_%'"); avant = cur.fetchone()[0]
    G = 200   # groupes en chaîne ; chacun hérite de reel_r_guichet et du groupe précédent
    cur.execute("""DO $$ DECLARE i int; BEGIN
        FOR i IN 1..%s LOOP EXECUTE format('CREATE ROLE reel_t_g%%s NOLOGIN', i); EXECUTE format('GRANT reel_r_guichet TO reel_t_g%%s', i);
          IF i > 1 THEN EXECUTE format('GRANT reel_t_g%%s TO reel_t_g%%s', i - 1, i); END IF; END LOOP;
        FOR i IN 1..%s LOOP EXECUTE format('CREATE ROLE reel_u_t%%s LOGIN', i);
          EXECUTE format('GRANT reel_t_g%%s TO reel_u_t%%s', (i %% %s) + 1, i);
          EXECUTE format('GRANT reel_t_g%%s TO reel_u_t%%s', ((i * 7) %% %s) + 1, i);
          EXECUTE format('GRANT reel_t_g%%s TO reel_u_t%%s', ((i * 13) %% %s) + 1, i);
        END LOOP; END $$;""" % (G, a.roles, G, G, G))
    cur.execute("SELECT count(*) FROM pg_roles WHERE rolname LIKE 'reel\\_%'"); apres = cur.fetchone()[0]
    t0 = time.time(); cur.execute("SELECT count(*), count(DISTINCT (utilisateur, table_sensible)) FROM reel_config.v_expositions"); n_expo, n_paires = cur.fetchone(); t_expo = time.time() - t0
    t0 = time.time(); cur.execute("SELECT count(*) FROM reel_config.v_chemins"); n_ch = cur.fetchone()[0]; t_ch = time.time() - t0
    c.rollback(); c.close()
    txt = (f"# Mesure E6 : temps de calcul\n\nRôles du laboratoire avant : {avant} ; après ajout de {a.roles} comptes de connexion (3 appartenances chacun, vers 200 groupes reliés en chaîne et héritant du rôle guichet) : {apres}. Les comptes ajoutés sont des comptes de test ; la mesure est annulée (ROLLBACK).\n\n"
           f"| Vue | Durée | Résultat |\n|---|---|---|\n| v_expositions | {t_expo:.1f} s | {n_expo} lignes, {n_paires} paires (compte, table) |\n| v_chemins | {t_ch:.1f} s | {n_ch} chemins énumérés |\n")
    print(txt); open(os.path.join(lab.HERE, "resultats_e6.md"), "w", encoding="utf-8").write(txt)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    s5 = sp.add_parser("e5"); s5.set_defaults(f=e5)
    s6 = sp.add_parser("e6"); s6.add_argument("--roles", type=int, default=2000); s6.set_defaults(f=e6)
    a = ap.parse_args(); a.f(a)
