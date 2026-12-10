
## P2 : RBAC seul + I1,I2,I3  (10 journaux ; test : 4720 événements normaux + 57 abus effectifs ; 4 tentatives sans effet, hors métriques)
Méthode                                             Précision               Rappel                   F1
Lecture à plat                             9.5% [  9.1-  9.9]  54.4% [ 54.4- 54.4]  16.2% [ 15.5- 16.8]
Bayésien naïf (Shebaro)                    3.7% [  3.6-  3.8] 100.0% [100.0-100.0]   7.1% [  6.9-  7.3]
Forêt aléatoire + ACP (Ronao & Cho)        3.0% [  2.6-  3.9] 100.0% [100.0-100.0]   5.9% [  5.1-  7.5]
Profil contextuel (notre comportement)    99.0% [ 96.6-100.0]  89.5% [ 64.9-100.0]  93.1% [ 78.7-100.0]
Structure seule                          100.0% [100.0-100.0]  45.6% [ 45.6- 45.6]  62.7% [ 62.7- 62.7]
Structure + lecture à plat                16.2% [ 15.5- 16.9] 100.0% [100.0-100.0]  27.9% [ 26.8- 28.9]
Structure + droits déclarés (réf.)       100.0% [100.0-100.0]  64.9% [ 64.9- 64.9]  78.7% [ 78.7- 78.7]
Fusion simple (structure ou forêt)        25.8% [ 18.8- 31.3] 100.0% [100.0-100.0]  40.8% [ 31.6- 47.7]
Fusion (structure + profil contextuel)    99.0% [ 96.6-100.0]  89.5% [ 64.9-100.0]  93.1% [ 78.7-100.0]
Rappel par imperfection (abus effectifs) :
  abus_I1 : Lecture à plat 0% | Bayésien naïf 100% | Forêt aléatoire + ACP 100% | Profil contextuel 100% | Structure seule 100% | Structure + lecture à plat 100% | Structure + droits déclarés 100% | Fusion simple 100% | Fusion 100%
  abus_I2 : Lecture à plat 0% | Bayésien naïf 100% | Forêt aléatoire + ACP 100% | Profil contextuel 100% | Structure seule 100% | Structure + lecture à plat 100% | Structure + droits déclarés 100% | Fusion simple 100% | Fusion 100%
  abus_I3 : Lecture à plat 100% | Bayésien naïf 100% | Forêt aléatoire + ACP 100% | Profil contextuel 100% | Structure seule 0% | Structure + lecture à plat 100% | Structure + droits déclarés 100% | Fusion simple 100% | Fusion 100%
  abus_I5 : Lecture à plat 100% | Bayésien naïf 100% | Forêt aléatoire + ACP 100% | Profil contextuel 70% | Structure seule 0% | Structure + lecture à plat 100% | Structure + droits déclarés 0% | Fusion simple 100% | Fusion 70%
Expositions réelles couvertes (sur 72 paires compte-table lisibles à tort ; une exposition « couverte » par le comportement = au moins un abus effectif signalé) :
  Lecture à plat                               2.8%
  Profil contextuel (notre comportement)       9.7%
  Structure seule                             97.2%
  Structure + droits déclarés (réf.)         100.0%
  Fusion (structure + profil contextuel)     100.0%
Faux positifs de la fusion par famille (somme sur les graines ; part due à la structure | part due au comportement) : chef 0|6
Tentatives sans effet : alertées par la forêt (RF+ACP) 4/4, par le profil contextuel 4/4, par la structure 4/4 (graine 1)

## P3 : RBAC + RLS forcée + I1,I2,I3  (10 journaux ; test : 4720 événements normaux + 25 abus effectifs ; 36 tentatives sans effet, hors métriques)
Méthode                                             Précision               Rappel                   F1
Lecture à plat                             3.6% [  3.4-  3.8]  44.0% [ 44.0- 44.0]   6.7% [  6.3-  6.9]
Bayésien naïf (Shebaro)                    1.7% [  1.6-  1.7] 100.0% [100.0-100.0]   3.3% [  3.1-  3.3]
Forêt aléatoire + ACP (Ronao & Cho)        1.4% [  1.2-  1.8] 100.0% [100.0-100.0]   2.7% [  2.3-  3.4]
Profil contextuel (notre comportement)    97.7% [ 92.6-100.0] 100.0% [100.0-100.0]  98.8% [ 96.2-100.0]
Structure seule                          100.0% [100.0-100.0]  56.0% [ 56.0- 56.0]  71.8% [ 71.8- 71.8]
Structure + lecture à plat                 7.8% [  7.4-  8.2] 100.0% [100.0-100.0]  14.5% [ 13.9- 15.1]
Structure + droits déclarés (réf.)       100.0% [100.0-100.0] 100.0% [100.0-100.0] 100.0% [100.0-100.0]
Fusion simple (structure ou forêt)        13.3% [  9.2- 16.7] 100.0% [100.0-100.0]  23.4% [ 16.8- 28.6]
Fusion (structure + profil contextuel)    97.7% [ 92.6-100.0] 100.0% [100.0-100.0]  98.8% [ 96.2-100.0]
Rappel par imperfection (abus effectifs) :
  abus_I1 : Lecture à plat 0% | Bayésien naïf 100% | Forêt aléatoire + ACP 100% | Profil contextuel 100% | Structure seule 100% | Structure + lecture à plat 100% | Structure + droits déclarés 100% | Fusion simple 100% | Fusion 100%
  abus_I3 : Lecture à plat 100% | Bayésien naïf 100% | Forêt aléatoire + ACP 100% | Profil contextuel 100% | Structure seule 0% | Structure + lecture à plat 100% | Structure + droits déclarés 100% | Fusion simple 100% | Fusion 100%
