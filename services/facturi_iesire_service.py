from io import BytesIO
import io
import os
import xml.etree.ElementTree as ET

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


def format_data(valoare):
    if valoare is None:
        return "-"
    if hasattr(valoare, "date"):
        return str(valoare.date())
    return str(valoare)


def _safe_text(valoare, default=""):
    if valoare is None:
        return default
    return str(valoare).strip()


def _safe_float(valoare, default=0.0):
    try:
        if valoare is None:
            return default
        return float(valoare)
    except Exception:
        return default


def get_all_facturi_iesire():
    conn = get_connection()
    try:
        facturi = conn.execute(
            """
            SELECT
                FOE.ID,
                FOE.Nr_factura,
                FOE.Data_factura,
                FOE.Data_scadenta,
                FOE.ID_BVE,
                COALESCE(FOE.Observatii, '') AS Observatii,
                FOE.Este_anulata,
                CASE
                    WHEN CLT.Tip_client = 'PersoanaFizica'
                        THEN TRIM(COALESCE(CLT.Nume, '') || ' ' || COALESCE(CLT.Prenume, ''))
                    WHEN CLT.Tip_client = 'PersoanaJuridica'
                        THEN CLT.Denumire
                    ELSE '-'
                END AS Client
            FROM FACTURI_IESIRE FOE
            JOIN CLIENTI CLT ON FOE.ID_CLT = CLT.ID
            ORDER BY FOE.ID DESC
            """
        ).fetchdf()

        if facturi.empty:
            return facturi

        totaluri_calculate = []

        for _, factura in facturi.iterrows():
            id_factura = int(factura["ID"])
            detalii = get_detalii_factura_iesire(id_factura)

            if detalii.empty:
                totaluri_calculate.append(0.0)
            else:
                totaluri_calculate.append(round(float(detalii["Valoare_cu_TVA"].sum()), 2))

        facturi["Total_calculat"] = totaluri_calculate
        return facturi

    finally:
        conn.close()


def get_factura_iesire_by_id(id_factura):
    conn = get_connection()
    try:
        result = conn.execute(
            """
            SELECT
                FOE.ID,
                FOE.Nr_factura,
                FOE.Data_factura,
                FOE.Data_scadenta,
                FOE.ID_BVE,
                COALESCE(FOE.Observatii, '') AS Observatii,
                FOE.Este_anulata,
                CLT.ID AS ID_CLT,
                CLT.Tip_client,
                CLT.Nume,
                CLT.Prenume,
                CLT.Denumire,
                CLT.CUI,
                CLT.Adresa,
                CLT.Telefon,
                CLT.Email
            FROM FACTURI_IESIRE FOE
            JOIN CLIENTI CLT ON FOE.ID_CLT = CLT.ID
            WHERE FOE.ID = ?
            """,
            (id_factura,)
        ).fetchdf()

        return result

    finally:
        conn.close()


