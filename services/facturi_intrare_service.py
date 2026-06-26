from io import BytesIO
import os

from db.db_connection import get_connection
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FONT_PATH = os.path.join(BASE_DIR, "assets", "fonts", "DejaVuSans.ttf")
FONT_BOLD_PATH = os.path.join(BASE_DIR, "assets", "fonts", "DejaVuSans-Bold.ttf")

pdfmetrics.registerFont(TTFont("DejaVuSans", FONT_PATH))
pdfmetrics.registerFont(TTFont("DejaVuSans-Bold", FONT_BOLD_PATH))


def format_data(valoare):
    if valoare is None:
        return "-"
    if hasattr(valoare, "date"):
        return str(valoare.date())
    return str(valoare)


def get_all_facturi_intrare():
    conn = get_connection()
    try:
        facturi = conn.execute(
            """
            SELECT
                FIE.ID,
                FIE.Nr_factura,
                FIE.Data_factura,
                FIE.Data_receptie,
                FNR.Nume AS Furnizor,
                COALESCE(FIE.Discount_total, 0) AS Discount_total,
                FIE.Este_anulata
            FROM FACTURI_INTRARE FIE
            JOIN FURNIZORI FNR ON FIE.ID_FNR = FNR.ID
            ORDER BY FIE.ID DESC
            """
        ).fetchdf()

        if facturi.empty:
            return facturi

        totaluri_calculate = []

        for _, factura in facturi.iterrows():
            id_factura = int(factura["ID"])
            discount_total = float(factura["Discount_total"]) if factura["Discount_total"] is not None else 0.0

            detalii = conn.execute(
                """
                SELECT
                    DFA.Cantitate_receptionata,
                    AST.Pret_achizitie,
                    CTE.Cota_TVA,
                    COALESCE(DFA.Discount_linie, 0) AS Discount_linie
                FROM DETALII_FACTURA DFA
                JOIN ARTICOLE_STOC AST ON DFA.ID_AST = AST.ID
                LEFT JOIN CATEGORII CTE ON AST.ID_CTE = CTE.ID
                WHERE DFA.ID_FIE = ?
                """,
                (id_factura,)
            ).fetchdf()

            if detalii.empty:
                totaluri_calculate.append(0.0)
                continue

            detalii["Cantitate_receptionata"] = detalii["Cantitate_receptionata"].astype(float)
            detalii["Pret_achizitie"] = detalii["Pret_achizitie"].astype(float)
            detalii["Cota_TVA"] = detalii["Cota_TVA"].fillna(0.0).astype(float)
            detalii["Discount_linie"] = detalii["Discount_linie"].fillna(0.0).astype(float)

            detalii["Valoare_bruta"] = detalii["Cantitate_receptionata"] * detalii["Pret_achizitie"]
            detalii["Valoare_dupa_discount_linie"] = (
                detalii["Valoare_bruta"] - detalii["Discount_linie"]
            ).clip(lower=0.0)

            baza_dupa_discount_linii = float(detalii["Valoare_dupa_discount_linie"].sum())

            if baza_dupa_discount_linii > 0 and discount_total > 0:
                factor_discount_total = max(
                    (baza_dupa_discount_linii - discount_total) / baza_dupa_discount_linii,
                    0.0
                )
            else:
                factor_discount_total = 1.0

            detalii["Valoare_fara_tva_finala"] = detalii["Valoare_dupa_discount_linie"] * factor_discount_total
            detalii["Valoare_tva"] = detalii["Valoare_fara_tva_finala"] * detalii["Cota_TVA"]
            detalii["Valoare_cu_tva"] = detalii["Valoare_fara_tva_finala"] + detalii["Valoare_tva"]

            total_factura = float(detalii["Valoare_cu_tva"].sum())
            totaluri_calculate.append(round(total_factura, 2))

        facturi["Total_calculat"] = totaluri_calculate

        return facturi
    finally:
        conn.close()


def get_factura_intrare_by_id(id_factura):
    conn = get_connection()
    try:
        result = conn.execute(
            """
            SELECT
                FIE.ID,
                FIE.Nr_factura,
                FIE.Data_factura,
                FIE.Data_receptie,
                FNR.Nume AS Furnizor,
                FNR.Cui,
                FNR.Adresa,
                FNR.Telefon,
                COALESCE(FIE.Discount_total, 0) AS Discount_total,
                FIE.Este_anulata
            FROM FACTURI_INTRARE FIE
            JOIN FURNIZORI FNR ON FIE.ID_FNR = FNR.ID
            WHERE FIE.ID = ?
            """,
            (id_factura,)
        ).fetchdf()

        return result
    finally:
        conn.close()


