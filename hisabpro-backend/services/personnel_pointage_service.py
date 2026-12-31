"""Lot 988 : pointage mensuel, heures supplémentaires et réglages de la prime d'ancienneté.

Lot 990 : durée du travail propre à un salarié et temps à payer des salariés à l'heure ou à la journée.
"""
from calendar import monthrange
from datetime import date, time, timedelta
from decimal import Decimal as D
import json
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import Field, field_validator, model_validator
from sqlalchemy import text

from services import personnel_absences_service as absences, personnel_workflow_service as w
from services import paie_temps_moteur as moteur
from services.paie_presence_moteur import jours_absence, nombre
from services.personnel_workflow_schemas import Base

Heures = Field(default=D(0), ge=0, le=744, max_digits=6, decimal_places=2)


class Jour(Base):
    date: date
    ferie: bool = Field(default=False, strict=True)
    plages: list[tuple[time, time]] = Field(default_factory=list, max_length=3)

    @field_validator('plages')
    @classmethod
    def minutes(cls, v):
        if any(t.second or t.microsecond or t.tzinfo for p in v for t in p):
            raise ValueError('Horaires en heures et minutes requis.')
        if any(a == b for a, b in v):
            raise ValueError('Une période de travail doit avoir une durée.')
        return v


class Feuille(Base):
    employe_id: int = Field(gt=0, strict=True)
    periode: date
    revision: int = Field(default=0, ge=0, strict=True)
    jours: list[Jour] = Field(default_factory=list, max_length=31)
    mode_heures: Literal['POINTAGE', 'MANUEL'] = 'POINTAGE'
    hs_jour: D = Heures
    hs_nuit: D = Heures
    hs_repos_jour: D = Heures
    hs_repos_nuit: D = Heures
    heures_ferie: D = Heures
    quantite_travail: D | None = Field(default=None, ge=0, le=744, max_digits=6, decimal_places=2)
    note: str | None = Field(default=None, max_length=500)

    @model_validator(mode='after')
    def coherente(self):
        if self.periode.day != 1:
            raise ValueError('Période au premier du mois requise.')
        dates = [j.date for j in self.jours]
        if len(dates) != len(set(dates)) or any((d.year, d.month) != (self.periode.year, self.periode.month) for d in dates):
            raise ValueError('Chaque jour du mois ne peut être pointé qu’une fois.')
        manuel = any(getattr(self, k) for k in moteur.HEURES) or self.quantite_travail is not None
        if self.mode_heures == 'POINTAGE' and manuel:
            raise ValueError('Les heures calculées d’après le pointage ne se saisissent pas à la main.')
        if self.mode_heures == 'MANUEL' and manuel and not self.note:
            raise ValueError('Indiquez dans la note la source des heures saisies à la main.')
        self.jours = sorted((j for j in self.jours if j.plages or j.ferie), key=lambda j: j.date)
        return self


class Decision(Base):
    motif: str = Field(min_length=1, max_length=500)
    revision: int = Field(gt=0, strict=True)


class Duree(Base):
    """Durée du travail d'un salarié ; heures et jours vides = durée de la société."""
    employe_id: int = Field(gt=0, strict=True)
    a_partir_de: date
    heures_semaine: D | None = Field(default=None, ge=1, le=60, max_digits=4, decimal_places=2)
    jours: list[Annotated[int, Field(ge=1, le=7, strict=True)]] | None = Field(default=None, min_length=1, max_length=7)
    motif: str = Field(min_length=1, max_length=500)

    @model_validator(mode='after')
    def coherente(self):
        if self.a_partir_de.day != 1:
            raise ValueError('La durée du travail commence au premier jour d’un mois.')
        if (self.heures_semaine is None) != (self.jours is None):
            raise ValueError('Heures par semaine et jours de travail à renseigner ensemble.')
        if self.jours:
            if len(set(self.jours)) != len(self.jours):
                raise ValueError('Chaque jour de travail se choisit une seule fois.')
            if self.heures_semaine > 24 * len(self.jours):
                raise ValueError('Trop d’heures pour le nombre de jours choisis.')
            self.jours = sorted(self.jours)
        return self


