import io
import os
import pandas as pd
from db.db_connection import get_connection
from services.produse_service import calculeaza_pret_vanzare_produs, get_tva_istoric
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FONT_PATH = os.path.join(BASE_DIR, "assets", "fonts", "DejaVuSans.ttf")
FONT_BOLD_PATH = os.path.join(BASE_DIR, "assets", "fonts", "DejaVuSans-Bold.ttf")

pdfmetrics.registerFont(TTFont("DejaVuSans", FONT_PATH))
pdfmetrics.registerFont(TTFont("DejaVuSans-Bold", FONT_BOLD_PATH))


def get_all_bonuri_vanzare():
    conn = get_connection()
    try:
        bonuri = conn.execute(
            """
            SELECT
                B.ID,
                B.Data_ora,
                U.Username,
                U.Nume_complet,
                B.Metoda_plata
            FROM BONURI_VANZARE B
            JOIN UTILIZATORI U ON B.ID_UTR = U.ID
            ORDER BY B.ID DESC
            """
        ).fetchdf()

        if bonuri.empty:
            return bonuri

        totaluri = []

        for _, bon in bonuri.iterrows():
            id_bon = int(bon["ID"])
            detalii = get_detalii_bon_vanzare(id_bon)

            if detalii.empty:
                totaluri.append(0.0)
            else:
                totaluri.append(round(float(detalii["Valoare"].sum()), 2))

        bonuri["Total_calculat"] = totaluri
        return bonuri

    finally:
        conn.close()


def get_bon_vanzare_by_id(id_bon):
    conn = get_connection()
    try:
        result = conn.execute(
            """
            SELECT
                B.ID,
                B.Data_ora,
                B.Metoda_plata,
                U.ID AS ID_UTR,
                U.Username,
                U.Nume_complet,
                U.Rol
            FROM BONURI_VANZARE B
            JOIN UTILIZATORI U ON B.ID_UTR = U.ID
            WHERE B.ID = ?
            """,
            (id_bon,)
        ).fetchdf()

        if result.empty:
            return None

        bon = result.iloc[0].copy()
        detalii = get_detalii_bon_vanzare(id_bon)

        if detalii.empty:
            bon["Total_calculat"] = 0.0
        else:
            bon["Total_calculat"] = round(float(detalii["Valoare"].sum()), 2)

        return bon
    finally:
        conn.close()


def get_detalii_bon_vanzare(id_bon):
    conn = get_connection()
    try:
        bon_info = conn.execute(
            """
            SELECT Data_ora
            FROM BONURI_VANZARE
            WHERE ID = ?
            """,
            (id_bon,)
        ).fetchone()

        if bon_info is None:
            return pd.DataFrame()

        data_ora_bon = bon_info[0]

        result = conn.execute(
            """
            SELECT
                DV.ID,
                DV.ID_PFT,
                P.Denumire_preparat,
                P.Tip_produs,
                P.ID_CTE,
                C.Denumire AS Categorie,
                C.Cota_TVA,
                DV.Cantitate_vanduta,
                COALESCE(DV.Discount_linie, 0) AS Discount_linie
            FROM DETALII_VANZARE DV
            JOIN PRODUSE_FINITE P ON DV.ID_PFT = P.ID
            LEFT JOIN CATEGORII C ON P.ID_CTE = C.ID
            WHERE DV.ID_BVE = ?
            ORDER BY DV.ID
            """,
            (id_bon,)
        ).fetchdf()

        if result.empty:
            return result

        preturi_calculate = []
        valori = []
        valori_fara_tva = []
        valori_tva = []

        for _, row in result.iterrows():
            id_pft = int(row["ID_PFT"])
            cantitate = float(row["Cantitate_vanduta"])
            discount_linie = float(row["Discount_linie"]) if pd.notna(row["Discount_linie"]) else 0.0
            cota_tva_istoric = get_tva_istoric(id_pft, data_referinta=data_ora_bon, conn=conn)
            cota_tva = float(cota_tva_istoric) if cota_tva_istoric is not None else (
                float(row["Cota_TVA"]) if pd.notna(row["Cota_TVA"]) else 0.0
            )

            pret_vanzare = float(
                calculeaza_pret_vanzare_produs(
                    id_pft,
                    data_referinta=data_ora_bon,
                    conn=conn
                )
            )

            valoare_initiala = cantitate * pret_vanzare
            valoare_finala = max(valoare_initiala - discount_linie, 0.0)

            valoare_fara_tva = valoare_finala / (1 + cota_tva) if cota_tva > 0 else valoare_finala
            valoare_tva = valoare_finala - valoare_fara_tva

            preturi_calculate.append(round(pret_vanzare, 2))
            valori.append(round(valoare_finala, 2))
            valori_fara_tva.append(round(valoare_fara_tva, 2))
            valori_tva.append(round(valoare_tva, 2))

        result["Pret_vanzare_calculat"] = preturi_calculate
        result["Valoare"] = valori
        result["Valoare_fara_TVA"] = valori_fara_tva
        result["Valoare_TVA"] = valori_tva

        return result

    finally:
        conn.close()


