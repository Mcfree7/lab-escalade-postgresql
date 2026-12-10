"""Mesure E1 : le graphe face à la vérification NATIVE de PostgreSQL (has_table_privilege), et non plus seulement face à la lecture à plat.
Pour chaque palier (P2, P3, P3+I4) : 4 méthodes comparées à la vérité terrain par exécution (v_verite) :
  lecture à plat | has_table_privilege | has_table_privilege moins droits déclarés | structure (R1 + R2).
Sortie : tableau par imperfection (paires retrouvées / paires réelles) et fausses alertes ; écrit resultats_e1.md.
Usage : python3 mesure_e1.py   (variables PG* comme lab.py ; base de TEST dédiée)
Pour les 120 configurations (lab_alea.py) : appeler  mesure_e1.evaluer_methodes(c)  sur la connexion d'une configuration déjà construite."""
import os, sys
import lab

METHODES = [("lecture à plat", "v_a_plat"), ("has_table_privilege", "v_native"),
            ("has_table_privilege moins droits déclarés", "v_native_moins_declare"), ("structure (R1 + R2)", "v_expositions")]

def evaluer_methodes(c):
    """c : connexion sur un laboratoire DÉJÀ construit (00 à 08). Applique 11 (idempotent) puis compare les 4 méthodes."""
    lab.sql(c, "11_reference_native.sql")
    paires = lambda v: {(u, t) for u, t in lab.q(c, f"SELECT utilisateur, table_sensible FROM reel_config.{v}")}
    verite = {}
    for u, t, i in lab.q(c, "SELECT utilisateur, table_sensible, imperfection FROM reel_config.v_verite"): verite.setdefault(i, set()).add((u, t))
    toute = set().union(*verite.values()) if verite else set()
    res = {}
    for nom, v in METHODES:
        d = paires(v)
        res[nom] = dict(par_imp={i: (len(s & d), len(s)) for i, s in verite.items()}, fausses_alertes=len(d - toute), total_signale=len(d))
    return dict(verite_total=len(toute), imperfections=sorted(verite), res=res)

def tableau(nom, e):
    imps = e["imperfections"]
    L = [f"\n## {nom}", f"Expositions réelles : {e['verite_total']} paires (imperfections effectives : {', '.join(imps) or 'aucune'})", "",
         "| Méthode | " + " | ".join(imps) + " | Fausses alertes |", "|---|" + "---|" * (len(imps) + 1)]
    for m, r in e["res"].items():
        L.append(f"| {m} | " + " | ".join(f"{r['par_imp'][i][0]}/{r['par_imp'][i][1]}" for i in imps) + f" | {r['fausses_alertes']} |")
    return L

if __name__ == "__main__":
    sortie = ["# Mesure E1 : référence native has_table_privilege (valeurs de CE laboratoire)"]
    for nom, p, i4 in (("P2 : RBAC seul + I1, I2, I3", 2, False), ("P3 : RBAC + RLS forcée + I1, I2, I3", 3, False), ("P3 + I4 (RLS non forcée)", 3, True)):
        print(f"[*] {nom} ..."); c = lab.construire(p, i4); e = evaluer_methodes(c); c.close()
        sortie += tableau(nom, e)
    txt = "\n".join(sortie) + "\n"; print(txt)
    open(os.path.join(lab.HERE, "resultats_e1.md"), "w", encoding="utf-8").write(txt)