class Reglage(Base):
    a_partir_de: date
    anciennete: bool = Field(strict=True)
    employe_id: int | None = Field(default=None, gt=0, strict=True)
    date_anciennete: date | None = None
    heures_semaine: D | None = Field(default=None, ge=1, le=60, max_digits=4, decimal_places=2)
    heures_annuelles: D | None = Field(default=None, ge=52, le=2496, max_digits=6, decimal_places=2)
    jour_repos: int | None = Field(default=None, ge=1, le=7, strict=True)
    agricole: bool | None = None
    heure_debut: time | None = None
    heure_fin: time | None = None
    motif: str = Field(min_length=1, max_length=500)

    @model_validator(mode='after')
    def coherent(self):
        if self.a_partir_de.day != 1:
            raise ValueError('Le réglage commence au premier jour d’un mois.')
        societe = (self.heures_semaine, self.heures_annuelles, self.jour_repos, self.agricole)
        if self.employe_id is None:
            if None in societe or self.date_anciennete is not None:
                raise ValueError('Durée du travail, jour de repos et activité requis.')
            if (self.heure_debut is None) != (self.heure_fin is None) or self.heure_debut and self.heure_fin <= self.heure_debut:
                raise ValueError('Heures habituelles d’arrivée et de départ à renseigner ensemble, dans l’ordre.')
        elif any(v is not None for v in (*societe, self.heure_debut, self.heure_fin)):
            raise ValueError('Un cas particulier concerne seulement l’ancienneté.')
        return self


# ── Lecture ─────────────────────────────────────────────────────────────────

def installee(db):
    return bool(db.scalar(text("SELECT to_regclass('public.personnel_pointages') IS NOT NULL AND to_regclass('public.paie_reglages_temps') IS NOT NULL")))


def durees_installees(db):
    return bool(db.scalar(text("SELECT to_regclass('public.personnel_durees_travail') IS NOT NULL")))


def autoriser(db, user, action=None):
    ctx = w.autoriser(db, user, action)
    if not installee(db):
        raise HTTPException(503, 'Installer la migration136 du pointage et des heures supplémentaires.')
    return ctx


def fin_mois(periode):
    return periode.replace(day=monthrange(periode.year, periode.month)[1])


def reglage_au(db, sid, periode, eid=None):
    """Réglage en vigueur pour un mois : le plus récent dont la date de départ est atteinte."""
    r = db.execute(text('SELECT * FROM paie_reglages_temps WHERE societe_id=:s AND employe_id IS NOT DISTINCT FROM CAST(:e AS integer) AND a_partir_de<=:p '
                        'ORDER BY a_partir_de DESC,id DESC LIMIT 1'), {'s': sid, 'e': eid, 'p': periode}).mappings().first()
    return dict(r) if r else None


def duree_au(db, sid, eid, periode):
    """Durée propre au salarié pour ce mois, ou None s'il suit celle de la société."""
    if not durees_installees(db):
        return None
    r = db.execute(text('SELECT a_partir_de,heures_semaine,jours,motif FROM personnel_durees_travail WHERE societe_id=:s AND employe_id=:e AND a_partir_de<=:p '
                        'ORDER BY a_partir_de DESC,id DESC LIMIT 1'), {'s': sid, 'e': eid, 'p': periode}).mappings().first()
    return dict(r) if r and r['heures_semaine'] is not None else None


def reglage_de(db, sid, eid, periode, societe):
    return moteur.reglage_salarie(societe or moteur.DEFAUT, duree_au(db, sid, eid, periode))


def anciennete_salarie(db, sid, eid, entree, periode, societe):
    """Ancienneté et taux du mois ; `regle` = None tant que l'entreprise n'a pas fait son choix."""
    cas = reglage_au(db, sid, periode, eid)
    origine = cas['date_anciennete'] if cas and cas['date_anciennete'] else entree
    annees, taux = moteur.anciennete(origine, fin_mois(periode))
    if cas and not cas['anciennete']:
        regle = False
    else:
        regle = None if societe is None else societe['anciennete']
    return {'depuis': origine, 'annees': annees, 'taux_legal': taux, 'regle': regle, 'taux': taux if regle else 0,
            'cas_particulier': None if cas is None else {'calculee': cas['anciennete'], 'motif': cas['motif'], 'a_partir_de': cas['a_partir_de']}}


