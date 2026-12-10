# Mesure E3 : ablation des méthodes de référence (palier P2, 10 graines)

F1 moyen [min-max] au niveau des événements :

| Méthode | Variables d'origine | Avec tables sensibles et hors agence |
|---|---|---|
| Bayésien naïf | 7.1 % [6.9-7.3] | 7.1 % [6.9-7.3] |
| Forêt aléatoire + ACP | 5.9 % [5.1-7.5] | 3.6 % [3.3-3.8] |
| Isolation Forest (contamination 1 %) | aucun abus trouvé | aucun abus trouvé |
| Profil contextuel (θ = 0,5 %) | sans objet | 93.1 % [78.7-100.0] |
| Profil sans la variable hors agence | sans objet | 78.7 % [78.7-78.7] |

I5 signalé (graines sur 10) : profil contextuel 7, profil sans hors agence 0.