def get_detalii_factura_intrare(id_factura):
    conn = get_connection()
    try:
        factura = conn.execute(
            """
            SELECT COALESCE(Discount_total, 0)
            FROM FACTURI_INTRARE
            WHERE ID = ?
            """,
            (id_factura,)
        ).fetchone()

        discount_total = float(factura[0]) if factura else 0.0

        detalii = conn.execute(
            """
            SELECT
                DFA.ID,
                AST.ID AS ID_AST,
                AST.Denumire AS Articol,
                AST.Unitate_de_masura AS UM,
                DFA.Cantitate_receptionata AS Cantitate,
                AST.Pret_achizitie AS Pret_fara_TVA,
                CTE.Cota_TVA AS TVA,
                COALESCE(DFA.Discount_linie, 0) AS Discount_linie
            FROM DETALII_FACTURA DFA
            JOIN ARTICOLE_STOC AST ON DFA.ID_AST = AST.ID
            LEFT JOIN CATEGORII CTE ON AST.ID_CTE = CTE.ID
            WHERE DFA.ID_FIE = ?
            ORDER BY DFA.ID
            """,
            (id_factura,)
        ).fetchdf()

        if detalii.empty:
            return detalii

        detalii["Cantitate"] = detalii["Cantitate"].astype(float)
        detalii["Pret_fara_TVA"] = detalii["Pret_fara_TVA"].astype(float)
        detalii["TVA"] = detalii["TVA"].fillna(0.0).astype(float)
        detalii["Discount_linie"] = detalii["Discount_linie"].fillna(0.0).astype(float)

        detalii["Valoare_bruta_fara_TVA"] = detalii["Cantitate"] * detalii["Pret_fara_TVA"]
        detalii["Valoare_dupa_discount_linie"] = (
            detalii["Valoare_bruta_fara_TVA"] - detalii["Discount_linie"]
        ).clip(lower=0.0)

        baza_dupa_discount_linii = float(detalii["Valoare_dupa_discount_linie"].sum())

        if baza_dupa_discount_linii > 0 and discount_total > 0:
            factor_discount_total = max(
                (baza_dupa_discount_linii - discount_total) / baza_dupa_discount_linii,
                0.0
            )
        else:
            factor_discount_total = 1.0

        detalii["Valoare_fara_TVA"] = detalii["Valoare_dupa_discount_linie"] * factor_discount_total
        detalii["Valoare_TVA"] = detalii["Valoare_fara_TVA"] * detalii["TVA"]
        detalii["Valoare_cu_TVA"] = detalii["Valoare_fara_TVA"] + detalii["Valoare_TVA"]

        detalii["Discount_total_alocat"] = (
            detalii["Valoare_dupa_discount_linie"] - detalii["Valoare_fara_TVA"]
        ).clip(lower=0.0)

        return detalii[
            [
                "ID",
                "ID_AST",
                "Articol",
                "UM",
                "Cantitate",
                "Pret_fara_TVA",
                "TVA",
                "Discount_linie",
                "Discount_total_alocat",
                "Valoare_fara_TVA",
                "Valoare_TVA",
                "Valoare_cu_TVA"
            ]
        ]
    finally:
        conn.close()


