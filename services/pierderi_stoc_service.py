from db.db_connection import get_connection


def get_all_articole_pentru_pierderi():
    conn = get_connection()
    try:
        result = conn.execute(
            """
            SELECT ID, Denumire, Tip_articol, Unitate_de_masura, Stoc_actual, Stoc_minim
            FROM ARTICOLE_STOC
            ORDER BY Denumire
            """
        ).fetchdf()
        return result
    finally:
        conn.close()


def get_all_utilizatori_pentru_pierderi():
    conn = get_connection()
    try:
        result = conn.execute(
            """
            SELECT ID, Username, Nume_complet, Rol
            FROM UTILIZATORI
            ORDER BY Username
            """
        ).fetchdf()
        return result
    finally:
        conn.close()


def get_all_pierderi_stoc():
    conn = get_connection()
    try:
        result = conn.execute(
            """
            SELECT
                P.ID,
                COALESCE(A.Denumire, '[Articol șters]') AS Articol,
                A.Unitate_de_masura AS UM,
                P.Cantitate,
                P.Motiv,
                P.Data_inregistrare,
                COALESCE(U.Username, '[Utilizator șters]') AS Username,
                U.Nume_complet,
                P.Observatii
            FROM PIERDERI_STOC P
            LEFT JOIN ARTICOLE_STOC A ON P.ID_AST = A.ID
            LEFT JOIN UTILIZATORI U ON P.ID_UTR = U.ID
            ORDER BY P.ID DESC
            """
        ).fetchdf()
        return result
    finally:
        conn.close()


def inregistreaza_pierdere_stoc(id_ast, cantitate, motiv, id_utr, observatii=None):
    conn = get_connection()

    try:
        if cantitate <= 0:
            raise ValueError("Cantitatea pierdută trebuie să fie mai mare decât 0.")

        if not motiv or not motiv.strip():
            raise ValueError("Motivul pierderii este obligatoriu.")

        motiv = motiv.strip()
        observatii = observatii.strip() if observatii and observatii.strip() else None

        conn.execute("BEGIN TRANSACTION")

        articol = conn.execute(
            """
            SELECT ID, Denumire, Unitate_de_masura, Stoc_actual
            FROM ARTICOLE_STOC
            WHERE ID = ?
            """,
            (id_ast,)
        ).fetchone()

        if articol is None:
            raise ValueError("Articolul selectat nu există.")

        utilizator = conn.execute(
            """
            SELECT ID, Username
            FROM UTILIZATORI
            WHERE ID = ?
            """,
            (id_utr,)
        ).fetchone()

        if utilizator is None:
            raise ValueError("Utilizatorul selectat nu există.")

        _, denumire_articol, um, stoc_actual = articol

        if float(cantitate) > float(stoc_actual):
            raise ValueError(
                f"Stoc insuficient pentru articolul '{denumire_articol}'. "
                f"Stoc actual: {float(stoc_actual):.2f} {um}, "
                f"cantitate cerută: {float(cantitate):.2f} {um}."
            )

        next_pierdere_id = conn.execute(
            "SELECT COALESCE(MAX(ID), 0) + 1 FROM PIERDERI_STOC"
        ).fetchone()[0]

        next_miscare_id = conn.execute(
            "SELECT COALESCE(MAX(ID), 0) + 1 FROM MISCARI_STOC"
        ).fetchone()[0]

        conn.execute(
            """
            INSERT INTO PIERDERI_STOC (
                ID, ID_AST, Cantitate, Motiv, Data_inregistrare, ID_UTR, Observatii
            )
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP, ?, ?)
            """,
            (
                next_pierdere_id,
                id_ast,
                cantitate,
                motiv,
                id_utr,
                observatii
            )
        )

        conn.execute(
            """
            UPDATE ARTICOLE_STOC
            SET Stoc_actual = Stoc_actual - ?
            WHERE ID = ?
            """,
            (cantitate, id_ast)
        )

        observatii_miscare = f"Pierdere stoc - motiv: {motiv}"
        if observatii:
            observatii_miscare += f" | {observatii}"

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
                cantitate,
                "PierdereStoc",
                next_pierdere_id,
                observatii_miscare
            )
        )

        conn.execute("COMMIT")
        return next_pierdere_id

    except Exception:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        raise

    finally:
        conn.close()