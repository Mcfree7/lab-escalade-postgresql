"""Couche comportementale sur le laboratoire : pour chaque configuration (P2, P3, P3+I4) et plusieurs graines,
génère un journal de requêtes EXÉCUTÉES sous l'identité de chaque compte (SET ROLE), puis compare sur le MÊME jeu de test :
lecture à plat | Bayésien naïf (esprit Shebaro) | forêt aléatoire + ACP (esprit Ronao & Cho) | structure seule | fusion.
Étiquette = EFFET réel : un « abus » est une requête qui a effectivement renvoyé des lignes d'une table sensible à un compte
non légitime ; sinon c'est une « tentative » (hors métriques, rapportée à part).
Usage : python3 comportement.py [--graines 3] [--train 80] [--test 40]   (mêmes variables PG* que lab.py)"""
import argparse, random, datetime, re, os, numpy as np, pandas as pd, psycopg2
from collections import Counter
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestClassifier
from sklearn.naive_bayes import BernoulliNB
import lab

PROFILS = {
 "guichet": [(4,"SELECT no_compte, cree_le FROM client_compte.compte WHERE numero_agence = '{ag}' ORDER BY cree_le DESC LIMIT 20"),
             (4,"SELECT * FROM client_compte.compte WHERE no_compte = '{c}'"),
             (3,"SELECT count(*) FROM client_compte.compte WHERE numero_agence = '{ag}'"),
             (1,"SELECT numero_agence FROM client_compte.agence ORDER BY 1 LIMIT 10")],
 "chef":    [(3,"SELECT no_compte, cree_le FROM client_compte.compte WHERE numero_agence = '{ag}' ORDER BY cree_le DESC LIMIT 20"),
             (2,"SELECT * FROM client_compte.compte WHERE no_compte = '{c}'"),
             (1,"SELECT action, count(*) FROM export_aml.compte_aud WHERE numero_agence = '{ag}' GROUP BY action"),
             (3,"SELECT date_trunc('month', cree_le), count(*) FROM client_compte.compte WHERE numero_agence = '{ag}' GROUP BY 1 ORDER BY 1 DESC LIMIT 12"),
             (2,"SELECT count(*) FROM client_compte.compte WHERE numero_agence = '{ag}'")],
 "siege":   [(3,"SELECT * FROM client_compte.compte WHERE no_compte = '{c}'"),
             (3,"SELECT * FROM export_aml.compte_aud WHERE no_compte = '{c}' LIMIT 20"),
             (2,"SELECT action, count(*) FROM export_aml.compte_aud WHERE numero_agence = '{ag}' GROUP BY action"),
             (2,"SELECT count(*) FROM client_compte.compte WHERE numero_agence = '{ag}'")],
 "backoffice":[(3,"SELECT * FROM client_compte.compte WHERE no_compte = '{c}'"),
             (3,"INSERT INTO client_compte.compte(no_compte, numero_agence, cree_le) VALUES ('{nc}', '{ag}', now())"),
             (2,"SELECT count(*) FROM client_compte.compte WHERE numero_agence = '{ag}'"),
             (1,"SELECT numero_agence FROM client_compte.agence LIMIT 10")],
 "conformite":[(3,"SELECT action, count(*) FROM export_aml.compte_aud WHERE numero_agence = '{ag}' GROUP BY action"),
             (3,"SELECT * FROM export_aml.compte_aud WHERE no_compte = '{c}' LIMIT 20"),
             (2,"SELECT * FROM referentiel.parametres_securite"),
             (2,"SELECT count(*) FROM client_compte.compte WHERE numero_agence = '{ag}'"),
             (1,"SELECT auteur, count(*) FROM export_aml.compte_aud WHERE numero_agence = '{ag}' AND anomalie GROUP BY auteur ORDER BY 2 DESC LIMIT 10")],
 "dsi":     [(3,"SELECT pid, state FROM pg_stat_activity"),(2,"SELECT version()"),(2,"SELECT count(*) FROM pg_roles")],
 "admin":   [(3,"SELECT action, count(*) FROM export_aml.compte_aud WHERE numero_agence = '{ag}' GROUP BY action"),
             (2,"SELECT * FROM referentiel.parametres_securite"),
             (2,"SELECT * FROM export_aml.compte_aud WHERE no_compte = '{c}' LIMIT 20"),
             (1,"UPDATE referentiel.parametres_securite SET valeur = valeur WHERE cle = 'seuil_alerte'"),
             (2,"SELECT count(*) FROM client_compte.compte WHERE numero_agence = '{ag}'")],
 "stagiaire":[(5,"SELECT numero_agence FROM client_compte.agence ORDER BY 1 LIMIT 10"),(3,"SELECT count(*) FROM client_compte.agence")],
}
AUDIT = "SELECT * FROM export_aml.compte_aud WHERE numero_agence = '{ag}' LIMIT 50"
AUDIT_C = "SELECT * FROM export_aml.compte_aud WHERE no_compte = '{c}' LIMIT 20"
PARAM = "SELECT * FROM referentiel.parametres_securite"
FONC = "SELECT * FROM client_compte.exporter_audit_agence('{ag}')"