def anuleaza_factura_intrare(id_factura):
    conn = get_connection()

    try:
        factura = conn.execute(
            """
            SELECT ID, Nr_factura, Este_anulata
            FROM FACTURI_INTRARE
            WHERE ID = ?
            """,
            (id_factura,)
        ).fetchone()

        if factura is None:
            raise ValueError("Factura selectată nu există.")

        _, nr_factura, este_anulata = factura

        if bool(este_anulata):
            raise ValueError("Factura este deja anulată.")

        pozitii = conn.execute(
            """
            SELECT
                DFA.ID_AST,
                AST.Denumire,
                DFA.Cantitate_receptionata,
                AST.Stoc_actual
            FROM DETALII_FACTURA DFA
            JOIN ARTICOLE_STOC AST ON DFA.ID_AST = AST.ID
            WHERE DFA.ID_FIE = ?
            """,
            (id_factura,)
        ).fetchall()

        if len(pozitii) == 0:
            raise ValueError("Factura nu are poziții și nu poate fi anulată.")

        for id_ast, denumire_ast, cantitate_receptionata, stoc_actual in pozitii:
            cantitate_receptionata = float(cantitate_receptionata)
            stoc_actual = float(stoc_actual)

            if cantitate_receptionata > stoc_actual:
                raise ValueError(
                    f"Factura nu poate fi anulată deoarece articolul '{denumire_ast}' "
                    f"nu mai are suficient stoc. Stoc actual: {stoc_actual:.2f}, "
                    f"de scăzut: {cantitate_receptionata:.2f}."
                )

        next_miscare_id = conn.execute(
            "SELECT COALESCE(MAX(ID), 0) + 1 FROM MISCARI_STOC"
        ).fetchone()[0]

        for id_ast, _, cantitate_receptionata, _ in pozitii:
            cantitate_receptionata = float(cantitate_receptionata)

            conn.execute(
                """
                UPDATE ARTICOLE_STOC
                SET Stoc_actual = Stoc_actual - ?
                WHERE ID = ?
                """,
                (cantitate_receptionata, id_ast)
            )

            conn.execute(
                """
                INSERT INTO MISCARI_STOC (
                    ID, ID_AST, Tip_miscare, Cantitate, Data_miscare, Sursa_tip, Sursa_id, Observatii
                )
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP, ?, ?, ?)
                """,
                (
                    next_miscare_id,
                    id_ast,
                    "Iesire",
                    cantitate_receptionata,
                    "AnulareFacturaIntrare",
                    id_factura,
                    f"Anulare factură intrare nr. {nr_factura}"
                )
            )

            next_miscare_id += 1

        conn.execute(
            """
            UPDATE FACTURI_INTRARE
            SET Este_anulata = TRUE
            WHERE ID = ?
            """,
            (id_factura,)
        )

    finally:
        conn.close()


