import re

from db.db_connection import get_connection


def valideaza_furnizor(nume, cui, adresa, telefon):
    nume = (nume or "").strip()
    cui = (cui or "").strip().upper()
    adresa = (adresa or "").strip()
    telefon = (telefon or "").strip()

    # =========================
    # VALIDARE NUME
    # =========================

    if not nume:
        raise ValueError("Numele furnizorului este obligatoriu.")

    if len(nume) < 3:
        raise ValueError(
            "Numele furnizorului trebuie să aibă minim 3 caractere."
        )

    if len(nume) > 100:
        raise ValueError(
            "Numele furnizorului este prea lung."
        )

    # =========================
    # VALIDARE CUI
    # =========================

    if not cui:
        raise ValueError("CUI-ul este obligatoriu.")

    if " " in cui:
        raise ValueError("CUI-ul nu poate conține spații.")

    if not re.fullmatch(r"(RO)?\d{2,15}", cui):
        raise ValueError(
            "CUI invalid. Exemple valide: RO12345678 sau 12345678."
        )

    # =========================
    # VALIDARE ADRESĂ
    # =========================

    if not adresa:
        raise ValueError("Adresa este obligatorie.")

    if len(adresa) < 5:
        raise ValueError(
            "Adresa trebuie să aibă minim 5 caractere."
        )

    if len(adresa) > 150:
        raise ValueError(
            "Adresa este prea lungă."
        )

    # =========================
    # VALIDARE TELEFON
    # =========================

    if not telefon:
        raise ValueError("Telefonul este obligatoriu.")

    telefon_curat = (
        telefon
        .replace(" ", "")
        .replace("-", "")
    )

    if not telefon_curat.isdigit():
        raise ValueError(
            "Telefonul trebuie să conțină doar cifre."
        )

    if len(telefon_curat) < 10:
        raise ValueError(
            "Telefonul trebuie să aibă minim 10 cifre."
        )

    if len(telefon_curat) > 15:
        raise ValueError(
            "Telefonul este prea lung."
        )

    return nume, cui, adresa, telefon_curat


def get_all_furnizori():
    conn = get_connection()

    try:
        return conn.execute(
            """
            SELECT
                ID,
                Nume,
                Cui,
                Adresa,
                Telefon
            FROM FURNIZORI
            ORDER BY ID
            """
        ).fetchdf()

    finally:
        conn.close()


def adauga_furnizor(nume, cui, adresa, telefon):
    conn = get_connection()

    try:
        # =========================
        # VALIDARE DATE
        # =========================

        nume, cui, adresa, telefon = valideaza_furnizor(
            nume,
            cui,
            adresa,
            telefon
        )

        # =========================
        # VERIFICARE DUPLICAT CUI
        # =========================

        exista = conn.execute(
            """
            SELECT COUNT(*)
            FROM FURNIZORI
            WHERE UPPER(Cui) = ?
            """,
            (cui,)
        ).fetchone()[0]

        if exista > 0:
            raise ValueError(
                "Există deja un furnizor cu acest CUI."
            )

        # =========================
        # GENERARE ID
        # =========================

        next_id = conn.execute(
            """
            SELECT COALESCE(MAX(ID), 0) + 1
            FROM FURNIZORI
            """
        ).fetchone()[0]

        # =========================
        # INSERT
        # =========================

        conn.execute(
            """
            INSERT INTO FURNIZORI (
                ID,
                Nume,
                Cui,
                Adresa,
                Telefon
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                next_id,
                nume,
                cui,
                adresa,
                telefon
            )
        )

    finally:
        conn.close()


def update_furnizor(
    id_furnizor,
    nume,
    cui,
    adresa,
    telefon
):
    conn = get_connection()

    try:
        # =========================
        # VALIDARE DATE
        # =========================

        nume, cui, adresa, telefon = valideaza_furnizor(
            nume,
            cui,
            adresa,
            telefon
        )

        # =========================
        # VERIFICARE EXISTENȚĂ
        # =========================

        exista_furnizor = conn.execute(
            """
            SELECT COUNT(*)
            FROM FURNIZORI
            WHERE ID = ?
            """,
            (id_furnizor,)
        ).fetchone()[0]

        if exista_furnizor == 0:
            raise ValueError(
                "Furnizorul selectat nu există."
            )

        # =========================
        # VERIFICARE DUPLICAT CUI
        # =========================

        exista_altul = conn.execute(
            """
            SELECT COUNT(*)
            FROM FURNIZORI
            WHERE UPPER(Cui) = ?
              AND ID <> ?
            """,
            (
                cui,
                id_furnizor
            )
        ).fetchone()[0]

        if exista_altul > 0:
            raise ValueError(
                "Mai există deja un furnizor cu acest CUI."
            )

        # =========================
        # UPDATE
        # =========================

        conn.execute(
            """
            UPDATE FURNIZORI
            SET
                Nume = ?,
                Cui = ?,
                Adresa = ?,
                Telefon = ?
            WHERE ID = ?
            """,
            (
                nume,
                cui,
                adresa,
                telefon,
                id_furnizor
            )
        )

    finally:
        conn.close()


def sterge_furnizor(id_furnizor):
    conn = get_connection()

    try:
        # =========================
        # VERIFICARE EXISTENȚĂ
        # =========================

        exista_furnizor = conn.execute(
            """
            SELECT COUNT(*)
            FROM FURNIZORI
            WHERE ID = ?
            """,
            (id_furnizor,)
        ).fetchone()[0]

        if exista_furnizor == 0:
            raise ValueError(
                "Furnizorul selectat nu există."
            )

        # =========================
        # VERIFICARE FACTURI
        # =========================

        nr_facturi = conn.execute(
            """
            SELECT COUNT(*)
            FROM FACTURI_INTRARE
            WHERE ID_FNR = ?
            """,
            (id_furnizor,)
        ).fetchone()[0]

        if nr_facturi > 0:
            raise ValueError(
                "Furnizorul nu poate fi șters deoarece are facturi de intrare asociate."
            )

        # =========================
        # DELETE
        # =========================

        conn.execute(
            """
            DELETE FROM FURNIZORI
            WHERE ID = ?
            """,
            (id_furnizor,)
        )

    finally:
        conn.close()