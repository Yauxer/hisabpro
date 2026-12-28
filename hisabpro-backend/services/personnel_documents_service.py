"""Lot 986 : documents RH en PDF, depuis les seules données approuvées du dossier.

Rien n'est inventé : une donnée indispensable absente bloque le document avec la liste à compléter.
Textes lus dans le Code du travail (loi 65-99, version consolidée du 26/10/2011, adala.justice.gov.ma) :
art. 14 (essai), 15 (deux exemplaires, signatures légalisées), 16 et 17 (cas du CDD), 72 (certificat :
exclusivement entrée, sortie et postes ; « libre de tout engagement » admis), 184 (44 h) et 231 (congé).
"""
from datetime import date
from decimal import Decimal
from io import BytesIO
from typing import Literal
from xml.sax.saxutils import escape
import re

from fastapi import HTTPException
from pydantic import Field, model_validator
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import text

import models
from services import personnel_workflow_service as w
from services.paie_presence_moteur import nombre
from services.personnel_workflow_schemas import Base

TypeDocument = Literal['attestation_travail', 'attestation_salaire', 'attestation_anciennete',
                       'attestation_presence', 'certificat_travail', 'solde_tout_compte', 'contrat']
TITRES = {'attestation_travail': 'Attestation de travail', 'attestation_salaire': 'Attestation de salaire',
          'attestation_anciennete': "Attestation d'ancienneté", 'attestation_presence': 'Attestation de présence',
          'certificat_travail': 'Certificat de travail', 'solde_tout_compte': 'Reçu pour solde de tout compte', 'contrat': 'Contrat de travail'}
LIBELLES = {'civilite': 'civilité', 'cin': 'CIN', 'poste': 'poste', 'date_embauche': 'date d’entrée', 'contrat': 'contrat approuvé',
            'remuneration': 'rémunération approuvée', 'date_naissance': 'date de naissance', 'adresse': 'adresse', 'sortie': 'sortie approuvée'}
MOIS = ('janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre')
A_COMPLETER = '[À COMPLÉTER'
SEMAINE = ('lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche')
PERIODICITE = {'mensuelle': 'mensuel', 'journaliere': 'journalier', 'horaire': 'horaire'}


class Poste(Base):
    poste: str = Field(min_length=1, max_length=150)
    du: date
    au: date

    @model_validator(mode='after')
    def ordre(self):
        if self.au < self.du:
            raise ValueError('La fin d’un poste précède son début.')
        return self


class Article(Base):
    titre: str = Field(min_length=1, max_length=150)
    texte: str = Field(min_length=1, max_length=4000)


class Demande(Base):
    signataire: str = Field(min_length=1, max_length=150)
    qualite: str = Field(min_length=1, max_length=120)
    lieu: str = Field(min_length=1, max_length=100)
    date_document: date
    periode_debut: date | None = None
    periode_fin: date | None = None
    inclure_net: bool = False
    libre_engagement: bool = False
    postes: list[Poste] = Field(default_factory=list, max_length=15)
    articles: list[Article] = Field(default_factory=list, max_length=40)


def jour(d):
    return f"{'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]} {d.year}"


def mad(v):
    return f'{Decimal(str(v)):,.2f}'.replace(',', ' ').replace('.', ',') + ' MAD'


def anciennete(debut, fin):
    mois = (fin.year - debut.year) * 12 + fin.month - debut.month - (fin.day < debut.day)
    ans, reste = divmod(max(mois, 0), 12)
    morceaux = ([f"{ans} an{'s' if ans > 1 else ''}"] if ans else []) + ([f'{reste} mois'] if reste else [])
    return ' et '.join(morceaux) or f'{(fin - debut).days} jour(s)'


def duree_contrat(type_contrat):
    t = re.sub(r'[^A-Z ]', '', str(type_contrat).upper().replace('É', 'E'))
    if 'CDI' in t or 'INDETERMINEE' in t:
        return 'à durée indéterminée'
    if 'CDD' in t or 'DETERMINEE' in t:
        return 'à durée déterminée'
    return f'de type {type_contrat}'


