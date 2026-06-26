from db.db_connection import get_connection
from services.produse_service import actualizeaza_istoric_pret


def get_produse_pentru_retetar():
    conn = get_connection()
    try:
        result = conn.execute(
            """
            SELECT ID, Denumire_preparat, Tip_produs
            FROM PRODUSE_FINITE
            WHERE Tip_produs IN ('PreparatFinal', 'Subpreparat')
            ORDER BY Denumire_preparat
            """
        ).fetchdf()

        return result
    finally:
        conn.close()


def get_articole_stoc():
    conn = get_connection()
    try:
        result = conn.execute(
            """
            SELECT ID, Denumire, Unitate_de_masura, Pret_achizitie
            FROM ARTICOLE_STOC
            ORDER BY Denumire
            """
        ).fetchdf()

        return result
    finally:
        conn.close()


def get_subpreparate():
    conn = get_connection()
    try:
        result = conn.execute(
            """
            SELECT ID, Denumire_preparat
            FROM PRODUSE_FINITE
            WHERE Tip_produs = 'Subpreparat'
            ORDER BY Denumire_preparat
            """
        ).fetchdf()

        return result
    finally:
        conn.close()


def get_retetar_complet():
    conn = get_connection()
    try:
        result = conn.execute(
            """
            SELECT
                RTR.ID,
                RTR.ID_PFT,
                PFT.Denumire_preparat AS Produs,
                CASE
                    WHEN RTR.ID_AST IS NOT NULL THEN AST.Denumire
                    WHEN RTR.ID_PFT_COMPONENTA IS NOT NULL THEN PFTC.Denumire_preparat
                END AS Componenta,
                CASE
                    WHEN RTR.ID_AST IS NOT NULL THEN 'ArticolStoc'
                    WHEN RTR.ID_PFT_COMPONENTA IS NOT NULL THEN 'Subpreparat'
                END AS Tip_Componenta,
                AST.Unitate_de_masura AS UM,
                RTR.Cantitate_necesara AS Cantitate,
                RTR.Tip_prelucrare,
                RTR.Adaos_procesare,
                RTR.ID_AST,
                RTR.ID_PFT_COMPONENTA
            FROM RETETAR RTR
            JOIN PRODUSE_FINITE PFT ON RTR.ID_PFT = PFT.ID
            LEFT JOIN ARTICOLE_STOC AST ON RTR.ID_AST = AST.ID
            LEFT JOIN PRODUSE_FINITE PFTC ON RTR.ID_PFT_COMPONENTA = PFTC.ID
            ORDER BY PFT.Denumire_preparat, Componenta
            """
        ).fetchdf()

        return result
    finally:
        conn.close()


def _get_produse_parinte(id_pft_componenta, conn):
    rezultate = conn.execute(
        """
        SELECT DISTINCT ID_PFT
        FROM RETETAR
        WHERE ID_PFT_COMPONENTA = ?
        """,
        (id_pft_componenta,)
    ).fetchall()

    return [int(row[0]) for row in rezultate]


def _get_toate_produsele_dependente(id_produs_baza, conn, vizitate=None):
    if vizitate is None:
        vizitate = set()

    if id_produs_baza in vizitate:
        return set()

    vizitate.add(id_produs_baza)
    rezultate = {id_produs_baza}

    parinti = _get_produse_parinte(id_produs_baza, conn)

    for id_parinte in parinti:
        rezultate.update(_get_toate_produsele_dependente(id_parinte, conn, vizitate))

    return rezultate


def _actualizeaza_istoric_pentru_produs_si_dependente(id_produs, conn):
    produse_afectate = _get_toate_produsele_dependente(id_produs, conn)

    for id_pft in produse_afectate:
        actualizeaza_istoric_pret(id_pft, conn=conn)


