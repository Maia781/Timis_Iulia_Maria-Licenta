from db.db_connection import get_connection
from services.produse_service import actualizeaza_istoric_pret


def get_all_articole(): #returneaza toate articolele
    conn = get_connection()
    try:
        return conn.execute("""
            SELECT 
                ast.*,
                cte.Denumire AS Denumire_categorie,
                cte.Cota_TVA
            FROM ARTICOLE_STOC ast
            LEFT JOIN CATEGORII cte ON ast.ID_CTE = cte.ID  
            ORDER BY ast.ID
        """).fetchdf()
    finally:
        conn.close()


def get_categorii_articole(): #returneaza lista categoriilor
    conn = get_connection()
    try:
        return conn.execute("""
            SELECT ID, Denumire, Cota_TVA
            FROM CATEGORII
            ORDER BY Denumire
        """).fetchdf()
    finally:
        conn.close()


def _get_produse_afectate_de_articol(id_articol, conn):
    produse_directe = conn.execute(  #pt a gasi produsele ce contin un anumit articol in retetar
        """
        SELECT DISTINCT ID_PFT
        FROM RETETAR
        WHERE ID_AST = ?
        """,
        (id_articol,)
    ).fetchall()

    produse_afectate = {int(row[0]) for row in produse_directe}

    articol = conn.execute(
        """
        SELECT Denumire
        FROM ARTICOLE_STOC
        WHERE ID = ?
        """,
        (id_articol,)
    ).fetchone()

    if articol is not None and articol[0] is not None:
        denumire_articol = str(articol[0]).strip()

        produse_marfa = conn.execute(
            """
            SELECT ID
            FROM PRODUSE_FINITE
            WHERE Tip_produs = 'Marfa'
              AND LOWER(TRIM(Denumire_preparat)) = LOWER(TRIM(?))
            """,
            (denumire_articol,)
        ).fetchall()

        produse_afectate.update(int(row[0]) for row in produse_marfa)

    return list(produse_afectate)


def _actualizeaza_istoric_pentru_produse_afectate_de_articol(id_articol, conn):
    produse_afectate = _get_produse_afectate_de_articol(id_articol, conn)

    for id_produs in produse_afectate:
        actualizeaza_istoric_pret(id_produs, conn=conn)


def adauga_articol(denumire, tip_articol, unitate_de_masura,
                   stoc_actual, stoc_minim, id_cte, pret_achizitie):
    conn = get_connection()
    try:
        denumire = denumire.strip()

        if not denumire:
            raise ValueError("Denumirea articolului este obligatorie.")

        if pret_achizitie < 0:
            raise ValueError("Prețul de achiziție nu poate fi negativ.")

        if stoc_actual < 0 or stoc_minim < 0:
            raise ValueError("Valorile pentru stoc nu pot fi negative.")

        next_id = conn.execute( #calculeaza urmatorul id disponibil
            "SELECT COALESCE(MAX(ID), 0) + 1 FROM ARTICOLE_STOC"
        ).fetchone()[0]

        conn.execute(
            """
            INSERT INTO ARTICOLE_STOC (
                ID, Denumire, Tip_articol, Unitate_de_masura,
                Stoc_actual, Stoc_minim, ID_CTE, Pret_achizitie
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                next_id,
                denumire,
                tip_articol,
                unitate_de_masura,
                stoc_actual,
                stoc_minim,
                id_cte,
                pret_achizitie
            )
        )

        _actualizeaza_istoric_pentru_produse_afectate_de_articol(next_id, conn)

    finally:
        conn.close()


def update_articol(id_articol, denumire, tip_articol, unitate_de_masura,
                   stoc_actual, stoc_minim, id_cte, pret_achizitie):
    conn = get_connection()
    try:
        articol_vechi = conn.execute(
            """
            SELECT Denumire, Pret_achizitie
            FROM ARTICOLE_STOC
            WHERE ID = ?
            """,
            (id_articol,)
        ).fetchone() #returneaza articolul gasit nou

        denumire = denumire.strip()

        if not denumire:
            raise ValueError("Denumirea articolului este obligatorie.")

        if pret_achizitie < 0:
            raise ValueError("Prețul de achiziție nu poate fi negativ.")

        if stoc_actual < 0 or stoc_minim < 0:
            raise ValueError("Valorile pentru stoc nu pot fi negative.")

        conn.execute(
            """
            UPDATE ARTICOLE_STOC
            SET Denumire = ?,
                Tip_articol = ?,
                Unitate_de_masura = ?,
                Stoc_actual = ?,
                Stoc_minim = ?,
                ID_CTE = ?,
                Pret_achizitie = ?
            WHERE ID = ?
            """,
            (
                denumire,
                tip_articol,
                unitate_de_masura,
                stoc_actual,
                stoc_minim,
                id_cte,
                pret_achizitie,
                id_articol
            )
        )

        trebuie_actualizat_istoric = False

        if articol_vechi is None: #daca articolul vechi nu a fost gasit se  marcheaza actualizarea istoricului
            trebuie_actualizat_istoric = True
        else:
            denumire_veche = str(articol_vechi[0]).strip() if articol_vechi[0] is not None else ""
            pret_vechi = float(articol_vechi[1]) if articol_vechi[1] is not None else 0.0

            if denumire_veche != denumire or round(pret_vechi, 4) != round(float(pret_achizitie), 4):
                trebuie_actualizat_istoric = True

        if trebuie_actualizat_istoric:
            _actualizeaza_istoric_pentru_produse_afectate_de_articol(id_articol, conn)

    finally:
        conn.close()


def sterge_articol(id_articol):
    conn = get_connection()
    try:
        articol = conn.execute(
            """
            SELECT Denumire
            FROM ARTICOLE_STOC
            WHERE ID = ?
            """,
            (id_articol,)
        ).fetchone()

        if articol is None:
            raise ValueError("Articolul nu există.")

        este_folosit_in_retete = conn.execute(
            """
            SELECT COUNT(*)
            FROM RETETAR
            WHERE ID_AST = ?
            """,
            (id_articol,)
        ).fetchone()[0]

        if este_folosit_in_retete > 0:
            raise ValueError(
                f'Articolul „{articol[0]}” nu poate fi șters deoarece este folosit în una sau mai multe rețete.'
            )

        conn.execute(
            """
            DELETE FROM ARTICOLE_STOC
            WHERE ID = ?
            """,
            (id_articol,)
        )

    finally:
        conn.close()