def get_detalii_factura_iesire(id_factura):
    conn = get_connection()
    try:
        factura_info = conn.execute(
            """
            SELECT
                FOE.Data_factura,
                FOE.ID_BVE,
                BVE.Data_ora
            FROM FACTURI_IESIRE FOE
            LEFT JOIN BONURI_VANZARE BVE ON FOE.ID_BVE = BVE.ID
            WHERE FOE.ID = ?
            """,
            (id_factura,)
        ).fetchone()

        if factura_info is None:
            return conn.execute(
                """
                SELECT
                    CAST(NULL AS INTEGER) AS ID,
                    CAST(NULL AS INTEGER) AS ID_PFT,
                    CAST(NULL AS VARCHAR) AS Produs,
                    CAST(NULL AS VARCHAR) AS Tip_produs,
                    CAST(NULL AS DOUBLE) AS Cantitate,
                    CAST(NULL AS DOUBLE) AS Pret_fara_TVA,
                    CAST(NULL AS DOUBLE) AS Pret_cu_TVA,
                    CAST(NULL AS DOUBLE) AS TVA,
                    CAST(NULL AS DOUBLE) AS Discount_linie,
                    CAST(NULL AS DOUBLE) AS Valoare_fara_TVA,
                    CAST(NULL AS DOUBLE) AS Valoare_TVA,
                    CAST(NULL AS DOUBLE) AS Valoare_cu_TVA
                WHERE 1 = 0
                """
            ).fetchdf()

        data_factura = factura_info[0]
        id_bon = factura_info[1]
        data_ora_bon = factura_info[2]

        if id_bon is None:
            raise ValueError("Factura nu are bon asociat. Modelul final cere factură generată doar din bon.")

        data_referinta_pret = data_ora_bon if data_ora_bon is not None else data_factura

        detalii = conn.execute(
            """
            SELECT
                DVE.ID,
                DVE.ID_PFT,
                PFT.Denumire_preparat AS Produs,
                PFT.Tip_produs,
                CAST(DVE.Cantitate_vanduta AS DOUBLE) AS Cantitate,
                COALESCE(DVE.Discount_linie, 0) AS Discount_linie
            FROM DETALII_VANZARE DVE
            JOIN PRODUSE_FINITE PFT ON DVE.ID_PFT = PFT.ID
            WHERE DVE.ID_BVE = ?
            ORDER BY DVE.ID
            """,
            (id_bon,)
        ).fetchdf()

        if detalii.empty:
            return detalii

        preturi_cu_tva = []
        tva_istoric_list = []

        for _, row in detalii.iterrows():
            id_pft = int(row["ID_PFT"])

            pret_cu_tva = float(
                calculeaza_pret_vanzare_produs(
                    id_pft,
                    data_referinta=data_referinta_pret,
                    conn=conn
                )
            )

            cota_tva_istoric = get_tva_istoric(
                id_pft,
                data_referinta=data_referinta_pret,
                conn=conn
            )

            preturi_cu_tva.append(pret_cu_tva)
            tva_istoric_list.append(float(cota_tva_istoric) if cota_tva_istoric is not None else 0.0)

        detalii["Cantitate"] = detalii["Cantitate"].astype(float)
        detalii["Discount_linie"] = detalii["Discount_linie"].fillna(0.0).astype(float)
        detalii["TVA"] = tva_istoric_list
        detalii["Pret_cu_TVA"] = preturi_cu_tva

        detalii["Valoare_bruta_cu_TVA"] = detalii["Cantitate"] * detalii["Pret_cu_TVA"]

        if (detalii["Discount_linie"] < 0).any():
            raise ValueError("Există poziții cu discount negativ.")

        if (detalii["Discount_linie"] > detalii["Valoare_bruta_cu_TVA"]).any():
            raise ValueError("Există poziții unde discountul pe linie depășește valoarea brută.")

        detalii["Valoare_cu_TVA"] = detalii["Valoare_bruta_cu_TVA"] - detalii["Discount_linie"]
        detalii["Valoare_fara_TVA"] = detalii.apply(
            lambda row: row["Valoare_cu_TVA"] / (1 + row["TVA"]) if row["TVA"] > 0 else row["Valoare_cu_TVA"],
            axis=1
        )
        detalii["Valoare_TVA"] = detalii["Valoare_cu_TVA"] - detalii["Valoare_fara_TVA"]
        detalii["Pret_fara_TVA"] = detalii.apply(
            lambda row: row["Pret_cu_TVA"] / (1 + row["TVA"]) if row["TVA"] > 0 else row["Pret_cu_TVA"],
            axis=1
        )

        return detalii[
            [
                "ID",
                "ID_PFT",
                "Produs",
                "Tip_produs",
                "Cantitate",
                "Pret_fara_TVA",
                "Pret_cu_TVA",
                "TVA",
                "Discount_linie",
                "Valoare_fara_TVA",
                "Valoare_TVA",
                "Valoare_cu_TVA"
            ]
        ]

    finally:
        conn.close()