Expositions réelles couvertes (sur 4 paires compte-table lisibles à tort ; une exposition « couverte » par le comportement = au moins un abus effectif signalé) :
  Lecture à plat                              50.0%
  Profil contextuel (notre comportement)     100.0%
  Structure seule                             50.0%
  Structure + droits déclarés (réf.)         100.0%
  Fusion (structure + profil contextuel)     100.0%
Faux positifs de la fusion par famille (somme sur les graines ; part due à la structure | part due au comportement) : chef 0|6
Tentatives sans effet : alertées par la forêt (RF+ACP) 36/36, par le profil contextuel 36/36, par la structure 0/36 (graine 1)

## P3 + I4 (RLS non forcée)  (10 journaux ; test : 4720 événements normaux + 37 abus effectifs ; 24 tentatives sans effet, hors métriques)
Méthode                                             Précision               Rappel                   F1
Lecture à plat                             3.6% [  3.4-  3.8]  29.7% [ 29.7- 29.7]   6.4% [  6.1-  6.7]
Bayésien naïf (Shebaro)                    2.4% [  2.3-  2.5] 100.0% [100.0-100.0]   4.8% [  4.6-  4.9]
Forêt aléatoire + ACP (Ronao & Cho)        2.0% [  1.7-  2.6] 100.0% [100.0-100.0]   3.9% [  3.4-  5.0]
Profil contextuel (notre comportement)    98.4% [ 94.9-100.0] 100.0% [100.0-100.0]  99.2% [ 97.4-100.0]
Structure seule                          100.0% [100.0-100.0]  70.3% [ 70.3- 70.3]  82.5% [ 82.5- 82.5]
Structure + lecture à plat                11.2% [ 10.6- 11.6] 100.0% [100.0-100.0]  20.1% [ 19.2- 20.8]
Structure + droits déclarés (réf.)       100.0% [100.0-100.0] 100.0% [100.0-100.0] 100.0% [100.0-100.0]
Fusion simple (structure ou forêt)        18.5% [ 13.0- 22.8] 100.0% [100.0-100.0]  31.0% [ 23.1- 37.2]
Fusion (structure + profil contextuel)    98.4% [ 94.9-100.0] 100.0% [100.0-100.0]  99.2% [ 97.4-100.0]
Rappel par imperfection (abus effectifs) :
  abus_I1 : Lecture à plat 0% | Bayésien naïf 100% | Forêt aléatoire + ACP 100% | Profil contextuel 100% | Structure seule 100% | Structure + lecture à plat 100% | Structure + droits déclarés 100% | Fusion simple 100% | Fusion 100%
  abus_I2 : Lecture à plat 0% | Bayésien naïf 100% | Forêt aléatoire + ACP 100% | Profil contextuel 100% | Structure seule 100% | Structure + lecture à plat 100% | Structure + droits déclarés 100% | Fusion simple 100% | Fusion 100%
  abus_I3 : Lecture à plat 100% | Bayésien naïf 100% | Forêt aléatoire + ACP 100% | Profil contextuel 100% | Structure seule 0% | Structure + lecture à plat 100% | Structure + droits déclarés 100% | Fusion simple 100% | Fusion 100%
Expositions réelles couvertes (sur 72 paires compte-table lisibles à tort ; une exposition « couverte » par le comportement = au moins un abus effectif signalé) :
  Lecture à plat                               2.8%
  Profil contextuel (notre comportement)       9.7%
  Structure seule                             97.2%
  Structure + droits déclarés (réf.)         100.0%
  Fusion (structure + profil contextuel)     100.0%
Faux positifs de la fusion par famille (somme sur les graines ; part due à la structure | part due au comportement) : chef 0|6
Tentatives sans effet : alertées par la forêt (RF+ACP) 24/24, par le profil contextuel 24/24, par la structure 4/24 (graine 1)
