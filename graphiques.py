#!/usr/bin/env python3
"""Graphiques du chapitre 4, à partir des sorties texte des scripts (rien n'est recalculé : on lit les résultats).
Usage :  python3 graphiques.py --comportement ~/resultats_comportement.txt --comparer ~/resultats_comparer.txt --sortie ~/graphiques
Produit des PNG (300 dpi) : fig1 précision/rappel/F1 (P2), fig2 F1 par palier, fig3 couverture des expositions,
fig4 rappel par imperfection (P2), fig5 structure contre lecture à plat et effet de la RLS."""
import argparse, os, re
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

BLEU, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"       # palette validée (3 premières teintes, toutes paires, daltonisme)
ENCRE, ENCRE2, GRILLE, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": GRILLE, "axes.labelcolor": ENCRE2,
    "xtick.color": ENCRE2, "ytick.color": ENCRE, "text.color": ENCRE, "figure.facecolor": SURF, "axes.facecolor": SURF,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False, "axes.grid": True, "axes.axisbelow": True,
    "grid.color": GRILLE, "grid.linewidth": 0.6})
COURT = {"Lecture à plat": "Lecture à plat", "Bayésien naïf (Shebaro)": "Bayésien naïf\n(Shebaro)", "Forêt aléatoire + ACP (Ronao & Cho)": "Forêt aléatoire + ACP\n(Ronao & Cho)",
         "Profil contextuel (notre comportement)": "Profil contextuel\n(notre apport)", "Structure seule": "Structure seule\n(graphe)", "Structure + lecture à plat": "Structure +\nlecture à plat",
         "Structure + droits déclarés (réf.)": "Structure + droits\ndéclarés (réf.)", "Fusion simple (structure ou forêt)": "Fusion simple\n(structure ou forêt)", "Fusion (structure + profil contextuel)": "Fusion\n(structure + profil)"}
PALIERS = ["P2", "P3", "P3+I4"]
NOMS_P = {"P2": "P2 : RBAC seul", "P3": "P3 : RBAC + RLS forcée", "P3+I4": "P3 + I4 : RLS non forcée"}
NUM = r"(nan|\d+\.\d)%"
TRI = re.compile(NUM + r" \[\s*(nan|\d+\.\d)-\s*(nan|\d+\.\d)\]")

def val(x): return float("nan") if x == "nan" else float(x)

def lire_comportement(chemin):
    R, palier, mode = {}, None, None
    for ligne in open(os.path.expanduser(chemin), encoding="utf-8"):
        l = ligne.rstrip("\n")
        m = re.match(r"## (P2|P3 \+ I4|P3)\b", l)
        if m: palier = {"P2": "P2", "P3": "P3", "P3 + I4": "P3+I4"}[m.group(1)]; R[palier] = {"perf": {}, "imp": {}, "expo": {}}; mode = "perf"; continue
        if palier is None: continue
        if l.startswith("Rappel par imperfection"): mode = "imp"; continue
        if l.startswith("Expositions réelles couvertes"): mode = "expo"; continue
        if l.startswith("Faux positifs") or l.startswith("Tentatives"): mode = None; continue
        if mode == "perf":
            t = TRI.findall(l)
            if len(t) == 3: R[palier]["perf"][l[:40].strip()] = [(val(a), val(b), val(c)) for a, b, c in t]
        elif mode == "imp":
            m = re.match(r"\s+(?:abus_)?(I\d) : (.*)", l)
            if m: R[palier]["imp"][m.group(1)] = {k.rsplit(" ", 1)[0]: float(k.rsplit(" ", 1)[1].rstrip("%")) for k in m.group(2).split(" | ")}
        elif mode == "expo":
            m = re.match(r"\s+(.+?)\s+(\d+\.\d)%\s*$", l)
            if m: R[palier]["expo"][m.group(1).strip()] = float(m.group(2))
    return R

def lire_comparer(chemin):
    R, palier = {}, None
    for l in open(os.path.expanduser(chemin), encoding="utf-8"):
        m = re.match(r"## (P2|P3 \+ I4|P3)\b", l)
        if m: palier = {"P2": "P2", "P3": "P3", "P3 + I4": "P3+I4"}[m.group(1)]; R[palier] = {}; continue
        if palier is None: continue
        m = re.match(r"\s+(structure|lecture à plat)\s+VP=\s*(\d+) FP=\s*(\d+) FN=\s*(\d+)", l)
        if m: R[palier][m.group(1)] = tuple(int(m.group(i)) for i in (2, 3, 4))
        m = re.search(r"dont (\d+) hors de leur agence", l)
        if m: R[palier]["hors"] = int(m.group(1))
        m = re.search(r"Expositions réelles .*: (\d+) paires", l)
        if m: R[palier]["expo"] = int(m.group(1))
    return R

def sauver(fig, sortie, nom):
    p = os.path.join(sortie, nom); fig.savefig(p, dpi=300, bbox_inches="tight", facecolor=SURF); plt.close(fig); print("[OK]", p)

