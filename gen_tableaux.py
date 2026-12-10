#!/usr/bin/env python3
"""Genere parties/tableaux_resultats.tex a partir de data/resultats_comportement.txt (sortie brute de comportement.py)."""
import re, sys
src = open('data/resultats_comportement.txt', encoding='utf-8').read()
blocs = re.split(r'(?m)^## ', src)[1:]
NOMS = {'Lecture à plat':'Lecture à plat','Bayésien naïf (Shebaro)':'Bayésien naïf','Forêt aléatoire + ACP (Ronao & Cho)':'Forêt aléatoire + ACP',
 'Profil contextuel (notre comportement)':'Profil contextuel','Structure seule':'Structure seule','Structure + lecture à plat':'Structure + lecture à plat',
 'Structure + droits déclarés (réf.)':'Structure + droits déclarés (réf.)','Fusion simple (structure ou forêt)':'Fusion simple (structure ou forêt)',
 'Fusion (structure + profil contextuel)':'Fusion proposée (structure ou profil)'}
CLE = {'Lecture à plat':'Lecture à plat','Bayésien naïf':'Bayésien naïf','Forêt aléatoire + ACP':'Forêt aléatoire + ACP','Profil contextuel':'Profil contextuel',
 'Structure seule':'Structure seule','Structure + lecture à plat':'Structure + lecture à plat','Structure + droits déclarés':'Structure + droits déclarés (réf.)',
 'Fusion simple':'Fusion simple (structure ou forêt)','Fusion':'Fusion proposée (structure ou profil)'}
PAL = ['P2','P3','P3+I4']
D = {}
num = r'([\d.]+)%\s*\[\s*([\d.]+)-\s*([\d.]+)\]'
for p, b in zip(PAL, blocs):
    d = {'metr':{}, 'imp':{}, 'expo':{}, 'tent':None, 'fp':None}
    d['entete'] = b.split('\n')[0]
    for l in b.split('\n'):
        m = re.match(r'(.+?)\s+'+num+r'\s+'+num+r'\s+'+num+r'\s*$', l)
        if m and m.group(1) in NOMS:
            g = m.groups(); d['metr'][NOMS[g[0]]] = [g[1:4], g[4:7], g[7:10]]
        m = re.match(r'\s+(?:abus_)?(I\d) : (.+)$', l)
        if m:
            d['imp'][m.group(1)] = {k.strip(): v.strip().rstrip('%') for k, v in (x.rsplit(' ', 1) for x in m.group(2).split('|'))} if False else \
                {x.rsplit(' ', 1)[0].strip(): x.rsplit(' ', 1)[1].rstrip('%') for x in m.group(2).split(' | ')}
        m = re.match(r'\s+(.+?)\s+([\d.]+)%\s*$', l)
        if m and not l.strip().startswith('abus') and ':' not in l:
            nm = m.group(1).strip()
            nm = {'Profil contextuel (notre comportement)':'Profil contextuel','Structure + droits déclarés (réf.)':'Structure + droits déclarés (réf.)',
                  'Fusion (structure + profil contextuel)':'Fusion proposée (structure ou profil)'}.get(nm, nm)
            d['expo'][nm] = m.group(2)
        m = re.search(r'Tentatives sans effet : alertées par la forêt \(RF\+ACP\) (\S+), par le profil contextuel (\S+), par la structure (\S+) ', l)
        if m: d['tent'] = m.groups()
        m = re.search(r'Faux positifs de la fusion.*: (.+)$', l)
        if m: d['fp'] = m.group(1)
    m = re.search(r'(\d+) événements normaux \+ (\d+) abus effectifs ; (\d+) tentatives', d['entete']); d['n'] = m.groups()
    m = re.search(r'sur (\d+) paires', b); d['npaires'] = m.group(1)
    D[p] = d
# --- verifs
for p in PAL: assert len(D[p]['metr']) == 9, (p, len(D[p]['metr'])); assert len(D[p]['expo']) == 5, (p, D[p]['expo']); assert D[p]['tent']
for p in PAL:
    for i, v in D[p]['imp'].items(): assert len(v) == 9, (p, i, v)
def f(x): return x.replace('.', '{,}')
def cell(t): return f"{f(t[0])}\\,\\,[{f(t[1])}--{f(t[2])}]"
out = []
out.append('% Fichier genere par outils/gen_tableaux.py a partir de data/resultats_comportement.txt -- ne pas editer a la main.')
# Ordre commun des tableaux : celui du protocole (chapitre 3)
GROUPES = [('Méthodes de référence', ['Lecture à plat', 'Bayésien naïf', 'Forêt aléatoire + ACP']),
           ('Détecteur proposé : chaque couche seule, puis leur fusion', ['Structure seule', 'Profil contextuel', 'Fusion proposée (structure ou profil)']),
           ('Variantes de comparaison', ['Structure + lecture à plat', 'Fusion simple (structure ou forêt)', 'Structure + droits déclarés (réf.)'])]