def feuille_active(db, sid, eid, periode, bloquer=False):
    return db.execute(text("SELECT * FROM personnel_pointages WHERE societe_id=:s AND employe_id=:e AND periode=:p AND statut IN ('BROUILLON','APPROUVE')" + (' FOR UPDATE' if bloquer else '')),
                      {'s': sid, 'e': eid, 'p': periode}).mappings().first()


def jours_de(r):
    return [Jour.model_validate(j).model_dump() for j in r['jours']] if r else []


def absences_mois(db, sid, eid, debut, fin, statut='APPROUVE'):
    if not absences.installee(db):
        return []
    return [dict(a) for a in db.execute(text("SELECT * FROM personnel_absences WHERE societe_id=:s AND employe_id=:e AND statut=:st AND date_debut<=:f AND date_fin>=:d ORDER BY date_debut"),
                                        {'st': statut, 's': sid, 'e': eid, 'd': debut, 'f': fin}).mappings()]


def proposition(db, sid, d, periode, jours, societe):
    fin = fin_mois(periode)
    lundi = moteur.semaine(periode)
    precedente = feuille_active(db, sid, d['employe_id'], (periode - timedelta(1)).replace(day=1))
    reduits = {}
    for a in absences_mois(db, sid, d['employe_id'], lundi, fin):
        if a['type_absence'] in {'CONGE_PAYE', 'ACCIDENT_TRAVAIL'}:
            for i in range((min(a['date_fin'], fin) - max(a['date_debut'], lundi)).days + 1):
                j = max(a['date_debut'], lundi) + timedelta(i)
                reduits[j] = jours_absence(a, j, j)
    try:
        r = moteur.proposer(periode, fin, jours_de(precedente), jours, reglage_de(db, sid, d['employe_id'], periode, societe), reduits, d['date_embauche'], d['date_sortie_approuvee'])
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    notes = []
    if jours and lundi < periode and precedente is None and (d['date_embauche'] is None or d['date_embauche'] < periode):
        notes.append(f'La première semaine commence le {lundi:%d/%m/%Y}, un mois sans pointage : ses heures supplémentaires peuvent être incomplètes.')
    return r, notes


def temps_a_payer(db, sid, d, periode, periodicite, feuille, reglage):
    """Heures ou jours à payer d'un salarié à l'heure ou à la journée, d'après sa feuille du mois."""
    eid, fin = d['employe_id'], fin_mois(periode)
    precedente = feuille_active(db, sid, eid, (periode - timedelta(1)).replace(day=1))
    abs_ = absences_mois(db, sid, eid, periode - timedelta(13), fin)
    manuel = bool(feuille) and feuille['mode_heures'] == 'MANUEL'
    q, notes = moteur.quantites(periode, fin, periodicite, jours_de(feuille), reglage, [a for a in abs_ if a['remuneree']], {f for a in abs_ for f in a['jours_feries'] or ()},
                                jours_de(precedente), d['date_embauche'], d['date_sortie_approuvee'], (feuille.get('quantite_travail') or D(0)) if manuel else None,
                                feuille['heures_ferie'] if manuel else 0, bool(precedente) and bool(precedente.get('quantite_travail')))
    return {'periodicite': periodicite, 'quantites': q, 'notes': notes, 'a_saisir': manuel and feuille.get('quantite_travail') is None}


def cumul_annuel(db, sid, eid, periode):
    """Heures supplémentaires approuvées de l'année, jusqu'au mois demandé."""
    return db.scalar(text("SELECT coalesce(sum(hs_jour+hs_nuit+hs_repos_jour+hs_repos_nuit),0) FROM personnel_pointages WHERE societe_id=:s AND employe_id=:e AND statut='APPROUVE' "
                          "AND periode BETWEEN date_trunc('year',CAST(:p AS date)) AND :p"), {'s': sid, 'e': eid, 'p': periode})