def _situation(db, user, eid):
    ctx = w.autoriser(db, user, 'proposer')
    if w.SENSIBLE not in ctx['capacites']:
        raise HTTPException(403, 'Habilitation identifiants sensibles requise pour les documents RH.')
    d = w.dossier(db, user['societe_id'], eid)
    au = min(date.today(), d['date_sortie_approuvee']) if d['date_sortie_approuvee'] else date.today()
    p = w.projection(db, d, ctx, au)
    if p['contrat'] is None:   # contrat approuvé qui commence plus tard
        futur = db.scalar(text('SELECT min(date_effet) FROM personnel_contrats_versions WHERE societe_id=:s AND employe_id=:e AND approuvee_at IS NOT NULL AND date_effet>:d'),
                          {'s': user['societe_id'], 'e': eid, 'd': au})
        if futur:
            p = w.projection(db, d, ctx, futur)
    v = {**{k: p[k] for k in ('nom', 'poste', 'matricule', 'date_embauche', 'numero_cnss', 'contrat', 'remuneration')}, **p['fiche'],
         'sortie': d['date_sortie_approuvee'], 'statut': d['statut'], 'remuneration_autorisee': not p['remuneration_masquee']}
    from services import personnel_pointage_service as pointage
    if v['contrat'] and pointage.installee(db):
        v['duree'] = pointage.duree_au(db, user['societe_id'], eid, max(au, v['contrat']['date_debut']).replace(day=1))
    if v['sortie'] and db.scalar(text("SELECT to_regclass('public.paie_bulletins') IS NOT NULL")):
        from services.paie_bulletins_service import sortie as verifier
        b = db.execute(text("SELECT * FROM paie_bulletins WHERE societe_id=:s AND employe_id=:e AND periode=:p AND statut='VALIDE'"),
                       {'s': user['societe_id'], 'e': eid, 'p': v['sortie'].replace(day=1)}).mappings().first()
        v['bulletin_sortie'] = b and verifier(b)['contenu']
    if v['contrat'] and v['date_embauche'] is None:
        v['date_embauche'] = v['contrat']['date_debut']
    return ctx, d, v


REQUIS = {'attestation_travail': ('civilite', 'cin', 'poste', 'date_embauche', 'contrat'),
          'attestation_salaire': ('civilite', 'cin', 'poste', 'date_embauche', 'contrat', 'remuneration'),
          'attestation_anciennete': ('civilite', 'cin', 'poste', 'date_embauche', 'contrat'),
          'attestation_presence': ('civilite', 'cin', 'poste', 'date_embauche', 'contrat'),
          'certificat_travail': ('civilite', 'cin', 'poste', 'date_embauche', 'sortie'),
          'solde_tout_compte': ('civilite', 'cin', 'date_embauche', 'sortie'),
          'contrat': ('civilite', 'cin', 'date_naissance', 'adresse', 'poste', 'contrat', 'remuneration')}


def blocage(v, nature):
    if v['statut'] in {'BROUILLON', 'A_VALIDER'}:
        return 'Faire approuver le dossier du salarié avant de générer un document.'
    if nature in {'attestation_salaire', 'solde_tout_compte', 'contrat'} and not v['remuneration_autorisee']:
        return 'Habilitation rémunération requise pour ce document.'
    parti = v['sortie'] is not None and v['sortie'] <= date.today()
    if nature.startswith('attestation') and parti:
        return 'Le salarié est sorti : utiliser le certificat de travail.'
    if nature == 'certificat_travail' and v['sortie'] is not None and not parti:
        return 'Le certificat se délivre à la fin du contrat : la date de sortie n’est pas encore atteinte.'
    if nature == 'solde_tout_compte' and v['sortie'] is not None and not v.get('bulletin_sortie'):
        return 'Calculez d’abord la paie du mois de sortie : le reçu reprend ce bulletin.'
    absents = [LIBELLES[k] for k in REQUIS[nature] if not v.get(k)]
    return 'À compléter dans le dossier : ' + ', '.join(absents) + '.' if absents else None