ORDRE = [n for _, g in GROUPES for n in g]
assert sorted(ORDRE) == sorted(NOMS.values())
GRAS = ('Profil contextuel', 'Fusion proposée (structure ou profil)')
COUL = lambda v: r'\cellbon' if float(v) >= 90 else (r'\cellmauvais' if float(v) <= 20 else r'\cellmoyen')
SERRE = r'\setlength{\aboverulesep}{0pt}\setlength{\belowrulesep}{0pt}\renewcommand{\arraystretch}{1.25}'
# Table 1 : P2 detaillee (lignes groupees par famille de methodes)
def table_pr(p, label, cap):
    L = [r'\begin{table}[!htbp]\centering\small' + SERRE, r'\setlength{\tabcolsep}{3pt}\begin{tabular}{@{}>{\raggedright\arraybackslash}p{6.6cm}*{3}{>{\centering\arraybackslash}p{2.7cm}}@{}}\toprule',
         r'\rowcolor{bleu!14}\textbf{Méthode} & \textbf{Précision (\%)} & \textbf{Rappel (\%)} & \textbf{F1 (\%)}\\\midrule']
    for titre, noms in GROUPES:
        L.append(r'\rowcolor{black!6}\multicolumn{4}{@{}l}{\textbf{' + titre + r'}}\\')
        for n in noms:
            m = D[p]['metr'][n]
            b = (lambda v: r'\textbf{' + v + '}') if n in GRAS else (lambda v: v)
            L.append((r'\rowcolor{bleu!6}' if n == 'Fusion proposée (structure ou profil)' else '') + r'\quad ' + n + ' & ' + ' & '.join(b(f(x[0])) + r' {\scriptsize\textcolor{gray}{[' + f(x[1]) + '--' + f(x[2]) + ']}}' for x in m) + r'\\')
    L += [r'\bottomrule\end{tabular}', r'\caption{' + cap + '}\\label{' + label + '}', r'\end{table}']
    return '\n'.join(L)
n2 = D['P2']['n']
out.append(table_pr('P2', 'tab:comp-p2',
  "Performances des neuf méthodes au palier P2"))
# Table 2 : synthese P3 et P3+I4 (style simple, bordures entre paliers)
L = [r'\begin{table}[!htb]\centering\small' + SERRE, r'\setlength{\tabcolsep}{2pt}\begin{tabular}{|>{\raggedright\arraybackslash}p{5.8cm}|*{3}{>{\centering\arraybackslash}p{1.42cm}}|*{3}{>{\centering\arraybackslash}p{1.42cm}}|}\hline',
     r'\rowcolor{bleu!14}[\dimexpr\tabcolsep-0.5pt\relax][\dimexpr\tabcolsep-0.5pt\relax]\multicolumn{1}{|l|}{} & \multicolumn{3}{c|}{\textbf{P3 (RLS forcée)}} & \multicolumn{3}{c|}{\textbf{P3\,+\,I4 (RLS non forcée)}}\\',
     r'\rowcolor{bleu!14}[\dimexpr\tabcolsep-0.5pt\relax][\dimexpr\tabcolsep-0.5pt\relax]\multicolumn{1}{|l|}{\textbf{Méthode}} & Précision & Rappel & \multicolumn{1}{c|}{F1} & Précision & Rappel & \multicolumn{1}{c|}{F1}\\\hline']
for titre, noms in GROUPES:
    if titre != GROUPES[0][0]: L.append(r'\hline')
    for n in noms:
        a = D['P3']['metr'][n]; b = D['P3+I4']['metr'][n]
        vals = [f(x[0]) for x in a] + [f(x[0]) for x in b]
        L.append(n + ' & ' + ' & '.join(vals) + r'\\')
L += [r'\hline\end{tabular}',
      r'\caption{Performances aux paliers P3 et P3\,+\,I4 (en \%)}\label{tab:comp-p3}',
      r'\end{table}']
out.append('\n'.join(L))
# Table 3 : rappel par imperfection (valeurs seules ; les echecs ressortent en couleur)
cols = [('P2', ['I1','I2','I3','I5']), ('P3', ['I1','I3']), ('P3+I4', ['I1','I2','I3'])]
def VAL(v):
    return v
L = [r'\begin{table}[!htbp]\centering\small\setlength{\tabcolsep}{4pt}' + SERRE,
     r'\setlength{\tabcolsep}{2pt}\begin{tabular}{|>{\raggedright\arraybackslash}p{5.8cm}|*{4}{>{\centering\arraybackslash}p{0.86cm}}|*{2}{>{\centering\arraybackslash}p{0.86cm}}|*{3}{>{\centering\arraybackslash}p{0.86cm}}|}\hline',
     r'\rowcolor{bleu!14}[\dimexpr\tabcolsep-0.5pt\relax][\dimexpr\tabcolsep-0.5pt\relax]\multicolumn{1}{|l|}{} & \multicolumn{4}{c|}{\textbf{P2}} & \multicolumn{2}{c|}{\textbf{P3}} & \multicolumn{3}{c|}{\textbf{P3\,+\,I4}}\\',
     r'\rowcolor{bleu!14}[\dimexpr\tabcolsep-0.5pt\relax][\dimexpr\tabcolsep-0.5pt\relax]\multicolumn{1}{|l|}{\textbf{Méthode}} & I1 & I2 & I3 & \multicolumn{1}{c|}{I5} & I1 & \multicolumn{1}{c|}{I3} & I1 & I2 & \multicolumn{1}{c|}{I3}\\\hline']
