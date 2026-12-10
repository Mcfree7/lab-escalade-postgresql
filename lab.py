"""Laboratoire sur contenu RÉEL anonymisé : charge l'extrait, construit les paliers (RBAC, RBAC+RLS), injecte les
imperfections, mesure (vérité par exécution) et compare détecteur structurel / lecture à plat.
Connexion : variables libpq (PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE). Compte SUPERUTILISATEUR, base de TEST dédiée (ex. lab_reel).
  python3 lab.py charger --events DOSSIER_comportemental --graphe DOSSIER_graphe
  python3 lab.py comparer          # construit P2, P3 et P3+I4 et affiche la synthèse"""
import argparse, os, csv, sys, psycopg2
HERE = os.path.dirname(os.path.abspath(__file__))
def conn():
    c = psycopg2.connect(""); c.autocommit = True; return c
def sql(c, name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f: c.cursor().execute(f.read())
def q(c, s):
    cur = c.cursor(); cur.execute(s); return cur.fetchall()

def charger(a):
    c = conn(); cur = c.cursor()
    cur.execute("CREATE SCHEMA IF NOT EXISTS reel_raw; DROP TABLE IF EXISTS reel_raw.evenements;"
                "CREATE TABLE reel_raw.evenements (ts text, pseudo_compte text, numero_agence text, action text, pseudo_auteur text, agence_auteur text, anomalie text);")
    p = os.path.join(a.events, "evenements_comptes.csv")
    with open(p, encoding="utf-8", newline="") as f:
        cur.copy_expert("COPY reel_raw.evenements FROM STDIN WITH (FORMAT csv, HEADER true)", f)
    n = q(c, "SELECT count(*) FROM reel_raw.evenements")[0][0]
    print(f"[OK] {n} événements chargés dans reel_raw.evenements")
    if a.graphe:   # nœuds/arêtes : conservés pour mémoire (constat du terrain réel)
        cur.execute("DROP TABLE IF EXISTS reel_raw.nodes; DROP TABLE IF EXISTS reel_raw.edges;"
                    "CREATE TABLE reel_raw.nodes (id text, node_type text, label text, attributes text);"
                    "CREATE TABLE reel_raw.edges (source text, target text, edge_type text, attributes text);")
        for t in ("nodes", "edges"):
            with open(os.path.join(a.graphe, t + ".csv"), encoding="utf-8", newline="") as f:
                cur.copy_expert(f"COPY reel_raw.{t} FROM STDIN WITH (FORMAT csv, HEADER true)", f)
        print("[OK] graphe réel (nodes/edges) conservé dans reel_raw")

def construire(palier, i4, silencieux=False):
    c = conn()
    for f in ["00_reset.sql", "01_contenu.sql", "02_rbac_palier2.sql"] + (["03_rls_palier3.sql"] if palier == 3 else []) \
             + ["04_imperfections.sql"] + (["05_i4_rls_non_forcee.sql"] if i4 else []) + ["06_detecteur.sql", "07_verite_empirique.sql", "08_horizontal.sql", "10_noms_parlants.sql"]:
        sql(c, f)
    return c

def evaluer(c, nom):
    pairs = lambda v: {(u, t) for u, t in q(c, f"SELECT utilisateur, table_sensible FROM reel_config.{v}")}
    verite = pairs("v_verite"); det = {"structure": pairs("v_expositions"), "lecture à plat": pairs("v_a_plat")}
    imp = {}
    for u, t, i in q(c, "SELECT utilisateur, table_sensible, imperfection FROM reel_config.v_verite"): imp.setdefault(i, set()).add((u, t))
    res = {}
    for k, d in det.items():
        vp = len(d & verite); fp = len(d - verite); fn = len(verite - d)
        res[k] = dict(vp=vp, fp=fp, fn=fn, prec=vp / (vp + fp) if vp + fp else float("nan"), rap=vp / (vp + fn) if vp + fn else float("nan"),
                      par_imp={i: (len(s & d) > 0) for i, s in imp.items()})
    hor = q(c, "SELECT round(avg(total_lisible)), round(avg(hors_agence)), count(*) FROM reel_config.mesure_horizontale")[0]
    lat = [r[0] for r in q(c, "SELECT table_name FROM reel_config.v_latents")]
    exemples = q(c, "SELECT utilisateur, chemin FROM reel_config.v_expositions ORDER BY vecteur, utilisateur LIMIT 3")
    return dict(nom=nom, verite=len(verite), res=res, imps=sorted(imp), hor=hor, lat=lat, ex=exemples)

def etat(a):
    """Construit le laboratoire et le LAISSE dans cet état (P2, P3 ou P3+I4) pour une démonstration en direct (pgAdmin ou psql)."""
    c = construire(a.palier, a.i4)
    print(f"[OK] laboratoire prêt : palier {a.palier}" + (" + I4 (RLS non forcée)" if a.i4 else "") + ". Ouvrir 09_demo_pgadmin.sql dans l'outil de requêtes (connexion en superutilisateur).")
    c.close()

def comparer(a):
    sorties = []
    for nom, p, i4 in (("P2 : RBAC seul + I1,I2,I3", 2, False), ("P3 : RBAC + RLS forcée + I1,I2,I3", 3, False), ("P3 + I4 (RLS non forcée)", 3, True)):
        print(f"[*] construction {nom} ..."); c = construire(p, i4); sorties.append(evaluer(c, nom)); c.close()
    L = []
    pr = lambda *s: (print(*s), L.append(" ".join(str(x) for x in s)))
    pr("\n===== SYNTHÈSE (vérité terrain obtenue par EXÉCUTION des lectures, indépendante du détecteur) =====")
    for s in sorties:
        pr(f"\n## {s['nom']}\nExpositions réelles (comptes illégitimes qui lisent une table sensible) : {s['verite']} paires ; imperfections effectives : {', '.join(s['imps']) or 'aucune'}")
        for k, r in s["res"].items():
            f = lambda x: "n/a" if x != x else f"{x*100:.1f}%"
            pr(f"  {k:15s} VP={r['vp']:3d} FP={r['fp']:3d} FN={r['fn']:3d} précision={f(r['prec'])} rappel={f(r['rap'])}  par imperfection : " + ", ".join(f"{i}={'oui' if v else 'non'}" for i, v in sorted(r['par_imp'].items())))
        pr(f"  Mesure horizontale ({s['hor'][2]} agents de guichet) : {s['hor'][0]} comptes lisibles en moyenne, dont {s['hor'][1]} hors de leur agence")
        pr(f"  Risques latents (structure) : {', '.join(s['lat']) or 'aucun'}")
        for u, ch in s["ex"]: pr(f"  ex. chemin : {ch}")
    open(os.path.join(HERE, "resultats_lab_reel.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    c1 = sp.add_parser("charger"); c1.add_argument("--events", required=True); c1.add_argument("--graphe"); c1.set_defaults(f=charger)
    c2 = sp.add_parser("comparer"); c2.set_defaults(f=comparer)
    c3 = sp.add_parser("etat", help="laisse le laboratoire dans un état donné (pour la démonstration dans pgAdmin)"); c3.add_argument("--palier", type=int, choices=(2, 3), required=True); c3.add_argument("--i4", action="store_true"); c3.set_defaults(f=etat)
    a = ap.parse_args(); a.f(a)