def alerte_annuelle(total):
    if total <= moteur.LIMITE_ANNUELLE:
        return None
    suite = '' if total <= moteur.LIMITE_MAXIMALE else ' et la limite de 100 heures'
    return (f"{nombre(total).replace('.', ',')} heures supplémentaires cette année : la limite de 80 heures par salarié{suite} est dépassée "
            '(décret n° 2-04-570, art. 2).')


def analyser(db, sid, d, periode, jours, societe):
    """Heures par jour, retards et jours ouvrables sans pointage ; purement informatif."""
    r = reglage_de(db, sid, d['employe_id'], periode, societe)
    travailles = moteur.jours_travail(r)
    fin = fin_mois(periode)
    pointes = {j['date']: j for j in jours}
    abs_ = absences_mois(db, sid, d['employe_id'], periode, fin)
    lignes, total, sans = [], D(0), 0
    for i in range((fin - periode).days + 1):
        j = periode + timedelta(i)
        p = pointes.get(j, {'date': j, 'ferie': False, 'plages': []})
        h = moteur.heures_jour(p)
        total += h
        repos = j.isoweekday() not in travailles
        part = max((jours_absence(a, j, j) for a in abs_), default=D(0))
        hors = bool(d['date_embauche'] and j < d['date_embauche'] or d['date_sortie_approuvee'] and j > d['date_sortie_approuvee'])
        retard = avance = 0
        if p['plages'] and r['heure_debut'] and not (repos or p['ferie'] or part):
            minutes = lambda t: t.hour * 60 + t.minute
            a, b = min(x for x, _ in p['plages']), p['plages'][-1]
            retard = max(0, minutes(a) - minutes(r['heure_debut']))
            avance = max(0, minutes(r['heure_fin']) - minutes(b[1])) if b[1] > b[0] else 0
        manque = not (p['plages'] or p['ferie'] or repos or part == 1 or hors)
        sans += manque
        lignes.append({'date': j, 'ferie': p['ferie'], 'plages': [[f'{a:%H:%M}', f'{b:%H:%M}'] for a, b in p['plages']], 'heures': nombre(h.quantize(D('0.01'))), 'repos': repos,
                       'absence': nombre(part) if part else None, 'hors_contrat': hors, 'retard': retard, 'depart_anticipe': avance, 'plus_de_dix_heures': h > 10})
    return {'jours': lignes, 'jours_pointes': sum(bool(j['plages']) for j in jours), 'jours_sans_pointage': sans, 'heures': nombre(total.quantize(D('0.01'))),
            'retard_minutes': sum(x['retard'] for x in lignes), 'depart_minutes': sum(x['depart_anticipe'] for x in lignes)}


def fiche_sortie(r):
    if r is None:
        return None
    return {**{k: r[k] for k in ('id', 'revision', 'statut', 'mode_heures', 'note', 'prepare_par', 'motif_decision')}, **{k: nombre(r[k]) for k in moteur.HEURES},
            'quantite_travail': None if r.get('quantite_travail') is None else nombre(r['quantite_travail'])}


def duree_sortie(r):
    return r and {**r, 'heures_semaine': nombre(r['heures_semaine'])}


def reglage_sortie(r):
    v = r or moteur.DEFAUT
    return {'choisi': r is not None, **{k: r[k] if r else None for k in ('a_partir_de', 'anciennete')}, 'heures_semaine': nombre(v['heures_semaine']), 'heures_annuelles': nombre(v['heures_annuelles']),
            'jour_repos': v['jour_repos'], 'agricole': v['agricole'], **{k: f'{v[k]:%H:%M}' if v[k] else None for k in ('heure_debut', 'heure_fin')}}