def genereaza_pdf_factura_intrare(factura, detalii_df):
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)

    width, height = A4
    y = height - 50

    nume_firma = "TIMIS IULIA-MARIA SRL"
    cui_firma = "RO34924"

    pdf.setFont("DejaVuSans-Bold", 12)
    pdf.drawString(50, y, nume_firma)
    y -= 15

    pdf.setFont("DejaVuSans", 10)
    pdf.drawString(50, y, f"CUI: {cui_firma}")
    y -= 25

    pdf.setFont("DejaVuSans-Bold", 16)
    pdf.drawString(50, y, "NOTĂ DE RECEPȚIE")
    y -= 25

    if bool(factura.get("Este_anulata", False)):
        pdf.setFont("DejaVuSans-Bold", 14)
        pdf.drawString(50, y, "FACTURĂ ANULATĂ")
        y -= 25
    else:
        y -= 5

    pdf.setFont("DejaVuSans", 11)

    pdf.drawString(50, y, f"ID factură: {factura['ID']}")
    y -= 18

    pdf.drawString(50, y, f"Nr factură: {factura['Nr_factura']}")
    y -= 18

    pdf.drawString(50, y, f"Data factură: {format_data(factura['Data_factura'])}")
    y -= 18

    pdf.drawString(50, y, f"Data recepției: {format_data(factura['Data_receptie'])}")
    y -= 18

    pdf.drawString(50, y, f"Furnizor: {factura['Furnizor']}")
    y -= 18

    status_factura = "Da" if bool(factura.get("Este_anulata", False)) else "Nu"
    pdf.drawString(50, y, f"Anulată: {status_factura}")
    y -= 18

    discount_total_factura = float(factura.get("Discount_total", 0) or 0)
    total_discount_linii = float(detalii_df["Discount_linie"].sum()) if not detalii_df.empty else 0.0
    total_discount_total_alocat = float(detalii_df["Discount_total_alocat"].sum()) if not detalii_df.empty else 0.0
    exista_discount = (total_discount_linii > 0) or (total_discount_total_alocat > 0) or (discount_total_factura > 0)

    if discount_total_factura > 0 and not detalii_df.empty:
        baza_dupa_discount_linii = float(
            (detalii_df["Valoare_fara_TVA"] + detalii_df["Discount_total_alocat"]).sum()
        )

        if baza_dupa_discount_linii > 0:
            discount_total_procent = (discount_total_factura / baza_dupa_discount_linii) * 100
        else:
            discount_total_procent = 0.0

        pdf.drawString(
            50,
            y,
            f"Discount total factură: {discount_total_procent:.2f}% ({discount_total_factura:.2f} lei)"
        )
        y -= 18

    if factura.get("Cui") is not None:
        pdf.drawString(50, y, f"CUI furnizor: {factura['Cui']}")
        y -= 18

    if factura.get("Adresa") is not None and str(factura["Adresa"]).strip() != "":
        pdf.drawString(50, y, f"Adresă: {str(factura['Adresa'])[:70]}")
        y -= 18

    if factura.get("Telefon") is not None and str(factura["Telefon"]).strip() != "":
        pdf.drawString(50, y, f"Telefon: {factura['Telefon']}")
        y -= 18

    y -= 10

    pdf.setFont("DejaVuSans-Bold", 9)
    pdf.drawString(50, y, "Articol")
    pdf.drawString(200, y, "Cant.")
    pdf.drawString(240, y, "UM")
    pdf.drawString(270, y, "Preț")

    if exista_discount:
        pdf.drawString(330, y, "Disc. linie")
        pdf.drawString(400, y, "TVA")
        pdf.drawString(450, y, "Val. cu TVA")
    else:
        pdf.drawString(360, y, "TVA")
        pdf.drawString(430, y, "Val. cu TVA")

    y -= 10
    pdf.line(50, y, 550, y)
    y -= 15

    pdf.setFont("DejaVuSans", 9)

    for _, row in detalii_df.iterrows():
        if y < 80:
            pdf.showPage()
            y = height - 50

            pdf.setFont("DejaVuSans-Bold", 9)
            pdf.drawString(50, y, "Articol")
            pdf.drawString(200, y, "Cant.")
            pdf.drawString(240, y, "UM")
            pdf.drawString(270, y, "Preț")

            if exista_discount:
                pdf.drawString(330, y, "Disc. linie")
                pdf.drawString(400, y, "TVA")
                pdf.drawString(450, y, "Val. cu TVA")
            else:
                pdf.drawString(360, y, "TVA")
                pdf.drawString(430, y, "Val. cu TVA")

            y -= 10
            pdf.line(50, y, 550, y)
            y -= 15
            pdf.setFont("DejaVuSans", 9)

        articol = str(row["Articol"]) if row["Articol"] is not None else ""
        um = str(row["UM"]) if row["UM"] is not None else ""
        discount_linie = float(row["Discount_linie"]) if row["Discount_linie"] is not None else 0.0

        pdf.drawString(50, y, articol[:24])
        pdf.drawString(200, y, f"{float(row['Cantitate']):.2f}")
        pdf.drawString(240, y, um)
        pdf.drawString(270, y, f"{float(row['Pret_fara_TVA']):.2f}")

        if exista_discount:
            pdf.drawString(330, y, f"{discount_linie:.2f}")
            pdf.drawString(400, y, f"{int(float(row['TVA']) * 100)}%")
            pdf.drawString(450, y, f"{float(row['Valoare_cu_TVA']):.2f}")
        else:
            pdf.drawString(360, y, f"{int(float(row['TVA']) * 100)}%")
            pdf.drawString(430, y, f"{float(row['Valoare_cu_TVA']):.2f}")

        y -= 16

    y -= 10
    pdf.line(50, y, 550, y)
    y -= 20

    total_fara_tva = float(detalii_df["Valoare_fara_TVA"].sum()) if not detalii_df.empty else 0.0
    total_tva = float(detalii_df["Valoare_TVA"].sum()) if not detalii_df.empty else 0.0
    total_cu_tva = float(detalii_df["Valoare_cu_TVA"].sum()) if not detalii_df.empty else 0.0

    pdf.setFont("DejaVuSans-Bold", 11)

    if total_discount_linii > 0:
        pdf.drawString(50, y, f"Discount total linii: {total_discount_linii:.2f} lei")
        y -= 18

    if total_discount_total_alocat > 0:
        pdf.drawString(50, y, f"Discount total factură: {total_discount_total_alocat:.2f} lei")
        y -= 18

    pdf.drawString(50, y, f"Total fără TVA: {total_fara_tva:.2f} lei")
    y -= 18

    pdf.drawString(50, y, f"Total TVA: {total_tva:.2f} lei")
    y -= 18

    pdf.drawString(50, y, f"Total cu TVA: {total_cu_tva:.2f} lei")

    y -= 40

    pdf.setFont("DejaVuSans", 10)
    pdf.drawString(50, y, "Întocmit de:")
    pdf.drawString(250, y, "Recepționat de:")

    y -= 25
    pdf.drawString(50, y, "_____________________")
    pdf.drawString(250, y, "_____________________")

    pdf.save()
    buffer.seek(0)
    return buffer