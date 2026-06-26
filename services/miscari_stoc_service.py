from db.db_connection import get_connection


def get_all_miscari_stoc():
    conn = get_connection()
    print(conn.execute("PRAGMA database_list").fetchall())

    result = conn.execute(
        """
        SELECT
            MS.ID,
            COALESCE(AST.Denumire, '[Articol șters]') AS Articol,
            AST.Unitate_de_masura AS UM,
            MS.Tip_miscare,
            MS.Cantitate,
            MS.Data_miscare,
            MS.Sursa_tip,
            MS.Sursa_id,
            MS.Observatii
        FROM MISCARI_STOC MS
        LEFT JOIN ARTICOLE_STOC AST ON MS.ID_AST = AST.ID
        ORDER BY MS.Data_miscare DESC, MS.ID DESC
        """
    ).fetchdf()

    conn.close()

    return result