def lister(db, user, periode):
    ctx = autoriser(db, user)
    sid, fin = user['societe_id'], fin_mois(periode)
    societe = reglage_au(db, sid, periode)
    rows = db.execute(text("SELECT d.employe_id,e.nom,d.matricule_cle AS matricule,e.date_embauche,d.date_sortie_approuvee,d.utilisateur_beneficiaire_id FROM personnel_dossiers d "
                           "JOIN employes e ON e.id=d.employe_id AND e.societe_id=d.societe_id WHERE d.societe_id=:s AND d.statut IN ('ACTIF','SUSPENDU','SORTI') "
                           "AND (e.date_embauche IS NULL OR e.date_embauche<=:f) AND (d.date_sortie_approuvee IS NULL OR d.date_sortie_approuvee>=:p) ORDER BY e.nom,d.employe_id LIMIT 501"),
                      {'s': sid, 'p': periode, 'f': fin}).mappings().all()
    if len(rows) > 500:
        raise HTTPException(409, 'Plus de 500 salariés : liste non tronquée silencieusement.')
    elements = []
    for d in rows:
        f = feuille_active(db, sid, d['employe_id'], periode)
        jours = jours_de(f)
        cumul = cumul_annuel(db, sid, d['employe_id'], periode)
        elements.append({'employe_id': d['employe_id'], 'nom': d['nom'], 'matricule': d['matricule'], 'feuille': fiche_sortie(f),
                         'jours_pointes': sum(bool(j['plages']) for j in jours), 'heures': nombre(sum((moteur.heures_jour(j) for j in jours), D(0)).quantize(D('0.01'))),
                         'supplementaires': nombre(sum((f[k] for k in moteur.SUPPLEMENTAIRES), D(0))) if f else '0', 'cumul_annuel': nombre(cumul), 'alerte': alerte_annuelle(cumul),
                         'anciennete': anciennete_salarie(db, sid, d['employe_id'], d['date_embauche'], periode, societe),
                         'periodicite': absences.periodicite(db, sid, d['employe_id'], periode, fin), 'duree': duree_sortie(duree_au(db, sid, d['employe_id'], periode))})
    return {'periode': periode, 'reglage': reglage_sortie(societe), 'durees_disponibles': durees_installees(db), 'elements': elements}


def lire(db, user, eid, periode):
    autoriser(db, user)
    sid = user['societe_id']
    d = w.dossier(db, sid, eid)
    f = feuille_active(db, sid, eid, periode)
    societe = reglage_au(db, sid, periode)
    jours = jours_de(f)
    calcul, notes = proposition(db, sid, d, periode, jours, societe)
    reglage, mode = reglage_de(db, sid, eid, periode, societe), absences.periodicite(db, sid, eid, periode, fin_mois(periode))
    temps = temps_a_payer(db, sid, d, periode, mode, f, reglage) if mode in ('horaire', 'journaliere') and durees_installees(db) else None
    return {'employe_id': eid, 'nom': d['nom'], 'periode': periode, 'feuille': fiche_sortie(f), 'reglage': {**reglage_sortie(societe), 'heures_semaine': nombre(reglage['heures_semaine'])},
            'periodicite': mode, 'duree': duree_sortie(duree_au(db, sid, eid, periode)), 'temps_paye': temps and {**{k: nombre(v) for k, v in temps['quantites'].items()}, 'notes': temps['notes']},
            **analyser(db, sid, d, periode, jours, societe), 'calcul': {k: nombre(v) for k, v in calcul.items()}, 'notes': notes, 'est_beneficiaire': d['utilisateur_beneficiaire_id'] == user['id']}


# ── Écriture ────────────────────────────────────────────────────────────────

def refuser_mois_paye(db, sid, periode, eid=None, ensuite=False):
    if not db.scalar(text("SELECT to_regclass('public.paie_bulletins') IS NOT NULL")):
        return
    p = db.scalar(text("SELECT max(periode) FROM paie_bulletins WHERE societe_id=:s AND statut='VALIDE' AND (CAST(:e AS integer) IS NULL OR employe_id=:e) AND "
                       + ('periode>=:p' if ensuite else 'periode=:p')), {'s': sid, 'e': eid, 'p': periode})
    if p:
        raise HTTPException(409, f'La paie de {p:%m/%Y} est déjà établie : ' + ('choisissez un mois suivant, ou annulez les bulletins concernés.' if ensuite else 'annulez le bulletin avant cette modification.'))


def dossier_modifiable(db, user, eid):
    d = w.dossier(db, user['societe_id'], eid, bloquer=True)
    if d['utilisateur_beneficiaire_id'] == user['id']:
        raise HTTPException(403, 'Un salarié ne peut pas enregistrer ni décider de ses propres heures.')
    if d['statut'] in {'BROUILLON', 'A_VALIDER'}:
        raise HTTPException(409, 'Faire approuver le dossier du salarié avant de saisir son pointage.')
    return d


