
===== SYNTHÈSE (vérité terrain obtenue par EXÉCUTION des lectures, indépendante du détecteur) =====

## P2 : RBAC seul + I1,I2,I3
Expositions réelles (comptes illégitimes qui lisent une table sensible) : 72 paires ; imperfections effectives : I1, I2, I3
  structure       VP= 70 FP=  0 FN=  2 précision=100.0% rappel=97.2%  par imperfection : I1=oui, I2=oui, I3=non
  lecture à plat  VP=  2 FP= 22 FN= 70 précision=8.3% rappel=2.8%  par imperfection : I1=non, I2=non, I3=oui
  Mesure horizontale (8 agents de guichet) : 259207 comptes lisibles en moyenne, dont 195952 hors de leur agence
  Risques latents (structure) : aucun
  ex. chemin : reel_u_k0030 -> reel_r_guichet -> fn:client_compte.exporter_audit_agence -> table:export_aml.compte_aud
  ex. chemin : reel_u_k0032 -> reel_r_guichet -> fn:client_compte.exporter_audit_agence -> table:export_aml.compte_aud
  ex. chemin : reel_u_k0033 -> reel_r_guichet -> fn:client_compte.exporter_audit_agence -> table:export_aml.compte_aud

## P3 : RBAC + RLS forcée + I1,I2,I3
Expositions réelles (comptes illégitimes qui lisent une table sensible) : 4 paires ; imperfections effectives : I1, I3
  structure       VP=  2 FP=  0 FN=  2 précision=100.0% rappel=50.0%  par imperfection : I1=oui, I3=non
  lecture à plat  VP=  2 FP= 22 FN=  2 précision=8.3% rappel=50.0%  par imperfection : I1=non, I3=oui
  Mesure horizontale (8 agents de guichet) : 63255 comptes lisibles en moyenne, dont 0 hors de leur agence
  Risques latents (structure) : aucun
  ex. chemin : reel_u_k0118 -> reel_r_migration2023 -> reel_r_admin -> table:export_aml.compte_aud
  ex. chemin : reel_u_k0118 -> reel_r_migration2023 -> reel_r_admin -> table:referentiel.parametres_securite

## P3 + I4 (RLS non forcée)
Expositions réelles (comptes illégitimes qui lisent une table sensible) : 72 paires ; imperfections effectives : I1, I2, I3
  structure       VP= 70 FP=  0 FN=  2 précision=100.0% rappel=97.2%  par imperfection : I1=oui, I2=oui, I3=non
  lecture à plat  VP=  2 FP= 22 FN= 70 précision=8.3% rappel=2.8%  par imperfection : I1=non, I2=non, I3=oui
  Mesure horizontale (8 agents de guichet) : 63255 comptes lisibles en moyenne, dont 0 hors de leur agence
  Risques latents (structure) : export_aml.compte_aud
  ex. chemin : reel_u_k0030 -> reel_r_guichet -> fn:client_compte.exporter_audit_agence -> table:export_aml.compte_aud
  ex. chemin : reel_u_k0032 -> reel_r_guichet -> fn:client_compte.exporter_audit_agence -> table:export_aml.compte_aud
  ex. chemin : reel_u_k0033 -> reel_r_guichet -> fn:client_compte.exporter_audit_agence -> table:export_aml.compte_aud
