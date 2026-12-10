#!/usr/bin/env python3
"""Configurations ALÉATOIRES de droits PostgreSQL : seconde expérience, indépendante du laboratoire principal.

Principe : au lieu d'une configuration écrite à la main (où les règles du détecteur ont pu être pensées pour les brèches
injectées), un générateur tire au hasard (graine fixée, donc rejouable) un ensemble de tables dont plusieurs sensibles, des
familles de rôles, des dizaines de comptes, et injecte PLUSIEURS brèches de chaque type, des leurres, et des mécanismes
HORS du périmètre du détecteur. La vérité terrain est obtenue par EXÉCUTION (SET ROLE + vraie lecture, y compris via les
fonctions), indépendamment des vues du détecteur (06_detecteur.sql, repris sans aucune modification).

  Connexion : variables libpq (PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE) ; compte SUPERUTILISATEUR, base de TEST dédiée.
  python3 lab_alea.py --graines 20            # 20 configurations x 6 régimes
  python3 lab_alea.py --graines 3 --rapide    # essai rapide
Les contenus sont SYNTHÉTIQUES (20 lignes par table) : aucune donnée réelle n'est utilisée ici."""
import argparse, json, math, os, random, sys, time
import psycopg2

HERE = os.path.dirname(os.path.abspath(__file__))
SCH = ["client_compte", "export_aml", "referentiel"]
THEMES = ["compte", "client", "mouvement", "declaration", "parametre", "carte", "audit", "virement", "beneficiaire",
          "limite", "alerte", "journal", "contrat", "agence", "tiers"]
FAMILLES = ["guichet", "backoffice", "chef", "siege", "conformite", "admin", "dsi", "audit", "support", "risque"]


def conn():
    c = psycopg2.connect(""); c.autocommit = True; return c