@w.transaction
def enregistrer(db, user, data):
    autoriser(db, user, 'proposer')
    sid = user['societe_id']
    d = dossier_modifiable(db, user, data.employe_id)
    refuser_mois_paye(db, sid, data.periode, data.employe_id)
    jours = [j.model_dump() for j in data.jours]
    if any(d['date_embauche'] and j['date'] < d['date_embauche'] or d['date_sortie_approuvee'] and j['date'] > d['date_sortie_approuvee'] for j in jours if j['plages']):
        raise HTTPException(400, 'Un jour pointé est hors des dates d’entrée et de sortie du salarié.')
    calcul, _ = proposition(db, sid, d, data.periode, jours, reglage_au(db, sid, data.periode))
    heures = calcul if data.mode_heures == 'POINTAGE' else {k: getattr(data, k) for k in moteur.HEURES}
    mode = absences.periodicite(db, sid, data.employe_id, data.periode, fin_mois(data.periode))
    au_temps = mode in ('horaire', 'journaliere')
    if data.quantite_travail is not None:
        if not au_temps:
            raise HTTPException(400, 'Les heures ou jours travaillés se saisissent à la main seulement pour un salaire à l’heure ou à la journée.')
        if mode == 'journaliere' and data.quantite_travail > 31:
            raise HTTPException(400, 'Un mois compte 31 jours au plus.')
    if au_temps:
        if not durees_installees(db):
            raise HTTPException(503, 'Installer la migration138 des salaires à l’heure et à la journée.')
        if data.mode_heures == 'MANUEL' and data.quantite_travail is None:
            raise HTTPException(400, 'Indiquez le nombre d’heures travaillées.' if mode == 'horaire' else 'Indiquez le nombre de jours travaillés.')
    f = feuille_active(db, sid, data.employe_id, data.periode, True)
    if f and f['statut'] != 'BROUILLON':
        raise HTTPException(409, 'Ce pointage est approuvé : annulez-le avant de le modifier.')
    if (f['revision'] if f else 0) != data.revision:
        raise HTTPException(409, 'Pointage modifié entre-temps. Rechargez avant de réessayer.')
    p = {**heures, 's': sid, 'e': data.employe_id, 'p': data.periode, 'm': data.mode_heures, 'n': data.note, 'u': user['id'],
         'j': json.dumps([j.model_dump(mode='json') for j in data.jours])}
    colonnes = list(moteur.HEURES)
    if durees_installees(db):
        colonnes.append('quantite_travail'); p['quantite_travail'] = data.quantite_travail
    if f:
        db.execute(text('UPDATE personnel_pointages SET jours=CAST(:j AS jsonb),mode_heures=:m,note=:n,prepare_par=:u,modifie_at=clock_timestamp(),revision=revision+1,'
                        + ','.join(f'{k}=:{k}' for k in colonnes) + ' WHERE id=:i AND societe_id=:s'), {**p, 'i': f['id']})
        ident = f['id']
    else:
        c = ','.join(colonnes)
        ident = db.scalar(text(f'INSERT INTO personnel_pointages(societe_id,employe_id,periode,jours,mode_heures,note,prepare_par,{c}) '
                               f"VALUES(:s,:e,:p,CAST(:j AS jsonb),:m,:n,:u,{','.join(':' + k for k in colonnes)}) RETURNING id"), p)
    return {'id': ident, 'revision': data.revision + 1, 'statut': 'BROUILLON', **{k: nombre(v) for k, v in heures.items()}}