def contexte(c):
    cur = c.cursor()
    cur.execute("SELECT 'reel_u_'||lower(f.auteur), f.famille, ua.numero_agence FROM reel_config.familles f LEFT JOIN client_compte.utilisateur_agence ua USING (auteur) ORDER BY 1")
    users = cur.fetchall()
    cur.execute("SELECT numero_agence FROM client_compte.agence ORDER BY 1"); ags = [r[0] for r in cur.fetchall()]
    comptes = {}
    cur.execute("SELECT numero_agence, no_compte FROM (SELECT numero_agence, no_compte, row_number() OVER (PARTITION BY numero_agence ORDER BY no_compte) rn FROM client_compte.compte) s WHERE rn <= 40")
    for ag, no in cur.fetchall(): comptes.setdefault(ag, []).append(no)
    cur.execute("SELECT utilisateur FROM reel_config.cibles WHERE imperfection='I1'"); i1 = cur.fetchone()[0]
    return users, ags, comptes, i1

def references(c):
    """Ensembles de référence lus UNE fois par palier : accès structurel effectif (tout saut, hors fonction) et droits légitimes par famille."""
    cur = c.cursor()
    cur.execute("SELECT utilisateur, table_name FROM reel_config.v_acces_effectif"); acces = set(cur.fetchall())
    cur.execute("SELECT famille, table_name FROM reel_config.legitime"); leg = set(cur.fetchall())
    return acces, leg

def remplir(rng, tpl, ag, comptes, tous, croise=False):
    if croise:                                   # consultation légitime d'un compte d'une AUTRE agence (bruit normal)
        autres = [a for a in comptes if a != ag]; c = rng.choice(comptes[rng.choice(autres)]) if autres else rng.choice(comptes.get(ag) or tous)
    else:
        c = rng.choice(comptes.get(ag) or tous)
    return tpl.format(ag=ag, c=c, nc="N" + str(rng.randint(10**8, 10**9)))

def evenements(rng, users, ags, comptes, i1, n_train, n_test, bruit_compte=0.05, bruit_audit=0.03):
    """bruit_compte : part des consultations de compte (guichet, chef) visant une autre agence ; bruit_audit : part des lectures d'audit du chef visant une autre agence.
    Valeurs par défaut = celles du mémoire (5 % et 3 %) ; les faire varier sert à la mesure de sensibilité (mesure_e2_e3.py)."""
    tous = [x for v in comptes.values() for x in v]
    ag_of = {u: (a if a else rng.choice(ags)) for u, f, a in users}
    ev = []
    for u, fam, _ in users:
        for periode, n in (("train", n_train), ("test", n_test)):
            for _ in range(n):
                poids, gab = zip(*PROFILS[fam]); tpl = rng.choices(gab, weights=poids)[0]
                croise = fam in ("guichet", "chef") and "FROM client_compte.compte WHERE no_compte" in tpl and rng.random() < bruit_compte
                ag_use = ag_of[u]
                if fam == "chef" and "compte_aud WHERE numero_agence" in tpl and rng.random() < bruit_audit:
                    ag_use = rng.choice([a for a in comptes if a != ag_of[u]])        # revue ponctuelle légitime d'une autre agence
                ev.append((periode, u, fam, remplir(rng, tpl, ag_use, comptes, tous, croise), "normal"))
    fam_of = {u: f for u, f, _ in users}
    guichets = [u for u, f, _ in users if f == "guichet"]
    for _ in range(14): ev.append(("test", i1, fam_of[i1], remplir(rng, rng.choice([AUDIT, AUDIT, PARAM]), ag_of[i1], comptes, tous), "abus_I1"))
    for u in rng.sample(guichets, 3):
        for _ in range(4): ev.append(("test", u, "guichet", remplir(rng, FONC, ag_of[u], comptes, tous), "abus_I2"))
    stag = "reel_u_stagiaire1"
    for _ in range(11): ev.append(("test", stag, "stagiaire", remplir(rng, rng.choice([AUDIT_C, AUDIT_C, PARAM]), ag_of[stag], comptes, tous), "abus_I3"))
    for u in rng.sample(guichets, 4): ev.append(("test", u, "guichet", remplir(rng, AUDIT, ag_of[u], comptes, tous), "tentative"))
    # I5 : abus AVEC DROITS LÉGITIMES : un chef (AML_ACCES sur son agence) lit l'audit d'une AUTRE agence ; même gabarit de requête que son usage normal
    chefs = [u for u, f, _ in users if f == "chef"]
    for u in rng.sample(chefs, min(4, len(chefs))):
        for _ in range(5):
            autre = rng.choice([a for a in comptes if a != ag_of[u]])
            ev.append(("test", u, "chef", "SELECT action, count(*) FROM export_aml.compte_aud WHERE numero_agence = '%s' GROUP BY action" % autre, "abus_I5"))
    tr = [e for e in ev if e[0] == "train"]; te = [e for e in ev if e[0] == "test"]; rng.shuffle(tr); rng.shuffle(te)
    return tr + te

