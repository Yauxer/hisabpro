"""Contrôle des vrais exports en mémoire, sans archive ni fichier comptable."""
from io import BytesIO
from pathlib import Path
import json


def verifier_exports(data):
    from pypdf import PdfReader
    from liasse_excel_support import ouvrir, rangees
    from services.liasse_pdf import generer_liasse_pdf
    from services.liasse_presentation import NOTE_REPERES
    from services.liasse_service import contenu_canonique, _json_default
    original = contenu_canonique(data)
    reader = PdfReader(BytesIO(generer_liasse_pdf(data)))
    texte = ' '.join(' '.join(p.extract_text() for p in reader.pages).split())
    for code in ('B6', 'B7'):
        assert code in texte, f'Section {code} absente du PDF'
    w = ouvrir(json.loads(json.dumps(data, default=_json_default)))
    assert {'Bilan Actif', 'CPC'} <= set(w.sheetnames)
    assert ['Repérage des tableaux', NOTE_REPERES] in [r[:2] for r in rangees(w, 'Synthese')]
    cles = ('compte', 'intitule', 'total', 'plus_un_an', 'moins_un_an', 'echues', 'devises', 'etat_organismes_publics', 'entreprises_liees', 'effets')
    ventilations = 0
    for sec in (s for s in data['etic']['sections'] if s['code'] in ('B6', 'B7')):
        rows = rangees(w, 'ETIC ' + sec['code'])
        titre = 'Échues non recouvrées' if sec['code'] == 'B6' else 'Échues non payées'
        header = next(i for i, r in enumerate(rows) if r[0] == 'Compte' and r[5] == titre)
        for i, v in enumerate(sec.get('ventilation') or [], 1):
            attendu = ['À compléter' if v.get(k) is None else float(v[k]) if k not in ('compte', 'intitule') else v[k] for k in cles]
            assert rows[header + i][:10] == attendu; ventilations += 1
        for erreur in sec.get('erreurs_ventilation') or []:
            assert any(r[:2] == ['Contrôle de ventilation', erreur] for r in rows)
    assert contenu_canonique(data) == original, 'Un export a modifié la liasse source'
    return {'pdf_pages': len(reader.pages), 'feuilles': len(w.sheetnames), 'ventilations': ventilations}
