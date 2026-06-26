import pandas as pd
from db.db_connection import get_connection


def get_all_produse():
    conn = get_connection()

    try:
        produse = conn.execute(
            """
            SELECT
                p.ID,
                p.Denumire_preparat,
                p.ID_CTE,
                c.Denumire AS Categorie,
                c.Cota_TVA,
                p.Tip_produs,
                p.Adaos_comercial,
                p.Imagine_path
            FROM PRODUSE_FINITE p
            LEFT JOIN CATEGORII c ON p.ID_CTE = c.ID
            ORDER BY p.ID
            """
        ).fetchdf()

        if produse.empty:
            return produse

        costuri = []
        preturi_calculate = []
        preturi_lista = []

        for _, produs in produse.iterrows():
            id_produs = int(produs["ID"])
            tip_produs = produs["Tip_produs"]

            cost_produs = calculeaza_cost_produs(id_produs, conn)
            pret_vanzare_calculat = _calculeaza_pret_vanzare_din_formula(id_produs, conn)

            if tip_produs == "Subpreparat":
                pret_lista = None
            else:
                pret_lista = get_pret_istoric(id_produs=id_produs, conn=conn) #se citeste pretul activ din istoricul de pret

            costuri.append(round(cost_produs, 2))
            preturi_calculate.append(
                None if pret_vanzare_calculat is None else round(pret_vanzare_calculat, 2)
            )
            preturi_lista.append(
                None if pret_lista is None else round(pret_lista, 2)
            )

#adauga coloanele in DataFrame
        produse["Cost_produs"] = costuri
        produse["Pret_vanzare_calculat"] = preturi_calculate
        produse["Pret_lista_activ"] = preturi_lista

        return produse

    finally:
        conn.close()