def etiq(ax, x, y, v, couleur=ENCRE2):
    if not np.isnan(v): ax.text(x, y, f"{v:.0f}" if v >= 99.5 or v == 0 else f"{v:.1f}", va="center", ha="left", fontsize=7, color=couleur)

def fig1(R, sortie, palier="P2"):
    P = R[palier]["perf"]; noms = list(P); n = len(noms)
    fig, ax = plt.subplots(figsize=(8.2, 0.62 * n + 1.6)); h = 0.26
    for k, (nom_m, col) in enumerate((("Précision", BLEU), ("Rappel", ORANGE), ("F1", AQUA))):
        ys = np.arange(n) + (k - 1) * h * 1.08
        vals = [P[m][k][0] for m in noms]; lo = [P[m][k][0] - P[m][k][1] for m in noms]; hi = [P[m][k][2] - P[m][k][0] for m in noms]
        ax.barh(ys, np.nan_to_num(vals), height=h, color=col, label=nom_m, edgecolor=SURF, linewidth=1.2)
        if max(hi) > 0.05 or max(lo) > 0.05: ax.errorbar(np.nan_to_num(vals), ys, xerr=[lo, hi], fmt="none", ecolor=ENCRE2, elinewidth=0.7, capsize=1.5)
        for y, v, h_ in zip(ys, vals, hi): etiq(ax, v + h_ + 1.2, y, v)
    ax.set_yticks(range(n)); ax.set_yticklabels([COURT.get(m, m) for m in noms]); ax.invert_yaxis()
    ax.set_xlim(0, 118); ax.set_xticks(range(0, 101, 20)); ax.set_xlabel("%  (moyenne sur les graines ; barres fines : min–max)")
    ax.grid(axis="y", visible=False); ax.tick_params(axis="y", length=0)
    ax.legend(ncol=3, loc="lower center", bbox_to_anchor=(0.45, 1.0), frameon=False)
    ax.set_title(f"Détection au niveau événements, {NOMS_P[palier]}", loc="left", fontsize=11, pad=24, fontweight="bold")
    sauver(fig, sortie, f"fig1_precision_rappel_f1_{palier.replace('+','_')}.png")

def fig2(R, sortie):
    noms = list(R["P2"]["perf"]); n = len(noms); fig, ax = plt.subplots(figsize=(8.2, 0.55 * n + 1.6)); h = 0.26
    for k, (p, col) in enumerate(zip(PALIERS, (BLEU, ORANGE, AQUA))):
        if p not in R: continue
        ys = np.arange(n) + (k - 1) * h * 1.08; vals = [R[p]["perf"].get(m, [(np.nan,) * 3] * 3)[2][0] for m in noms]
        ax.barh(ys, np.nan_to_num(vals), height=h, color=col, label=NOMS_P[p], edgecolor=SURF, linewidth=1.2)
        for y, v in zip(ys, vals): etiq(ax, v + 1.2, y, v)
    ax.set_yticks(range(n)); ax.set_yticklabels([COURT.get(m, m) for m in noms]); ax.invert_yaxis(); ax.set_xlim(0, 112); ax.set_xticks(range(0, 101, 20))
    ax.set_xlabel("F1 (%)"); ax.grid(axis="y", visible=False); ax.tick_params(axis="y", length=0)
    ax.legend(ncol=3, loc="lower center", bbox_to_anchor=(0.45, 1.0), frameon=False)
    ax.set_title("F1 par méthode et par configuration", loc="left", fontsize=11, pad=24, fontweight="bold")
    sauver(fig, sortie, "fig2_f1_par_palier.png")

def fig3(R, sortie):
    noms = list(R["P2"]["expo"]); n = len(noms); fig, ax = plt.subplots(figsize=(8.2, 0.7 * n + 1.5)); h = 0.26
    for k, (p, col) in enumerate(zip(PALIERS, (BLEU, ORANGE, AQUA))):
        if p not in R: continue
        ys = np.arange(n) + (k - 1) * h * 1.08; vals = [R[p]["expo"].get(m, np.nan) for m in noms]
        ax.barh(ys, np.nan_to_num(vals), height=h, color=col, label=NOMS_P[p], edgecolor=SURF, linewidth=1.2)
        for y, v in zip(ys, vals): etiq(ax, v + 1.2, y, v)
    ax.set_yticks(range(n)); ax.set_yticklabels([COURT.get(m, m) for m in noms]); ax.invert_yaxis(); ax.set_xlim(0, 112); ax.set_xticks(range(0, 101, 20))
    ax.set_xlabel("% des expositions réelles couvertes (P2 : 72 ; P3 : 4 ; P3 + I4 : 72)"); ax.grid(axis="y", visible=False); ax.tick_params(axis="y", length=0)
    ax.legend(ncol=3, loc="lower center", bbox_to_anchor=(0.45, 1.0), frameon=False)
    ax.set_title("Couverture des expositions réelles (ce que chaque méthode voit du potentiel d'abus)", loc="left", fontsize=11, pad=24, fontweight="bold")
    sauver(fig, sortie, "fig3_couverture_expositions.png")

