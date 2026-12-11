#!/usr/bin/env python3
"""Genere des tableaux LaTeX (et une figure) a partir de resultats_alea.json (sortie brute de lab_alea.py). Aucune valeur n'est saisie a la main."""
import json, sys, collections
import lab_alea as L
src = sys.argv[1] if len(sys.argv) > 1 else "resultats_alea.json"; out = sys.argv[2] if len(sys.argv) > 2 else "tableaux_alea.tex"
rs = json.load(open(src, encoding="utf-8"))
f = lambda x: f"{x*100:.1f}".replace(".", "{,}")
th = lambda n: f"{n:,}".replace(",", r"\,")
HORS = {"X1", "X2a", "X2b", "X3"}
NOM = {"P": "Lecture à plat", "N": r"\texttt{has\_\allowbreak table\_\allowbreak privilege}", "ND": r"\texttt{has\_\allowbreak table\_\allowbreak privilege} moins droits déclarés",
       "S": "Structure (R1 + R2)", "SD": "Structure filtrée"}
METH = ("P", "N", "ND", "S", "SD")
NM = r"\textcolor{gray}{n.m.}"   # mecanisme non modelise par la structure
T = []
# --- plan d'experience
nconf = len(rs); seeds = len({r["seed"] for r in rs}); regimes = sorted({(r["rls"], r["h"]) for r in rs})
tot_V = sum(r["V"] for r in rs)
T.append(r"""\begin{table}[!htbp]\centering\small\sansespace\renewcommand{\arraystretch}{1.25}
\begin{tabular}{>{\columncolor{bleu!14}\raggedright\arraybackslash}p{6.6cm}>{\columncolor{black!4}}p{7.4cm}}\toprule\lignesblanches
Configurations générées & %d (%d graines $\times$ %d régimes)\\\hline
Comptes de connexion par configuration & %d à %d\\\hline
Tables sensibles par configuration & %d à %d (sur 10 à 14 tables)\\\hline
Familles de rôles par configuration & 6 à 8\\\hline
Régimes de RLS & aucune ; mixte (forcée, non forcée ou absente selon la table) ; forcée\\\hline
Hiérarchie légitime ($p_{\text{hiér}}$, notée \texttt{h} dans les scripts) & 0 (familles indépendantes) ; 0,4 (une famille peut hériter d'une autre, avec cette probabilité)\\\hline
Expositions réelles (vérité par exécution) & %s paires (compte, table)\\\lignesnoires\bottomrule
\end{tabular}
\caption{Plan de la seconde expérience}\label{tab:alea-plan}
\end{table}""" % (nconf, seeds, len(regimes), min(r["nU"] for r in rs), max(r["nU"] for r in rs), min(r["nS"] for r in rs), max(r["nS"] for r in rs), f"{tot_V:,}".replace(",", r"\,")))
# --- performance : methodes en lignes, perimetre et ensemble cote a cote, IC sous la valeur
def perf_cells(ens):
    a = L.agreger(rs, ens); out_ = {}
    for k in METH:
        tp, fp, fn, p, r_, f1 = a[k]; lo, hi = L.boot_ic_graine(rs, k, ens, 4); plo, phi = L.boot_ic_graine(rs, k, ens, 3)
        cel2 = lambda v, a_, b_: r"\begin{tabular}[c]{@{}c@{}}" + f(v) + r"\\[-2pt]{\scriptsize\textcolor{gray}{[" + f(a_) + "--" + f(b_) + r"]}}\end{tabular}"
        out_[k] = [cel2(p, plo, phi), cel2(r_, lo, hi), f(f1)]
    return out_, a
dA, aA = perf_cells("dans"); dB, aB = perf_cells("tout")
nA = aA["S"][0] + aA["S"][2]; nB = aB["S"][0] + aB["S"][2]
lignes = []
for k in METH:
    lignes.append((r"\rowcolor{bleu!6}" if k == "S" else "") + NOM[k] + " & " + " & ".join(dA[k]) + " & " + " & ".join(dB[k]) + r"\\[3pt]")