def genereaza_factura_iesire_din_bon(id_bon, nr_factura, data_factura, data_scadenta, id_clt, observatii=None):
    conn = get_connection()

    try:
        bon = conn.execute(
            """
            SELECT ID, Data_ora
            FROM BONURI_VANZARE
            WHERE ID = ?
            """,
            (id_bon,)
        ).fetchone()

        if bon is None:
            raise ValueError("Bonul selectat nu există.")

        nr_factura = nr_factura.strip()
        observatii = observatii.strip() if observatii else None

        if not nr_factura:
            raise ValueError("Numărul facturii este obligatoriu.")

        if id_clt is None:
            raise ValueError("Clientul este obligatoriu.")

        exista_factura = conn.execute(
            """
            SELECT COUNT(*)
            FROM FACTURI_IESIRE
            WHERE ID_BVE = ?
            """,
            (id_bon,)
        ).fetchone()[0]

        if exista_factura > 0:
            raise ValueError("Pentru acest bon există deja o factură de ieșire.")

        exista_numar = conn.execute(
            "SELECT COUNT(*) FROM FACTURI_IESIRE WHERE Nr_factura = ?",
            (nr_factura,)
        ).fetchone()[0]

        if exista_numar > 0:
            raise ValueError("Există deja o factură de ieșire cu acest număr.")

        client_exista = conn.execute(
            "SELECT COUNT(*) FROM CLIENTI WHERE ID = ?",
            (id_clt,)
        ).fetchone()[0]

        if client_exista == 0:
            raise ValueError("Clientul selectat nu există.")

        pozitii_bon = conn.execute(
            """
            SELECT COUNT(*)
            FROM DETALII_VANZARE
            WHERE ID_BVE = ?
            """,
            (id_bon,)
        ).fetchone()[0]

        if pozitii_bon == 0:
            raise ValueError("Bonul nu are poziții și nu se poate genera factura.")

        next_factura_id = conn.execute(
            "SELECT COALESCE(MAX(ID), 0) + 1 FROM FACTURI_IESIRE"
        ).fetchone()[0]

        conn.execute(
            """
            INSERT INTO FACTURI_IESIRE (
                ID, Nr_factura, Data_factura, Data_scadenta, ID_CLT, ID_BVE, Este_anulata, Observatii
            )
            VALUES (?, ?, ?, ?, ?, ?, FALSE, ?)
            """,
            (
                next_factura_id,
                nr_factura,
                data_factura,
                data_scadenta,
                id_clt,
                id_bon,
                observatii
            )
        )

        return next_factura_id

    finally:
        conn.close()


def anuleaza_factura_iesire(id_factura):
    conn = get_connection()

    try:
        factura = conn.execute(
            """
            SELECT ID, Nr_factura, Este_anulata
            FROM FACTURI_IESIRE
            WHERE ID = ?
            """,
            (id_factura,)
        ).fetchone()

        if factura is None:
            raise ValueError("Factura selectată nu există.")

        _, _, este_anulata = factura

        if bool(este_anulata):
            raise ValueError("Factura este deja anulată.")

        conn.execute(
            """
            UPDATE FACTURI_IESIRE
            SET Este_anulata = TRUE
            WHERE ID = ?
            """,
            (id_factura,)
        )

    finally:
        conn.close()


