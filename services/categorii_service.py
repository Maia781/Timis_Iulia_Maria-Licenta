from db.db_connection import get_connection
from services.produse_service import actualizeaza_istoric_pret


def get_all_categorii():
    conn = get_connection()
    try:
        return conn.execute("""
            SELECT
                ID,
                Denumire,
                Cota_TVA
            FROM CATEGORII
            ORDER BY ID
        """).fetchdf()
    finally:
        conn.close()


def _actualizeaza_istoric_pentru_produse_din_categorie(id_categorie, conn):
    produse = conn.execute("""
        SELECT ID
        FROM PRODUSE_FINITE
        WHERE ID_CTE = ?
    """, (id_categorie,)).fetchall()

    for row in produse:
        actualizeaza_istoric_pret(int(row[0]), conn=conn)


def adauga_categorie(denumire, cota_tva):
    conn = get_connection()
    try:
        denumire = denumire.strip()

        if not denumire:
            raise ValueError("Denumirea categoriei este obligatorie.")

        if cota_tva not in (0.11, 0.21):
            raise ValueError("Cota TVA trebuie să fie 0.11 sau 0.21.")

        exista = conn.execute("""
            SELECT COUNT(*)
            FROM CATEGORII
            WHERE LOWER(TRIM(Denumire)) = LOWER(TRIM(?))
        """, (denumire,)).fetchone()[0]

        if exista > 0:
            raise ValueError("Există deja o categorie cu această denumire.")

        next_id = conn.execute("""
            SELECT COALESCE(MAX(ID), 0) + 1
            FROM CATEGORII
        """).fetchone()[0]

        conn.execute("""
            INSERT INTO CATEGORII (ID, Denumire, Cota_TVA)
            VALUES (?, ?, ?)
        """, (next_id, denumire, cota_tva))

    finally:
        conn.close()


def update_categorie(id_categorie, denumire, cota_tva):
    conn = get_connection()
    try:
        categorie_veche = conn.execute("""
            SELECT Denumire, Cota_TVA
            FROM CATEGORII
            WHERE ID = ?
        """, (id_categorie,)).fetchone()

        denumire = denumire.strip()

        if not denumire:
            raise ValueError("Denumirea categoriei este obligatorie.")

        if cota_tva not in (0.11, 0.21):
            raise ValueError("Cota TVA trebuie să fie 0.11 sau 0.21.")

        exista = conn.execute("""
            SELECT COUNT(*)
            FROM CATEGORII
            WHERE LOWER(TRIM(Denumire)) = LOWER(TRIM(?))
              AND ID <> ?
        """, (denumire, id_categorie)).fetchone()[0]

        if exista > 0:
            raise ValueError("Există deja o altă categorie cu această denumire.")

        conn.execute("""
            UPDATE CATEGORII
            SET Denumire = ?,
                Cota_TVA = ?
            WHERE ID = ?
        """, (denumire, cota_tva, id_categorie))

        trebuie_actualizat_istoric = False

        if categorie_veche is None:
            trebuie_actualizat_istoric = True
        else:
            denumire_veche = str(categorie_veche[0]).strip() if categorie_veche[0] is not None else ""
            cota_tva_veche = float(categorie_veche[1]) if categorie_veche[1] is not None else 0.0

            if denumire_veche != denumire or round(cota_tva_veche, 2) != round(float(cota_tva), 2):
                trebuie_actualizat_istoric = True

        if trebuie_actualizat_istoric:
            _actualizeaza_istoric_pentru_produse_din_categorie(id_categorie, conn)

    finally:
        conn.close()


def sterge_categorie(id_categorie):
    conn = get_connection()
    try:
        folosita_articole = conn.execute("""
            SELECT COUNT(*)
            FROM ARTICOLE_STOC
            WHERE ID_CTE = ?
        """, (id_categorie,)).fetchone()[0]

        if folosita_articole > 0:
            raise ValueError(
                "Categoria nu poate fi ștearsă deoarece este folosită de unul sau mai multe articole de stoc."
            )

        folosita_produse = conn.execute("""
            SELECT COUNT(*)
            FROM PRODUSE_FINITE
            WHERE ID_CTE = ?
        """, (id_categorie,)).fetchone()[0]

        if folosita_produse > 0:
            raise ValueError(
                "Categoria nu poate fi ștearsă deoarece este folosită de unul sau mai multe produse."
            )

        conn.execute("""
            DELETE FROM CATEGORII
            WHERE ID = ?
        """, (id_categorie,))

    finally:
        conn.close()