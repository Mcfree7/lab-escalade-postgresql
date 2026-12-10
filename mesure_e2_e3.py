"""Mesures E2 et E3 (voir la feuille de route technique).
E2 : sensibilité du profil contextuel au seuil θ et au bruit légitime (lectures d'audit du chef visant une autre agence), N graines.
E3 : ablation des méthodes de référence : variables d'origine, puis variables d'origine + tables sensibles touchées + « hors agence » ;
     ajoute Isolation Forest et le profil sans la variable « hors agence ».
Les deux travaillent sur le palier P2 SANS exécuter les requêtes : à ce palier l'étiquette de chaque abus est connue d'avance
(abus effectif ; les 4 « tentatives » des guichets sont refusées et restent hors métriques). L'option --verifier le contrôle en exécutant
réellement un journal (comportement.executer) et en comparant les étiquettes.
Usage :  python3 mesure_e2_e3.py e2 [--graines 100] ;  python3 mesure_e2_e3.py e3 [--graines 10] ;  python3 mesure_e2_e3.py verifier
Variables PG* comme lab.py (base de TEST dédiée). Écrit resultats_e2.md / resultats_e3.md."""
import argparse, os, random
from collections import Counter
import numpy as np, pandas as pd
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestClassifier, IsolationForest
from sklearn.naive_bayes import BernoulliNB
import lab, comportement as cp

THETAS = [0.0025, 0.005, 0.01, 0.02]
BRUITS = [0.03, 0.05, 0.097, 0.15]     # lectures d'audit légitimes du chef visant une autre agence (3 % = mémoire ; 9,7 % = taux observé, ordre de grandeur)

def preparer():
    c = lab.construire(2, False); users, ags, comptes, i1 = cp.contexte(c); cur = c.cursor()
    cur.execute("SELECT table_name FROM reel_config.tables_sensibles"); sens = sorted(r[0] for r in cur.fetchall())
    cur.execute("SELECT split_part(src,'.',2), replace(dst,'table:','') FROM reel_config.v_aretes WHERE type='REFERENCES'"); fn2 = {}
    for f, t in cur.fetchall(): fn2.setdefault(f, set()).add(t)
    ag_ref = {u: a for u, f, a in users}; rev = {no: ag for ag, l in comptes.items() for no in l}
    return c, dict(users=users, ags=ags, comptes=comptes, i1=i1, sens=sens, fn2=fn2, ag_ref=ag_ref, rev=rev)

def journal(P, graine, n_train=80, n_test=40, bruit_audit=0.03, bruit_compte=0.05):
    ev = cp.evenements(random.Random(graine), P["users"], P["ags"], P["comptes"], P["i1"], n_train, n_test, bruit_compte, bruit_audit)
    j = pd.DataFrame(ev, columns=["periode", "utilisateur", "role_declare", "requete", "etiquette"])
    def touche(q):
        t = {s for s in P["sens"] if s in q}
        for f, ts in P["fn2"].items():
            if f + "(" in q: t |= ts
        return t
    j["tabs"] = [touche(q) for q in j.requete]
    j["hors"] = [cp.hors_agence(q, P["ag_ref"].get(u), P["rev"]) for u, q in zip(j.utilisateur, j.requete)]
    return j

def profil(j, theta, avec_hors=True):
    tr = (j.periode == "train").values
    cle = [(f, tuple(sorted(ts)), (h if avec_hors else 0)) for f, ts, h in zip(j.role_declare, j.tabs, j.hors)]
    cnt = Counter(k for k, t in zip(cle, tr) if t); ntr = Counter(k[0] for k, t in zip(cle, tr) if t)
    return np.array([(cnt[k] / ntr[k[0]] if ntr[k[0]] else 0.0) < theta for k in cle])

def evalue(j, flag):
    te = (j.periode == "test").values & (j.etiquette != "tentative").values
    y = j.etiquette[te].str.startswith("abus").values; return cp.metriques(np.asarray(flag)[te], y), te

def e2(a):
    c, P = preparer(); c.close(); N = a.graines
    sig = {}; prec = {}; fpn = {}; rapp5 = {}
    for g in range(1, N + 1):
        for b in BRUITS:
            j = journal(P, g, bruit_audit=b)
            for th in THETAS:
                m, te = evalue(j, profil(j, th)); flag = profil(j, th)
                i5 = flag[(j.etiquette == "abus_I5").values]
                k = (b, th); sig.setdefault(k, []).append(bool(i5.any())); rapp5.setdefault(k, []).append(float(i5.mean())); prec.setdefault(k, []).append(m["precision"]); fpn.setdefault(k, []).append(m["fp"])
        if g % 10 == 0: print(f"[*] graine {g}/{N}", flush=True)
    L = [f"# Mesure E2 : sensibilité du profil contextuel (palier P2, {N} graines)", "",
         "Probabilité empirique que I5 soit signalé (au moins un des 20 événements d'abus de I5 alerté), en % des graines :", "",
         "| Lectures d'audit légitimes d'une autre agence | " + " | ".join(f"θ = {t*100:g} %".replace(".", ",") for t in THETAS) + " |", "|---|" + "---|" * len(THETAS)]
    for b in BRUITS: L.append(f"| {b*100:g} % | ".replace(".", ",") + " | ".join(f"{np.mean(sig[(b,t)])*100:.0f}" for t in THETAS) + " |")
    L += ["", "Précision du profil contextuel (événements, moyenne) | fausses alertes par journal (moyenne) :", "",
          "| Bruit | " + " | ".join(f"θ = {t*100:g} %".replace(".", ",") for t in THETAS) + " |", "|---|" + "---|" * len(THETAS)]
    for b in BRUITS: L.append(f"| {b*100:g} % | ".replace(".", ",") + " | ".join(f"{np.nanmean(prec[(b,t)])*100:.0f} % \\| {np.mean(fpn[(b,t)]):.1f}" for t in THETAS) + " |")
    L += ["", "Remarque : les 20 événements de I5 partagent la même clé de profil (famille chef, table d'audit, hors agence) : I5 est signalé en entier ou pas du tout, d'où un rappel par graine « tout ou rien »."]
    txt = "\n".join(L) + "\n"; print(txt); open(os.path.join(lab.HERE, "resultats_e2.md"), "w", encoding="utf-8").write(txt)

