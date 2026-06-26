from io import BytesIO
import os
from datetime import datetime

from db.db_connection import get_connection
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


# =========================
# CONFIGURARE FONTURI
# =========================
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FONT_PATH = os.path.join(BASE_DIR, "assets", "fonts", "DejaVuSans.ttf")
FONT_BOLD_PATH = os.path.join(BASE_DIR, "assets", "fonts", "DejaVuSans-Bold.ttf")

pdfmetrics.registerFont(TTFont("DejaVuSans", FONT_PATH))
pdfmetrics.registerFont(TTFont("DejaVuSans-Bold", FONT_BOLD_PATH))


def get_articole_dupa_tip(tip_articol):
    conn = get_connection()

    try:
        result = conn.execute(
            """
            SELECT
                Denumire,
                Tip_articol,
                Unitate_de_masura,
                Stoc_actual,
                Stoc_minim
            FROM ARTICOLE_STOC
            WHERE LOWER(Tip_articol) = LOWER(?)
            ORDER BY Denumire
            """,
            (tip_articol,)
        ).fetchdf()

        return result

    finally:
        conn.close()


def genereaza_pdf_stoc(tip_articol):
    articole = get_articole_dupa_tip(tip_articol)

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)

    width, height = A4
    y = height - 50

    # =========================
    # ANTET FIRMA
    # =========================
    pdf.setFont("DejaVuSans-Bold", 14)
    pdf.drawString(50, y, "TIMIS IULIA-MARIA SRL")
    y -= 18

    pdf.setFont("DejaVuSans", 10)
    pdf.drawString(50, y, "CUI: RO34924")
    y -= 30

    # =========================
    # TITLU RAPORT
    # =========================
    pdf.setFont("DejaVuSans-Bold", 13)
    pdf.drawString(50, y, f"RAPORT STOC - {tip_articol.upper()}")
    y -= 20

    pdf.setFont("DejaVuSans", 10)
    pdf.drawString(50, y, f"Data generării: {datetime.now().strftime('%d-%m-%Y %H:%M')}")
    y -= 25

    # =========================
    # HEADER TABEL
    # =========================
    pdf.setFont("DejaVuSans-Bold", 10)

    pdf.drawString(50, y, "Articol")
    pdf.drawString(280, y, "UM")
    pdf.drawString(330, y, "Stoc")
    pdf.drawString(410, y, "Stoc minim")
    pdf.drawString(500, y, "Status")

    y -= 10
    pdf.line(50, y, 540, y)
    y -= 18

    # =========================
    # LINII
    # =========================
    pdf.setFont("DejaVuSans", 10)

    total_articole = 0
    articole_critice = 0

    for _, row in articole.iterrows():

        if y < 80:
            pdf.showPage()
            y = height - 50

            pdf.setFont("DejaVuSans-Bold", 10)
            pdf.drawString(50, y, "Articol")
            pdf.drawString(280, y, "UM")
            pdf.drawString(330, y, "Stoc")
            pdf.drawString(410, y, "Stoc minim")
            pdf.drawString(500, y, "Status")

            y -= 10
            pdf.line(50, y, 540, y)
            y -= 18

            pdf.setFont("DejaVuSans", 10)

        articol = str(row["Denumire"])[:35]
        um = str(row["Unitate_de_masura"])
        stoc = float(row["Stoc_actual"])
        stoc_min = float(row["Stoc_minim"])

        status = "OK"
        if stoc < stoc_min:
            status = "CRITIC"
            articole_critice += 1

        pdf.drawString(50, y, articol)
        pdf.drawString(280, y, um)
        pdf.drawRightString(380, y, f"{stoc:.2f}")
        pdf.drawRightString(470, y, f"{stoc_min:.2f}")
        pdf.drawRightString(530, y, status)

        total_articole += 1
        y -= 18

    y -= 10
    pdf.line(50, y, 540, y)
    y -= 20

    # =========================
    # TOTALURI
    # =========================
    pdf.setFont("DejaVuSans-Bold", 11)

    pdf.drawString(50, y, f"Total articole: {total_articole}")
    y -= 18

    pdf.drawString(50, y, f"Articole stoc critic: {articole_critice}")

    pdf.save()
    buffer.seek(0)

    return buffer