T.append(r"""\begin{table}[!htbp]\centering\small\renewcommand{\arraystretch}{1.3}\setlength{\tabcolsep}{4pt}
\begin{tabular}{@{}>{\raggedright\arraybackslash}p{4.2cm}*{6}{>{\centering\arraybackslash}p{1.45cm}}@{}}
\specialrule{1.2pt}{0pt}{3pt}
 & \multicolumn{3}{c}{\textbf{Périmètre du détecteur}} & \multicolumn{3}{c}{\textbf{Hors périmètre inclus}}\\
 & \multicolumn{3}{c}{\footnotesize M1 à M3, leurres : %s expositions} & \multicolumn{3}{c}{\footnotesize X1 à X3 en plus : %s expositions}\\
\cmidrule(lr){2-4}\cmidrule(l){5-7}
\textbf{Méthode} & Précision & Rappel & F1 & Précision & Rappel & F1\\
\midrule
%s
\specialrule{1.2pt}{2pt}{0pt}
\end{tabular}
\caption{Détection sur 120 configurations aléatoires (en \%%)}\label{tab:alea-perf}
\end{table}""" % (th(nA), th(nB), "\n".join(lignes)))
# --- rappel par type (cellules colorées ; périmètre puis mécanismes hors périmètre)
cel = lambda x: (r"\cellbon " if x >= .9 else r"\cellmauvais " if x <= .2 else r"\cellmoyen ") + f(x)
cats = [("M1", "M1 héritage résiduel"), ("M2", "M2 fonction \\texttt{SECURITY DEFINER}"), ("M3", "M3 affectation erronée"), ("X1", "X1 SQL dynamique"),
        ("X2a", "X2a droit \\texttt{SELECT} à \\texttt{PUBLIC}"), ("X2b", "X2b fonction exécutable par \\texttt{PUBLIC}"), ("X3", "X3 politique RLS permissive")]
rows = []; fig = []
for c, nom in cats + [("multi", "Plusieurs causes")]:
    tot = {k: [0, 0] for k in ("P", "N", "S", "SD")}
    for r in rs:
        for p, cc in r["cat"].items():
            if (cc == [c]) if c != "multi" else (len(cc) > 1):
                for k in tot: tot[k][1] += 1; tot[k][0] += (p in set(r[k]))
    n = tot["S"][1]
    if n:
        st = (lambda k: NM) if c in HORS else (lambda k: cel(tot[k][0]/n))
        rows.append(f"{nom} & {th(n)} & {cel(tot['P'][0]/n)} & {cel(tot['N'][0]/n)} & {st('S')} & {st('SD')}\\\\\\hline"); fig.append((c, n, [tot[k][0] / n if not (c in HORS and k in ('S', 'SD')) else 0.0 for k in ("P", "N", "S", "SD")]))
T.append(r"""\begin{table}[!htbp]\centering\footnotesize\setlength{\tabcolsep}{5pt}\sansespace\renewcommand{\arraystretch}{1.3}
\begin{tabular}{lrc!{\color{white}\vrule width 2pt}c!{\color{white}\vrule width 2pt}c!{\color{white}\vrule width 2pt}c}\toprule\lignesblanches\rowcolor{bleu!14}
\textbf{Type de brèche} & \textbf{Paires} & \textbf{Lecture à plat} & \textbf{\texttt{has\_table\_privilege}} & \textbf{Structure} & \textbf{Structure filtrée}\\\hline
\multicolumn{6}{l}{\emph{Brèches du périmètre (une seule cause)}}\\\hline
%s
\multicolumn{6}{l}{\emph{Mécanismes hors périmètre (une seule cause) ; n.m. : non modélisé par la structure}}\\\hline
%s
\multicolumn{6}{l}{\emph{Paires atteignables par plusieurs voies}}\\\hline
%s
\end{tabular}
\caption{Rappel par type de brèche (en \%%)}\label{tab:alea-types}
\end{table}""" % ("\n".join(rows[:3]), "\n".join(rows[3:-1]), rows[-1].replace(r"\hline", r"\lignesnoires\bottomrule")))
# --- par regime : tableau croisé (RLS en lignes, niveau h en colonnes)
hs = sorted({r["h"] for r in rs}); rows = []
for rls in ("aucune", "mixte", "forcee"):
    c_ = []
    for h in hs:
        a = L.agreger([r for r in rs if r["rls"] == rls and r["h"] == h], "dans"); s = a["S"]; sd = a["SD"]
        c_ += [th(s[0]+s[2]), f(s[3]), f(s[4]), f(sd[3])]
    rows.append({'aucune':'aucune','mixte':'mixte','forcee':'forcée'}[rls] + " & " + " & ".join(c_) + r"\\")
