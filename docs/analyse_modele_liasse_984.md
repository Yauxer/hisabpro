# Modèle de liasse fourni et liasse HisabPro : analyse des écarts (lot 984)

Date : 19/12/2026. Analyse seule : aucun code modifié. Le classeur contient les données réelles d'une entreprise ; ce rapport ne reprend que sa structure. Le classeur ne doit pas être ajouté à git.

> Suite donnée (lot 985) : les étapes 1 et 2 de la section 6 sont faites. Le 3941 est repris au bilan et la numérotation T1 à T25 est retirée.

## 1. L'essentiel

1. **HisabPro calcule déjà les états principaux** (bilan, CPC, ESG, tableau de financement, passage fiscal, TVA). L'écart porte surtout sur le **niveau de détail** et sur **six tableaux absents**.
2. **Le modèle porte les codes de télédéclaration de la DGI** sur environ 1 100 de ses cellules. C'est son apport le plus intéressant pour un futur export SIMPL-IS.
3. **La numérotation interne de HisabPro (T1 à T25) ne correspond pas à celle de la DGI** et peut induire en erreur.
4. **Un défaut a été trouvé dans le bilan de HisabPro** : le compte 3941 n'y est pas repris (voir 5).

## 2. Ce que contient vraiment le classeur

- 25 onglets. Les états sont presque tous des **valeurs figées** : les formules font des totaux et quelques rapprochements.
- L'onglet de balance générale est **vide** (il reste des totaux), et aucun état n'y fait référence. Le classeur ne calcule donc pas la liasse à partir d'une balance.
- L'onglet CHECK est une **liste de suivi** de 25 états, aux colonnes Statut et Validation vides. Il ne contient aucun contrôle calculé.
- Les vrais contrôles sont dans les tableaux : immobilisations, amortissements et provisions comparés au bilan ; actif comparé au passif ; affectation du résultat comparée au report à nouveau.
- Quelques cellules dépendent de classeurs externes non fournis (TVA et devises).
- La liste CHECK cite deux états qui n'ont pas d'onglet : les baux (N22) et l'état des ventes.

Ce classeur est un bon modèle de **présentation**, pas un moteur de calcul à reproduire.

## 3. Correspondance tableau par tableau