@w.transaction
def decider(db, user, ident, cible, data):
    from services.personnel_acces_service import validation_unique
    sid = user['societe_id']
    autoriser(db, user, 'proposer' if cible == 'ANNULE' else 'approuver')
    q = 'SELECT * FROM personnel_pointages WHERE id=:i AND societe_id=:s'
    f = db.execute(text(q), {'i': ident, 's': sid}).mappings().first()
    if not f:
        raise HTTPException(404, 'Pointage introuvable dans cette société.')
    d = dossier_modifiable(db, user, f['employe_id'])   # même ordre de verrous que l'enregistrement : dossier puis feuille
    f = db.execute(text(q + ' FOR UPDATE'), {'i': ident, 's': sid}).mappings().one()
    if f['statut'] not in ({'BROUILLON', 'APPROUVE'} if cible == 'ANNULE' else {'BROUILLON'}):
        raise HTTPException(409, 'Ce pointage est déjà traité.')
    if f['revision'] != data.revision:
        raise HTTPException(409, 'Pointage modifié entre-temps. Rechargez avant de réessayer.')
    if cible == 'APPROUVE' and user['id'] == f['prepare_par'] and not validation_unique(db, sid):
        raise HTTPException(403, 'L’approbation doit être faite par un autre compte habilité.')
    refuser_mois_paye(db, sid, f['periode'], f['employe_id'])
    if cible == 'APPROUVE' and f['mode_heures'] == 'POINTAGE':
        calcul, _ = proposition(db, sid, d, f['periode'], jours_de(f), reglage_au(db, sid, f['periode']))
        if any(calcul[k] != f[k] for k in calcul):
            raise HTTPException(409, 'Le mois précédent, une absence ou un réglage a changé : enregistrez de nouveau ce pointage pour recalculer ses heures.')
    db.execute(text('UPDATE personnel_pointages SET statut=:c,decision_par=:u,decision_at=clock_timestamp(),motif_decision=:m WHERE id=:i AND societe_id=:s'),
               {'c': cible, 'u': user['id'], 'm': data.motif, 'i': ident, 's': sid})
    w.evenement(db, user, d, 'POINTAGE_' + cible, f"Pointage {f['periode']:%m/%Y} : décision enregistrée")
    return {'id': ident, 'statut': cible}


@w.transaction
def regler(db, user, data):
    ctx = autoriser(db, user, 'approuver')   # le réglage change la paie : réservé à la personne qui approuve
    if w.REMUNERATION not in ctx['capacites']:
        raise HTTPException(403, 'Habilitation rémunération requise pour régler la prime d’ancienneté.')
    sid = user['societe_id']
    if data.employe_id is not None:
        d = dossier_modifiable(db, user, data.employe_id)
        if data.date_anciennete and data.date_anciennete > date.today():
            raise HTTPException(400, 'La date d’ancienneté ne peut pas être future.')
    refuser_mois_paye(db, sid, data.a_partir_de, data.employe_id, ensuite=True)
    v = data.model_dump()
    db.execute(text(f"INSERT INTO paie_reglages_temps(societe_id,auteur_id,{','.join(v)}) VALUES(:s,:u,{','.join(':' + k for k in v)})"), {**v, 's': sid, 'u': user['id']})
    if data.employe_id is not None:
        w.evenement(db, user, d, 'ANCIENNETE_REGLAGE', 'Cas particulier de prime d’ancienneté enregistré')
    return {'enregistre': True}


@w.transaction
def regler_duree(db, user, data):
    ctx = autoriser(db, user, 'approuver')
    if w.REMUNERATION not in ctx['capacites']:
        raise HTTPException(403, 'Habilitation rémunération requise pour régler la durée du travail.')
    if not durees_installees(db):
        raise HTTPException(503, 'Installer la migration138 de la durée du travail par salarié.')
    sid = user['societe_id']
    d = dossier_modifiable(db, user, data.employe_id)
    refuser_mois_paye(db, sid, data.a_partir_de, data.employe_id, ensuite=True)
    v = data.model_dump()
    db.execute(text(f"INSERT INTO personnel_durees_travail(societe_id,auteur_id,{','.join(v)}) VALUES(:s,:u,{','.join(':' + k for k in v)})"), {**v, 's': sid, 'u': user['id']})
    w.evenement(db, user, d, 'DUREE_TRAVAIL', 'Durée du travail du salarié enregistrée')
    return {'enregistre': True}


# ── Paie ────────────────────────────────────────────────────────────────────