def _net(db, sid, eid):
    """Net du dernier bulletin validé, avant retenue d'avances : jamais recalculé."""
    if not db.scalar(text("SELECT to_regclass('public.paie_bulletins') IS NOT NULL")):
        return None
    r = db.execute(text("SELECT periode,contenu->>'brut' AS brut,contenu->>'cotisations_salariales' AS cot,contenu->>'ir_retenu' AS ir FROM paie_bulletins "
                        "WHERE societe_id=:s AND employe_id=:e AND statut='VALIDE' ORDER BY periode DESC LIMIT 1"), {'s': sid, 'e': eid}).mappings().first()
    return {'periode': r['periode'], 'montant': Decimal(r['brut']) - Decimal(r['cot']) - Decimal(r['ir'])} if r else None


def articles_contrat(v):
    """Modèle de départ, modifiable. Les choix de l'employeur sont laissés à compléter."""
    c, r = v['contrat'], v['remuneration']
    duree = duree_contrat(c['type_contrat'])
    cdd = duree == 'à durée déterminée'
    fin = jour(c['date_fin']) if c['date_fin'] else A_COMPLETER + ' : date de fin]'
    articles = [('Engagement', f"L'employeur engage le salarié, qui accepte, en qualité de {v['poste']}, à compter du {jour(c['date_debut'])}.")]
    if cdd:
        articles.append(('Durée et motif du contrat', f"Le présent contrat est conclu {duree}, du {jour(c['date_debut'])} au {fin}, pour le motif suivant : "
                         f"{A_COMPLETER} : remplacement d'un salarié, accroissement temporaire d'activité, travail saisonnier ou autre cas prévu par les articles 16 et 17 du Code du travail]."))
    else:
        articles.append(('Durée du contrat', f"Le présent contrat est conclu {duree}" + (f", jusqu'au {fin}." if c['date_fin'] else '.')))
    articles += [
        ("Période d'essai", f"Le contrat devient définitif à l'issue d'une période d'essai de {A_COMPLETER} : durée ; "
         + ("un jour par semaine de travail dans la limite de deux semaines si le contrat dure moins de six mois, un mois au plus au-delà" if cdd
            else "au plus trois mois pour un cadre, un mois et demi pour un employé, quinze jours pour un ouvrier, renouvelable une fois") + ' (article 14)].'),
        ('Fonctions et lieu de travail', f"Le salarié exerce les fonctions de {v['poste']}" + (f", au sein du service {v['service']}" if v.get('service') else '')
         + f", à {A_COMPLETER} : lieu de travail]."),
        ('Durée du travail', f"La durée de travail du salarié est de {nombre(v['duree']['heures_semaine']).replace('.', ',')} heures par semaine, réparties sur les jours suivants : "
         f"{', '.join(SEMAINE[j - 1] for j in v['duree']['jours'])}." if v.get('duree') else
         "La durée normale de travail est de 44 heures par semaine, conformément à l'article 184 du Code du travail."),
        ('Rémunération', f"Le salarié perçoit un salaire brut {PERIODICITE.get(r['periodicite'], r['periodicite'])} de {mad(r['montant'])}, dont sont déduites les cotisations salariales et l'impôt sur le revenu."),
        ('Congés payés', "Le salarié bénéficie du congé annuel payé dans les conditions prévues par le Code du travail (articles 231 et suivants)."),
        ('Protection sociale', "L'employeur déclare le salarié à la Caisse nationale de sécurité sociale."),
        ('Obligations du salarié', "Le salarié respecte les instructions de l'employeur et le règlement intérieur, et garde confidentielles les informations dont il a connaissance dans ses fonctions."),
        ('Fin du contrat', "La rupture du contrat obéit aux dispositions du Code du travail."),
        ('Dispositions générales', "Pour tout ce qui n'est pas prévu au présent contrat, les parties s'en remettent au Code du travail. "
         "Le contrat est établi en deux exemplaires, dont un est remis au salarié ; les signatures sont légalisées par l'autorité compétente (article 15)."),
    ]
    return [{'titre': t, 'texte': x} for t, x in articles]