| Modèle | HisabPro | Couverture | Écart principal |
|---|---|---|---|
| N01 Bilan actif | Bilan actif | Couvert | « Autres immobilisations corporelles » et « en cours » sont regroupées. Les amortissements ne sont pas ventilés par sous-poste. |
| N02 Bilan passif | Bilan passif | Partiel | Regroupés dans HisabPro : réserve légale et autres réserves, provisions pour risques et pour charges, emprunts obligataires et autres dettes, crédit d'escompte et de trésorerie. Capital non appelé, appelé et versé non distingués. |
| N03, N04 CPC | CPC | Partiel | Le modèle sépare « propres à l'exercice » et « exercices précédents ». HisabPro n'a qu'une colonne N. |
| TP Passage fiscal | B12 et Résultat fiscal / IS | Partiel | B12 ne donne que des totaux. Le modèle liste chaque réintégration et déduction (courantes, non courantes) et les déficits par année. Ces données existent dans l'écran fiscal. |
| N06 Immobilisations | B2 | Partiel | HisabPro : une ligne par compte, trois colonnes. Modèle : une ligne par rubrique, avec acquisition, production, virement, cession et retrait séparés. |
| N07 ESG | ESG | Partiel | HisabPro : 11 soldes. Le modèle détaille chaque composante, la CAF et l'autofinancement. |
| N08, N09 Détail du CPC | B11 | Partiel | HisabPro : liste par compte. Modèle : regroupement par poste (611, 612, 613/614, 617…). |
| TF Financement | Tableau de financement | Couvert | Mêmes rubriques A à H. |
| N10 Crédit-bail | B10 | Saisie manuelle | Colonnes à aligner. |
| N11 Amortissements | B2bis | Partiel | Par compte et non par rubrique. |
| N12 Provisions | B5 | Partiel | Le modèle sépare dotations et reprises en exploitation, financier et non courant, et classe les provisions en six catégories. |
| 13 Capital | C1 | Saisie manuelle | Manquent : capital souscrit, appelé, libéré ; titres N-1. |
| 14 Titres de participation | B4 | Partiel | Montants automatiques ; les informations sur l'émetteur sont à saisir. |
| T12 Détail de la TVA | B14 | Couvert | Même structure, y compris charges et immobilisations (renforcé par le lot 979). |
| N17 Affectation du résultat | C2 | Saisie manuelle | Pourrait être préremplie depuis l'écriture d'affectation. |
| Cession des immobilisations | B3 | Couvert | Ajouter les amortissements cumulés, et séparer plus-values et moins-values. |
| Devises | C4 | Saisie manuelle | Présentation différente : entrées et sorties par nature. |
| N18 Impôt des entreprises encouragées | Aucun | **Absent** | Utile seulement aux sociétés concernées. |
| N20 Plus-values de fusion | Aucun | **Absent** | Cas rare. |
| N21 Intérêts des emprunts (associés, tiers) | Aucun | **Absent** | Saisie nécessaire. |
| N22 Locations et baux | Aucun | **Absent** | Cité dans CHECK, sans onglet. Saisie nécessaire. |
| N23 État détaillé des stocks | Aucun dans la liasse | **Absent** | Les soldes et l'inventaire existent ; la ventilation fine serait à confirmer. |
| État des ventes | Préparation de l'état des ventes | Couvert ailleurs | Hors de l'écran Liasse. |

**Un sixième tableau absent, qui manque aussi au modèle** : l'« état de dotations aux amortissements relatifs aux immobilisations ». Le cahier des charges EDI le cite comme tableau n° 16 du modèle normal. Le registre des immobilisations contient l'essentiel des données.

**Ce que HisabPro a en plus** : créances et dettes par échéance (B6, B7), sûretés, engagements, trois derniers exercices, événements postérieurs, contrôle du FEC, archivage avec empreinte.

## 4. Codes EDI et numérotation

