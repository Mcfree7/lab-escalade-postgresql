# Mesure E2 : sensibilité du profil contextuel (palier P2, 100 graines)

Probabilité empirique que I5 soit signalé (au moins un des 20 événements d'abus de I5 alerté), en % des graines :

| Lectures d'audit légitimes d'une autre agence | θ = 0,25 % | θ = 0,5 % | θ = 1 % | θ = 2 % |
|---|---|---|---|---|
| 3 % | 50 | 95 | 100 | 100 |
| 5 % | 18 | 79 | 100 | 100 |
| 9,7 % | 3 | 18 | 75 | 100 |
| 15 % | 0 | 1 | 17 | 95 |

Précision du profil contextuel (événements, moyenne) | fausses alertes par journal (moyenne) :

| Bruit | θ = 0,25 % | θ = 0,5 % | θ = 1 % | θ = 2 % |
|---|---|---|---|---|
| 3 % | 99 % \| 0.5 | 99 % \| 0.8 | 99 % \| 0.8 | 98 % \| 1.6 |
| 5 % | 99 % \| 0.4 | 98 % \| 1.2 | 98 % \| 1.3 | 97 % \| 2.0 |
| 9,7 % | 100 % \| 0.1 | 99 % \| 0.5 | 96 % \| 2.2 | 96 % \| 2.7 |
| 15 % | 100 % \| 0.0 | 100 % \| 0.0 | 99 % \| 0.9 | 94 % \| 4.0 |

Remarque : les 20 événements de I5 partagent la même clé de profil (famille chef, table d'audit, hors agence) : I5 est signalé en entier ou pas du tout, d'où un rappel par graine « tout ou rien ».