def genereaza_pdf_factura_iesire(factura, detalii_df):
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
    y -= 30

    pdf.setFont("DejaVuSans-Bold", 16)
    pdf.drawString(50, y, "FACTURĂ DE IEȘIRE")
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

    if factura.get("Data_scadenta") is not None:
        pdf.drawString(50, y, f"Data scadenței: {format_data(factura['Data_scadenta'])}")
        y -= 18

    tip_client = factura.get("Tip_client")

    if tip_client == "PersoanaFizica":
        client_text = f"{factura.get('Nume', '')} {factura.get('Prenume', '')}".strip()
    else:
        client_text = factura.get("Denumire", "-")

    pdf.drawString(50, y, f"Client: {client_text}")
    y -= 18

    status_factura = "Da" if bool(factura.get("Este_anulata", False)) else "Nu"
    pdf.drawString(50, y, f"Anulată: {status_factura}")
    y -= 18

    if factura.get("ID_BVE") is not None:
        pdf.drawString(50, y, f"Bon asociat: {factura['ID_BVE']}")
        y -= 18

    if factura.get("CUI") is not None and str(factura.get("CUI")).strip() != "":
        pdf.drawString(50, y, f"CUI client: {factura['CUI']}")
        y -= 18

    if factura.get("Adresa") is not None and str(factura["Adresa"]).strip() != "":
        pdf.drawString(50, y, f"Adresă: {str(factura['Adresa'])[:70]}")
        y -= 18

    if factura.get("Telefon") is not None and str(factura["Telefon"]).strip() != "":
        pdf.drawString(50, y, f"Telefon: {factura['Telefon']}")
        y -= 18

    if factura.get("Email") is not None and str(factura["Email"]).strip() != "":
        pdf.drawString(50, y, f"Email: {factura['Email']}")
        y -= 18

    if factura.get("Observatii") is not None and str(factura["Observatii"]).strip() != "":
        pdf.drawString(50, y, f"Observații: {str(factura['Observatii'])[:70]}")
        y -= 18

    y -= 10

    pdf.setFont("DejaVuSans-Bold", 9)
    pdf.drawString(50, y, "Produs")
    pdf.drawString(210, y, "Cant.")
    pdf.drawString(255, y, "Preț")
    pdf.drawString(330, y, "Disc. linie")
    pdf.drawString(405, y, "TVA")
    pdf.drawString(450, y, "Val. cu TVA")

    y -= 10
    pdf.line(50, y, 550, y)
    y -= 15

    pdf.setFont("DejaVuSans", 9)

    for _, row in detalii_df.iterrows():
        if y < 80:
            pdf.showPage()
            y = height - 50

            pdf.setFont("DejaVuSans-Bold", 9)
            pdf.drawString(50, y, "Produs")
            pdf.drawString(210, y, "Cant.")
            pdf.drawString(255, y, "Preț")
            pdf.drawString(330, y, "Disc. linie")
            pdf.drawString(405, y, "TVA")
            pdf.drawString(450, y, "Val. cu TVA")
            y -= 10
            pdf.line(50, y, 550, y)
            y -= 15
            pdf.setFont("DejaVuSans", 9)

        produs = str(row["Produs"]) if row["Produs"] is not None else ""
        discount_linie = float(row["Discount_linie"]) if row["Discount_linie"] is not None else 0.0

        pdf.drawString(50, y, produs[:28])
        pdf.drawString(210, y, f"{float(row['Cantitate']):.2f}")
        pdf.drawString(255, y, f"{float(row['Pret_cu_TVA']):.2f}")
        pdf.drawString(330, y, f"{discount_linie:.2f}")
        pdf.drawString(405, y, f"{int(float(row['TVA']) * 100)}%")
        pdf.drawString(450, y, f"{float(row['Valoare_cu_TVA']):.2f}")

        y -= 16

    y -= 10
    pdf.line(50, y, 550, y)
    y -= 20

    total_discount_linii = float(detalii_df["Discount_linie"].sum()) if not detalii_df.empty else 0.0
    total_fara_tva = float(detalii_df["Valoare_fara_TVA"].sum()) if not detalii_df.empty else 0.0
    total_tva = float(detalii_df["Valoare_TVA"].sum()) if not detalii_df.empty else 0.0
    total_cu_tva = float(detalii_df["Valoare_cu_TVA"].sum()) if not detalii_df.empty else 0.0

    pdf.setFont("DejaVuSans-Bold", 11)

    if total_discount_linii > 0:
        pdf.drawString(50, y, f"Discount total linii: {total_discount_linii:.2f} lei")
        y -= 18

    pdf.drawString(50, y, f"Total fără TVA: {total_fara_tva:.2f} lei")
    y -= 18

    pdf.drawString(50, y, f"Total TVA: {total_tva:.2f} lei")
    y -= 18

    pdf.drawString(50, y, f"Total cu TVA: {total_cu_tva:.2f} lei")

    pdf.save()
    buffer.seek(0)
    return buffer