assert hs == [0.0, 0.4]
T.append(r"""\begin{table}[!htbp]\centering\small\setlength{\tabcolsep}{4pt}\renewcommand{\arraystretch}{1.25}
\begin{tabular}{|l|rccc|rccc|}\hline
\rowcolor{bleu!14}[\dimexpr\tabcolsep-0.5pt\relax][\dimexpr\tabcolsep-0.5pt\relax]\multicolumn{1}{|l|}{} & \multicolumn{4}{c|}{\textbf{Familles indépendantes ($p_{\text{hiér}}=0$)}} & \multicolumn{4}{c|}{\textbf{Hiérarchie légitime ($p_{\text{hiér}}=0{,}4$)}}\\
\rowcolor{bleu!14}[\dimexpr\tabcolsep-0.5pt\relax][\dimexpr\tabcolsep-0.5pt\relax]\multicolumn{1}{|l|}{\textbf{RLS}} & Expo. & Préc. & Rappel & \multicolumn{1}{c|}{Préc.\ filtrée} & Expo. & Préc. & Rappel & \multicolumn{1}{c|}{Préc.\ filtrée}\\\hline
%s
\hline\end{tabular}
\caption{Structure selon le régime de RLS et la hiérarchie (en \%%, sauf Expo.)}\label{tab:alea-regimes}
\end{table}""" % ("\n".join(rows),))
# --- faux positifs
cnt = collections.Counter(raison for r in rs for raison in r["fp"].values()); tot = sum(cnt.values())
reste = collections.Counter(raison for r in rs for p, raison in r["fp"].items() if p in set(r["SD"]))     # fausses alertes qui survivent au filtre
assert sum(reste.values()) == L.agreger(rs, "dans")["SD"][1]
LIB = {"hér": "Héritage légitime à plusieurs sauts, que R1 ne sait pas juger", "che": "Compte à héritage résiduel (M1), sur une table déjà légitime pour lui",
       "fon": "Fonction dont le propriétaire n'a aucun droit sur la table (leurre)"}
rows = "\n".join(f"{LIB[k[:3]]} & {th(v)} & {f(v/tot)} & {th(reste[k])}\\\\\\hline" for k, v in cnt.most_common())
T.append(r"""\begin{table}[!htbp]\centering\small\renewcommand{\arraystretch}{1.25}\setlength{\tabcolsep}{5pt}
\begin{tabular}{|>{\raggedright\arraybackslash}p{7.4cm}|>{\centering\arraybackslash}p{1.9cm}|>{\centering\arraybackslash}p{1.9cm}|>{\centering\arraybackslash}p{2.2cm}|}\hline
\rowcolor{bleu!14}[\dimexpr\tabcolsep-0.5pt\relax][\dimexpr\tabcolsep-0.5pt\relax]\multicolumn{1}{|l|}{\textbf{Origine de la fausse alerte}} & \multicolumn{1}{c|}{\textbf{Nombre}} & \multicolumn{1}{c|}{\textbf{Part (\%%)}} & \multicolumn{1}{c|}{\textbf{Après filtre}}\\\hline
%s
\textbf{Total} & \textbf{%s} & \textbf{100{,}0} & \textbf{%s}\\\hline
\end{tabular}
\caption{Origine des fausses alertes de la structure}\label{tab:alea-fp}
\end{table}""" % (rows, th(tot), th(sum(reste.values()))))
open(out, "w", encoding="utf-8").write("% Genere par gen_tableaux_alea.py a partir de resultats_alea.json -- ne pas editer a la main.\n" + "\n\n".join(T) + "\n")
# un fichier par tableau (a cote du fichier combine), pour les intercaler avec le commentaire
import os, re
for b in T:
    lab = re.search(r"\\label\{tab:([a-z0-9-]+)\}", b).group(1).replace("-", "_")
    open(os.path.join(os.path.dirname(os.path.abspath(out)), "tab_" + lab + ".tex"), "w", encoding="utf-8").write(b + "\n")