def options(db, user, eid):
    _, d, v = _situation(db, user, eid)
    s = db.query(models.Societe).filter_by(id=user['societe_id']).one()
    net = _net(db, user['societe_id'], eid) if v['remuneration_autorisee'] else None
    return {'documents': [{'type': k, 'titre': t, 'blocage': blocage(v, k)} for k, t in TITRES.items()],
            'lieu': s.ville or '', 'net_disponible': f"{MOIS[net['periode'].month - 1]} {net['periode'].year}" if net else None,
            'postes': [{'poste': v['poste'] or '', 'du': v['date_embauche'], 'au': v['sortie']}] if v['sortie'] else [],
            'articles': articles_contrat(v) if not blocage(v, 'contrat') else []}


def _corps(v, nature, data, soc, net):
    femme = v['civilite'] == 'MME'
    e = 'e' if femme else ''
    titre = 'Madame' if femme else 'Monsieur'
    interesse = "l'intéressée" if femme else "l'intéressé"
    x = lambda t: escape(str(t))
    b = lambda t: f'<b>{x(t)}</b>'
    siege = ', '.join(t for t in (soc.adresse, soc.ville) if t)
    entete = f"Je soussigné(e), {b(data.signataire)}, {x(data.qualite)} de la société {b(soc.raison_sociale)}" + (f", dont le siège social est situé {x(siege)}" if siege else '')
    if nature == 'solde_tout_compte':   # art. 73 à 76 : détail des paiements, délai de 60 jours, deux exemplaires
        from pdf_generator import montant_en_lettres
        c = v['bulletin_sortie']
        retenues = [('Cotisations salariales', c['cotisations_salariales']), ('Impôt sur le revenu', c['ir_retenu']), ('Avances et prêts remboursés', c['total_avances'])]
        return [f"Je soussigné{e}, {titre} {b(v['nom'])}, titulaire de la carte d'identité nationale n° {b(v['cin'])}, employé{e} du {b(jour(v['date_embauche']))} au {b(jour(v['sortie']))} "
                f"par la société {b(soc.raison_sociale)}" + (f", dont le siège social est situé {x(siege)}" if siege else '') + f", reconnais avoir reçu de cette société, pour solde de tout compte, "
                f"la somme totale de {b(mad(c['net_a_payer']))} ({x(montant_en_lettres(c['net_a_payer']))}), dont le détail est le suivant :",
                [(g['libelle'], mad(g['montant'])) for g in c['gains']] + [('Total brut', mad(c['brut']))] + [(t, '- ' + mad(m)) for t, m in retenues if Decimal(m)] + [('Total net versé', mad(c['net_a_payer']))],
                '<b>LE PRÉSENT REÇU PEUT ÊTRE DÉNONCÉ DANS UN DÉLAI DE FORCLUSION DE SOIXANTE (60) JOURS À COMPTER DE LA DATE DE SA SIGNATURE.</b>',
                "La dénonciation se fait par lettre recommandée avec accusé de réception adressée à l'employeur, ou par assignation devant le tribunal, en précisant les droits réclamés (article 75 du Code du travail).",
                'Le présent reçu est établi en deux exemplaires, dont un est remis au salarié.']
    if nature == 'certificat_travail':
        # Art. 72 : pas de n° CNSS, de motif ni d'appréciation.
        postes = data.postes or [Poste(poste=v['poste'], du=v['date_embauche'], au=v['sortie'])]
        if any(p.du < v['date_embauche'] or p.au > v['sortie'] for p in postes):
            raise HTTPException(422, 'Les postes doivent se situer entre la date d’entrée et la date de sortie.')
        return [f"{entete}, certifie que {titre} {b(v['nom'])}, titulaire de la carte d'identité nationale n° {b(v['cin'])}, a été employé{e} au sein de notre société "
                f"du {b(jour(v['date_embauche']))} au {b(jour(v['sortie']))}, en qualité de :",
                *[f"•  {b(p.poste)}, du {jour(p.du)} au {jour(p.au)}" for p in postes],
                *([f"{titre} {b(v['nom'])} nous quitte libre de tout engagement."] if data.libre_engagement else []),
                'Le présent certificat est délivré pour servir et valoir ce que de droit.']
    naissance = f", né{e} le {jour(v['date_naissance'])}" + (f" à {x(v['lieu_naissance'])}" if v.get('lieu_naissance') else '') if v.get('date_naissance') else ''
    cnss = f" et immatriculé{e} à la CNSS sous le n° {b(v['numero_cnss'])}" if v.get('numero_cnss') else ''
    fin = ', et occupe toujours ce poste à la date de la présente attestation' if nature == 'attestation_travail' else ''
    textes = [f"{entete}, atteste que {titre} {b(v['nom'])}{naissance}, titulaire de la carte d'identité nationale n° {b(v['cin'])}{cnss}, est employé{e} au sein de notre société "
              f"depuis le {b(jour(v['date_embauche']))}, en qualité de {b(v['poste'])}, dans le cadre d'un contrat de travail {b(duree_contrat(v['contrat']['type_contrat']))}{fin}."]
    if nature == 'attestation_salaire':
        from pdf_generator import montant_en_lettres
        r = v['remuneration']
        phrase = f"{interesse.capitalize()} perçoit un salaire {PERIODICITE.get(r['periodicite'], '')} brut de base de {b(mad(r['montant']))} ({x(montant_en_lettres(r['montant']))})."
        if data.inclure_net:
            if not net:
                raise HTTPException(409, 'Aucun bulletin validé : le salaire net ne peut pas être attesté.')
            phrase += f" Son salaire net du mois de {MOIS[net['periode'].month - 1]} {net['periode'].year}, après cotisations sociales et impôt sur le revenu, s'élève à {b(mad(net['montant']))} ({x(montant_en_lettres(net['montant']))})."
        textes.append(phrase)
    elif nature == 'attestation_anciennete':
        textes.append(f"À la date de la présente attestation, {interesse} justifie d'une ancienneté de {b(anciennete(v['date_embauche'], data.date_document))} au sein de notre société.")
    elif nature == 'attestation_presence':
        if not data.periode_debut or not data.periode_fin or data.periode_fin < data.periode_debut:
            raise HTTPException(422, 'Indiquer la période de présence, du début à la fin.')
        if data.periode_debut < v['date_embauche'] or data.periode_fin > data.date_document:
            raise HTTPException(422, 'La période de présence doit se situer entre la date d’entrée et la date du document.')
        textes.append(f"Nous attestons que {interesse} a été présent{e} à son poste de travail du {b(jour(data.periode_debut))} au {b(jour(data.periode_fin))}.")
    return textes + [f"La présente attestation est délivrée à {interesse}, sur sa demande, pour servir et valoir ce que de droit."]


