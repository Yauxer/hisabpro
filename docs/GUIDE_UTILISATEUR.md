# HisabPro — Mode d'emploi

*Version du 27 décembre 2026. Ce guide décrit les écrans tels qu'ils existent aujourd'hui dans l'application.*

HisabPro regroupe trois modules, accessibles depuis le menu de gauche :

| Module | À quoi il sert |
|---|---|
| **Facturation** | Devis, commandes, livraisons, factures, avoirs, acomptes, règlements, chèques et effets, clients, fournisseurs, articles et stock. |
| **Comptabilité** | Journal et écritures, plan comptable, grand livre, balances, lettrage, trésorerie, rapprochement bancaire, immobilisations, TVA, IS, liasse fiscale, clôture. |
| **Personnel & Paie** | Salariés, cotisations, calcul de la paie du mois, bulletins, avances, paiement et comptabilisation des salaires. |

Les trois modules sont reliés : une facture validée produit son écriture comptable, un règlement produit son écriture de banque ou de caisse, la paie produit l'écriture des salaires.

> HisabPro aide à tenir une comptabilité conforme au plan comptable marocain (CGNC) et à préparer les déclarations. Il n'est ni certifié ni homologué par l'administration, et les déclarations (TVA, IS, CNSS, IR) se déposent toujours sur les portails officiels (DGI, Damancom).

---

## Sommaire