for titre, noms in GROUPES:
    if titre != GROUPES[0][0]: L.append(r'\hline')
    for n in noms:
        key = {v: k for k, v in CLE.items()}[n]
        vals = [VAL(D[p]['imp'][i][key]) for p, ims in cols for i in ims]
        L.append(n + ' & ' + ' & '.join(vals) + r'\\')
L += [r'\hline\end{tabular}',
      r'\caption{Rappel par brèche (en \%)}\label{tab:rappel-imp}',
      r'\end{table}']
out.append('\n'.join(L))
# Table 4 : expositions couvertes (valeurs accompagnees d'une barre proportionnelle)
L = [r'\begin{table}[!htbp]\centering\small\setlength{\tabcolsep}{4pt}\renewcommand{\arraystretch}{1.25}', r'\setlength{\aboverulesep}{0pt}\setlength{\belowrulesep}{0pt}\begin{tabular}{|>{\raggedright\arraybackslash}p{5.8cm}|>{\centering\arraybackslash}p{2.8cm}|>{\centering\arraybackslash}p{2.8cm}|>{\centering\arraybackslash}p{2.8cm}|}\hline',
     r'\rowcolor{bleu!14}[\dimexpr\tabcolsep-0.5pt\relax][\dimexpr\tabcolsep-0.5pt\relax]\multicolumn{1}{|l|}{} & \multicolumn{1}{c|}{\textbf{P2}} & \multicolumn{1}{c|}{\textbf{P3}} & \multicolumn{1}{c|}{\textbf{P3\,+\,I4}}\\',
     r'\rowcolor{bleu!14}[\dimexpr\tabcolsep-0.5pt\relax][\dimexpr\tabcolsep-0.5pt\relax]\multicolumn{1}{|l|}{\textbf{Méthode}} & \multicolumn{1}{c|}{' + D['P2']['npaires'] + r' paires} & \multicolumn{1}{c|}{' + D['P3']['npaires'] + r' paires} & \multicolumn{1}{c|}{' + D['P3+I4']['npaires'] + r' paires}\\\hline']
exp_ordre = ['Lecture à plat', 'Structure seule', 'Profil contextuel', 'Fusion proposée (structure ou profil)', 'Structure + droits déclarés (réf.)']
for n in exp_ordre:
    L.append(n + ' & ' + ' & '.join(f(D[p]['expo'][n]) for p in PAL) + r'\\')
L += [r'\hline\end{tabular}',
      r'\caption{Couverture des expositions réelles (en \%)}\label{tab:expo}',
      r'\end{table}']
out.append('\n'.join(L))
# Table 5 : tentatives sans effet (bordures entre colonnes)
L = [r'\begin{table}[!htb]\centering\small\renewcommand{\arraystretch}{1.25}', r'\setlength{\tabcolsep}{6pt}\begin{tabular}{|l|c|c|c|}\hline',
     r'\rowcolor{bleu!14}[\dimexpr\tabcolsep-0.5pt\relax][\dimexpr\tabcolsep-0.5pt\relax]\multicolumn{1}{|l|}{\textbf{Palier}} & \multicolumn{1}{c|}{\textbf{Forêt aléatoire + ACP}} & \multicolumn{1}{c|}{\textbf{Profil contextuel}} & \multicolumn{1}{c|}{\textbf{Structure}}\\\hline']
for p, nm in zip(PAL, ['P2', 'P3', r'P3\,+\,I4']):
    t = D[p]['tent']; L.append(nm + ' & ' + ' & '.join(x.replace('/', ' sur ') for x in t) + r'\\\hline')
L += [r'\end{tabular}',
      r'\caption{Tentatives sans effet signalées (première graine)}\label{tab:tentatives}',
      r'\end{table}']
out.append('\n'.join(L))
open('parties/tableaux_resultats.tex', 'w', encoding='utf-8').write(('\n\n'.join(out) + '\n').replace('4720', r'4\,720'))
# un fichier par tableau (pour les intercaler avec le commentaire dans le texte)
import re as _re
for _b in out:
    _m = _re.search(r'\\label\{tab:([a-z0-9-]+)\}', _b)
    if not _m: continue
    _lab = _m.group(1).replace('-', '_')
    open('parties/tab_' + _lab + '.tex', 'w', encoding='utf-8').write(_b.replace('4720', r'4\,720') + '\n')
print('OK', {p: D[p]['fp'] for p in PAL})