def _pdf(soc, apparence, nature, v, data, textes):
    from pdf_generator import _pied_de_page
    from services.logo_export_service import logo_pdf
    couleur = colors.HexColor((apparence or {}).get('couleur') or '#1F4E79')
    times = (apparence or {}).get('police') == 'times'
    normal, gras = ('Times-Roman', 'Times-Bold') if times else ('Helvetica', 'Helvetica-Bold')
    corps = ParagraphStyle('corps', fontName=normal, fontSize=10.5 if nature != 'contrat' else 9.8, leading=14 if nature in {'contrat', 'solde_tout_compte'} else 18, alignment=TA_JUSTIFY, spaceAfter=9)
    titre = ParagraphStyle('titre', fontName=gras, fontSize=17, leading=22, alignment=TA_CENTER, textColor=couleur)
    signature = ParagraphStyle('sign', parent=corps, alignment=TA_CENTER, leading=14, spaceAfter=2)
    logo = logo_pdf(soc)
    nom = Paragraph(escape(soc.raison_sociale or ''), ParagraphStyle('soc', fontName=gras, fontSize=13, leading=16, textColor=couleur))
    entete = Table([[logo, nom]] if logo else [[nom]], colWidths=[32*mm, 138*mm] if logo else [170*mm])
    entete.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('LEFTPADDING', (0, 0), (-1, -1), 0)]))
    story = [entete, Spacer(1, 3*mm), HRFlowable(width='100%', color=couleur, thickness=1.2), Spacer(1, (8 if nature in {'contrat', 'solde_tout_compte'} else 22)*mm),
             Paragraph(TITRES[nature].upper() + (f" {duree_contrat(v['contrat']['type_contrat']).upper()}" if nature == 'contrat' and v['contrat'] else ''), titre),
             Spacer(1, (8 if nature in {'contrat', 'solde_tout_compte'} else 18)*mm)]
    if nature == 'contrat':
        siege = ', '.join(t for t in (soc.adresse, soc.ville) if t)
        ids = ', '.join(f'{n} {i}' for n, i in (('ICE', soc.ice), ('RC', soc.rc), ('CNSS', soc.cnss_numero)) if i)
        story += [Paragraph('Entre les soussignés :', corps),
                  Paragraph(f"<b>{escape(soc.raison_sociale)}</b>" + (f", {escape(siege)}" if siege else '') + (f" ({escape(ids)})" if ids else '')
                            + f", représentée par {escape(data.signataire)}, {escape(data.qualite)}, ci-après « l'employeur »,", corps),
                  Paragraph(f"et <b>{'Madame' if v['civilite'] == 'MME' else 'Monsieur'} {escape(v['nom'])}</b>, né{'e' if v['civilite'] == 'MME' else ''} le {jour(v['date_naissance'])}"
                            + (f" à {escape(v['lieu_naissance'])}" if v.get('lieu_naissance') else '') + f", CIN n° {escape(v['cin'])}, demeurant {escape(', '.join(t for t in (v['adresse'], v.get('ville')) if t))}, ci-après « le salarié »,", corps),
                  Paragraph('il a été convenu ce qui suit :', corps)]
        sous = ParagraphStyle('sous', parent=corps, fontName=gras, textColor=couleur, spaceBefore=5, spaceAfter=3, keepWithNext=1)
        for i, a in enumerate(data.articles, 1):
            texte = escape(a.texte).replace('\n', '<br/>')
            story += [Paragraph(f'Article {i} — {escape(a.titre)}', sous), Paragraph(texte, corps)]
        bas = Table([[Paragraph("<b>L'employeur</b><br/>" + escape(data.signataire), signature), Paragraph('<b>Le salarié</b><br/>' + escape(v['nom']), signature)],
                     [Paragraph('(signature légalisée et cachet)', signature), Paragraph('(signature légalisée)', signature)]], colWidths=[85*mm, 85*mm], rowHeights=[14*mm, 28*mm])
        story.append(KeepTogether([Spacer(1, 6*mm), Paragraph(f'Fait à {escape(data.lieu)}, le {jour(data.date_document)}, en deux exemplaires.', corps), bas]))
    else:
        for t in textes:
            if isinstance(t, str):
                story.append(Paragraph(t, corps)); continue
            gauche = ParagraphStyle('g', parent=corps, alignment=TA_LEFT, spaceAfter=0)
            detail = Table([[Paragraph(escape(a), gauche), Paragraph(m, ParagraphStyle('d', parent=gauche, alignment=TA_RIGHT))] for a, m in t], colWidths=[120*mm, 50*mm])
            detail.setStyle(TableStyle([('LINEBELOW', (0, 0), (-1, -1), .3, colors.HexColor('#D0D5DD')), ('LINEABOVE', (0, -1), (-1, -1), 1, couleur),
                                        ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 4), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE')]))
            story += [detail, Spacer(1, 5*mm)]
        bloc = [Paragraph(f'Fait à {escape(data.lieu)}, le {jour(data.date_document)}', signature), Spacer(1, 3*mm),
                Paragraph(f'<b>{escape(data.qualite)}</b><br/>{escape(data.signataire)}', signature), Spacer(1, 20*mm), Paragraph('(signature et cachet)', signature)]
        if nature == 'solde_tout_compte':   # le salarié signe, après la mention manuscrite de l'article 74
            bloc = [bloc[0], Spacer(1, 3*mm), Paragraph(f"<b>Le salarié</b><br/>{escape(v['nom'])}", signature), Spacer(1, 16*mm), Paragraph('(signature précédée de la mention<br/>manuscrite « lu et approuvé »)', signature)]
        t = Table([['', bloc]], colWidths=[85*mm, 85*mm])
        story.append(KeepTogether([Spacer(1, 12*mm), t]))
    pied = _pied_de_page(soc)

    def page(canv, doc):
        canv.saveState(); canv.setStrokeColor(couleur); canv.setLineWidth(.6); canv.line(20*mm, 21*mm, A4[0] - 20*mm, 21*mm)
        canv.setFillColor(colors.HexColor('#667085')); canv.setFont(normal, 6.8)
        for i, ligne in enumerate(pied[:3]):
            canv.drawCentredString(A4[0] / 2, (17 - i * 3.3)*mm, str(ligne)[:170])
        if nature == 'contrat':
            canv.drawRightString(A4[0] - 20*mm, 6*mm, f'Page {doc.page}')
        canv.restoreState()
    buf = BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=20*mm, rightMargin=20*mm, topMargin=16*mm, bottomMargin=27*mm,
                      title=TITRES[nature], author=soc.raison_sociale or 'HisabPro').build(story, onFirstPage=page, onLaterPages=page)
    return buf.getvalue()


@w.transaction
def generer(db, user, eid, nature, data):
    from services.apparence_documents_service import lire as lire_apparence
    _, d, v = _situation(db, user, eid)
    motif = blocage(v, nature)
    if motif:
        raise HTTPException(409, motif)
    if nature in {'attestation_travail', 'attestation_anciennete', 'attestation_salaire'} and data.date_document < v['date_embauche']:
        raise HTTPException(422, 'La date du document précède l’entrée du salarié.')
    if nature == 'solde_tout_compte' and data.date_document < v['sortie']:
        raise HTTPException(422, 'La date du reçu précède la sortie du salarié.')
    if nature == 'certificat_travail' and data.date_document < v['sortie']:
        raise HTTPException(422, 'La date du certificat précède la sortie du salarié.')
    textes = []
    if nature == 'contrat':
        if not data.articles:
            raise HTTPException(422, 'Un contrat doit comporter au moins un article.')
        restants = [a.titre for a in data.articles if A_COMPLETER in a.texte.upper()]
        if restants:
            raise HTTPException(422, 'Articles à compléter avant de générer le contrat : ' + ', '.join(restants) + '.')
    soc = db.query(models.Societe).filter_by(id=user['societe_id']).one()
    if nature != 'contrat':
        textes = _corps(v, nature, data, soc, _net(db, user['societe_id'], eid) if data.inclure_net else None)
    pdf = _pdf(soc, lire_apparence(db, user['societe_id']), nature, v, data, textes)
    w.evenement(db, user, d, 'DOCUMENT_GENERE', f'{TITRES[nature]} du {data.date_document:%d/%m/%Y}')
    return pdf, f"{nature}_{re.sub(r'[^A-Za-z0-9_-]', '_', v['matricule'])}.pdf"