1. [Premiers pas](#1-premiers-pas)
2. [Tableau de bord](#2-tableau-de-bord)
3. [Facturation](#3-facturation)
4. [Comptabilité](#4-comptabilité)
5. [Personnel & Paie](#5-personnel--paie)
6. [Parcours pas à pas](#6-parcours-pas-à-pas)
7. [Questions fréquentes et messages](#7-questions-fréquentes-et-messages)
8. [Ce que HisabPro ne fait pas encore](#8-ce-que-hisabpro-ne-fait-pas-encore)

---

## 1. Premiers pas

### 1.1 Se connecter, choisir la société et l'exercice

- Connectez-vous avec votre e-mail et votre mot de passe.
- En haut de l'écran :
  - le **sélecteur de société** permet de passer d'une société à l'autre si vous en gérez plusieurs ;
  - le **sélecteur d'exercice** (« 2026 — Ouvert ») choisit l'année affichée. Un exercice clôturé reste consultable mais n'accepte plus d'écriture.

### 1.2 Les rôles des utilisateurs

| Rôle | Ce qu'il peut faire |
|---|---|
| **Administrateur** | Tout, y compris les paramètres, les utilisateurs et les habilitations Personnel. |
| **Comptable** | Saisir, valider, comptabiliser, déclarer. |
| **Consultation seule** | Lire sans rien modifier. |
| **Personnel seul** | Accès limité au module Personnel & Paie (salariés, paie). |

Les utilisateurs se gèrent dans **Paramètres → Utilisateurs**.

### 1.3 Les réglages à faire une fois (menu Paramètres)

| Onglet | À renseigner |
|---|---|
| **Fiche société** | Raison sociale, forme juridique, IF, ICE, RC, patente, n° CNSS, adresse, logo (repris sur les PDF). |
| **Apparence des documents** | Couleur principale (8 teintes proposées ou couleur libre), modèle de mise en page (*Classique*, *Bandeau* : en-tête dans un bandeau coloré, *Épuré* : filets de couleur sans aplats) et police (moderne ou classique) des factures, devis, bons et avoirs. *Aperçu PDF* montre le résultat avant d'enregistrer (administrateur). Seule l'apparence change, pas le contenu. |
| **Modules** | Activer Facturation, Comptabilité, Paie / GRH selon vos besoins. |
| **Fiscalité** | Régime de TVA (encaissement ou débit) et périodicité (mensuelle ou trimestrielle). |
| **Comptes bancaires** | Chaque banque utilisée, pour que les règlements arrivent sur le bon compte. |
| **Facturation** | Préfixes et présentation des factures, avoirs et règlements. |
| **Utilisateurs** | Inviter vos collaborateurs et leur donner un rôle. |
| **Sociétés liées** | Relier plusieurs sociétés que vous gérez. |
| **Sécurité & contrôle**, **Mon compte** | Mot de passe et sessions. |

### 1.4 Préparer les données de base

1. **Plan de comptes** (Comptabilité → Plan de comptes) : le plan CGNC est fourni ; ajoutez seulement vos sous-comptes si besoin.
2. **Clients / Fournisseurs** (Facturation) : identité, coordonnées, **conditions de règlement** (délai), paramétrage comptable.
3. **Articles** (Facturation) : désignation, prix, taux de TVA, nature (bien stocké ou service), comptes comptables.
4. **Soldes d'ouverture** : si l'entreprise existait avant HisabPro, saisissez les soldes de départ (banque, caisse, clients, fournisseurs, capital…) par une écriture au journal **AN — À nouveau**. **Sans solde d'ouverture, la caisse est vide** et HisabPro refusera les paiements en espèces.

---

## 2. Tableau de bord

La page d'accueil résume l'activité de l'exercice : chiffre d'affaires, ventes par article, dernières écritures.

Le bloc **« À faire »** liste ce qui attend une action, avec un lien direct :

- écritures en brouillon à valider ;
- factures échues non soldées ;
- chèques et effets à remettre ou à encaisser, effets fournisseurs à payer ;
- FEC bloqué par des anomalies ;
- déclaration de TVA de la période à enregistrer.

Si le bloc indique « Rien d'urgent », aucune action n'est en attente.

---

## 3. Facturation

### 3.1 Cycle commercial

C'est le cœur de la facturation. Les onglets suivent le parcours d'une vente ou d'un achat :

| Onglet | Rôle |
|---|---|
| **Devis** | Proposition au client. Actions : *Marquer envoyé*, *Marquer accepté*, *Acter le statut Expiré*, *Transformer le devis* (en bon de commande ou directement en facture), *Télécharger PDF*. |
| **Bons de commande** | Commande client ou fournisseur. Le détail montre *Commandé*, *Livré / réceptionné*, *Facturé*, *Reste à livrer*, *Reste à facturer*. Actions : créer un bon de livraison ou de réception sur le reliquat, *Facturer directement la commande*. |
| **Bons de livraison** | Ce qui part chez le client. Actions : confirmer l'expédition, *Confirmer la remise au client*, *Facturer tout ou partie du reliquat*. |
| **Réception client** | Documents reçus du client et retours client. |
| **Bons de réception** | Ce que vous recevez d'un fournisseur. Actions : *Marquer réceptionné*, *Retour fournisseur*, *Créer la facture fournisseur depuis ce bon de réception*. |
| **Factures** | Raccourci vers les factures du cycle. |
| **Règlements** | Tous les paiements reçus et émis (voir 3.3). |

**Vente classique** : Devis → accepté → Bon de commande → Bon de livraison → Facture → Règlement.
**Achat classique** : Bon de commande fournisseur → Bon de réception → Facture fournisseur → Règlement.
Chaque étape est facultative : on peut créer une facture directement.
On peut aussi partir d'une facture validée et créer son bon de livraison (bouton camion de la liste des factures). Ce bon est alors **déjà facturé** : il ne propose plus *Facturer*. Une facture issue d'un bon de livraison ou d'un bon de commande ne propose pas non plus de nouveau bon de livraison : la livraison existe déjà, ou se fait depuis le bon de commande.

### 3.2 Factures

**Créer une facture** (bouton *Créer une facture*) :

- **Type** : vente ou achat.
- **Tiers**, **date**, **délai de paiement** : l'échéance se calcule automatiquement (*Auto*), ou se saisit à la main. Un **échéancier** est possible (boutons *50 / 50*, *30 / 40 / 30*, *4 × 25 %*).
- **Lignes** : article ou désignation libre, quantité, prix HT, taux de TVA, remise éventuelle.
- **Retenue à la source** (RAS) si elle s'applique.
- Pour un achat, le **N° de facture du fournisseur** est obligatoire avant validation.

**Le cycle de vie d'une facture** :

1. **Brouillon** : modifiable librement.
2. **Valider** : la facture devient définitive et reçoit son numéro.
3. **Comptabiliser** : HisabPro crée l'écriture comptable (clients ou fournisseurs, ventes ou achats, TVA). Cette écriture arrive **en brouillon dans le Journal**.
4. Dans le **Journal**, *Valider les brouillons* rend l'écriture définitive.

Une facture validée ne se modifie plus : pour la corriger, on émet un **avoir**. Autres actions : *Dupliquer*, télécharger le PDF, joindre des pièces.

Statuts : *En attente*, *Part. payée*, *Payée*, *En retard*, *Annulée*.

### 3.3 Règlements

Un règlement s'enregistre depuis la facture ou depuis **Cycle commercial → Règlements** :

- **Montant**, **date**, **mode** : virement, chèque, effet, espèces.
- **Référence** (n° de chèque, de virement…) et **banque** concernée.
- Option **comptabiliser** : crée l'écriture de banque (BQ), de caisse (CA) ou d'effet, en brouillon dans le Journal.

Ce qu'il faut savoir :

- **Chèque client** : il va d'abord « en portefeuille », puis se suit dans **Effets & Chèques** (remise à l'encaissement, puis encaissé ou rejeté).
- **Effet fournisseur** : il reste « à payer » jusqu'à son échéance, puis se règle depuis **Effets & Chèques**.
- **Espèces** : la caisse doit contenir assez d'argent à la date du paiement. Sinon, HisabPro refuse et indique le solde disponible (voir la [question 7.1](#71-pourquoi-hisabpro-refuse-mon-paiement-en-espèces-)).
- **Erreur de règlement** : utilisez *Annuler par contrepassation* ; HisabPro passe l'écriture inverse, rien n'est effacé.
- Un règlement peut couvrir plusieurs factures d'un même tiers (*Ventiler par tiers*).

### 3.4 Avoirs

Un avoir corrige une facture validée : retour de marchandise, remise après facture, correction de prix, autre avoir financier. On choisit la **facture d'origine**, la **nature** et le montant (en pourcentage ou en montant fixe). Ensuite l'avoir peut être **utilisé** sur une autre facture ou **remboursé**. Statuts : *Émis*, *Utilisé*, *Remboursé*, *Annulé*.

### 3.5 Acomptes

Un acompte est une avance reçue d'un client ou versée à un fournisseur avant la facture. On le saisit (date, montant, mode, traitement de la TVA), puis on l'**impute** sur la facture le moment venu. Statuts : *Disponible*, *Partiellement imputé*, *Imputé*, *Annulé*.

### 3.6 Effets & Chèques

Suivi de tous les chèques et effets, filtrables par statut : en portefeuille, à l'encaissement, encaissés, rejetés ou impayés, effets à payer, payés. Chaque action (remettre, encaisser, payer) enregistre la date réelle de l'opération et produit l'écriture correspondante.

### 3.7 Situation financière

Vue d'ensemble du recouvrement : créances clients, clients en retard, dettes fournisseurs, taux de règlement, chèques et effets en portefeuille, à l'encaissement, à payer.

### 3.8 Délais de paiement

Suivi des délais de paiement par facture et par tiers, avec les retards. Le bouton *Compléter* permet de renseigner les informations manquantes.

### 3.9 Clients / Fournisseurs

Fiche de chaque tiers : identité (ICE, IF), coordonnées, **conditions de règlement**, **paramétrage comptable** (compte client 3421 ou fournisseur 4411 et compte auxiliaire), délai de paiement.

### 3.10 Articles

Fiche article : informations générales, prix et fiscalité (TVA), emballage et transport, nature (stocké ou non) et comptes comptables de vente et d'achat. Le **compte d'achat** peut être un compte de charge (classe 6) ou un compte d'immobilisation (classe 2, par exemple 2355 matériel informatique) pour les biens durables achetés par facture.

### 3.11 Inventaire & stock

- **Comptage physique** à une date donnée.
- **Valeur du stock** et **mouvements**, valorisés au coût moyen pondéré (CMUP).
- **Rapprochement comptable** entre le stock physique et la comptabilité.

---

## 4. Comptabilité

### 4.1 Journal

C'est la liste de toutes les écritures, quelle que soit leur origine (factures, règlements, paie, saisie manuelle).

**Brouillon ou définitive** :

- une écriture **brouillon** se modifie et se supprime, et n'a pas de numéro ;
- une écriture **définitive** (validée) reçoit un numéro (par exemple `CA-2026-0001`) et ne se modifie plus. Pour la corriger, on la **contrepasse** : HisabPro crée l'écriture inverse, et les deux restent visibles (piste d'audit).

**Les journaux** : AC Achats, VT Ventes, BQ Banque, CA Caisse, OD Opérations diverses, AV Avoirs, AN À nouveau, EN Encours, AE À encaisser, AM Amortissements, TV TVA, PR Provisions, CL Clôture, SA Salaires.

**Saisir une écriture** (*Nouvelle écriture*) : date, journal, référence du justificatif, libellé, puis les lignes (compte, débit ou crédit). L'écriture doit être **équilibrée** (total débit = total crédit). La case *Valider immédiatement* la rend définitive tout de suite.

**Valider les brouillons** : valide en une fois les brouillons affichés, dans l'ordre chronologique. Les écritures refusées sont listées avec la raison (écriture déséquilibrée, tiers manquant, caisse insuffisante…).

Autres fonctions : filtres par journal, par date, regroupement par jour, mois ou trimestre ; justificatifs joints ; *Imprimer* ; *Exporter CSV* ; **export FEC** (écritures définitives uniquement).

### 4.2 Plan de comptes

Le plan comptable CGNC de la société. Vous pouvez y ajouter des sous-comptes. Quand un compte est choisi dans une écriture, son libellé s'affiche automatiquement.

### 4.3 Grand livre

Tous les mouvements, compte par compte, avec les soldes d'ouverture et cumulés, sur une période. Export CSV.

### 4.4 Balances

| Onglet | Contenu |
|---|---|
| **Balance générale** | Total des débits, crédits et soldes de chaque compte. |
| **Balance âgée** | Créances et dettes par ancienneté. |
| **Balance auxiliaire** | Détail par client et par fournisseur. |
| **Balance résultat** | Comptes de charges et de produits. |
| **Balance comparative** | Comparaison avec l'exercice précédent. |

Exports Excel et PDF.

### 4.5 Lettrage

Le lettrage relie une facture à son règlement sur un compte client ou fournisseur : les montants exactement opposés sont associés par un code. Un **règlement partiel** laisse le code ouvert jusqu'au solde complet. On peut *délettrer* en cas d'erreur.

### 4.6 Trésorerie

Vue d'ensemble de l'argent disponible, à la date choisie : **banques** (514…), **caisses** (516…), **chèques et effets à encaisser** (511…), crédits de trésorerie, et **trésorerie nette**. Chaque compte montre son solde validé, les brouillons non encore validés et la date du dernier mouvement ; les anomalies sont signalées (caisse créditrice, banque à découvert, virement sans contrepartie). Les derniers mouvements de banque et de caisse sont listés en bas.

**Alimenter la caisse** (ou *Virement de fonds*) : choisissez le sens (banque → caisse, caisse → banque, ou entre banques), le montant, la date et la référence (n° du chèque de retrait, du bordereau). HisabPro affiche puis passe les deux écritures, par le compte de liaison **5115 Virements de fonds** : dans le journal BQ (débit 5115, crédit banque) et dans le journal CA (débit caisse, crédit 5115). Une caisse qui donne de l'argent ne peut pas devenir créditrice.

### 4.7 Rapprochement bancaire

Comparez votre relevé bancaire avec la comptabilité. Le relevé se saisit à la main (*Saisie manuelle*) ou s'importe (*Import Excel / CSV*). On pointe ensuite chaque ligne avec l'écriture correspondante ; les écarts restants indiquent une opération oubliée ou une erreur.

### 4.8 Immobilisations

Registre des immobilisations : acquisition (catégorie, comptes, date, valeur), puis **dotations aux amortissements**, calculées et générées depuis l'écran (journal AM). En fin de vie : **Cession / mise au rebut**, avec un aperçu du résultat de sortie, puis *Encaisser la cession*.

**Achat d'une immobilisation par facture fournisseur.** Utilisez un article dont le compte d'achat est un compte d'immobilisation (classe 2). À la comptabilisation, la ligne est portée au compte d'actif, la TVA au compte **34551 TVA récupérable sur immobilisations** (la TVA des autres lignes reste en **34552 sur charges**) ; une facture qui ne contient que des immobilisations est due au fournisseur en **4481 Dettes sur acquisitions d'immobilisations**, une facture mixte reste en 4411. L'écran Immobilisations liste ensuite ces achats dans *Achats d'immobilisations sans fiche* : **Créer la fiche** démarre les amortissements sans nouvelle écriture ni seconde TVA. Le paiement se fait par les règlements de la facture.

### 4.9 Déclaration TVA

La page reprend la TVA de la période selon votre régime (encaissement ou débit) et votre périodicité. Une barre de navigation mène à chaque section :

- **Déclaration** : *Synthèse* (TVA collectée, récupérable, crédit antérieur, TVA due ou crédit), *Détail par taux*, *Préparation DGI* (les montants à reporter). La TVA récupérable est séparée entre **charges** et **immobilisations**, comme sur le formulaire de la DGI.
- **Dépôt** : HisabPro **prépare** la déclaration ; **le dépôt se fait sur le portail de la DGI**. Une fois déposée, enregistrez la **date** et la **référence du dépôt** : la période est alors figée. Une erreur se corrige par une **rectificative**, avec un motif.
- **RAS TVA** : retenues à la source sur la TVA.
- **Paramètres** : régime et périodicité.

### 4.10 Résultat fiscal / IS

Le passage du résultat comptable au résultat fiscal, puis le calcul de l'impôt :

1. résultat comptable avant IS ;
2. **réintégrations** et **déductions** fiscales ;
3. **déficit antérieur** imputé ;
4. bénéfice fiscal imposable et **IS théorique** ;
5. **cotisation minimale** (CM) ;
6. acomptes versés, retenues et crédits ;
7. reste à payer ou crédit.

Une fois les chiffres vérifiés, la **liquidation** est confirmée et figée.

### 4.11 Liasse fiscale

Le dossier fiscal annuel : bilan (actif et passif), CPC, état des soldes de gestion, tableau de financement, état des informations complémentaires (ETIC, tableaux A1 à C5), passage fiscal, IS et CM.

Le **CPC** sépare ce qui est propre à l'exercice de ce qui concerne les exercices précédents, selon les comptes utilisés (6118, 6148, 7118…). Le **passif** montre ses sous-postes (réserve légale, autres réserves, emprunts obligataires…), pour mémoire. L'**ESG** détaille chaque composante, puis la capacité d'autofinancement et l'autofinancement, après déduction des bénéfices distribués.

Deux onglets détaillent les comptes. **Postes du CPC** décompose les achats, charges externes, ventes et autres postes, avec l'exercice précédent. **Immobilisations** suit, par rubrique, les valeurs brutes (acquisitions, cessions, mises au rebut…), les amortissements et les provisions, du début à la fin de l'exercice. Il contient aussi l'**état de dotations aux amortissements** : chaque bien du registre, avec sa date d'entrée, son prix, son taux et son amortissement de l'année. L'onglet **Stocks** compare le stock du début et celui de la fin de l'exercice, par nature. Les lignes que les comptes ne permettent pas de remplir (biens immeubles ou meubles, pièces détachées, carburants…) restent vides et sont à compléter, par exemple dans le fichier Excel. L'onglet **Locations et emprunts** se remplit à la main avec les boutons *Saisir les locations* et *Saisir les emprunts* : les biens loués et leur propriétaire, puis les prêts reçus des associés ou d'autres personnes, hors banque. Si rien n'est à déclarer, cochez **Néant**. L'année suivante, *Reprendre les lignes* recopie les contrats et cumule les remboursements. L'onglet **Fiscal** donne le passage du résultat comptable au résultat fiscal ligne par ligne. Une colonne « À préciser » apparaît si une écriture ne dit pas clairement de quoi il s'agit : voyez alors avec votre comptable.

Le bouton **Excel** donne un classeur prêt à imprimer : un onglet par tableau, avec le nom de la société et l'exercice en haut, et un sommaire cliquable dans l'onglet *Synthese*. Chaque tableau de l'ETIC a son onglet.

La section **Contrôles de finalisation** liste ce qui empêche de finaliser : balance déséquilibrée, brouillons restants, exercice non clôturé, liquidation IS non confirmée, **caisse créditrice**, etc. Elle vérifie aussi que les immobilisations, amortissements et provisions sont égaux au bilan. D'autres contrôles sont de simples alertes : début des tableaux différent de la fin de l'année précédente, mouvement à préciser, affectation du résultat qui ne correspond pas au report à nouveau, dotation du registre non comptabilisée, ou variation de stock oubliée. Chaque contrôle indique quoi faire. Une fois tous les contrôles bloquants au vert, la liasse se finalise et s'archive. L'envoi électronique (EDI / SIMPL-IS) n'est pas encore activé : la liasse se dépose sur le portail de la DGI.

### 4.12 Clôture d'exercice

En fin d'année :

1. vérifier les contrôles d'inventaire (stock physique et immobilisations rapprochés de la comptabilité) ;
2. passer les **ajustements** de fin d'exercice (charges et produits à rattacher, provisions…) ;
3. calculer le **résultat** comptable puis net après impôt ;
4. enregistrer l'**affectation du résultat** : décision ou PV, réserve légale, autres réserves, report à nouveau, dividendes ;
5. clôturer : HisabPro génère les écritures de clôture et les **à-nouveaux** de l'exercice suivant.

### 4.13 Livre d'inventaire

Document annuel regroupant le bilan (actif et passif), la synthèse du CPC, l'inventaire des stocks et des immobilisations, les écritures d'inventaire et la balance des comptes de bilan.

---

## 5. Personnel & Paie

### 5.1 Mettre la paie en service (une seule fois)

À la première ouverture d'une page Paie, un encadré **« Mise en service de la paie »** indique ce qui manque : module activé, protection des données du personnel, habilitations. Un administrateur clique sur **« Tout activer maintenant »**.

La case **« Je gère seul la paie »**, cochée par défaut, active la **validation par une seule personne** : dans une petite entreprise, l'administrateur peut préparer **et** valider lui-même (chaque décision reste enregistrée à son nom). Ce réglage se change ensuite dans **Personnel → Habilitations → Mode de validation**. Dans tous les cas, un salarié ne peut jamais valider ses propres données.

### 5.2 Paie du mois : la page de départ

Choisissez le mois. La page affiche les étapes dans l'ordre, chacune avec son état (*Fait*, *En cours*, *À faire*, *Après l'étape précédente*) et un bouton vers le bon écran :

1. Salariés
2. Paramètres de paie (cotisations)
3. Primes et variables du mois
4. Calcul du brut
5. Cotisations sociales
6. Bases fiscales
7. Impôt sur le revenu (IR)
8. Bulletins de paie
9. Comptabilisation
10. Paiement des salaires

**« Calculer la paie du mois »** fait les étapes 4 à 8 en une fois pour tous les salariés actifs. Les hypothèses sont affichées avant le calcul :

- salaire de base soumis à 100 % à la CNSS et à l'AMO, et imposable à 100 % (les primes suivent la règle de leur rubrique) ;
- frais professionnels selon le CGI (article 59-I-A : 35 % ou 25 % selon le revenu annuel, plafond 35 000 DH par an, soit 2 916,66 DH par mois) ;
- personnes à charge reprises de la fiche du salarié ;
- **mois incomplet** (entrée, sortie, absence non payée) : chaque jour de travail manquant retire 1/26 du salaire de base ; au-delà de 13 jours manquants, seuls les jours travaillés sont payés. Le dimanche n'est pas compté. C'est une convention d'usage : la loi ne fixe pas de formule, vérifiez votre contrat ou votre convention. Le plafond CNSS et le barème IR du mois ne sont pas réduits ;
- **heures supplémentaires et prime d'ancienneté** : ajoutées au salaire et soumises à 100 % à la CNSS, à l'AMO et à l'IR. Une heure vaut le salaire de base mensuel × 12 / 2 288. La prime se calcule sur le salaire de base payé et les heures supplémentaires ; les autres primes n'y sont pas ajoutées : vérifiez si elles doivent l'être (articles 202 et 353) ;
- **salaire à l'heure ou à la journée** : le temps du pointage approuvé, les jours fériés et les congés payés, au taux du contrat. À l'heure, les heures supplémentaires ajoutent seulement leur majoration, car l'heure est déjà payée. L'impôt suit le barème, comme pour tout salarié, même occasionnel ou saisonnier. La retenue de 30 % concerne d'autres personnes, par exemple un intervenant non salarié, un administrateur payé en jetons de présence ou un enseignant vacataire (CGI, articles 58-II-C et 73-II-G) : ne les payez pas par un bulletin de paie HisabPro.

**Salaire minimum légal** : HisabPro signale en rouge un salaire trop bas, avec le montant qui manque, sans bloquer le bulletin. Minimum en 2026 : 17,92 DH l'heure (environ 3 416,75 DH par mois à temps complet) ; dans l'agriculture, 97,44 DH la journée depuis avril (93 DH avant). L'activité agricole se coche dans **Personnel → Pointage**. Les heures supplémentaires et la prime d'ancienneté ne comptent pas dans ce contrôle. Si le minimum n'est atteint qu'avec les primes du mois, un message vous demande de les vérifier. Pour corriger, proposez une nouvelle rémunération dans la fiche du salarié.

Le résultat s'affiche salarié par salarié. Un salarié incomplet est écarté avec la raison exacte (par exemple « Personnes à charge non renseignées »), sans bloquer les autres. Relancer le calcul ne refait pas un bulletin déjà établi.

### 5.3 Personnel

- **Salariés** : fiche, contrat, rémunération, date d'entrée, n° CNSS, situation familiale et **personnes à charge** (indispensable pour l'IR). Chaque modification est une **demande** qui doit être validée (par une autre personne, ou par vous-même en validation unique).
- **Fiche complète** : civilité, CIN, date et lieu de naissance, nationalité, adresse, service, catégorie et qualification. Le matricule est proposé automatiquement et reste modifiable. La CIN, la naissance, l'adresse et le motif de sortie sont réservés aux personnes autorisées à voir les identifiants sensibles.
- **Liste des salariés** : effectif, salariés actifs, sorties du mois et total des salaires de base mensuels ; recherche par nom, matricule ou CIN ; filtres par statut, service et contrat ; **Exporter en Excel**.
- **Documents à imprimer** (sur la fiche) : attestations de travail, de salaire, d'ancienneté et de présence, certificat de travail, reçu pour solde de tout compte, contrat de travail. Si une information manque, HisabPro indique laquelle au lieu de l'inventer. Le certificat n'est disponible qu'après la sortie du salarié. Le contrat est un **modèle à adapter** : complétez les passages « [À COMPLÉTER…] », modifiez, ajoutez ou retirez des articles, puis faites-le relire avant signature.
- **Indemnités de fin de contrat** : une fois la sortie approuvée, la fiche affiche un encadré du même nom. Choisissez le motif, vérifiez les valeurs proposées, puis enregistrez et approuvez **avant** de calculer la paie du mois de sortie. HisabPro calcule :
  - les **congés non pris** (1/26 du salaire du mois par jour, quel que soit le motif) ;
  - le **préavis** non travaillé, selon la catégorie et l'ancienneté (8 jours à 3 mois) ;
  - l'**indemnité de licenciement** après six mois de travail : 96, 144, 192 puis 240 heures de salaire par année, une année commencée comptant en entier ; vous pouvez saisir un montant plus élevé, jamais plus bas.

  Les congés et le préavis sont soumis à la CNSS, à l'AMO et à l'IR. L'indemnité de licenciement et les dommages et intérêts sont exonérés d'IR jusqu'à 1 000 000 DH au total. Ils sont exonérés de CNSS seulement avec une conciliation, une décision de justice ou une sentence arbitrale : faites confirmer ce point par votre comptable. L'impôt du mois peut être plus élevé que l'impôt réel de l'année, car HisabPro applique le barème du mois.
- **Reçu pour solde de tout compte** : disponible quand le bulletin du mois de sortie est établi. Il se fait en deux exemplaires ; le salarié écrit « lu et approuvé » et signe. Il peut le dénoncer pendant 60 jours.
- **Reprendre un salarié déjà enregistré** : reprend une fiche existante sans tout ressaisir.
- **Congés & absences** : ajoutez un congé, une maladie ou une autre absence, puis approuvez-la. Une absence **non payée** réduit le salaire du mois ; une absence **payée** ne le change pas. Une absence non payée encore à décider bloque la paie du salarié. Si le bulletin du mois existe déjà, annulez-le d'abord. Le **solde de congés** s'affiche après la saisie d'un solde de départ : c'est une estimation (Code du travail, articles 231 et 232).
- **Pointage** (facultatif pour un salaire au mois, obligatoire à l'heure ou à la journée) : notez l'arrivée, la pause, la reprise et le départ de chaque jour ; « Remplir les jours vides » applique l'horaire habituel. HisabPro compte les heures, les retards et les **heures supplémentaires** au-delà de 44 heures par semaine : +25 % le jour, +50 % la nuit (21 h à 6 h), +50 % et +100 % le jour de repos (Code du travail, article 201). Vous pouvez aussi saisir ces heures à la main, avec leur source. Le pointage doit être **approuvé** avant la paie. Un retard ou un jour sans pointage ne réduit pas le salaire : ajoutez une absence non payée si nécessaire.
- **Salaire à l'heure ou à la journée** : dans la fiche, proposez une rémunération « Horaire » ou « Journalière » avec le montant d'une heure ou d'une journée. Chaque mois, faites approuver le pointage : l'encadré **Temps à payer** montre ce qui sera payé. Un jour pointé vaut une journée, ou une demi-journée s'il ne dépasse pas la moitié de la durée habituelle. Cochez les jours fériés : un jour férié non travaillé est payé si le salarié a travaillé dans les 13 jours qui précèdent (article 219). Une absence payée n'est ajoutée que si vous l'enregistrez comme payée ; pour ces salariés, la loi impose le paiement de deux jours pour leur mariage et d'un jour pour le décès du conjoint, du père, de la mère ou d'un enfant (article 276). Vous pouvez aussi saisir le total à la main, avec sa source.
- **Temps partiel** : dans l'onglet Pointage, **Durée du travail** permet d'indiquer les heures par semaine et les jours de travail d'un salarié. Ses heures supplémentaires commencent au-delà de cette durée, et son contrat type la reprend. Pour un salaire au mois, saisissez dans la fiche le salaire du temps partiel : HisabPro ne le réduit pas.
- **Prime d'ancienneté** : dans l'onglet Pointage, cliquez sur **Régler**. Elle est due par la loi après deux ans de service (5 %, puis 10 % après 5 ans, 15 % après 12 ans, 20 % après 20 ans, 25 % après 25 ans), sauf si le salaire tient déjà compte de l'ancienneté (article 350). « Cas particulier » permet d'exclure un salarié ou de compter son ancienneté depuis une autre date. Tant que rien n'est réglé, la paie affiche un rappel et ne calcule pas la prime.
- **Photo** : sur la fiche du salarié, « Ajouter une photo » (JPEG ou PNG, 10 Mo au plus). HisabPro la recadre au carré et n'en garde qu'une petite version. Elle est facultative et peut être supprimée.
- **Organigramme** : pour chaque salarié en poste, choisissez son responsable direct. Sans responsable, il est placé sous la société. Si un responsable quitte l'entreprise, un message vous demande d'en choisir un autre.
- **Candidatures** (facultatif) : notez les candidats, leurs coordonnées, leurs études, leur expérience et le poste demandé, puis suivez leur statut. Le CV et la lettre de motivation se joignent quand le coffre RH est configuré. Pour une candidature « Retenue », « Créer le salarié » reprend les informations déjà saisies. Le candidat doit savoir que ses données sont enregistrées et être d'accord ; supprimez sa candidature quand elle n'est plus utile.
- **Demandes à traiter** : les modifications en attente de validation.
- **Habilitations** (administrateur) : qui peut voir l'identité, voir les salaires, préparer, valider ; mode de validation.

### 5.4 Éléments de paie

- **Catalogue** : les **rubriques** (primes, indemnités, heures supplémentaires…), avec leur traitement CNSS, AMO et IR.
- **Variables mensuelles** : les montants du mois pour chaque salarié (une prime de novembre, par exemple), à soumettre puis approuver. Sans variable, le brut se calcule sur le seul salaire de base.

### 5.5 Charges sociales

- **Taux et plafonds** : les cotisations. Le bouton **« Charger le modèle CNSS (à vérifier) »** propose les 5 cotisations CNSS du secteur privé (taux relevés sur cnss.ma) et la taxe de formation professionnelle (décret n° 2-73-633), avec leur déductibilité IR :

  | Cotisation | Salarié | Employeur | Base |
  |---|---|---|---|
  | Prestations sociales court terme | 0,52 % | 1,05 % | plafonnée à 6 000 DH |
  | Prestations sociales long terme | 3,96 % | 7,93 % | plafonnée à 6 000 DH |
  | Prestations familiales | — | 6,40 % | salaire total |
  | AMO | 2,26 % | 2,26 % | salaire total |
  | Solidarité AMO | — | 1,85 % | salaire total |
  | Taxe de formation professionnelle | — | 1,60 % | salaire brut total |

  **Relisez-les, puis approuvez-les une par une** : ce sont des propositions, à vérifier par rapport aux taux en vigueur. Si vous aviez déjà chargé le modèle, le bouton **« Ajouter la taxe de formation professionnelle »** ajoute la ligne manquante.
- **Calcul des cotisations** : l'historique des calculs mensuels.

### 5.6 Traitement, Fiscalité salariale

Ces écrans montrent le détail des étapes, et servent à contrôler un cas précis ou à faire le calcul étape par étape :

- **Traitement de la paie** : calcul du brut du mois.
- **Fiscalité salariale** : *Bases fiscales* (salaire imposable), *IR du mois* (salarié par salarié), *Cumuls et frais annuels*, *Contrôle annuel IR*.

### 5.7 Bulletins de paie

Un bulletin par salarié et par mois : brut, cotisations, revenu net imposable, IR, retenues sur avances, **net à payer**, coût employeur. On peut l'**imprimer**. Un bulletin validé est figé : pour le corriger, on l'annule puis on l'établit de nouveau (tant qu'il n'est ni comptabilisé ni payé).

### 5.8 Avances & prêts

Registre des avances sur salaire et des prêts, avec la retenue mensuelle prévue. Le remboursement se fait par des retenues sur les bulletins. Le versement se comptabilise (débit 3431).

### 5.9 Comptabilisation, Paiements, États

- **Comptabilisation** : une écriture par mois au journal des salaires (SA), en brouillon. Au débit : 6171 rémunérations, 6174 charges patronales. Au crédit : 4441 CNSS/AMO, 44525 IR, 3431 avances, 4432 nets à payer.
- **Paiements** : sélectionnez les salariés à payer (virement, chèque ou espèces). HisabPro prépare l'écriture de paiement (débit 4432). La CNSS et l'IR se règlent depuis le Journal, après les déclarations sur Damancom et SIMPL.
- **États & reporting** : récapitulatif mensuel (brut, CNSS/AMO et IR à verser, nets, coût employeur) et **livre de paie** exportable en CSV.

---

## 6. Parcours pas à pas

### 6.1 Ma première vente, jusqu'au paiement

1. **Clients / Fournisseurs** : créez le client.
2. **Factures** → *Créer une facture* : type **vente**, le client, les lignes. Enregistrez.
3. **Valider**, puis **Comptabiliser**.
4. Le client paie par virement : **Règlements**, montant, mode *virement*, votre banque, *comptabiliser*.
5. **Journal** → *Valider les brouillons*.
6. La facture passe en *Payée*. Facultatif : **Lettrage** pour relier facture et règlement.

### 6.2 Un achat payé en espèces

1. **Avant tout** : la caisse doit contenir l'argent. Si ce n'est pas déjà fait, saisissez son alimentation au **Journal** (journal CA), par exemple :
   - débit 5161 Caisses ;
   - crédit 5141 Banques (retrait d'argent à la banque), **ou** 4463 Comptes courants des associés (apport d'un associé), **ou** 1111 Capital social (libération du capital).
2. **Factures** → type **achat**, le fournisseur, son **n° de facture**, les lignes. **Valider**, **Comptabiliser**.
3. **Règlement** en **espèces** à la date du paiement.
4. **Journal** → *Valider les brouillons*.

### 6.3 Déclarer la TVA du mois

1. Vérifiez que les factures du mois sont validées et comptabilisées, et que leurs écritures sont validées.
2. **Déclaration TVA**, choisissez la période : contrôlez la *Synthèse* et le *Détail par taux*.
3. *Préparation DGI* : reportez les montants sur le portail de la DGI et déposez.
4. Revenez dans HisabPro : **Dépôt**, saisissez la date et la référence du dépôt.

### 6.4 Faire la paie de novembre

1. **Personnel & Paie → Paie du mois**, mois de novembre.
2. Si l'encadré de mise en service apparaît : *Tout activer maintenant*.
3. Étape 2 : **Charges sociales** → *Charger le modèle CNSS (à vérifier)*, relisez, approuvez.
4. Étape 1 : vos salariés, avec contrat, salaire et **personnes à charge**.
5. Étape 3 (facultatif) : les primes du mois dans **Éléments de paie → Variables**.
6. **Calculer la paie du mois**. Corrigez les salariés signalés « À compléter », puis relancez.
7. **Comptabilisation** du mois, puis **Paiements**, puis **Journal** → *Valider les brouillons*.

### 6.5 Clôturer l'exercice

1. **Journal** : plus aucun brouillon.
2. **Inventaire & stock** et **Immobilisations** : comptage et rapprochements.
3. **Résultat fiscal / IS** : vérifiez puis confirmez la liquidation.
4. **Clôture d'exercice** : ajustements, résultat, affectation, clôture.
5. **Liasse fiscale** : contrôles au vert, finalisation, puis dépôt sur le portail de la DGI.

---

## 7. Questions fréquentes et messages

### 7.1 Pourquoi HisabPro refuse mon paiement en espèces ?

Message : *« Caisse insuffisante (5161) au … : solde disponible … DH »*.

Une caisse contient de l'argent physique : elle ne peut **jamais** être créditrice. Enregistrez d'abord l'argent qui y entre (solde d'ouverture, apport, ou retrait de la banque avec **Comptabilité → Trésorerie → Alimenter la caisse**), avec une date antérieure ou égale au paiement (voir le [parcours 6.2](#62-un-achat-payé-en-espèces)). Une **banque**, elle, peut être créditrice (découvert) : elle apparaît alors au passif du bilan.

### 7.2 Ma caisse est déjà créditrice, que faire ?

Rien n'est à supprimer : ajoutez l'entrée d'argent manquante avec une date antérieure ou égale à la sortie, ou annulez le paiement erroné par contrepassation. Le contrôle « Aucune caisse créditrice » de la liasse repasse alors au vert.

### 7.3 Que signifie l'alerte « Paiement en espèces au-delà des limites fiscales » ?

Le CGI (article 11-II pour l'IS, article 106-II pour la TVA) limite les paiements en espèces à un **même fournisseur** à **5 000 DH par jour** et **50 000 DH par mois**. Ce n'est pas une interdiction : HisabPro enregistre le paiement. Mais au-delà, la charge n'est pas entièrement déductible du résultat fiscal et la TVA de l'achat n'est pas récupérable. Préférez un chèque barré, un virement ou une carte.

L'alerte apparaît pendant la saisie d'un règlement ou d'un acompte fournisseur en espèces, en comptant ce qui a déjà été payé à ce fournisseur le même jour et le même mois. Les dépassements sont ensuite repris :

- dans **Trésorerie** (tableau des fournisseurs payés en espèces au-delà des limites) ;
- dans **Résultat fiscal / IS**, comme retraitement **à confirmer** (montant au-delà des limites) : rien n'est réintégré tant que vous ne l'avez pas confirmé, car la base exacte (HT ou TTC, charges concernées, exception des produits agricoles non transformés) dépend de chaque cas ;
- dans la **déclaration de TVA**, en alerte, avec la TVA comprise dans ces paiements : à retirer de la TVA récupérable si elle y figure.

### 7.4 Mon écriture ne se valide pas

- **Déséquilibrée** : le total des débits doit égaler le total des crédits.
- **Tiers manquant** : une ligne sur un compte client (3421) ou fournisseur (4411) doit être rattachée à un tiers.
- **Brouillons plus anciens** : les écritures se valident dans l'ordre chronologique ; validez d'abord les plus anciennes (*Valider les brouillons* les traite dans l'ordre).
- **Exercice ou période clôturé** : on ne peut plus y écrire ; passez la correction sur une période ouverte.

### 7.5 Je me suis trompé sur une écriture validée

On ne modifie pas une écriture définitive : **contrepassez-la** (bouton *Contrepasser* dans le Journal), puis saisissez la bonne écriture. Les deux restent visibles, c'est la piste d'audit.

### 7.6 Quelle différence entre « valider » une facture et « valider » une écriture ?

- **Valider une facture** la rend définitive et lui donne son numéro.
- **Comptabiliser** crée son écriture, en brouillon.
- **Valider l'écriture** au Journal la rend définitive et lui donne son numéro comptable.

### 7.7 Pourquoi un salarié est « À compléter » dans la paie ?

La raison est affichée : personnes à charge non renseignées, absence non payée à décider, pointage à approuver, salaire modifié en cours de mois, contrat ou salaire non validé, prime non approuvée, cotisation non approuvée… Complétez la fiche ou la donnée indiquée, puis relancez le calcul.

### 7.8 Pourquoi une page Paie affiche « Mise en service de la paie » ?

La paie n'est pas encore activée pour cette société, ou vos habilitations ne suffisent pas. Un administrateur clique sur *Tout activer maintenant*, ou vous accorde les droits dans **Personnel → Habilitations**.

### 7.9 Pourquoi la connexion est-elle lente la première fois ?

Sur la version de test en ligne, le serveur se met en veille quand personne ne l'utilise. Le premier accès peut alors prendre jusqu'à une minute : la page de connexion affiche « Démarrage du serveur… ». Vous pouvez saisir vos identifiants pendant ce temps ; ensuite, l'application répond normalement.

---

## 8. Ce que HisabPro ne fait pas encore

- **Dépôts officiels** : TVA, IS, liasse, CNSS et IR se déposent sur les portails (DGI, Damancom, SIMPL). HisabPro prépare les montants. L'EDI / SIMPL-IS n'est pas activé.
- **Paie** :
  - fin de contrat : le départ volontaire négocié et la prime de retraite sont payés pour le montant que vous saisissez ; l'impôt étalé sur quatre ans d'une prime de retraite doit être calculé par votre comptable ; pas de calcul pour un contrat à durée déterminée rompu avant son terme ou un préavis dû par le salarié ;
  - pas de taux de frais professionnels spéciaux (journalistes, VRP, navigants…) ;
  - régularisation IR annuelle en décembre ou au mois de sortie, barème 2026 seulement ; pas de remboursement du trop retenu ni de cumul avec un autre employeur ;
  - 50 salariés au maximum par calcul.
- **Certification** : HisabPro n'est ni certifié ni homologué. Les taux et règles proposés (CNSS, IR, TVA) restent à vérifier par l'utilisateur au regard des textes en vigueur.