def genereaza_pdf_bon_vanzare(id_bon):
    bon = get_bon_vanzare_by_id(id_bon)
    detalii = get_detalii_bon_vanzare(id_bon)

    if bon is None:
        return None

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    y = height - 50

    pdf.setFont("DejaVuSans-Bold", 14)
    pdf.drawString(50, y, "TIMIS IULIA-MARIA SRL")
    y -= 18

    pdf.setFont("DejaVuSans", 10)
    pdf.drawString(50, y, "CUI: RO34924")
    y -= 30

    pdf.setFont("DejaVuSans-Bold", 13)
    pdf.drawString(50, y, f"BON DE VÂNZARE #{bon['ID']}")
    y -= 25

    pdf.setFont("DejaVuSans", 10)
    pdf.drawString(50, y, f"Data/Ora: {str(bon['Data_ora'])}")
    y -= 16
    pdf.drawString(50, y, f"Utilizator: {bon['Username']} - {bon['Nume_complet']}")
    y -= 16
    pdf.drawString(50, y, f"Metodă plată: {bon['Metoda_plata']}")
    y -= 25

    exista_discount = False
    if not detalii.empty and "Discount_linie" in detalii.columns:
        exista_discount = any(float(x) > 0 for x in detalii["Discount_linie"])

    pdf.setFont("DejaVuSans-Bold", 10)
    pdf.drawString(50, y, "Produs")
    pdf.drawString(255, y, "Cant.")
    pdf.drawString(320, y, "Preț")

    if exista_discount:
        pdf.drawString(390, y, "Disc.")
        pdf.drawString(465, y, "Valoare")
    else:
        pdf.drawString(430, y, "Valoare")

    y -= 10

    pdf.line(50, y, 540, y)
    y -= 18

    pdf.setFont("DejaVuSans", 10)

    for _, row in detalii.iterrows():
        produs = str(row["Denumire_preparat"])[:32]
        cantitate = f"{float(row['Cantitate_vanduta']):.2f}"
        pret = f"{float(row['Pret_vanzare_calculat']):.2f}"
        valoare = f"{float(row['Valoare']):.2f}"

        pdf.drawString(50, y, produs)
        pdf.drawRightString(295, y, cantitate)
        pdf.drawRightString(375, y, pret)

        if exista_discount:
            discount = f"{float(row['Discount_linie']):.2f}" if float(row["Discount_linie"]) > 0 else "-"
            pdf.drawRightString(445, y, discount)
            pdf.drawRightString(525, y, valoare)
        else:
            pdf.drawRightString(525, y, valoare)

        y -= 18

        if y < 100:
            pdf.showPage()
            y = height - 50

            pdf.setFont("DejaVuSans-Bold", 10)
            pdf.drawString(50, y, "Produs")
            pdf.drawString(255, y, "Cant.")
            pdf.drawString(320, y, "Preț")

            if exista_discount:
                pdf.drawString(390, y, "Disc.")
                pdf.drawString(465, y, "Valoare")
            else:
                pdf.drawString(430, y, "Valoare")

            y -= 10

            pdf.line(50, y, 540, y)
            y -= 18

            pdf.setFont("DejaVuSans", 10)

    y -= 10
    pdf.line(50, y, 540, y)
    y -= 22

    total_discount = 0.0
    total_tva = 0.0

    if not detalii.empty:
        total_discount = float(detalii["Discount_linie"].sum())
        total_tva = float(detalii["Valoare_TVA"].sum()) if "Valoare_TVA" in detalii.columns else 0.0

    pdf.setFont("DejaVuSans-Bold", 12)

    if total_discount > 0:
        pdf.drawString(50, y, f"Discount total: {total_discount:.2f} lei")
        y -= 18

    if total_tva > 0:
        pdf.drawString(50, y, f"TVA total: {total_tva:.2f} lei")
        y -= 18

    pdf.drawString(50, y, f"TOTAL BON: {float(bon['Total_calculat']):.2f} lei")

    pdf.save()
    buffer.seek(0)
    return buffer