def du_mois(db, sid, d, periode):
    """Ce que la paie du mois doit reprendre ; None si la migration n'est pas installée."""
    if not installee(db):
        return None
    societe = reglage_au(db, sid, periode)
    f = feuille_active(db, sid, d['employe_id'], periode)
    approuve = f if f and f['statut'] == 'APPROUVE' else None
    return {'reglage': reglage_de(db, sid, d['employe_id'], periode, societe), 'feuille': approuve, 'en_attente': bool(f and f['statut'] == 'BROUILLON'), 'heures': approuve and {k: approuve[k] for k in moteur.HEURES},
            'pointage_id': approuve and approuve['id'], 'anciennete': anciennete_salarie(db, sid, d['employe_id'], d['date_embauche'], periode, societe)}


def base_du_mois(db, sid, d, periode, remuneration, temps):
    """(base du mois, None) ou (None, (code, message)) pour un salaire à l'heure ou à la journée."""
    mode = remuneration['periodicite']
    nom = 'à l’heure' if mode == 'horaire' else 'à la journée'
    if temps is None or not durees_installees(db):
        return None, ('BASE_NON_MENSUELLE', f'Salaire {nom} :installer la migration138.')
    if temps['feuille'] is None:
        return None, ('POINTAGE_REQUIS', f'Salaire {nom} :saisissez et faites approuver le pointage de ce mois (Personnel, onglet Pointage).')
    if any(a['remuneree'] for a in absences_mois(db, sid, d['employe_id'], periode, fin_mois(periode), 'DEMANDE')):
        return None, ('ABSENCES_EN_ATTENTE', 'Un congé ou une absence payée de ce mois reste à approuver ou à refuser.')
    t = temps_a_payer(db, sid, d, periode, mode, temps['feuille'], temps['reglage'])
    if t['a_saisir']:
        return None, ('TEMPS_A_SAISIR', f'Salaire {nom} :le pointage approuvé n’indique pas le temps travaillé. Annulez-le et ressaisissez-le.')
    if not any(t['quantites'].values()):
        return None, ('TEMPS_NUL', f'Salaire {nom} :aucun temps à payer dans le pointage de ce mois.')
    return moteur.base_au_temps(mode, remuneration['montant'], t['quantites'], temps['reglage']), None


# Lot 1002 : CGI 2026, art. 58-II-C et 73-II-G ; note circulaire DGI n° 717 (2011), p. 358 : la main-d'œuvre occasionnelle, temporaire
# ou saisonnière fait partie du personnel salarié, donc relève du barème. Aucune retenue de 30 % sur un bulletin de paie ordinaire.
IMPOT_AU_TEMPS = ("Impôt calculé au barème, comme pour tout salarié, même occasionnel ou saisonnier. La retenue de 30 % concerne d'autres personnes, "
                  "par exemple un intervenant non salarié ou un enseignant vacataire (CGI, art. 58-II-C et 73-II-G).")


def avertissements(db, sid, e, periode):
    """Points à signaler avec le bulletin, sans bloquer la paie."""
    t = du_mois(db, sid, e, periode)
    if t is None:
        return []
    r = []
    mode = absences.periodicite(db, sid, e['employe_id'], periode, fin_mois(periode))
    if mode in ('horaire', 'journaliere'):
        if t['feuille'] and durees_installees(db):
            r += temps_a_payer(db, sid, e, periode, mode, t['feuille'], t['reglage'])['notes']
        r.append(IMPOT_AU_TEMPS)
    a = t['anciennete']
    if a['regle'] is None and a['taux_legal']:
        r.append(f"{a['annees']} ans d'ancienneté : prime de {a['taux_legal']} % non calculée (Code du travail, art. 350). Faites votre choix dans Personnel, onglet Pointage.")
    limite = alerte_annuelle(cumul_annuel(db, sid, e['employe_id'], periode))
    if limite:
        r.append(limite)
    if (a['taux'] or any((t['heures'] or {}).values())) and db.scalar(text(
            "SELECT EXISTS(SELECT 1 FROM paie_variables WHERE societe_id=:s AND employe_id=:e AND periode=:p AND statut='APPROUVE')"), {'s': sid, 'e': e['employe_id'], 'p': periode}):
        r.append("Les primes du mois ne sont pas comprises dans le calcul des heures supplémentaires et de l'ancienneté : vérifiez si elles doivent l'être (Code du travail, art. 202 et 353).")
    return r