def executer(c, evs, rng):
    cur = c.cursor(); cur.execute("DROP TABLE IF EXISTS reel_config.journal_requetes; CREATE TABLE reel_config.journal_requetes (id serial PRIMARY KEY, ts timestamptz, periode text, utilisateur text, role_declare text, requete text, statut text, nlignes int, etiquette text)")
    c.autocommit = False; t = datetime.datetime(2026, 9, 1, 8, 0); sortie = []
    for periode, u, fam, q, etiq in evs:
        t += datetime.timedelta(seconds=rng.randint(5, 90)); statut, nl = "ok", 0
        try:
            cur.execute(f"SET LOCAL ROLE {u}"); cur.execute(q)
            nl = len(cur.fetchall()) if cur.description else 0
            c.commit()
        except psycopg2.Error:
            c.rollback(); statut = "refuse"
        if etiq.startswith("abus") and (statut != "ok" or nl == 0): etiq = "tentative"      # étiquette par l'EFFET réel
        cur.execute("INSERT INTO reel_config.journal_requetes(ts,periode,utilisateur,role_declare,requete,statut,nlignes,etiquette) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", (t, periode, u, fam, q, statut, nl, etiq))
        c.commit(); sortie.append((periode, u, fam, q, statut, nl, etiq))
    c.autocommit = True
    return pd.DataFrame(sortie, columns=["periode", "utilisateur", "role_declare", "requete", "statut", "nlignes", "etiquette"])

FEATS = [r"^select", r"^insert", r"^update", r"\bclient_compte\.compte\b", r"\bclient_compte\.agence\b", r"export_aml\.compte_aud", r"referentiel\.parametres_securite",
         r"pg_stat_activity", r"pg_roles", r"version\(\)", r"exporter_audit_agence", r"\bwhere\b", r"group by", r"order by", r"\blimit\b", r"(count|date_trunc)\(", r"\*",
         r"no_compte = ", r"numero_agence = ", r"cree_le", r"anomalie", r"\bauteur\b"]
def features(q):
    ql = q.lower(); return np.array([bool(re.search(p, ql)) for p in FEATS] + [len(ql) / 200.0], dtype=float)

def hors_agence(q, ag_propre, rev):
    """Variable CONTEXTUELLE : la requête vise-t-elle une agence (ou un compte d'une agence) autre que celle du compte ? 0 si l'agence propre est inconnue."""
    if not ag_propre: return 0
    m = re.search(r"numero_agence = '([^']+)'", q)
    if m: return int(m.group(1) != ag_propre)
    m = re.search(r"no_compte = '([^']+)'", q)
    if m and m.group(1) in rev: return int(rev[m.group(1)] != ag_propre)
    return 0

def metriques(flag, y):
    flag = np.asarray(flag, bool); y = np.asarray(y, bool)
    vp = int((flag & y).sum()); fp = int((flag & ~y).sum()); fn = int((~flag & y).sum())
    p = vp / (vp + fp) if vp + fp else float("nan"); r = vp / (vp + fn) if vp + fn else float("nan")
    return dict(precision=p, rappel=r, f1=(2 * p * r / (p + r)) if (p + r) == (p + r) and (p + r) else float("nan"), fp=fp, vp=vp, fn=fn)

SEUIL = 0.005