def adauga_produs(denumire_preparat, id_cte, tip_produs, adaos_comercial, imagine_path=None):
    conn = get_connection()

    try:
        denumire_preparat = denumire_preparat.strip()

        if not denumire_preparat:
            raise ValueError("Denumirea produsului este obligatorie.")

        if adaos_comercial < 0:
            raise ValueError("Adaosul comercial nu poate fi negativ.")

        next_id = conn.execute(
            "SELECT COALESCE(MAX(ID), 0) + 1 FROM PRODUSE_FINITE"
        ).fetchone()[0]

        conn.execute(
            """
            INSERT INTO PRODUSE_FINITE (
                ID, Denumire_preparat, ID_CTE, Tip_produs, Adaos_comercial, Imagine_path
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                next_id,
                denumire_preparat,
                id_cte,
                tip_produs,
                adaos_comercial,
                imagine_path
            )
        )

        initializeaza_istoric_pret_produs(next_id, conn=conn)

    finally:
        conn.close()


def update_produs(id_produs, denumire_preparat, id_cte, tip_produs, adaos_comercial, imagine_path=None):
    conn = get_connection()

    try:
        denumire_preparat = denumire_preparat.strip()

        if not denumire_preparat:
            raise ValueError("Denumirea produsului este obligatorie.")

        if adaos_comercial < 0:
            raise ValueError("Adaosul comercial nu poate fi negativ.")

        conn.execute(
            """
            UPDATE PRODUSE_FINITE
            SET Denumire_preparat = ?,
                ID_CTE = ?,
                Tip_produs = ?,
                Adaos_comercial = ?,
                Imagine_path = ?
            WHERE ID = ?
            """,
            (
                denumire_preparat,
                id_cte,
                tip_produs,
                adaos_comercial,
                imagine_path,
                id_produs
            )
        )

        sincronizeaza_cost_si_tva_istoric_pret(id_produs, conn=conn)

    finally:
        conn.close()


def sterge_produs(id_produs):
    conn = get_connection()

    try:
        produs = conn.execute(
            """
            SELECT Denumire_preparat
            FROM PRODUSE_FINITE
            WHERE ID = ?
            """,
            (id_produs,)
        ).fetchone()

        if produs is None:
            raise ValueError("Produsul nu există.")

        denumire_produs = produs[0]

        # Verifică dacă produsul a fost folosit în vânzări
        numar_vanzari = conn.execute(
            """
            SELECT COUNT(*)
            FROM DETALII_VANZARE
            WHERE ID_PFT = ?
            """,
            (id_produs,)
        ).fetchone()[0]

        if numar_vanzari > 0:
            raise ValueError(
                f'Produsul „{denumire_produs}” nu poate fi șters deoarece '
                "este folosit în bonuri de vânzare."
            )

        # Verifică dacă produsul este componentă în rețeta altui produs
        numar_retete_parinte = conn.execute(
            """
            SELECT COUNT(*)
            FROM RETETAR
            WHERE ID_PFT_COMPONENTA = ?
            """,
            (id_produs,)
        ).fetchone()[0]

        if numar_retete_parinte > 0:
            raise ValueError(
                f'Produsul „{denumire_produs}” nu poate fi șters deoarece '
                "este folosit ca subpreparat în rețeta altui produs."
            )

        conn.execute("BEGIN TRANSACTION")

        # Șterge propria rețetă a produsului
        conn.execute(
            """
            DELETE FROM RETETAR
            WHERE ID_PFT = ?
            """,
            (id_produs,)
        )

        # Șterge istoricul de preț al produsului
        conn.execute(
            """
            DELETE FROM ISTORIC_PRET
            WHERE ID_PFT = ?
            """,
            (id_produs,)
        )

        # Șterge produsul
        conn.execute(
            """
            DELETE FROM PRODUSE_FINITE
            WHERE ID = ?
            """,
            (id_produs,)
        )

        conn.execute("COMMIT")

    except Exception:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        raise

    finally:
        conn.close()


def calculeaza_cost_produs(id_produs, conn=None):
    conn_local = conn is None

    if conn_local:
        conn = get_connection()

    try:
        produs = conn.execute(
            """
            SELECT ID, Denumire_preparat, Tip_produs
            FROM PRODUSE_FINITE
            WHERE ID = ?
            """,
            (id_produs,)
        ).fetchone()

        if produs is None:
            return 0.0

        _, denumire_produs, tip_produs = produs

        if tip_produs == "Marfa":
            articol_marfa = conn.execute(
                """
                SELECT Pret_achizitie
                FROM ARTICOLE_STOC
                WHERE LOWER(TRIM(Denumire)) = LOWER(TRIM(?))
                """,
                (denumire_produs,)
            ).fetchone()

            if articol_marfa is None:
                return 0.0

            pret_achizitie = float(articol_marfa[0]) if articol_marfa[0] is not None else 0.0
            return round(pret_achizitie, 4)

        retetar = conn.execute(
            """
            SELECT
                RTR.ID_AST,
                RTR.ID_PFT_COMPONENTA,
                RTR.Cantitate_necesara,
                RTR.Tip_prelucrare,
                RTR.Adaos_procesare,
                AST.Pret_achizitie
            FROM RETETAR RTR
            LEFT JOIN ARTICOLE_STOC AST ON RTR.ID_AST = AST.ID
            WHERE RTR.ID_PFT = ?
            """,
            (id_produs,)
        ).fetchdf()

        if retetar.empty:
            return 0.0

        cost_total = 0.0

        for _, rand in retetar.iterrows():
            cantitate_necesara = float(rand["Cantitate_necesara"]) if pd.notna(rand["Cantitate_necesara"]) else 0.0
            adaos_procesare = float(rand["Adaos_procesare"]) if pd.notna(rand["Adaos_procesare"]) else 0.0

            cost_baza = 0.0

            if pd.notna(rand["ID_AST"]):
                pret_achizitie = float(rand["Pret_achizitie"]) if pd.notna(rand["Pret_achizitie"]) else 0.0
                cost_baza = cantitate_necesara * pret_achizitie

            elif pd.notna(rand["ID_PFT_COMPONENTA"]):
                id_componenta = int(rand["ID_PFT_COMPONENTA"])
                cost_componenta = calculeaza_cost_produs(id_componenta, conn)
                cost_baza = cantitate_necesara * cost_componenta   #calculeaza recursiv costul subpreparatului

            cost_final_componenta = cost_baza * (1 + adaos_procesare)
            cost_total += cost_final_componenta

        return round(cost_total, 4)

    finally:
        if conn_local:
            conn.close()


def _calculeaza_pret_vanzare_din_formula(id_produs, conn):
    produs = conn.execute(
        """
        SELECT
            p.Adaos_comercial,
            c.Cota_TVA
        FROM PRODUSE_FINITE p
        LEFT JOIN CATEGORII c ON p.ID_CTE = c.ID
        WHERE p.ID = ?
        """,
        (id_produs,)
    ).fetchone()

    if produs is None:
        return 0.0

    adaos_comercial, cota_tva = produs

    adaos_comercial = float(adaos_comercial) if adaos_comercial is not None else 0.0
    cota_tva = float(cota_tva) if cota_tva is not None else 0.0
    cost_produs = calculeaza_cost_produs(id_produs, conn)

    pret_fara_tva = cost_produs * (1 + adaos_comercial)
    pret_vanzare = pret_fara_tva * (1 + cota_tva)

    return round(pret_vanzare, 2)


def initializeaza_istoric_pret_produs(id_produs, data_start=None, conn=None):
    conn_local = conn is None

    if conn_local:
        conn = get_connection()

    try:
        data_start = pd.Timestamp.now() if data_start is None else pd.Timestamp(data_start)

        produs = conn.execute(
            """
            SELECT
                p.Tip_produs,
                c.Cota_TVA
            FROM PRODUSE_FINITE p
            LEFT JOIN CATEGORII c ON p.ID_CTE = c.ID
            WHERE p.ID = ?
            """,
            (id_produs,)
        ).fetchone()

        if produs is None:
            return

        tip_produs, cota_tva = produs
        cota_tva = float(cota_tva) if cota_tva is not None else 0.0

        if tip_produs == "Subpreparat":
            return

        istoric_activ = conn.execute(
            """
            SELECT ID
            FROM ISTORIC_PRET
            WHERE ID_PFT = ? AND Data_sfarsit IS NULL
            ORDER BY Data_start DESC
            LIMIT 1
            """,
            (id_produs,)
        ).fetchone()

        if istoric_activ is not None:
            return

        cost_nou = calculeaza_cost_produs(id_produs, conn)
        pret_initial = _calculeaza_pret_vanzare_din_formula(id_produs, conn)

        if pret_initial <= 0:
            return

        next_id = conn.execute(
            "SELECT COALESCE(MAX(ID), 0) + 1 FROM ISTORIC_PRET"
        ).fetchone()[0]

        conn.execute(
            """
            INSERT INTO ISTORIC_PRET (
                ID, ID_PFT, Cost_produs, Pret_vanzare, Cota_TVA, Data_start, Data_sfarsit
            )
            VALUES (?, ?, ?, ?, ?, ?, NULL)
            """,
            (next_id, id_produs, cost_nou, pret_initial, cota_tva, data_start)
        )

    finally:
        if conn_local:
            conn.close()


def sincronizeaza_cost_si_tva_istoric_pret(id_produs, conn=None): #actualizeaza doar costul produsului, tva-ul
    conn_local = conn is None

    if conn_local:
        conn = get_connection()

    try:
        produs = conn.execute(
            """
            SELECT
                p.Tip_produs,
                c.Cota_TVA
            FROM PRODUSE_FINITE p
            LEFT JOIN CATEGORII c ON p.ID_CTE = c.ID
            WHERE p.ID = ?
            """,
            (id_produs,)
        ).fetchone()

        if produs is None:
            return

        tip_produs, cota_tva = produs
        cota_tva = float(cota_tva) if cota_tva is not None else 0.0

        if tip_produs == "Subpreparat":
            return

        istoric_activ = conn.execute(
            """
            SELECT ID
            FROM ISTORIC_PRET
            WHERE ID_PFT = ? AND Data_sfarsit IS NULL
            ORDER BY Data_start DESC
            LIMIT 1
            """,
            (id_produs,)
        ).fetchone()

        if istoric_activ is None:
            initializeaza_istoric_pret_produs(id_produs, conn=conn)
            return

        cost_nou = calculeaza_cost_produs(id_produs, conn)
        id_istoric_activ = int(istoric_activ[0])

        conn.execute(
            """
            UPDATE ISTORIC_PRET
            SET Cost_produs = ?,
                Cota_TVA = ?
            WHERE ID = ?
            """,
            (cost_nou, cota_tva, id_istoric_activ)
        )

    finally:
        if conn_local:
            conn.close()


def actualizeaza_pret_lista_manual(id_produs, pret_nou, data_start=None, conn=None):
    conn_local = conn is None

    if conn_local:
        conn = get_connection()

    try:
        if pret_nou is None:
            raise ValueError("Prețul de listă este obligatoriu.")

        pret_nou = float(pret_nou)

        if pret_nou <= 0:
            raise ValueError("Prețul de listă trebuie să fie mai mare decât 0.")

        data_start = pd.Timestamp.now() if data_start is None else pd.Timestamp(data_start)

        produs = conn.execute(
            """
            SELECT
                p.Tip_produs,
                c.Cota_TVA
            FROM PRODUSE_FINITE p
            LEFT JOIN CATEGORII c ON p.ID_CTE = c.ID
            WHERE p.ID = ?
            """,
            (id_produs,)
        ).fetchone()

        if produs is None:
            raise ValueError("Produsul nu există.")

        tip_produs, cota_tva = produs
        cota_tva = float(cota_tva) if cota_tva is not None else 0.0

        if tip_produs == "Subpreparat":
            raise ValueError("Subpreparatele nu pot avea preț de listă.")

        cost_nou = calculeaza_cost_produs(id_produs, conn)

        istoric_activ = conn.execute(
            """
            SELECT ID, Pret_vanzare
            FROM ISTORIC_PRET
            WHERE ID_PFT = ? AND Data_sfarsit IS NULL
            ORDER BY Data_start DESC
            LIMIT 1
            """,
            (id_produs,)
        ).fetchone()

        if istoric_activ is None:
            next_id = conn.execute(
                "SELECT COALESCE(MAX(ID), 0) + 1 FROM ISTORIC_PRET"
            ).fetchone()[0]

            conn.execute(
                """
                INSERT INTO ISTORIC_PRET (
                    ID, ID_PFT, Cost_produs, Pret_vanzare, Cota_TVA, Data_start, Data_sfarsit
                )
                VALUES (?, ?, ?, ?, ?, ?, NULL)
                """,
                (next_id, id_produs, cost_nou, pret_nou, cota_tva, data_start)
            )
            return

        id_istoric_activ, pret_activ = istoric_activ
        pret_activ = float(pret_activ)

        if round(pret_activ, 2) == round(pret_nou, 2):
            conn.execute(
                """
                UPDATE ISTORIC_PRET
                SET Cost_produs = ?,
                    Cota_TVA = ?
                WHERE ID = ?
                """,
                (cost_nou, cota_tva, id_istoric_activ)
            )
            return

        conn.execute(
            """
            UPDATE ISTORIC_PRET
            SET Data_sfarsit = ?
            WHERE ID = ?
            """,
            (data_start, id_istoric_activ)
        )

        next_id = conn.execute(
            "SELECT COALESCE(MAX(ID), 0) + 1 FROM ISTORIC_PRET"
        ).fetchone()[0]

        conn.execute(
            """
            INSERT INTO ISTORIC_PRET (
                ID, ID_PFT, Cost_produs, Pret_vanzare, Cota_TVA, Data_start, Data_sfarsit
            )
            VALUES (?, ?, ?, ?, ?, ?, NULL)
            """,
            (next_id, id_produs, cost_nou, pret_nou, cota_tva, data_start)
        )

    finally:
        if conn_local:
            conn.close()


def actualizeaza_istoric_pret(id_produs, data_start=None, conn=None):
    """
    Păstrată pentru compatibilitate cu restul aplicației.
    Nu mai modifică automat prețul de vânzare.
    Sincronizează doar costul și TVA-ul în istoricul activ,
    iar dacă nu există istoric, creează unul inițial.
    """
    conn_local = conn is None

    if conn_local:
        conn = get_connection()

    try:
        istoric_activ = conn.execute(
            """
            SELECT ID
            FROM ISTORIC_PRET
            WHERE ID_PFT = ? AND Data_sfarsit IS NULL
            ORDER BY Data_start DESC
            LIMIT 1
            """,
            (id_produs,)
        ).fetchone()

        if istoric_activ is None:
            initializeaza_istoric_pret_produs(id_produs, data_start=data_start, conn=conn)
        else:
            sincronizeaza_cost_si_tva_istoric_pret(id_produs, conn=conn)

    finally:
        if conn_local:
            conn.close()


def get_pret_istoric(id_produs, data_referinta=None, conn=None):
    conn_local = conn is None

    if conn_local:
        conn = get_connection()

    try:
        data_referinta = pd.Timestamp.now() if data_referinta is None else pd.Timestamp(data_referinta)

        pret = conn.execute(
            """
            SELECT Pret_vanzare
            FROM ISTORIC_PRET
            WHERE ID_PFT = ?
              AND Data_start <= ?
              AND (Data_sfarsit IS NULL OR Data_sfarsit > ?)
            ORDER BY Data_start DESC
            LIMIT 1
            """,
            (id_produs, data_referinta, data_referinta)
        ).fetchone()

        if pret is None:
            return None

        return round(float(pret[0]), 2)

    finally:
        if conn_local:
            conn.close()


def calculeaza_pret_vanzare_produs(id_produs, data_referinta=None, conn=None):
    conn_local = conn is None

    if conn_local:
        conn = get_connection()

    try:
        pret_istoric = get_pret_istoric(
            id_produs=id_produs,
            data_referinta=data_referinta,
            conn=conn
        )

        if pret_istoric is not None:
            return pret_istoric

        return _calculeaza_pret_vanzare_din_formula(id_produs, conn)

    finally:
        if conn_local:
            conn.close()


def initializeaza_istoric_preturi_existente():
    conn = get_connection()

    try:
        produse = conn.execute(
            """
            SELECT ID
            FROM PRODUSE_FINITE
            ORDER BY ID
            """
        ).fetchall()

        for row in produse:
            id_produs = int(row[0])
            actualizeaza_istoric_pret(id_produs, conn=conn)

    finally:
        conn.close()


def get_cost_istoric(id_produs, data_referinta=None, conn=None): #returneaza costul produselor valabile la o anumita data
    conn_local = conn is None

    if conn_local:
        conn = get_connection()

    try:
        data_referinta = pd.Timestamp.now() if data_referinta is None else pd.Timestamp(data_referinta)

        cost = conn.execute(
            """
            SELECT Cost_produs
            FROM ISTORIC_PRET
            WHERE ID_PFT = ?
              AND Data_start <= ?
              AND (Data_sfarsit IS NULL OR Data_sfarsit > ?)
            ORDER BY Data_start DESC
            LIMIT 1
            """,
            (id_produs, data_referinta, data_referinta)
        ).fetchone()

        if cost is None:
            return None

        return round(float(cost[0]), 4)

    finally:
        if conn_local:
            conn.close()


def get_tva_istoric(id_produs, data_referinta=None, conn=None): #tva-ul valabil la o anumita data
    conn_local = conn is None

    if conn_local:
        conn = get_connection()

    try:
        data_referinta = pd.Timestamp.now() if data_referinta is None else pd.Timestamp(data_referinta)

        tva = conn.execute(
            """
            SELECT Cota_TVA
            FROM ISTORIC_PRET
            WHERE ID_PFT = ?
              AND Data_start <= ?
              AND (Data_sfarsit IS NULL OR Data_sfarsit > ?)
            ORDER BY Data_start DESC
            LIMIT 1
            """,
            (id_produs, data_referinta, data_referinta)
        ).fetchone()

        if tva is None:
            return None

        return round(float(tva[0]), 2)

    finally:
        if conn_local:
            conn.close()