Source lue : *Cahier des charges EDI SIMPL-IS, version 2.0.3*, document de la DGI consulté sur une [copie hébergée par un tiers](https://www.fcp.ma/assets/edi-guides-officiels/is-cahier.pdf). Le site des finances ne répondait pas. Avant tout développement, il faut reprendre la version publiée sur le portail de la DGI.

- Dans le fichier XML, chaque cellule de la liasse est identifiée par un **codeEdi** publié par la DGI.
- Le modèle contient des cellules nommées `_1527`, `_14045`, etc. J'ai comparé 65 codes cités par le cahier des charges : **51 sont présents, tous sur la bonne ligne ; 14 sont absents**. Les absents concernent le chiffre d'affaires, le résultat en instance d'affectation, le tableau de financement et le passage fiscal.
- Aucun code n'est posé sur le bilan actif, le passage fiscal, le financement, le crédit-bail, la TVA, le capital ni les titres.
- Le classeur porte les données de 2022. Ses codes sont un **indice à vérifier**, pas une référence.

**Risque de confusion** : dans HisabPro, « T16 » désigne le crédit-bail. Pour la DGI, le tableau n° 16 est l'état de dotations aux amortissements, et l'exemple XML l'identifie par `id` 12. Il y a donc trois repères différents : le numéro HisabPro, le numéro DGI et l'`id` EDI. HisabPro indique que sa numérotation est interne, mais « T » suivi d'un chiffre ressemble trop à celle de la DGI.

**Ce qui manque pour un export XML** : l'annexe « Codification des modèles et tableaux des Liasses » et les fichiers XSD en vigueur. Conformément à `AGENTS.md`, rien ne doit être codé avant.

## 5. Défaut trouvé dans le bilan HisabPro

J'ai testé un par un les 708 autres comptes des classes 1 à 7 du plan, avec des balances fictives équilibrées. Le bilan reste équilibré, et l'ESG donne le même résultat que le CPC, sauf pour :

- **3941, provisions pour dépréciation des fournisseurs débiteurs** : jamais déduit du bilan (`calculer_bilan`, ligne « 341 » de `liasse_service.py`). Le bilan est alors déséquilibré du montant du compte.
- **1601 et 1605, comptes de liaison** : non repris. Ils devraient être soldés à la clôture ; un message clair suffirait.

Le contrôle bloquant « Bilan équilibré » empêche de finaliser une liasse fausse. Mais une société qui utilise le 3941 serait bloquée sans explication.

## 6. Étapes proposées

| Ordre | Étape | Effort | Dépend de |
|---|---|---|---|
| 1 | Corriger le 3941 et expliquer le cas des comptes de liaison | Petit | Rien |
| 2 | Lever l'ambiguïté de la numérotation (afficher A1, B2, C1… au lieu de T3 à T25) | Petit | Accord sur le libellé |
| 3 | Détailler les états existants : CPC en deux colonnes, passif, ESG et CAF, postes du CPC, immobilisations, amortissements et provisions par rubrique, passage fiscal ligne à ligne | Moyen | Rien |
| 4 | Export Excel présenté comme le modèle, un onglet par tableau | Moyen | Étape 3 |
| 5 | Ajouter aux contrôles de finalisation les rapprochements du modèle : immobilisations, amortissements et provisions avec le bilan ; affectation avec le report à nouveau | Petit à moyen | Étape 3 |
| 6 | Ajouter les tableaux absents. D'abord dotations aux amortissements et stocks, puis baux et intérêts des emprunts. Fusion et entreprises encouragées ensuite, si un client en a besoin | Moyen à grand | Titres et colonnes officiels |
| 7 | Référentiel des codes DGI, puis export XML | Grand | Annexe de codification et XSD officiels |

Pour l'étape 3, la colonne « exercices précédents » du CPC peut être calculée avec certitude : le plan contient des comptes dédiés (6118, 6128, 7118, 7128…). En revanche, la distinction entre cession, retrait et virement, et certaines natures de provisions, demandent une information que HisabPro n'a pas toujours. Il faudra afficher « à compléter », jamais deviner.

**Suite donnée (lot 995)** : dans l'étape 3, le CPC en deux colonnes, le passif, l'ESG, la CAF et l'autofinancement sont faits. Lot 996 : les postes du CPC, les immobilisations, amortissements et provisions par rubrique, et le passage fiscal ligne à ligne sont faits. L'étape 3 est terminée. Lot 997 : l'export Excel présente un onglet par tableau, et les contrôles de rapprochement avant finalisation sont ajoutés (étapes 4 et 5). Lot 998 : l'état de dotations aux amortissements et l'état détaillé des stocks sont ajoutés (première partie de l'étape 6). Lot 999 : le tableau des locations et l'état des intérêts des emprunts hors banque sont ajoutés, en saisie manuelle (fin de l'étape 6).

Rappels de la feuille de route : `CODEX_PROGRESS.md` demande de valider la recette 09A avant d'ouvrir 09B. Les étapes 1 à 5 relèvent de la finition de l'existant ; les étapes 6 et 7 relèvent de 09B et 09C. L'import de balance (09D) existe déjà dans HisabPro.

## 7. Limites de cette analyse

- Les titres et colonnes du modèle viennent d'une entreprise, pas d'un formulaire officiel.
- La liste complète des tableaux officiels n'a pas été vérifiée : elle se trouve dans l'annexe non consultée.
- La couverture de HisabPro a été établie par lecture du code et par le test du bilan ; aucune liasse réelle n'a été produite pour comparaison.