def adauga_pozitie_retetar(
    id_pft,
    cantitate_necesara,
    id_ast=None,
    id_pft_componenta=None,
    tip_prelucrare=None,
    adaos_procesare=0.0
):
    conn = get_connection()

    try:
        if (id_ast is None and id_pft_componenta is None) or (id_ast is not None and id_pft_componenta is not None):
            raise ValueError("Trebuie selectat fie un articol de stoc, fie un subpreparat.")

        if id_pft_componenta is not None and id_pft == id_pft_componenta:
            raise ValueError("Un produs nu se poate conține pe el însuși în rețetă.")

        if float(cantitate_necesara) <= 0:
            raise ValueError("Cantitatea necesară trebuie să fie mai mare decât 0.")

        if float(adaos_procesare) < 0:
            raise ValueError("Adaosul de procesare nu poate fi negativ.")

        tip_prelucrare = (tip_prelucrare or "").strip() or None

        if id_ast is not None:
            exista = conn.execute(
                """
                SELECT COUNT(*)
                FROM RETETAR
                WHERE ID_PFT = ? AND ID_AST = ?
                """,
                (id_pft, id_ast)
            ).fetchone()[0]
        else:
            exista = conn.execute(
                """
                SELECT COUNT(*)
                FROM RETETAR
                WHERE ID_PFT = ? AND ID_PFT_COMPONENTA = ?
                """,
                (id_pft, id_pft_componenta)
            ).fetchone()[0]

        if exista > 0:
            raise ValueError("Componenta există deja în rețeta acestui produs.")

        next_id = conn.execute(
            "SELECT COALESCE(MAX(ID), 0) + 1 FROM RETETAR"
        ).fetchone()[0]

        conn.execute(
            """
            INSERT INTO RETETAR (
                ID, ID_PFT, ID_AST, ID_PFT_COMPONENTA, Cantitate_necesara, Tip_prelucrare, Adaos_procesare
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                next_id,
                id_pft,
                id_ast,
                id_pft_componenta,
                float(cantitate_necesara),
                tip_prelucrare,
                float(adaos_procesare)
            )
        )

        _actualizeaza_istoric_pentru_produs_si_dependente(id_pft, conn)

    finally:
        conn.close()


def update_pozitie_retetar(
    id_retetar,
    id_pft,
    cantitate_necesara,
    id_ast=None,
    id_pft_componenta=None,
    tip_prelucrare=None,
    adaos_procesare=0.0
):
    conn = get_connection()

    try:
        pozitie_veche = conn.execute(
            """
            SELECT ID_PFT
            FROM RETETAR
            WHERE ID = ?
            """,
            (id_retetar,)
        ).fetchone()

        if (id_ast is None and id_pft_componenta is None) or (id_ast is not None and id_pft_componenta is not None):
            raise ValueError("Trebuie selectat fie un articol de stoc, fie un subpreparat.")

        if id_pft_componenta is not None and id_pft == id_pft_componenta:
            raise ValueError("Un produs nu se poate conține pe el însuși în rețetă.")

        if float(cantitate_necesara) <= 0:
            raise ValueError("Cantitatea necesară trebuie să fie mai mare decât 0.")

        if float(adaos_procesare) < 0:
            raise ValueError("Adaosul de procesare nu poate fi negativ.")

        tip_prelucrare = (tip_prelucrare or "").strip() or None

        if id_ast is not None:
            exista = conn.execute(
                """
                SELECT COUNT(*)
                FROM RETETAR
                WHERE ID_PFT = ? AND ID_AST = ? AND ID != ?
                """,
                (id_pft, id_ast, id_retetar)
            ).fetchone()[0]
        else:
            exista = conn.execute(
                """
                SELECT COUNT(*)
                FROM RETETAR
                WHERE ID_PFT = ? AND ID_PFT_COMPONENTA = ? AND ID != ?
                """,
                (id_pft, id_pft_componenta, id_retetar)
            ).fetchone()[0]

        if exista > 0:
            raise ValueError("Componenta există deja în rețeta acestui produs.")

        conn.execute(
            """
            UPDATE RETETAR
            SET ID_PFT = ?,
                ID_AST = ?,
                ID_PFT_COMPONENTA = ?,
                Cantitate_necesara = ?,
                Tip_prelucrare = ?,
                Adaos_procesare = ?
            WHERE ID = ?
            """,
            (
                id_pft,
                id_ast,
                id_pft_componenta,
                float(cantitate_necesara),
                tip_prelucrare,
                float(adaos_procesare),
                id_retetar
            )
        )

        produse_de_actualizat = set()

        if pozitie_veche is not None:
            produse_de_actualizat.update(
                _get_toate_produsele_dependente(int(pozitie_veche[0]), conn)
            )

        produse_de_actualizat.update(
            _get_toate_produsele_dependente(int(id_pft), conn)
        )

        for id_produs_afectat in produse_de_actualizat:
            actualizeaza_istoric_pret(id_produs_afectat, conn=conn)

    finally:
        conn.close()


def sterge_pozitie_retetar(id_retetar):
    conn = get_connection()
    try:
        pozitie = conn.execute(
            """
            SELECT ID_PFT
            FROM RETETAR
            WHERE ID = ?
            """,
            (id_retetar,)
        ).fetchone()

        conn.execute(
            "DELETE FROM RETETAR WHERE ID = ?",
            (id_retetar,)
        )

        if pozitie is not None:
            _actualizeaza_istoric_pentru_produs_si_dependente(int(pozitie[0]), conn)

    finally:
        conn.close()


def get_retetar_pentru_produs(id_pft):
    conn = get_connection()
    try:
        result = conn.execute(
            """
            SELECT
                RTR.ID,
                CASE
                    WHEN RTR.ID_AST IS NOT NULL THEN AST.Denumire
                    WHEN RTR.ID_PFT_COMPONENTA IS NOT NULL THEN PFTC.Denumire_preparat
                END AS Componenta,
                CASE
                    WHEN RTR.ID_AST IS NOT NULL THEN 'ArticolStoc'
                    WHEN RTR.ID_PFT_COMPONENTA IS NOT NULL THEN 'Subpreparat'
                END AS Tip_Componenta,
                AST.Unitate_de_masura AS UM,
                RTR.Cantitate_necesara AS Cantitate,
                RTR.Tip_prelucrare,
                RTR.Adaos_procesare,
                RTR.ID_AST,
                RTR.ID_PFT_COMPONENTA
            FROM RETETAR RTR
            LEFT JOIN ARTICOLE_STOC AST ON RTR.ID_AST = AST.ID
            LEFT JOIN PRODUSE_FINITE PFTC ON RTR.ID_PFT_COMPONENTA = PFTC.ID
            WHERE RTR.ID_PFT = ?
            ORDER BY Componenta
            """,
            (id_pft,)
        ).fetchdf()

        return result
    finally:
        conn.close()