def fig4(R, sortie):
    d = R["P2"]["imp"]; imps = [i for i in ("I1", "I2", "I3", "I5") if i in d]; mets = list(d[imps[0]])
    M = np.array([[d[i].get(m, np.nan) for i in imps] for m in mets])
    fig, ax = plt.subplots(figsize=(6.4, 0.5 * len(mets) + 1.6))
    im = ax.imshow(M, cmap="Blues", vmin=0, vmax=100, aspect="auto")
    for k in range(1, M.shape[0]): ax.axhline(k - 0.5, color=SURF, lw=2)
    for k in range(1, M.shape[1]): ax.axvline(k - 0.5, color=SURF, lw=2)
    ax.set_xticks(range(len(imps))); ax.set_xticklabels(["I1 héritage\nrésiduel", "I2 fonction\nSECURITY DEFINER", "I3 rôle donné\npar erreur", "I5 abus avec\ndroits légitimes"][:len(imps)])
    ax.set_yticks(range(len(mets))); ax.set_yticklabels(mets); ax.grid(False); ax.xaxis.tick_top(); ax.tick_params(length=0)
    for a in range(M.shape[0]):
        for b in range(M.shape[1]):
            v = M[a, b]; ax.text(b, a, "—" if np.isnan(v) else f"{v:.0f}", ha="center", va="center", fontsize=9, color="white" if v > 55 else ENCRE)
    for s in ax.spines.values(): s.set_visible(False)
    ax.set_title("Rappel par imperfection (%), palier P2", loc="left", fontsize=11, pad=48, fontweight="bold")
    sauver(fig, sortie, "fig4_rappel_par_imperfection_P2.png")

def fig5(C, sortie):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.4, 3.8), gridspec_kw={"width_ratios": [1, 1.25]})
    hors = [C[p].get("hors", np.nan) for p in PALIERS]
    b = a1.bar(range(3), hors, color=ORANGE, width=0.55, edgecolor=SURF)
    for x, v in zip(range(3), hors): a1.text(x, v + 4000, f"{v:,}".replace(",", " "), ha="center", fontsize=8, color=ENCRE2)
    a1.set_xticks(range(3)); a1.set_xticklabels(["P2\nRBAC seul", "P3\n+ RLS forcée", "P3 + I4\nRLS non forcée"]); a1.set_ylim(0, max(hors) * 1.15)
    a1.set_ylabel("comptes lisibles hors de leur agence"); a1.set_yticks(range(0, 200001, 50000)); a1.set_yticklabels([f"{v:,}".replace(",", " ") for v in range(0, 200001, 50000)]); a1.grid(axis="x", visible=False)
    a1.set_title("Effet de la RLS sur un agent de guichet\n(moyenne de 8 agents)", loc="left", fontsize=10, fontweight="bold")
    w = 0.3
    for k, (m, col) in enumerate((("structure", BLEU), ("lecture à plat", ORANGE))):
        vp = [C[p][m][0] for p in PALIERS]; tot = [C[p]["expo"] for p in PALIERS]; rap = [100 * v / t for v, t in zip(vp, tot)]
        a2.bar(np.arange(3) + (k - 0.5) * w * 1.08, rap, width=w, color=col, label={"structure": "Structure (graphe)", "lecture à plat": "Lecture à plat"}[m], edgecolor=SURF)
        for x, v, p in zip(np.arange(3) + (k - 0.5) * w * 1.08, rap, PALIERS): a2.text(x, v + 2, f"{v:.1f}\n(FP {C[p][m][1]})", ha="center", fontsize=7, color=ENCRE2)
    a2.set_xticks(range(3)); a2.set_xticklabels([f"{NOMS_P[p].split(' : ')[0]}\n{C[p]['expo']} expositions" for p in PALIERS]); a2.set_ylim(0, 125); a2.set_ylabel("rappel (%) sur les expositions réelles")
    a2.grid(axis="x", visible=False); a2.legend(frameon=False, loc="upper center", ncol=2)
    a2.set_title("Détecteur contre lecture à plat (vérité par exécution)", loc="left", fontsize=10, fontweight="bold")
    sauver(fig, sortie, "fig5_structure_et_effet_RLS.png")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--comportement"); ap.add_argument("--comparer"); ap.add_argument("--sortie", default="graphiques"); a = ap.parse_args()
    s = os.path.expanduser(a.sortie); os.makedirs(s, exist_ok=True)
    if a.comportement:
        R = lire_comportement(a.comportement); print("[*] paliers lus (comportement) :", ", ".join(R))
        for p in R: fig1(R, s, p)
        if "P2" in R: fig2(R, s); fig3(R, s); fig4(R, s)
    if a.comparer:
        C = lire_comparer(a.comparer); print("[*] paliers lus (comparer) :", ", ".join(C))
        if all(p in C for p in PALIERS): fig5(C, s)
if __name__ == "__main__": main()