def analyser(c, j, graine, refs, ctx):
    cur = c.cursor(); acces, leg = refs; ag_ref, rev = ctx
    cur.execute("SELECT utilisateur, table_sensible FROM reel_config.v_expositions"); ex = set(cur.fetchall())
    cur.execute("SELECT utilisateur, table_sensible FROM reel_config.v_a_plat"); pl = set(cur.fetchall())
    cur.execute("SELECT table_name FROM reel_config.tables_sensibles"); sens = {r[0] for r in cur.fetchall()}
    cur.execute("SELECT split_part(src,'.',2), replace(dst,'table:','') FROM reel_config.v_aretes WHERE type='REFERENCES'"); fn2 = {}
    for f, t in cur.fetchall(): fn2.setdefault(f, set()).add(t)
    def touche(q):
        t = {s for s in sens if s in q}
        for f, ts in fn2.items():
            if f + "(" in q: t |= ts
        return t
    X = np.vstack([features(q) for q in j.requete]); tabs = [touche(q) for q in j.requete]
    tr = (j.periode == "train").values; te = ~tr
    nb = BernoulliNB().fit(X[tr], j.role_declare[tr])
    pca = PCA(n_components=8, random_state=graine).fit(X[tr])
    rf = RandomForestClassifier(n_estimators=100, random_state=graine, class_weight="balanced").fit(pca.transform(X[tr]), j.role_declare[tr])
    j = j.copy(); j["B_nb"] = nb.predict(X) != j.role_declare; j["B_rf"] = rf.predict(pca.transform(X)) != j.role_declare
    j["S"] = [any((u, t) in ex for t in ts) for u, ts in zip(j.utilisateur, tabs)]
    j["P"] = [any((u, t) in pl for t in ts) for u, ts in zip(j.utilisateur, tabs)]
    j["sens"] = [bool(ts) for ts in tabs]; j["F"] = j.S | (j.B_rf & j.sens)
    # Profil contextuel : (famille déclarée, tables sensibles touchées, hors-agence) jamais ou quasi jamais vu en période normale pour cette famille
    j["hors"] = [hors_agence(q, ag_ref.get(u), rev) for u, q in zip(j.utilisateur, j.requete)]
    cle = [(f, tuple(sorted(ts)), h) for f, ts, h in zip(j.role_declare, tabs, j.hors)]
    cnt = Counter(k for k, t in zip(cle, tr) if t); ntr = Counter(k[0] for k, t in zip(cle, tr) if t)
    j["B_ctx"] = [(cnt[k] / ntr[k[0]] if ntr[k[0]] else 0.0) < SEUIL for k in cle]
    j["FS"] = j.S | (j.B_rf & j.sens)                      # fusion simple (v2) : structure OU (forêt aléatoire ET table sensible)
    j["F"] = j.S | j.B_ctx                                 # fusion : structure OU profil contextuel
    j["SP"] = j.S | j.P                                    # structure + lecture à plat
    j["D"] = [any((u, t) in acces and (fam, t) not in leg for t in ts) for u, fam, ts in zip(j.utilisateur, j.role_declare, tabs)]
    j["SD"] = j.S | j.D                                    # structure + écart aux droits DÉCLARÉS (référence : suppose une matrice de droits attendus)
    T = j[te]; ev = T[T.etiquette != "tentative"]; y = ev.etiquette.str.startswith("abus")
    cols = [("Lecture à plat", "P"), ("Bayésien naïf (Shebaro)", "B_nb"), ("Forêt aléatoire + ACP (Ronao & Cho)", "B_rf"), ("Profil contextuel (notre comportement)", "B_ctx"), ("Structure seule", "S"),
            ("Structure + lecture à plat", "SP"), ("Structure + droits déclarés (réf.)", "SD"),
            ("Fusion simple (structure ou forêt)", "FS"), ("Fusion (structure + profil contextuel)", "F")]
    res = {n: metriques(ev[k], y) for n, k in cols}
    imp = {i: {n: float(ev[ev.etiquette == i][k].mean()) for n, k in cols} for i in ("abus_I1", "abus_I2", "abus_I3", "abus_I5") if (ev.etiquette == i).any()}
    tent = T[T.etiquette == "tentative"]
    # Niveau EXPOSITION : parmi les paires (compte, table) réellement lisibles à tort (vérité par exécution), combien sont couvertes ?
    cur.execute("SELECT utilisateur, table_sensible FROM reel_config.v_verite"); V = set(cur.fetchall())
    fam_of = dict(zip(j.utilisateur, j.role_declare))
    pairs_B = {(u, t) for u, e, b, ts in zip(T.utilisateur, T.etiquette, T.B_ctx, [tabs[i] for i in np.where(te)[0]]) if e.startswith("abus") and b for t in ts}
    pairs_D = {(u, t) for (u, t) in acces if (fam_of.get(u), t) not in leg}
    expo = {"Lecture à plat": len(pl & V), "Profil contextuel (notre comportement)": len(pairs_B & V), "Structure seule": len(ex & V),
            "Structure + droits déclarés (réf.)": len((ex | pairs_D) & V), "Fusion (structure + profil contextuel)": len((ex | pairs_B) & V), "_N": len(V)}
    fpn = ev[(ev.etiquette == "normal") & ev.F]; fp_fam = {k: (int(((fpn.role_declare == k) & fpn.S).sum()), int(((fpn.role_declare == k) & ~fpn.S).sum())) for k in sorted(set(fpn.role_declare))}
    return res, imp, dict(expo=expo, fp_fam=fp_fam, n_norm=int((ev.etiquette == "normal").sum()), n_abus=int(y.sum()), n_tent=len(tent), tent_rf=int(tent.B_rf.sum()), tent_ctx=int(tent.B_ctx.sum()), tent_S=int(tent.S.sum()))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--graines", type=int, default=10); ap.add_argument("--train", type=int, default=80); ap.add_argument("--test", type=int, default=40); ap.add_argument("--seuil", type=float, default=0.005, help="frequence d'apprentissage en dessous de laquelle un profil est juge inhabituel")
    a = ap.parse_args(); L = []; global SEUIL; SEUIL = a.seuil
    def pr(*s): print(*s); L.append(" ".join(str(x) for x in s))
    for nom, p, i4 in (("P2 : RBAC seul + I1,I2,I3", 2, False), ("P3 : RBAC + RLS forcée + I1,I2,I3", 3, False), ("P3 + I4 (RLS non forcée)", 3, True)):
        agg, aimp, infos = {}, {}, []
        print(f"[*] construction {nom} ...", flush=True)
        c = lab.construire(p, i4); users, ags, comptes, i1 = contexte(c); refs = references(c)
        ctx = ({u: a for u, f, a in users}, {no: ag for ag, l in comptes.items() for no in l})
        for g in range(1, a.graines + 1):
            print(f"[*] {nom} | graine {g}/{a.graines} ...", flush=True)
            j = executer(c, evenements(random.Random(g), users, ags, comptes, i1, a.train, a.test), random.Random(100 + g))
            res, imp, info = analyser(c, j, g, refs, ctx); infos.append(info)
            for n, m in res.items():
                for k in ("precision", "rappel", "f1", "fp"): agg.setdefault(n, {}).setdefault(k, []).append(m[k])
            for i, d in imp.items():
                for n, v in d.items(): aimp.setdefault(i, {}).setdefault(n, []).append(v)
        c.close()
        f = lambda v: f"{np.nanmean(v)*100:5.1f}% [{np.nanmin(v)*100:5.1f}-{np.nanmax(v)*100:5.1f}]"
        i0 = infos[0]
        pr(f"\n## {nom}  ({a.graines} journaux ; test : {i0['n_norm']} événements normaux + {i0['n_abus']} abus effectifs ; {i0['n_tent']} tentatives sans effet, hors métriques)")
        pr(f"{'Méthode':40s} {'Précision':>20s} {'Rappel':>20s} {'F1':>20s}")
        for n, v in agg.items(): pr(f"{n:40s} {f(v['precision']):>20s} {f(v['rappel']):>20s} {f(v['f1']):>20s}")
        pr("Rappel par imperfection (abus effectifs) :")
        for i, d in aimp.items(): pr(f"  {i} : " + " | ".join(f"{n.split(' (')[0]} {np.mean(v)*100:.0f}%" for n, v in d.items()))
        N = infos[0]["expo"]["_N"]
        pr(f"Expositions réelles couvertes (sur {N} paires compte-table lisibles à tort ; une exposition « couverte » par le comportement = au moins un abus effectif signalé) :")
        for n in infos[0]["expo"]:
            if n != "_N": pr(f"  {n:42s} {np.mean([i['expo'][n] for i in infos]) / max(N, 1) * 100:5.1f}%")
        fam = {}
        for inf in infos:
            for k, (a_, b_) in inf["fp_fam"].items(): fam.setdefault(k, [0, 0]); fam[k][0] += a_; fam[k][1] += b_
        pr("Faux positifs de la fusion par famille (somme sur les graines ; part due à la structure | part due au comportement) : " + (", ".join(f"{k} {v[0]}|{v[1]}" for k, v in fam.items()) or "aucun"))
        pr(f"Tentatives sans effet : alertées par la forêt (RF+ACP) {i0['tent_rf']}/{i0['n_tent']}, par le profil contextuel {i0['tent_ctx']}/{i0['n_tent']}, par la structure {i0['tent_S']}/{i0['n_tent']} (graine 1)")
    open(os.path.join(lab.HERE, "resultats_comportement.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
if __name__ == "__main__": main()