# --- figure en pgfplots (compilee par LaTeX, sans matplotlib) ; les mecanismes non modelises valent 0 pour la structure
labs_tex = [c if c != "multi" else "multi" for c, n, v in fig]
xt = ",".join(labs_tex)
xtl = ",".join(("{%s\\\\(n=%s)}" % (c if c != "multi" else "causes multiples", th(n))) for c, n, v in fig)
series = [("Lecture à plat", "orange!80!black"), (r"\texttt{has\_table\_privilege}", "black!55"), ("Structure (R1 + R2)", "bleu"), ("Structure filtrée", "green!50!black")]
plots = []
for i, (lib, col) in enumerate(series):
    pts = " ".join(f"({c},{v[i]*100:.1f})" for c, (cc, n, v) in zip(labs_tex, fig))
    plots.append(r"\addplot[fill=%s,draw=none] coordinates {%s};" % (col, pts))
nm = " ".join(r"\node[font=\scriptsize,text=gray,anchor=south] at (axis cs:%s,2) [xshift=0.55em] {n.m.};" % c for c in labs_tex if c in HORS)
fig_tex = r"""\begin{tikzpicture}
\begin{axis}[ybar, bar width=4.2pt, width=0.97\textwidth, height=6.4cm, ymin=0, ymax=105, ylabel={Rappel (\%%)},
  symbolic x coords={%s}, xtick=data, xticklabels={%s}, xticklabel style={font=\scriptsize,align=center},
  legend style={font=\scriptsize,draw=none,at={(0.5,1.02)},anchor=south,legend columns=4}, axis lines*=left, ymajorgrids, grid style={black!10}]
%s
\legend{%s}
%s
\end{axis}
\end{tikzpicture}""" % (xt, xtl, "\n".join(plots), ",".join(l for l, c in series), nm)
open(os.path.join(os.path.dirname(os.path.abspath(out)), "fig_alea_types.tex"), "w", encoding="utf-8").write("% Genere par gen_tableaux_alea.py -- ne pas editer a la main.\n" + fig_tex + "\n")
# --- figure
try:
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    labs = [c if c != "multi" else "causes\nmultiples" for c, n, v in fig]; import numpy as np
    x = np.arange(len(fig)); w = .2; cols = ["#eb6834", "#777777", "#2a78d6", "#1baf7a"]
    fg, ax = plt.subplots(figsize=(7.2, 3.9), dpi=220)
    for i, (k, col) in enumerate(zip(("Lecture à plat", "has_table_privilege", "Structure (R1 + R2)", "Structure filtrée (droits déclarés)"), cols)):
        ax.bar(x + (i - 1.5) * w, [v[i] * 100 for c, n, v in fig], w, label=k, color=col)
    ax.set_xticks(x); ax.set_xticklabels([f"{l}\n(n={n})" for l, (c, n, v) in zip(labs, fig)], fontsize=10); ax.set_ylabel("Rappel (%)", fontsize=11); ax.tick_params(axis="y", labelsize=10); ax.set_ylim(0, 105)
    ax.spines[["top", "right"]].set_visible(False); ax.legend(frameon=False, fontsize=10, loc="upper right"); fg.tight_layout()
    fg.savefig(out.replace(".tex", "_rappel_types.png")); print("figure ok")
except Exception as e: print("figure non produite :", e)
print("OK", out)
