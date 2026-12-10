#!/usr/bin/env python3
"""13 : appartenance auteur -> groupe Keycloak, SORTIE PSEUDONYMISEE UNIQUEMENT.

A lancer sur la VM de l'auteur. Interroge l'API d'administration Keycloak (lecture seule : liste des
groupes et de leurs membres), remplace chaque identifiant reel par son pseudonyme grace au fichier de
correspondance (lignes kind=keycloak), puis n'ecrit que (pseudo_auteur, groupe).
Aucun nom reel n'est ecrit sur disque ni affiche. Le fichier de correspondance n'est jamais modifie.

Exemple :
  python3 13_membres_groupes_keycloak.py --url http://10.0.2.2:8080 --realm sgdf \
      --corr ~/sauvegarde_extrait/correspondance_anonymisation_NE_PAS_PARTAGER.csv \
      --sortie membres_groupes_pseudo.csv
Le compte administrateur et son mot de passe sont demandes au clavier (mot de passe non affiche).
Keycloak ancien (< 17) : ajouter --prefixe /auth.
"""
import argparse, csv, getpass, json, sys, urllib.parse, urllib.request, urllib.error, os


def http(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        sys.exit(f"Erreur HTTP {e.code} sur {url.split('?')[0]} (droits insuffisants ? realm ? prefixe ?)")
    except urllib.error.URLError as e:
        sys.exit(f"Keycloak injoignable ({e.reason}) : verifier --url (passerelle de la VM, port)")


def jeton(base, utilisateur, mdp):
    corps = urllib.parse.urlencode({"grant_type": "password", "client_id": "admin-cli",
                                    "username": utilisateur, "password": mdp}).encode()
    r = http(f"{base}/realms/master/protocol/openid-connect/token", corps,
             {"Content-Type": "application/x-www-form-urlencoded"})
    return r["access_token"]


def groupes_plats(base, realm, h):
    """Retourne [(chemin, id)] pour tous les groupes, sous-groupes compris."""
    out = []

    def visiter(g):
        out.append((g.get("path") or "/" + g["name"], g["id"]))
        subs = g.get("subGroups") or []
        if not subs and g.get("subGroupCount", 0) > 0:
            subs = http(f"{base}/admin/realms/{realm}/groups/{g['id']}/children?first=0&max=500", headers=h)
        for s in subs:
            visiter(s)

    for g in http(f"{base}/admin/realms/{realm}/groups?first=0&max=500&briefRepresentation=true", headers=h):
        visiter(g)
    return out


def membres(base, realm, gid, h):
    res, debut = [], 0
    while True:
        lot = http(f"{base}/admin/realms/{realm}/groups/{gid}/members?first={debut}&max=200", headers=h)
        res += lot
        if len(lot) < 200:
            return res
        debut += 200


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True, help="ex. http://10.0.2.2:8080")
    ap.add_argument("--realm", default="sgdf")
    ap.add_argument("--prefixe", default="", help="/auth pour un Keycloak ancien")
    ap.add_argument("--corr", required=True, help="fichier de correspondance (kind,real,pseudonym)")
    ap.add_argument("--sortie", default="membres_groupes_pseudo.csv")
    a = ap.parse_args()
    base = a.url.rstrip("/") + a.prefixe

    corr = {}
    with open(os.path.expanduser(a.corr), newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["kind"] == "keycloak":
                corr[r["real"].strip().lower()] = r["pseudonym"].strip()
    print(f"[*] correspondance : {len(corr)} identifiants Keycloak pseudonymises")

    utilisateur = input("Compte admin Keycloak : ")
    mdp = getpass.getpass("Mot de passe (non affiche) : ")
    h = {"Authorization": "Bearer " + jeton(base, utilisateur, mdp)}
    del mdp

    lignes, non_trouves, vus = set(), 0, set()
    for chemin, gid in groupes_plats(base, a.realm, h):
        ms = membres(base, a.realm, gid, h)
        ok = 0
        for m in ms:
            cle = (m.get("username") or "").strip().lower()
            vus.add(cle)
            p = corr.get(cle)
            if p:
                lignes.add((p, chemin)); ok += 1
            else:
                non_trouves += 1
        print(f"    {chemin:40s} membres={len(ms):4d} pseudonymises={ok:4d}")

    with open(a.sortie, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["pseudo_auteur", "groupe"])
        for l in sorted(lignes):
            w.writerow(l)
    pseudos = {p for p, _ in lignes}
    print(f"[OK] {len(lignes)} appartenances, {len(pseudos)} auteurs pseudonymises -> {a.sortie}")
    print(f"     membres Keycloak sans pseudonyme (hors extrait) : {non_trouves} ; "
          f"pseudonymes de l'extrait absents de Keycloak : {len(set(corr.values())) - len(pseudos)}")
    plusieurs = len(lignes) - len(pseudos)
    if plusieurs:
        print(f"     {plusieurs} appartenance(s) supplementaires : des auteurs sont dans plusieurs groupes")


if __name__ == "__main__":
    main()