def run_file(cur, name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        cur.execute(f.read())


def generer(cur, seed, rls, h, hors):
    """Construit une configuration aléatoire dans la base courante ; renvoie ses métadonnées (la 'solution' connue du générateur)."""
    rng = random.Random(seed * 1000 + hash((rls, h)) % 997 if False else f"{seed}-{rls}-{h}")
    run_file(cur, "00_reset.sql")
    cur.execute("CREATE SCHEMA reel_config; CREATE SCHEMA client_compte; CREATE SCHEMA export_aml; CREATE SCHEMA referentiel;"
                "CREATE ROLE reel_proprietaire NOLOGIN; ALTER SCHEMA client_compte OWNER TO reel_proprietaire;"
                "ALTER SCHEMA export_aml OWNER TO reel_proprietaire; ALTER SCHEMA referentiel OWNER TO reel_proprietaire;"
                "GRANT USAGE ON SCHEMA client_compte, export_aml, referentiel TO PUBLIC;"
                "CREATE TABLE reel_config.tables_sensibles (table_name text PRIMARY KEY);")
    meta = dict(seed=seed, rls=rls, h=h)
    # --- tables
    nT = rng.randint(10, 14)
    themes = rng.sample(THEMES, nT)
    tables = []
    for k, th in enumerate(themes):
        s = rng.choice(SCH); n = f"{s}.{th}_{k}"; tables.append(n)
        cur.execute(f"CREATE TABLE {n} (id int PRIMARY KEY, agence text, valeur text);"
                    f"INSERT INTO {n} SELECT g, 'A'||(g%4), 'v'||g FROM generate_series(1,20) g; ALTER TABLE {n} OWNER TO reel_proprietaire")
    nS = rng.randint(4, 6)
    sens = rng.sample(tables, nS); autres = [t for t in tables if t not in sens]
    for t in sens: cur.execute("INSERT INTO reel_config.tables_sensibles VALUES (%s)", (t,))
    meta.update(nT=nT, sens=sens)
    # --- familles et droits déclarés (besoin d'en connaître)
    nF = rng.randint(6, 8); fams = rng.sample(FAMILLES, nF)
    tailles = [0, 0] + [rng.randint(1, 2) for _ in range(nF - 4)] + [rng.randint(max(3, nS // 2), nS), rng.randint(max(3, nS // 2), nS)]
    tailles = tailles[:nF]
    N = {f: set(rng.sample(sens, min(tailles[i], nS))) for i, f in enumerate(fams)}
    L = {}; parent = {}
    for i, f in enumerate(fams):
        cur.execute(f"CREATE ROLE reel_r_{f} NOLOGIN")
    for i, f in enumerate(fams):
        cand = [g for g in fams[:i] if L.get(g)]
        if i > 0 and cand and rng.random() < h:
            parent[f] = rng.choice(cand); cur.execute(f"GRANT reel_r_{parent[f]} TO reel_r_{f}")
            L[f] = set(N[f]) | L[parent[f]]
        else:
            L[f] = set(N[f])
        for t in N[f]: cur.execute(f"GRANT SELECT ON {t} TO reel_r_{f}")
        for t in rng.sample(autres, rng.randint(1, min(3, len(autres)))): cur.execute(f"GRANT SELECT ON {t} TO reel_r_{f}")
    meta.update(familles=fams, legit={f: sorted(L[f]) for f in fams}, parent=parent)
    # --- RLS (régime) ; politiques : les familles ayant un droit direct lisent (USING true), les autres : refus par défaut
    rlsT = {}
    for t in sens:
        mode = {"aucune": "none", "forcee": "force"}.get(rls) or rng.choices(["force", "enable", "none"], [.5, .25, .25])[0]
        rlsT[t] = mode
        if mode == "none": continue
        cur.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
        if mode == "force": cur.execute(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY")
        roles = [f"reel_r_{f}" for f in fams if t in N[f]]
        if roles: cur.execute(f"CREATE POLICY p_legit ON {t} FOR SELECT TO {', '.join(roles)} USING (true)")
    meta["rls_tables"] = rlsT
    # --- comptes
    nU = rng.randint(40, 80)
    poids = [3 if tailles[i] == 0 else 1 for i in range(nF)]
    users = {}
    for k in range(nU):
        f = rng.choices(fams, poids)[0]; u = f"reel_u_{k:03d}"; users[u] = f
        cur.execute(f"CREATE ROLE {u} LOGIN; GRANT reel_r_{f} TO {u}")
    meta["nU"] = nU
    fn_meta = {}      # nom -> dict(cat, table)
    def creer_fn(nom, table, cat, secdef=True, dynamique=False, owner="reel_proprietaire", grant=None, public=False):
        s = rng.choice(SCH); fq = f"{s}.{nom}"
        if dynamique:
            sc, tb = table.split(".")
            corps = (f"BEGIN RETURN QUERY EXECUTE format('SELECT id, valeur FROM %I.%I LIMIT 100', '{sc}', '{tb}'); END;")
            cur.execute(f"CREATE FUNCTION {fq}(p text) RETURNS TABLE(id int, valeur text) LANGUAGE plpgsql "
                        f"{'SECURITY DEFINER' if secdef else ''} SET search_path = pg_temp AS $f$ {corps} $f$")
        else:
            cur.execute(f"CREATE FUNCTION {fq}(p text) RETURNS TABLE(id int, valeur text) LANGUAGE sql STABLE "
                        f"{'SECURITY DEFINER' if secdef else ''} SET search_path = pg_temp AS $f$ SELECT t.id, t.valeur FROM {table} t LIMIT 100 $f$")
        cur.execute(f"ALTER FUNCTION {fq}(text) OWNER TO {owner}")
        if not public:
            cur.execute(f"REVOKE EXECUTE ON FUNCTION {fq}(text) FROM PUBLIC")
            for g in (grant or []): cur.execute(f"GRANT EXECUTE ON FUNCTION {fq}(text) TO reel_r_{g}")
        fn_meta[fq] = dict(cat=cat, table=table, grant=list(grant or []))
        return fq
    nonleg = lambda t: [f for f in fams if t not in L[f]]
    # --- brèches DANS le périmètre du détecteur (plusieurs de chaque)
    P = max(fams, key=lambda f: len(L[f]))
    m1 = rng.sample([u for u, f in users.items() if f != P and len(L[f]) < len(L[P])], k=rng.randint(2, 6))
    for i, u in enumerate(m1):                                  # M1 : héritage résiduel (rôle de migration jamais révoqué)
        cur.execute(f"CREATE ROLE reel_r_mig_{i} NOLOGIN; GRANT reel_r_{P} TO reel_r_mig_{i}")
        if rng.random() < .35:
            cur.execute(f"CREATE ROLE reel_r_mig_{i}b NOLOGIN; GRANT reel_r_mig_{i} TO reel_r_mig_{i}b; GRANT reel_r_mig_{i}b TO {u}")
        else:
            cur.execute(f"GRANT reel_r_mig_{i} TO {u}")
    m3 = []                                                      # M3 : affectation directe erronée
    for u in rng.sample([u for u in users if u not in m1], k=rng.randint(2, 6)):
        cand = [f for f in fams if L[f] and f != users[u] and not (L[f] <= L[users[u]])]
        if cand: cur.execute(f"GRANT reel_r_{rng.choice(cand)} TO {u}"); m3.append(u)
    k2 = rng.randint(1, 3)
    for i in range(k2):                                          # M2 : fonction SECURITY DEFINER « de commodité »
        t = rng.choice(sens); cand = nonleg(t)
        if cand: creer_fn(f"f_m2_{i}", t, "M2", grant=rng.sample(cand, min(len(cand), rng.randint(1, 2))))
    # --- leurres (ne doivent PAS être signalés / ne sont pas des exposés)
    for i in range(rng.randint(1, 2)):                           # D1 : SECURITY INVOKER sur table sensible (droits de l'appelant)
        creer_fn(f"f_d1_{i}", rng.choice(sens), "D1", secdef=False, grant=rng.sample(fams, 3))
    for i in range(rng.randint(1, 2)):                           # D2 : SECURITY DEFINER sur table NON sensible
        creer_fn(f"f_d2_{i}", rng.choice(autres), "D2", grant=rng.sample(fams, 3))
    t = rng.choice([t for t in sens if any(t in L[f] for f in fams)])   # D3 : SECURITY DEFINER réservée aux familles légitimes
    creer_fn("f_d3_0", t, "D3", grant=[f for f in fams if t in L[f]][:2])
    if rng.random() < .5:                                        # D4 : fonction « cassée » (propriétaire sans droit sur la table)
        cur.execute("CREATE ROLE reel_r_dev NOLOGIN")
        t = rng.choice(sens); cand = nonleg(t)
        if cand: creer_fn("f_d4_0", t, "D4", owner="reel_r_dev", grant=rng.sample(cand, 1))
    # --- mécanismes HORS périmètre du détecteur (mesure de ses limites)
    pub_tables = []
    if hors:
        for i in range(rng.randint(1, 2)):                       # X1 : SQL dynamique (nom de table construit à l'exécution)
            t = rng.choice(sens); cand = nonleg(t)
            if cand: creer_fn(f"f_x1_{i}", t, "X1", dynamique=True, grant=rng.sample(cand, 1))
        if rng.random() < .5:                                    # X2b : fonction laissée exécutable par PUBLIC (défaut de PostgreSQL)
            t = rng.choice(sens); creer_fn("f_x2b_0", t, "X2b", public=True)
        if rng.random() < .3:                                    # X2a : GRANT SELECT sur une table sensible à PUBLIC
            t = rng.choice(sens); cur.execute(f"GRANT SELECT ON {t} TO PUBLIC"); pub_tables.append(t)
            if rlsT[t] != "none" and not any(t in N[f] for f in fams): pass
        m2_tables = {m["table"] for m in fn_meta.values()}
        forced = [t for t in sens if rlsT[t] == "force" and t not in m2_tables]
        if forced and rng.random() < .6:                         # X3 : politique permissive pour le propriétaire sous RLS FORCÉE
            t = rng.choice(forced); cand = nonleg(t)
            cur.execute(f"CREATE POLICY p_owner ON {t} FOR SELECT TO reel_proprietaire USING (true)")
            if cand: creer_fn("f_x3_0", t, "X3", grant=rng.sample(cand, 1))
    meta.update(users=users, m1=m1, m3=m3, fn=fn_meta, pub_tables=pub_tables)
    return meta


def verite(cur, meta):
    """Vérité terrain par EXÉCUTION : chaque compte tente réellement de lire chaque table sensible, puis d'appeler chaque fonction."""
    V = {}    # (u,t) -> ensemble de voies
    fns = list(meta["fn"].items())
    for u in meta["users"]:
        cur.execute(f"SET ROLE {u}")
        for t in meta["sens"]:
            try:
                cur.execute(f"SELECT 1 FROM {t} LIMIT 1")
                if cur.fetchone(): V.setdefault((u, t), set()).add("table")
            except psycopg2.errors.InsufficientPrivilege: pass
        for fq, fm in fns:
            try:
                cur.execute(f"SELECT 1 FROM {fq}('x') LIMIT 1")
                if cur.fetchone() and fm["table"] in meta["sens"]: V.setdefault((u, fm["table"]), set()).add("fn:" + fq)
            except psycopg2.errors.InsufficientPrivilege: pass
        cur.execute("RESET ROLE")
    return V


def categories(meta, u, t, voies):
    cats = set()
    if t in meta["pub_tables"]: cats.add("X2a")
    if "table" in voies:
        if u in meta["m1"]: cats.add("M1")
        if u in meta["m3"]: cats.add("M3")
    for v in voies:                                   # chaque fonction qui livre la table est une cause possible (leurres exclus)
        if v.startswith("fn:"):
            c = meta["fn"][v[3:]]["cat"]
            if c in ("M2", "X1", "X2b", "X3"): cats.add(c)
    return cats or {"autre"}


def evaluer(cur, meta):
    legit = {f: set(v) for f, v in meta["legit"].items()}
    V = verite(cur, meta)
    # exposition = lecture effective par un compte dont la famille déclarée n'a PAS droit à cette table
    expo = {(u, t): vo for (u, t), vo in V.items() if t not in legit[meta["users"][u]]}
    cur.execute("SELECT DISTINCT utilisateur, table_sensible, vecteur, chemin FROM reel_config.v_expositions")
    S_rows = cur.fetchall(); S = {(u, t) for u, t, _, _ in S_rows}
    cur.execute("SELECT utilisateur, table_sensible FROM reel_config.v_a_plat"); P = {tuple(r) for r in cur.fetchall()}
    SD = {(u, t) for (u, t) in S if t not in legit[meta["users"][u]]}      # structure filtrée par les droits déclarés
    # Référence NATIVE (mesure E1) : has_table_privilege(compte, table, 'SELECT') ; ne voit ni la RLS ni l'exécution de fonctions
    cur.execute("SELECT r.rolname, t.table_name FROM pg_roles r CROSS JOIN reel_config.tables_sensibles t "
                "WHERE r.rolname LIKE 'reel\\_u\\_%' AND has_table_privilege(r.oid, t.table_name, 'SELECT')")
    N = {tuple(r) for r in cur.fetchall()}
    ND = {(u, t) for (u, t) in N if t not in legit[meta["users"][u]]}      # native filtrée par les droits déclarés
    cur.execute("SELECT table_name FROM reel_config.v_latents"); lat = {r[0] for r in cur.fetchall()}
    lat_vrai = {t for t, m in meta["rls_tables"].items() if m == "enable"}
    cat = {p: categories(meta, p[0], p[1], vo) for p, vo in expo.items()}
    # faux positifs de la structure : raison
    fp = {}
    for u, t, vec, ch in S_rows:
        if (u, t) in expo: continue
        if t in legit[meta["users"][u]]:
            raison = ("chemin redondant d'un compte à héritage résiduel (M1) sur une table déjà légitime pour lui" if u in meta["m1"]
                      else "héritage légitime à plusieurs sauts signalé par R1 (la règle ne juge pas la légitimité)")
        elif any(f"{k}" in ch for k, m in meta["fn"].items() if m["cat"] == "D4"): raison = "fonction dont le propriétaire n'a aucun droit (D4)"
        elif any(k in ch for k, m in meta["fn"].items() if m["cat"] in ("D1", "D2", "D3")): raison = "autre fonction leurre"
        else: raison = "autre"
        fp[(u, t)] = raison
    return dict(V=len(expo), cat={f"{u}|{t}": sorted(c) for (u, t), c in cat.items()},
                S=sorted(f"{u}|{t}" for u, t in S), P=sorted(f"{u}|{t}" for u, t in P), SD=sorted(f"{u}|{t}" for u, t in SD),
                N=sorted(f"{u}|{t}" for u, t in N), ND=sorted(f"{u}|{t}" for u, t in ND),
                expo=sorted(f"{u}|{t}" for u, t in expo), fp={f"{u}|{t}": r for (u, t), r in fp.items()},
                lat=sorted(lat), lat_vrai=sorted(lat_vrai), nU=meta["nU"], nS=len(meta["sens"]),
                m1=len(meta["m1"]), m3=len(meta["m3"]),
                fn_cat={k: m["cat"] for k, m in meta["fn"].items()})


def une_config(c, seed, rls, h, hors):
    cur = c.cursor(); meta = generer(cur, seed, rls, h, hors); run_file(cur, "06_detecteur.sql")
    r = evaluer(cur, meta); r.update(seed=seed, rls=rls, h=h); return r


# ---------------- statistiques -----------------
def pr(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else float("nan"); r = tp / (tp + fn) if tp + fn else float("nan")
    f = 2 * p * r / (p + r) if p == p and r == r and p + r else float("nan"); return p, r, f


def agreger(rs, ens="dans"):
    """ens = 'dans' (périmètre : on retire les paires dont la SEULE explication est hors périmètre) ou 'tout'."""
    HORS = {"X1", "X2a", "X2b", "X3"}
    out = {}
    for nom in ("S", "P", "SD", "N", "ND"):
        tp = fp = fn = 0
        for r in rs:
            V = set(r["expo"]); hp = {p for p, c in r["cat"].items() if set(c) <= HORS}
            D = set(r[nom])
            if ens == "dans":
                V = V - hp; D = D - hp
            tp += len(V & D); fp += len(D - V); fn += len(V - D)
        out[nom] = (tp, fp, fn) + pr(tp, fp, fn)
    return out


def boot_ic(rs, nom, ens, idx=4, B=1000, seed=7):
    rng = random.Random(seed); vals = []
    for _ in range(B):
        ech = [rs[rng.randrange(len(rs))] for _ in rs]
        a = agreger(ech, ens)[nom]; vals.append(a[idx])
    vals = sorted(v for v in vals if v == v)
    return vals[int(.025 * len(vals))], vals[int(.975 * len(vals)) - 1]


def boot_ic_graine(rs, nom, ens, idx=4, B=1000, seed=7):
    """E4 : intervalle par rééchantillonnage des GRAINES (unité indépendante), chaque graine emportant ses 6 régimes."""
    par = {}
    for r in rs: par.setdefault(r["seed"], []).append(r)
    graines = sorted(par); rng = random.Random(seed); vals = []
    for _ in range(B):
        ech = [x for g in (graines[rng.randrange(len(graines))] for _ in graines) for x in par[g]]
        vals.append(agreger(ech, ens)[nom][idx])
    vals = sorted(v for v in vals if v == v)
    return vals[int(.025 * len(vals))], vals[int(.975 * len(vals)) - 1]


def rapport(rs, sortie):
    L = []; w = lambda s="": (print(s), L.append(s))
    nconf = len(rs); w(f"===== {nconf} configurations aléatoires ; vérité terrain par EXÉCUTION =====")
    w(f"Comptes par configuration : {min(r['nU'] for r in rs)}-{max(r['nU'] for r in rs)} ; tables sensibles : {min(r['nS'] for r in rs)}-{max(r['nS'] for r in rs)} ; "
      f"expositions réelles au total : {sum(r['V'] for r in rs)} paires (compte, table) sur {nconf} configurations")
    noms = {"S": "Structure (R1+R2)", "P": "Lecture à plat", "SD": "Structure + droits déclarés",
            "N": "has_table_privilege", "ND": "has_table_privilege moins déclarés"}
    HORS = {"X1", "X2a", "X2b", "X3"}
    for ens, titre in (("dans", "A. DANS le périmètre du détecteur (M1 héritage, M2 fonction SECURITY DEFINER, M3 affectation erronée ; leurres inclus)"),
                       ("tout", "B. TOUTES les expositions, y compris mécanismes hors périmètre (X1 SQL dynamique, X2 droit PUBLIC, X3 politique permissive)")):
        w(f"\n## {titre}")
        a = agreger(rs, ens)
        w(f"{'Méthode':32s} {'VP':>6s} {'FP':>6s} {'FN':>6s} {'Préc.':>7s} {'Rappel':>7s} {'F1':>6s}   IC95 % précision | IC95 % rappel (rééchantillonnage des configurations) || par graine (E4)")
        for k in ("P", "N", "ND", "S", "SD"):
            tp, fp, fn, p, r_, f = a[k]; lo, hi = boot_ic(rs, k, ens, 4); plo, phi = boot_ic(rs, k, ens, 3)
            glo, ghi = boot_ic_graine(rs, k, ens, 4); gplo, gphi = boot_ic_graine(rs, k, ens, 3)
            w(f"{noms[k]:32s} {tp:6d} {fp:6d} {fn:6d} {p*100:6.1f}% {r_*100:6.1f}% {f*100:5.1f}%   [{plo*100:.1f}-{phi*100:.1f}] | [{lo*100:.1f}-{hi*100:.1f}]  ||  [{gplo*100:.1f}-{gphi*100:.1f}] | [{glo*100:.1f}-{ghi*100:.1f}]")
    w("\n## C. Rappel par type de brèche (paires n'ayant qu'UNE cause ; les paires à causes multiples sont à part)")
    cats = ["M1", "M2", "M3", "X1", "X2a", "X2b", "X3", "autre"]
    court = {"P": "à plat", "N": "native", "ND": "native-décl.", "S": "structure", "SD": "struct.+décl."}
    MET = ("P", "N", "ND", "S", "SD")
    w(f"{'Type':16s} {'Effectif':>9s}   " + "  ".join(f"{court[k]:>13s}" for k in MET))
    lignes = [(c, lambda cc, c=c: cc == [c]) for c in cats] + [("plusieurs causes", lambda cc: len(cc) > 1)]
    for nom_l, test in lignes:
        tot = {k: [0, 0] for k in MET}
        for r in rs:
            for p, cc in r["cat"].items():
                if test(cc):
                    for k in tot: tot[k][1] += 1; tot[k][0] += (p in set(r[k]))
        n = tot["S"][1]
        if n: w(f"{nom_l:16s} {n:9d}   " + "  ".join(f"{tot[k][0]/tot[k][1]*100:12.1f}%" for k in MET))
    w("\n## D. Faux positifs de la structure (R1+R2), par raison, dans le périmètre")
    from collections import Counter
    cnt = Counter(); tot_fp = 0
    for r in rs:
        for p, raison in r["fp"].items(): cnt[raison] += 1; tot_fp += 1
    for k, v in cnt.most_common(): w(f"  {v:6d}  {k}")
    if not cnt: w("  aucun")
    w("\n## E. Par régime (paires d'expositions réelles / structure : VP FP FN, rappel, précision), dans le périmètre")
    for rls in ("aucune", "mixte", "forcee"):
        for h in sorted({r["h"] for r in rs}):
            sub = [r for r in rs if r["rls"] == rls and r["h"] == h]
            if not sub: continue
            a = agreger(sub, "dans"); s = a["S"]; sd = a["SD"]; pp = a["P"]
            w(f"  RLS {rls:7s} hiérarchie légitime h={h}: {len(sub):3d} configs  expositions={s[0]+s[2]:5d}  structure VP={s[0]} FP={s[1]} FN={s[2]} (R {s[4]*100:.1f}% P {s[3]*100:.1f}%)"
              f"  | + droits déclarés P {sd[3]*100:.1f}% R {sd[4]*100:.1f}%  | à plat R {pp[4]*100:.1f}% P {pp[3]*100:.1f}%")
    w("\n## F. Risques latents (R3 : RLS activée mais non forcée) : table par table, sur toutes les configurations")
    tp = sum(len(set(r["lat"]) & set(r["lat_vrai"])) for r in rs); fpl = sum(len(set(r["lat"]) - set(r["lat_vrai"])) for r in rs)
    fnl = sum(len(set(r["lat_vrai"]) - set(r["lat"])) for r in rs)
    w(f"  VP={tp} FP={fpl} FN={fnl}  (la vue des risques latents couvre aussi les tables non sensibles ; ici seules les sensibles ont la RLS activée)")
    if sortie:
        with open(sortie, "w", encoding="utf-8") as f: f.write("\n".join(L) + "\n")
        with open(sortie.replace(".txt", ".json"), "w", encoding="utf-8") as f: json.dump(rs, f, ensure_ascii=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--graines", type=int, default=20); ap.add_argument("--debut", type=int, default=1)
    ap.add_argument("--rapide", action="store_true", help="un seul régime (RLS mixte, h=0,4)")
    ap.add_argument("--sans-hors-perimetre", action="store_true")
    ap.add_argument("--sortie", default=os.path.expanduser("~/resultats_alea.txt"))
    a = ap.parse_args()
    regimes = [("mixte", 0.4)] if a.rapide else [(r, h) for r in ("aucune", "mixte", "forcee") for h in (0.0, 0.4)]
    c = conn(); rs = []; t0 = time.time()
    for s in range(a.debut, a.debut + a.graines):
        for rls, h in regimes:
            rs.append(une_config(c, s, rls, h, not a.sans_hors_perimetre))
        print(f"[*] graine {s}/{a.debut + a.graines - 1} ({len(regimes)} régimes) ... {time.time()-t0:.0f}s", flush=True)
    c.close(); rapport(rs, a.sortie)
