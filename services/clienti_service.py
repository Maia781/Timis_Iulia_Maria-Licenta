from db.db_connection import get_connection


def get_all_clienti():
    conn = get_connection()
    try:
        return conn.execute(
            """
            SELECT
                ID,
                Tip_client,
                Nume,
                Prenume,
                Denumire,
                CUI,
                Adresa,
                Telefon,
                Email
            FROM CLIENTI
            ORDER BY ID
            """
        ).fetchdf()
    finally:
        conn.close()


def adauga_client(tip_client, nume, prenume, denumire, cui, adresa, telefon, email):
    conn = get_connection()
    try:
        tip_client = tip_client.strip()
        nume = nume.strip()
        prenume = prenume.strip()
        denumire = denumire.strip()
        cui = cui.strip()
        adresa = adresa.strip()
        telefon = telefon.strip()
        email = email.strip()

        if tip_client not in ["PersoanaFizica", "PersoanaJuridica"]:
            raise ValueError("Tipul clientului este invalid.")

        if tip_client == "PersoanaFizica":
            if not nume:
                raise ValueError("Numele clientului este obligatoriu.")
            if not prenume:
                raise ValueError("Prenumele clientului este obligatoriu.")

            denumire = ""
            cui = ""

        if tip_client == "PersoanaJuridica":
            if not denumire:
                raise ValueError("Denumirea clientului este obligatorie.")
            if not cui:
                raise ValueError("CUI este obligatoriu pentru persoana juridică.")

            nume = ""
            prenume = ""

            exista = conn.execute(
                "SELECT COUNT(*) FROM CLIENTI WHERE CUI = ?",
                (cui,)
            ).fetchone()[0]

            if exista > 0:
                raise ValueError("Există deja un client cu acest CUI.")

        next_id = conn.execute(
            "SELECT COALESCE(MAX(ID), 0) + 1 FROM CLIENTI"
        ).fetchone()[0]

        conn.execute(
            """
            INSERT INTO CLIENTI (
                ID, Tip_client, Nume, Prenume, Denumire, CUI, Adresa, Telefon, Email
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (next_id, tip_client, nume, prenume, denumire, cui, adresa, telefon, email)
        )
    finally:
        conn.close()


def update_client(id_client, tip_client, nume, prenume, denumire, cui, adresa, telefon, email):
    conn = get_connection()
    try:
        tip_client = tip_client.strip()
        nume = nume.strip()
        prenume = prenume.strip()
        denumire = denumire.strip()
        cui = cui.strip()
        adresa = adresa.strip()
        telefon = telefon.strip()
        email = email.strip()

        if tip_client not in ["PersoanaFizica", "PersoanaJuridica"]:
            raise ValueError("Tipul clientului este invalid.")

        if tip_client == "PersoanaFizica":
            if not nume:
                raise ValueError("Numele clientului este obligatoriu.")
            if not prenume:
                raise ValueError("Prenumele clientului este obligatoriu.")

            denumire = ""
            cui = ""

        if tip_client == "PersoanaJuridica":
            if not denumire:
                raise ValueError("Denumirea clientului este obligatorie.")
            if not cui:
                raise ValueError("CUI este obligatoriu pentru persoana juridică.")

            nume = ""
            prenume = ""

            exista_altul = conn.execute(
                "SELECT COUNT(*) FROM CLIENTI WHERE CUI = ? AND ID <> ?",
                (cui, id_client)
            ).fetchone()[0]

            if exista_altul > 0:
                raise ValueError("Mai există deja un client cu acest CUI.")

        conn.execute(
            """
            UPDATE CLIENTI
            SET Tip_client = ?,
                Nume = ?,
                Prenume = ?,
                Denumire = ?,
                CUI = ?,
                Adresa = ?,
                Telefon = ?,
                Email = ?
            WHERE ID = ?
            """,
            (tip_client, nume, prenume, denumire, cui, adresa, telefon, email, id_client)
        )
    finally:
        conn.close()


def sterge_client(id_client):
    conn = get_connection()
    try:
        exista_facturi = conn.execute(
            "SELECT COUNT(*) FROM FACTURI_IESIRE WHERE ID_CLT = ?",
            (id_client,)
        ).fetchone()[0]

        if exista_facturi > 0:
            raise ValueError("Clientul nu poate fi șters deoarece este folosit în facturi de ieșire.")

        conn.execute(
            "DELETE FROM CLIENTI WHERE ID = ?",
            (id_client,)
        )
    finally:
        conn.close()