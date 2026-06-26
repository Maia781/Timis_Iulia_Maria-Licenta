from db.db_connection import get_connection


def get_all_furnizori_pentru_receptie():
    conn = get_connection()
    try:
        result = conn.execute(
            """
            SELECT ID, Nume, Cui
            FROM FURNIZORI
            ORDER BY Nume
            """
        ).fetchdf()
        return result
    finally:
        conn.close()


def get_all_articole_pentru_receptie():
    conn = get_connection()
    try:
        result = conn.execute(
            """
            SELECT
                a.ID,
                a.Denumire,
                a.Unitate_de_masura,
                a.Stoc_actual,
                a.Pret_achizitie,
                a.ID_CTE,
                c.Denumire AS Denumire_categorie,
                c.Cota_TVA
            FROM ARTICOLE_STOC a
            JOIN CATEGORII c
                ON a.ID_CTE = c.ID
            ORDER BY a.Denumire
            """
        ).fetchdf()
        return result
    finally:
        conn.close()


def calculeaza_totaluri_factura(pozitii_factura, discount_total=0.0):
    total_brut_fara_tva = 0.0
    total_discount_linii = 0.0
    total_net_fara_tva = 0.0
    total_tva = 0.0

    for pozitie in pozitii_factura:
        cantitate = float(pozitie["cantitate"])
        pret_achizitie = float(pozitie["pret_achizitie"])
        cota_tva = float(pozitie["cota_tva"])
        discount_linie = float(pozitie.get("discount_linie", 0.0))

        valoare_bruta = cantitate * pret_achizitie
        valoare_dupa_discount_linie = max(valoare_bruta - discount_linie, 0.0)
        valoare_tva = valoare_dupa_discount_linie * cota_tva

        total_brut_fara_tva += valoare_bruta
        total_discount_linii += discount_linie
        total_net_fara_tva += valoare_dupa_discount_linie
        total_tva += valoare_tva

    discount_total = float(discount_total or 0.0)

    baza_dupa_discount_total = max(total_net_fara_tva - discount_total, 0.0)

    total_cu_tva = 0.0
    total_tva_final = 0.0

    if total_net_fara_tva > 0:
        factor_reducere = baza_dupa_discount_total / total_net_fara_tva
    else:
        factor_reducere = 0.0

    for pozitie in pozitii_factura:
        cantitate = float(pozitie["cantitate"])
        pret_achizitie = float(pozitie["pret_achizitie"])
        cota_tva = float(pozitie["cota_tva"])
        discount_linie = float(pozitie.get("discount_linie", 0.0))

        valoare_bruta = cantitate * pret_achizitie
        valoare_dupa_discount_linie = max(valoare_bruta - discount_linie, 0.0)
        valoare_finala_fara_tva = valoare_dupa_discount_linie * factor_reducere
        valoare_tva = valoare_finala_fara_tva * cota_tva

        total_tva_final += valoare_tva
        total_cu_tva += valoare_finala_fara_tva + valoare_tva

    return {
        "total_brut_fara_tva": round(total_brut_fara_tva, 2),
        "total_discount_linii": round(total_discount_linii, 2),
        "total_dupa_discount_linii_fara_tva": round(total_net_fara_tva, 2),
        "discount_total": round(discount_total, 2),
        "total_fara_tva": round(baza_dupa_discount_total, 2),
        "total_tva": round(total_tva_final, 2),
        "total_cu_tva": round(total_cu_tva, 2),
    }


def salveaza_receptie(
    nr_factura,
    data_factura,
    data_receptie,
    id_furnizor,
    discount_total,
    pozitii_factura
):
    conn = get_connection()

    try:
        next_factura_id = conn.execute(
            "SELECT COALESCE(MAX(ID), 0) + 1 FROM FACTURI_INTRARE"
        ).fetchone()[0]

        conn.execute(
            """
            INSERT INTO FACTURI_INTRARE (
                ID, Nr_factura, Data_factura, Data_receptie, ID_FNR, Discount_total
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                next_factura_id,
                nr_factura,
                data_factura,
                data_receptie,
                id_furnizor,
                float(discount_total or 0.0)
            )
        )

        next_detaliu_id = conn.execute(
            "SELECT COALESCE(MAX(ID), 0) + 1 FROM DETALII_FACTURA"
        ).fetchone()[0]

        next_miscare_id = conn.execute(
            "SELECT COALESCE(MAX(ID), 0) + 1 FROM MISCARI_STOC"
        ).fetchone()[0]

        for pozitie in pozitii_factura:
            id_ast = int(pozitie["id_ast"])
            cantitate = float(pozitie["cantitate"])
            pret_achizitie = float(pozitie["pret_achizitie"])
            discount_linie = float(pozitie.get("discount_linie", 0.0))

            articol_existent = conn.execute(
                """
                SELECT COUNT(*)
                FROM ARTICOLE_STOC
                WHERE ID = ?
                """,
                (id_ast,)
            ).fetchone()[0]

            if articol_existent == 0:
                raise ValueError(f"Articolul cu ID {id_ast} nu mai există în ARTICOLE_STOC.")

            conn.execute(
                """
                INSERT INTO DETALII_FACTURA (
                    ID, ID_FIE, ID_AST, Cantitate_receptionata, Discount_linie
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    next_detaliu_id,
                    next_factura_id,
                    id_ast,
                    cantitate,
                    discount_linie
                )
            )
            next_detaliu_id += 1

            conn.execute(
                """
                UPDATE ARTICOLE_STOC
                SET Stoc_actual = Stoc_actual + ?,
                    Pret_achizitie = ?
                WHERE ID = ?
                """,
                (cantitate, pret_achizitie, id_ast)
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
                    "Intrare",
                    cantitate,
                    "FacturaIntrare",
                    next_factura_id,
                    f"Recepție factura {nr_factura}"
                )
            )
            next_miscare_id += 1

        return next_factura_id

    finally:
        conn.close()