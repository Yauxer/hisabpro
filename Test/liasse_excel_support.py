"""Lecture du vrai classeur de liasse produit par le serveur (lot 997)."""
from io import BytesIO

from openpyxl import load_workbook


def ouvrir(data):
    from services.liasse_excel import generer_liasse_xlsx
    return load_workbook(BytesIO(generer_liasse_xlsx(data)))


def rangees(w, nom):
    return [list(r) for r in w[nom].values]


def rangees_etic(w):
    """Sommaire ETIC puis toutes ses sections, une feuille chacune."""
    return [list(r) for ws in w.worksheets if ws.title.startswith('ETIC') for r in ws.values]


def debute(rangee, attendu):
    return rangee[:len(attendu)] == list(attendu)