def matrices(j, ctx):
    X = np.vstack([cp.features(q) for q in j.requete])
    if ctx:
        extra = np.array([[float(s in ts) for s in P_SENS] + [float(h)] for ts, h in zip(j.tabs, j.hors)]); X = np.hstack([X, extra])
    return X

def e3(a):
    global P_SENS
    c, P = preparer(); c.close(); P_SENS = P["sens"]; res = {}
    for g in range(1, a.graines + 1):
        j = journal(P, g); tr = (j.periode == "train").values
        for nom_var, ctx in (("variables d'origine", False), ("avec tables sensibles et hors agence", True)):
            X = matrices(j, ctx)
            nb = BernoulliNB().fit(X[tr], j.role_declare[tr]); f_nb = nb.predict(X) != j.role_declare.values
            pca = PCA(n_components=8, random_state=g).fit(X[tr]); rf = RandomForestClassifier(n_estimators=100, random_state=g, class_weight="balanced").fit(pca.transform(X[tr]), j.role_declare[tr])
            f_rf = rf.predict(pca.transform(X)) != j.role_declare.values
            iso = IsolationForest(n_estimators=100, contamination=0.01, random_state=g).fit(X[tr]); f_if = iso.predict(X) == -1
            for nom, fl in (("Bayésien naïf", f_nb), ("Forêt aléatoire + ACP", f_rf), ("Isolation Forest (contamination 1 %)", f_if)):
                m, _ = evalue(j, fl); res.setdefault((nom, nom_var), []).append(m["f1"])
        for nom, fl in (("Profil contextuel (θ = 0,5 %)", profil(j, 0.005)), ("Profil sans la variable hors agence", profil(j, 0.005, avec_hors=False))):
            m, _ = evalue(j, fl); res.setdefault((nom, "(sans objet)"), []).append(m["f1"])
            res.setdefault((nom + " | I5 signalé", "(sans objet)"), []).append(float(fl[(j.etiquette == "abus_I5").values].any()))
    f = lambda v: "aucun abus trouvé" if np.all(np.isnan(v)) else f"{np.nanmean(v)*100:.1f} % [{np.nanmin(v)*100:.1f}-{np.nanmax(v)*100:.1f}]"
    L = [f"# Mesure E3 : ablation des méthodes de référence (palier P2, {a.graines} graines)", "", "F1 moyen [min-max] au niveau des événements :", "",
         "| Méthode | Variables d'origine | Avec tables sensibles et hors agence |", "|---|---|---|"]
    for nom in ("Bayésien naïf", "Forêt aléatoire + ACP", "Isolation Forest (contamination 1 %)"):
        L.append(f"| {nom} | {f(res[(nom,'variables d'+chr(39)+'origine')])} | {f(res[(nom,'avec tables sensibles et hors agence')])} |")
    for nom in ("Profil contextuel (θ = 0,5 %)", "Profil sans la variable hors agence"):
        L.append(f"| {nom} | sans objet | {f(res[(nom,'(sans objet)')])} |")
    L += ["", f"I5 signalé (graines sur {a.graines}) : profil contextuel {int(sum(res[('Profil contextuel (θ = 0,5 %) | I5 signalé','(sans objet)')]))}, profil sans hors agence {int(sum(res[('Profil sans la variable hors agence | I5 signalé','(sans objet)')]))}."]
    txt = "\n".join(L) + "\n"; print(txt); open(os.path.join(lab.HERE, "resultats_e3.md"), "w", encoding="utf-8").write(txt)

def verifier(a):
    c, P = preparer(); ok = True
    for g in (1, 2):
        j = journal(P, g)
        ex = cp.executer(c, cp.evenements(random.Random(g), P["users"], P["ags"], P["comptes"], P["i1"], 80, 40), random.Random(100 + g))
        diff = (ex.etiquette.values != j.etiquette.values).sum(); ok &= diff == 0
        print(f"graine {g} : {len(j)} événements ; étiquettes différentes entre « exécuté » et « connu d'avance » : {diff}")
    c.close(); print("VÉRIFICATION", "RÉUSSIE" if ok else "ÉCHEC : ne pas utiliser E2/E3 en l'état")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    p2 = sp.add_parser("e2"); p2.add_argument("--graines", type=int, default=100); p2.set_defaults(f=e2)
    p3 = sp.add_parser("e3"); p3.add_argument("--graines", type=int, default=10); p3.set_defaults(f=e3)
    pv = sp.add_parser("verifier"); pv.set_defaults(f=verifier)
    a = ap.parse_args(); a.f(a)
