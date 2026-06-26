import pandas as pd
from db.db_connection import get_connection
from services.produse_service import calculeaza_pret_vanzare_produs


def get_all_utilizatori_pentru_vanzare():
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


def get_all_produse_pentru_vanzare():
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
            WHERE p.Tip_produs IN ('PreparatFinal', 'Marfa')
            ORDER BY c.Denumire, p.Denumire_preparat
            """
        ).fetchdf()

        if produse.empty:
            return produse

        preturi_calculate = []

        for _, produs in produse.iterrows():
            id_produs = int(produs["ID"])
            pret_vanzare = calculeaza_pret_vanzare_produs(id_produs)
            preturi_calculate.append(round(float(pret_vanzare), 2))

        produse["Pret_vanzare_calculat"] = preturi_calculate

        return produse
    finally:
        conn.close()


def calculeaza_total_bon(pozitii_bon):
    total = 0.0

    for pozitie in pozitii_bon:
        cantitate = float(pozitie["cantitate"])
        pret_vanzare = float(pozitie["pret_vanzare"])
        discount_linie = float(pozitie.get("discount_linie", 0.0))

        valoare_linie = cantitate * pret_vanzare
        valoare_dupa_discount = max(valoare_linie - discount_linie, 0.0)

        total += valoare_dupa_discount

    return round(total, 2)


def get_retetar_produs(id_pft):
    conn = get_connection()
    try:
        result = conn.execute(
            """
            SELECT
                RTR.ID_AST,
                RTR.ID_PFT_COMPONENTA,
                CASE
                    WHEN RTR.ID_AST IS NOT NULL THEN AST.Denumire
                    WHEN RTR.ID_PFT_COMPONENTA IS NOT NULL THEN PFTC.Denumire_preparat
                END AS Denumire,
                AST.Unitate_de_masura,
                AST.Stoc_actual,
                RTR.Cantitate_necesara,
                CASE
                    WHEN RTR.ID_AST IS NOT NULL THEN 'ArticolStoc'
                    WHEN RTR.ID_PFT_COMPONENTA IS NOT NULL THEN 'Subpreparat'
                END AS Tip_Componenta
            FROM RETETAR RTR
            LEFT JOIN ARTICOLE_STOC AST ON RTR.ID_AST = AST.ID
            LEFT JOIN PRODUSE_FINITE PFTC ON RTR.ID_PFT_COMPONENTA = PFTC.ID
            WHERE RTR.ID_PFT = ?
            ORDER BY Denumire
            """,
            (id_pft,)
        ).fetchdf()

        return result
    finally:
        conn.close()


def get_articol_marfa_asociat_produs(id_pft):
    conn = get_connection()
    try:
        result = conn.execute(
            """
            SELECT
                PFT.ID AS ID_PFT,
                PFT.Denumire_preparat,
                AST.ID AS ID_AST,
                AST.Denumire,
                AST.Unitate_de_masura,
                AST.Stoc_actual
            FROM PRODUSE_FINITE PFT
            JOIN ARTICOLE_STOC AST ON LOWER(TRIM(PFT.Denumire_preparat)) = LOWER(TRIM(AST.Denumire))
            WHERE PFT.ID = ?
              AND PFT.Tip_produs = 'Marfa'
            """,
            (id_pft,)
        ).fetchdf()

        if result.empty:
            return None

        return result.iloc[0]
    finally:
        conn.close()


def _adauga_consum_articol(consum_total, id_ast, denumire_ast, stoc_actual, cantitate):
    if id_ast not in consum_total:
        consum_total[id_ast] = {
            "denumire": denumire_ast,
            "stoc_actual": float(stoc_actual),
            "cantitate_necesara": 0.0
        }

    consum_total[id_ast]["cantitate_necesara"] += float(cantitate)


def _expandeaza_retetar_recursiv(conn, id_pft, cantitate_produs, consum_total, produse_parcurse=None):
    if produse_parcurse is None:
        produse_parcurse = set()

    if id_pft in produse_parcurse:
        raise ValueError(
            f"A fost detectat un ciclu în rețetar la produsul cu ID {id_pft}. "
            f"Verifică subpreparatele definite recursiv."
        )

    produse_parcurse = set(produse_parcurse)
    produse_parcurse.add(id_pft)

    retetar = conn.execute(
        """
        SELECT
            RTR.ID_AST,
            RTR.ID_PFT_COMPONENTA,
            RTR.Cantitate_necesara,
            AST.Denumire AS Denumire_AST,
            AST.Stoc_actual,
            AST.Unitate_de_masura,
            PFTC.Denumire_preparat AS Denumire_Subpreparat
        FROM RETETAR RTR
        LEFT JOIN ARTICOLE_STOC AST ON RTR.ID_AST = AST.ID
        LEFT JOIN PRODUSE_FINITE PFTC ON RTR.ID_PFT_COMPONENTA = PFTC.ID
        WHERE RTR.ID_PFT = ?
        """,
        (id_pft,)
    ).fetchall()

    if len(retetar) == 0:
        raise ValueError(
            f"Produsul cu ID {id_pft} nu are rețetar definit."
        )

    for row in retetar:
        id_ast = row[0]
        id_pft_componenta = row[1]
        cantitate_necesara = float(row[2])
        denumire_ast = row[3]
        stoc_actual = row[4]

        consum = cantitate_necesara * float(cantitate_produs)

        if id_ast is not None:
            _adauga_consum_articol(
                consum_total=consum_total,
                id_ast=id_ast,
                denumire_ast=denumire_ast,
                stoc_actual=stoc_actual,
                cantitate=consum
            )

        elif id_pft_componenta is not None:
            _expandeaza_retetar_recursiv(
                conn=conn,
                id_pft=id_pft_componenta,
                cantitate_produs=consum,
                consum_total=consum_total,
                produse_parcurse=produse_parcurse
            )

        else:
            raise ValueError(
                f"Există o poziție invalidă în RETETAR pentru produsul cu ID {id_pft}: "
                f"nu are nici ID_AST, nici ID_PFT_COMPONENTA."
            )


def verifica_stoc_pentru_pozitii(pozitii_bon):
    conn = get_connection()

    try:
        consum_total = {}

        for pozitie in pozitii_bon:
            id_pft = int(pozitie["id_pft"])
            cantitate_vanduta = float(pozitie["cantitate"])
            tip_produs = str(pozitie["tip_produs"])

            if cantitate_vanduta <= 0:
                raise ValueError("Toate cantitățile din bon trebuie să fie mai mari decât 0.")

            if tip_produs == "PreparatFinal":
                exista_retetar = conn.execute(
                    """
                    SELECT COUNT(*)
                    FROM RETETAR
                    WHERE ID_PFT = ?
                    """,
                    (id_pft,)
                ).fetchone()[0]

                if exista_retetar == 0:
                    raise ValueError(
                        f"Produsul cu ID {id_pft} este de tip PreparatFinal, dar nu are rețetar definit."
                    )

                _expandeaza_retetar_recursiv(
                    conn=conn,
                    id_pft=id_pft,
                    cantitate_produs=cantitate_vanduta,
                    consum_total=consum_total
                )

            elif tip_produs == "Marfa":
                marfa = conn.execute(
                    """
                    SELECT
                        AST.ID,
                        AST.Denumire,
                        AST.Stoc_actual
                    FROM PRODUSE_FINITE PFT
                    JOIN ARTICOLE_STOC AST
                        ON LOWER(TRIM(PFT.Denumire_preparat)) = LOWER(TRIM(AST.Denumire))
                    WHERE PFT.ID = ?
                      AND PFT.Tip_produs = 'Marfa'
                    """,
                    (id_pft,)
                ).fetchone()

                if marfa is None:
                    raise ValueError(
                        f"Produsul marfă cu ID {id_pft} nu are corespondent în ARTICOLE_STOC. "
                        f"Pentru marfă, denumirea produsului trebuie să corespundă cu denumirea articolului din stoc."
                    )

                id_ast, denumire_ast, stoc_actual = marfa

                if id_ast not in consum_total:
                    consum_total[id_ast] = {
                        "denumire": denumire_ast,
                        "stoc_actual": float(stoc_actual),
                        "cantitate_necesara": 0.0
                    }

                consum_total[id_ast]["cantitate_necesara"] += cantitate_vanduta

            else:
                raise ValueError(
                    f"Tipul produsului '{tip_produs}' nu este permis la vânzare."
                )

        lipsuri = []

        for id_ast, info in consum_total.items():
            stoc_actual = float(info["stoc_actual"])
            necesar = float(info["cantitate_necesara"])

            if necesar > stoc_actual:
                lipsuri.append({
                    "id_ast": id_ast,
                    "denumire": info["denumire"],
                    "stoc_actual": round(stoc_actual, 2),
                    "necesar": round(necesar, 2),
                    "deficit": round(necesar - stoc_actual, 2)
                })

        return lipsuri

    finally:
        conn.close()


def salveaza_bon_vanzare(id_utr, metoda_plata, pozitii_bon):
    conn = get_connection()

    try:
        if len(pozitii_bon) == 0:
            raise ValueError("Bonul trebuie să conțină cel puțin o poziție.")

        if metoda_plata not in ["Numerar", "Card", "Voucher"]:
            raise ValueError("Metoda de plată este invalidă.")

        utilizator = conn.execute(
            """
            SELECT COUNT(*)
            FROM UTILIZATORI
            WHERE ID = ?
            """,
            (id_utr,)
        ).fetchone()[0]

        if utilizator == 0:
            raise ValueError("Utilizatorul selectat nu există.")

        lipsuri = verifica_stoc_pentru_pozitii(pozitii_bon)
        if len(lipsuri) > 0:
            mesaj = "Stoc insuficient pentru următoarele articole:\n"
            for lipsa in lipsuri:
                mesaj += (
                    f"- {lipsa['denumire']}: stoc {lipsa['stoc_actual']}, "
                    f"necesar {lipsa['necesar']}, deficit {lipsa['deficit']}\n"
                )
            raise ValueError(mesaj)

        next_bon_id = conn.execute(
            "SELECT COALESCE(MAX(ID), 0) + 1 FROM BONURI_VANZARE"
        ).fetchone()[0]

        conn.execute(
            """
            INSERT INTO BONURI_VANZARE (ID, Data_ora, Metoda_plata, ID_UTR)
            VALUES (?, CURRENT_TIMESTAMP, ?, ?)
            """,
            (next_bon_id, metoda_plata, id_utr)
        )

        next_detaliu_id = conn.execute(
            "SELECT COALESCE(MAX(ID), 0) + 1 FROM DETALII_VANZARE"
        ).fetchone()[0]

        next_miscare_id = conn.execute(
            "SELECT COALESCE(MAX(ID), 0) + 1 FROM MISCARI_STOC"
        ).fetchone()[0]

        for pozitie in pozitii_bon:
            id_pft = int(pozitie["id_pft"])
            cantitate_vanduta = float(pozitie["cantitate"])
            discount_linie = float(pozitie.get("discount_linie", 0.0))
            tip_produs = str(pozitie["tip_produs"])
            produs_label = str(pozitie["produs_label"])

            conn.execute(
                """
                INSERT INTO DETALII_VANZARE (
                    ID, ID_BVE, ID_PFT, Cantitate_vanduta, Discount_linie
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    next_detaliu_id,
                    next_bon_id,
                    id_pft,
                    cantitate_vanduta,
                    discount_linie
                )
            )
            next_detaliu_id += 1

            if tip_produs == "PreparatFinal":
                consum_total_produs = {}

                _expandeaza_retetar_recursiv(
                    conn=conn,
                    id_pft=id_pft,
                    cantitate_produs=cantitate_vanduta,
                    consum_total=consum_total_produs
                )

                for id_ast, info in consum_total_produs.items():
                    consum = float(info["cantitate_necesara"])

                    conn.execute(
                        """
                        UPDATE ARTICOLE_STOC
                        SET Stoc_actual = Stoc_actual - ?
                        WHERE ID = ?
                        """,
                        (consum, id_ast)
                    )

                    conn.execute(
                        """
                        INSERT INTO MISCARI_STOC (
                            ID, ID_AST, Tip_miscare, Cantitate, Sursa_tip, Sursa_id, Observatii
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            next_miscare_id,
                            id_ast,
                            "Iesire",
                            consum,
                            "BonVanzare",
                            next_bon_id,
                            f"Consum pentru produsul {produs_label}"
                        )
                    )
                    next_miscare_id += 1

            elif tip_produs == "Marfa":
                marfa = conn.execute(
                    """
                    SELECT
                        AST.ID,
                        AST.Denumire
                    FROM PRODUSE_FINITE PFT
                    JOIN ARTICOLE_STOC AST
                        ON LOWER(TRIM(PFT.Denumire_preparat)) = LOWER(TRIM(AST.Denumire))
                    WHERE PFT.ID = ?
                      AND PFT.Tip_produs = 'Marfa'
                    """,
                    (id_pft,)
                ).fetchone()

                if marfa is None:
                    raise ValueError(
                        f"Produsul marfă '{produs_label}' nu are corespondent în ARTICOLE_STOC."
                    )

                id_ast, _ = marfa

                conn.execute(
                    """
                    UPDATE ARTICOLE_STOC
                    SET Stoc_actual = Stoc_actual - ?
                    WHERE ID = ?
                    """,
                    (cantitate_vanduta, id_ast)
                )

                conn.execute(
                    """
                    INSERT INTO MISCARI_STOC (
                        ID, ID_AST, Tip_miscare, Cantitate, Sursa_tip, Sursa_id, Observatii
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        next_miscare_id,
                        id_ast,
                        "Iesire",
                        cantitate_vanduta,
                        "BonVanzare",
                        next_bon_id,
                        f"Vânzare marfă {produs_label}"
                    )
                )
                next_miscare_id += 1

            else:
                raise ValueError(f"Tipul produsului '{tip_produs}' nu este permis la vânzare.")

        return next_bon_id

    finally:
        conn.close()