def genereaza_xml_factura_iesire(factura, detalii_df):
    root = ET.Element("Invoice", {
        "xmlns": "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2",
        "xmlns:cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
        "xmlns:cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
    })

    # Identificatori UBL / e-Factura
    ET.SubElement(root, "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}CustomizationID").text = "urn:cen.eu:en16931:2017"
    ET.SubElement(root, "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}ProfileID").text = "urn:fdc:peppol.eu:2017:poacc:billing:01:1.0"
    ET.SubElement(root, "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}ID").text = str(factura["Nr_factura"])
    ET.SubElement(root, "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}IssueDate").text = format_data(factura["Data_factura"])

    if factura.get("Data_scadenta") is not None:
        ET.SubElement(root, "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}DueDate").text = format_data(factura["Data_scadenta"])

    ET.SubElement(root, "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}InvoiceTypeCode").text = "380"
    ET.SubElement(root, "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}DocumentCurrencyCode").text = "RON"

    # Furnizor
    accounting_supplier_party = ET.SubElement(
        root,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}AccountingSupplierParty"
    )
    supplier_party = ET.SubElement(
        accounting_supplier_party,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}Party"
    )

    endpoint_id = ET.SubElement(
        supplier_party,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}EndpointID"
    )
    endpoint_id.text = "RO34924"
    endpoint_id.set("schemeID", "0208")

    supplier_name = ET.SubElement(
        supplier_party,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}PartyName"
    )
    ET.SubElement(
        supplier_name,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}Name"
    ).text = "TIMIS IULIA-MARIA SRL"

    supplier_address = ET.SubElement(
        supplier_party,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}PostalAddress"
    )
    ET.SubElement(
        supplier_address,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}StreetName"
    ).text = "Adresă demonstrativă"
    ET.SubElement(
        supplier_address,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}CityName"
    ).text = "Timișoara"
    ET.SubElement(
        supplier_address,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}PostalZone"
    ).text = "300000"

    supplier_country = ET.SubElement(
        supplier_address,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}Country"
    )
    ET.SubElement(
        supplier_country,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}IdentificationCode"
    ).text = "RO"

    supplier_tax_scheme = ET.SubElement(
        supplier_party,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}PartyTaxScheme"
    )
    ET.SubElement(
        supplier_tax_scheme,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}CompanyID"
    ).text = "RO34924"

    supplier_tax = ET.SubElement(
        supplier_tax_scheme,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}TaxScheme"
    )
    ET.SubElement(
        supplier_tax,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}ID"
    ).text = "VAT"

    supplier_legal = ET.SubElement(
        supplier_party,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}PartyLegalEntity"
    )
    ET.SubElement(
        supplier_legal,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}RegistrationName"
    ).text = "TIMIS IULIA-MARIA SRL"
    ET.SubElement(
        supplier_legal,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}CompanyID"
    ).text = "RO34924"

    # Client
    accounting_customer_party = ET.SubElement(
        root,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}AccountingCustomerParty"
    )
    customer_party = ET.SubElement(
        accounting_customer_party,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}Party"
    )

    if factura.get("Tip_client") == "PersoanaFizica":
        customer_name_value = f"{factura.get('Nume', '')} {factura.get('Prenume', '')}".strip() or "Client PF"
        customer_cui = ""
    else:
        customer_name_value = str(factura.get("Denumire", "") or "Client PJ")
        customer_cui = str(factura.get("CUI", "") or "")

    customer_name = ET.SubElement(
        customer_party,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}PartyName"
    )
    ET.SubElement(
        customer_name,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}Name"
    ).text = customer_name_value

    customer_address = ET.SubElement(
        customer_party,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}PostalAddress"
    )
    ET.SubElement(
        customer_address,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}StreetName"
    ).text = str(factura.get("Adresa", "") or "")
    ET.SubElement(
        customer_address,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}CityName"
    ).text = ""
    ET.SubElement(
        customer_address,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}PostalZone"
    ).text = ""

    customer_country = ET.SubElement(
        customer_address,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}Country"
    )
    ET.SubElement(
        customer_country,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}IdentificationCode"
    ).text = "RO"

    if customer_cui.strip() != "":
        customer_tax_scheme = ET.SubElement(
            customer_party,
            "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}PartyTaxScheme"
        )
        ET.SubElement(
            customer_tax_scheme,
            "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}CompanyID"
        ).text = customer_cui

        customer_tax = ET.SubElement(
            customer_tax_scheme,
            "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}TaxScheme"
        )
        ET.SubElement(
            customer_tax,
            "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}ID"
        ).text = "VAT"

    customer_legal = ET.SubElement(
        customer_party,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}PartyLegalEntity"
    )
    ET.SubElement(
        customer_legal,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}RegistrationName"
    ).text = customer_name_value

    if customer_cui.strip() != "":
        ET.SubElement(
            customer_legal,
            "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}CompanyID"
        ).text = customer_cui

    # PaymentMeans - demonstrativ
    payment_means = ET.SubElement(
        root,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}PaymentMeans"
    )
    ET.SubElement(
        payment_means,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}PaymentMeansCode"
    ).text = "42"

    payee_account = ET.SubElement(
        payment_means,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}PayeeFinancialAccount"
    )
    ET.SubElement(
        payee_account,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}ID"
    ).text = "RO49AAAA1B31007593840000"

    # Totaluri
    total_fara_tva = round(float(detalii_df["Valoare_fara_TVA"].sum()) if not detalii_df.empty else 0.0, 2)
    total_tva = round(float(detalii_df["Valoare_TVA"].sum()) if not detalii_df.empty else 0.0, 2)
    total_cu_tva = round(float(detalii_df["Valoare_cu_TVA"].sum()) if not detalii_df.empty else 0.0, 2)

    tax_total = ET.SubElement(
        root,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}TaxTotal"
    )
    tax_amount = ET.SubElement(
        tax_total,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}TaxAmount"
    )
    tax_amount.set("currencyID", "RON")
    tax_amount.text = f"{total_tva:.2f}"

    if not detalii_df.empty:
        tva_groups = detalii_df.groupby("TVA", dropna=False, as_index=False).agg({
            "Valoare_fara_TVA": "sum",
            "Valoare_TVA": "sum"
        })

        for _, row in tva_groups.iterrows():
            subtotal = ET.SubElement(
                tax_total,
                "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}TaxSubtotal"
            )

            taxable_amount = ET.SubElement(
                subtotal,
                "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}TaxableAmount"
            )
            taxable_amount.set("currencyID", "RON")
            taxable_amount.text = f"{float(row['Valoare_fara_TVA']):.2f}"

            tax_sub_amount = ET.SubElement(
                subtotal,
                "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}TaxAmount"
            )
            tax_sub_amount.set("currencyID", "RON")
            tax_sub_amount.text = f"{float(row['Valoare_TVA']):.2f}"

            tax_category = ET.SubElement(
                subtotal,
                "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}TaxCategory"
            )
            ET.SubElement(
                tax_category,
                "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}ID"
            ).text = "S"
            ET.SubElement(
                tax_category,
                "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}Percent"
            ).text = f"{float(row['TVA']) * 100:.2f}"

            tax_scheme = ET.SubElement(
                tax_category,
                "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}TaxScheme"
            )
            ET.SubElement(
                tax_scheme,
                "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}ID"
            ).text = "VAT"

    legal_monetary_total = ET.SubElement(
        root,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}LegalMonetaryTotal"
    )

    line_extension = ET.SubElement(
        legal_monetary_total,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}LineExtensionAmount"
    )
    line_extension.set("currencyID", "RON")
    line_extension.text = f"{total_fara_tva:.2f}"

    tax_exclusive = ET.SubElement(
        legal_monetary_total,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}TaxExclusiveAmount"
    )
    tax_exclusive.set("currencyID", "RON")
    tax_exclusive.text = f"{total_fara_tva:.2f}"

    tax_inclusive = ET.SubElement(
        legal_monetary_total,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}TaxInclusiveAmount"
    )
    tax_inclusive.set("currencyID", "RON")
    tax_inclusive.text = f"{total_cu_tva:.2f}"

    payable_amount = ET.SubElement(
        legal_monetary_total,
        "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}PayableAmount"
    )
    payable_amount.set("currencyID", "RON")
    payable_amount.text = f"{total_cu_tva:.2f}"

    # Linii factura
    for index, (_, row) in enumerate(detalii_df.iterrows(), start=1):
        invoice_line = ET.SubElement(
            root,
            "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}InvoiceLine"
        )

        ET.SubElement(
            invoice_line,
            "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}ID"
        ).text = str(index)

        invoiced_quantity = ET.SubElement(
            invoice_line,
            "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}InvoicedQuantity"
        )
        invoiced_quantity.set("unitCode", "C62")
        invoiced_quantity.text = f"{float(row['Cantitate']):.2f}"

        line_extension_amount = ET.SubElement(
            invoice_line,
            "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}LineExtensionAmount"
        )
        line_extension_amount.set("currencyID", "RON")
        line_extension_amount.text = f"{float(row['Valoare_fara_TVA']):.2f}"

        item = ET.SubElement(
            invoice_line,
            "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}Item"
        )
        ET.SubElement(
            item,
            "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}Name"
        ).text = str(row["Produs"])

        classified_tax_category = ET.SubElement(
            item,
            "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}ClassifiedTaxCategory"
        )
        ET.SubElement(
            classified_tax_category,
            "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}ID"
        ).text = "S"
        ET.SubElement(
            classified_tax_category,
            "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}Percent"
        ).text = f"{float(row['TVA']) * 100:.2f}"

        line_tax_scheme = ET.SubElement(
            classified_tax_category,
            "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}TaxScheme"
        )
        ET.SubElement(
            line_tax_scheme,
            "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}ID"
        ).text = "VAT"

        price = ET.SubElement(
            invoice_line,
            "{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}Price"
        )
        price_amount = ET.SubElement(
            price,
            "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}PriceAmount"
        )
        price_amount.set("currencyID", "RON")
        price_amount.text = f"{float(row['Pret_fara_TVA']):.2f}"

    xml_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    return io.BytesIO(xml_bytes)