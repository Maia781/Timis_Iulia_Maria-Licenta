from datetime import date, timedelta
import pandas as pd

from db.db_connection import get_connection
from services.produse_service import (
    calculeaza_cost_produs,
    calculeaza_pret_vanzare_produs,
    get_cost_istoric,
    get_tva_istoric,
)


TIPURI_VANDABILE = ("PreparatFinal", "Marfa")


def _get_interval(n_zile: int):
    today = date.today()
    start_date = today - timedelta(days=n_zile - 1)
    return start_date, today


def _resolve_interval(n_zile=30, data_start=None, data_sfarsit=None):
    if data_start is not None and data_sfarsit is not None:
        return data_start, data_sfarsit
    return _get_interval(n_zile)


def _safe_float(val):
    if val is None:
        return 0.0
    try:
        if pd.isna(val):
            return 0.0
    except Exception:
        pass
    return float(val)


def _calculeaza_pret_teoretic_curent(id_pft, cota_tva_curenta=0.0):
    cost = _safe_float(calculeaza_cost_produs(id_pft))
    cota_tva_curenta = _safe_float(cota_tva_curenta)

    conn = get_connection()
    try:
        adaos = conn.execute(
            """
            SELECT Adaos_comercial
            FROM PRODUSE_FINITE
            WHERE ID = ?
            """,
            (id_pft,)
        ).fetchone()

        adaos_comercial = _safe_float(adaos[0]) if adaos is not None else 0.0

        pret_fara_tva = cost * (1 + adaos_comercial)
        pret_cu_tva = pret_fara_tva * (1 + cota_tva_curenta)

        return round(pret_cu_tva, 2)
    finally:
        conn.close()


def _get_vanzari_detaliate(n_zile=30, data_start=None, data_sfarsit=None):
    conn = get_connection()

    try:
        start_date, end_date = _resolve_interval(
            n_zile=n_zile,
            data_start=data_start,
            data_sfarsit=data_sfarsit
        )

        df = conn.execute(
            """
            SELECT
                DV.ID,
                DV.ID_BVE,
                DV.ID_PFT,
                DV.Cantitate_vanduta,
                COALESCE(DV.Discount_linie, 0) AS Discount_linie,
                B.Data_ora,
                CAST(B.Data_ora AS DATE) AS Data,
                B.Metoda_plata,
                P.Denumire_preparat AS Produs,
                P.ID_CTE,
                C.Denumire AS Categorie,
                C.Cota_TVA,
                P.Tip_produs
            FROM DETALII_VANZARE DV
            JOIN BONURI_VANZARE B ON DV.ID_BVE = B.ID
            JOIN PRODUSE_FINITE P ON DV.ID_PFT = P.ID
            LEFT JOIN CATEGORII C ON P.ID_CTE = C.ID
            WHERE CAST(B.Data_ora AS DATE) BETWEEN ? AND ?
              AND P.Tip_produs IN ('PreparatFinal', 'Marfa')
            ORDER BY B.Data_ora DESC, DV.ID DESC
            """,
            (start_date, end_date)
        ).fetchdf()

        if df.empty:
            return df

        df["Data"] = pd.to_datetime(df["Data"], errors="coerce").dt.date
        df["Data_ora"] = pd.to_datetime(df["Data_ora"], errors="coerce")

        cache_costuri = {}
        cache_preturi = {}
        cache_tva = {}

        preturi_unitare = []
        costuri_unitare = []
        valori_brute = []
        valori_finale = []
        profituri = []
        valori_fara_tva = []
        valori_tva = []

        for _, row in df.iterrows():
            id_pft = int(row["ID_PFT"])
            cantitate = _safe_float(row["Cantitate_vanduta"])
            discount_linie = _safe_float(row["Discount_linie"])
            data_referinta = row["Data_ora"]

            cheie_cost = (id_pft, data_referinta)
            cheie_pret = (id_pft, data_referinta)
            cheie_tva = (id_pft, data_referinta)

            if cheie_cost not in cache_costuri:
                cost_istoric = get_cost_istoric(id_pft, data_referinta=data_referinta)
                cache_costuri[cheie_cost] = _safe_float(
                    cost_istoric if cost_istoric is not None else calculeaza_cost_produs(id_pft)
                )

            if cheie_pret not in cache_preturi:
                cache_preturi[cheie_pret] = _safe_float(
                    calculeaza_pret_vanzare_produs(
                        id_pft,
                        data_referinta=data_referinta
                    )
                )

            if cheie_tva not in cache_tva:
                tva_istoric = get_tva_istoric(id_pft, data_referinta=data_referinta)
                cache_tva[cheie_tva] = _safe_float(
                    tva_istoric if tva_istoric is not None else row.get("Cota_TVA", 0.0)
                )

            cost_unitar = cache_costuri[cheie_cost]
            pret_unitar = cache_preturi[cheie_pret]
            cota_tva = cache_tva[cheie_tva]

            valoare_bruta = cantitate * pret_unitar
            valoare_finala = max(0.0, valoare_bruta - discount_linie)

            valoare_fara_tva = valoare_finala / (1 + cota_tva) if cota_tva > 0 else valoare_finala
            valoare_tva = valoare_finala - valoare_fara_tva

            cost_total = cantitate * cost_unitar
            profit = valoare_fara_tva - cost_total

            preturi_unitare.append(round(pret_unitar, 2))
            costuri_unitare.append(round(cost_unitar, 2))
            valori_brute.append(round(valoare_bruta, 2))
            valori_finale.append(round(valoare_finala, 2))
            profituri.append(round(profit, 2))
            valori_fara_tva.append(round(valoare_fara_tva, 2))
            valori_tva.append(round(valoare_tva, 2))

        df["Pret_unitar_calculat"] = preturi_unitare
        df["Cost_unitar_calculat"] = costuri_unitare
        df["Valoare_bruta"] = valori_brute
        df["Valoare_finala"] = valori_finale
        df["Profit_estimativ"] = profituri
        df["Valoare_fara_TVA"] = valori_fara_tva
        df["Valoare_TVA"] = valori_tva

        return df

    finally:
        conn.close()


def get_dashboard_kpi(n_zile=7, data_start=None, data_sfarsit=None):
    conn = get_connection()

    try:
        today = date.today()
        df = _get_vanzari_detaliate(
            n_zile=n_zile,
            data_start=data_start,
            data_sfarsit=data_sfarsit
        )

        stoc_critic = conn.execute(
            """
            SELECT COUNT(*)
            FROM ARTICOLE_STOC
            WHERE Stoc_actual < Stoc_minim
            """
        ).fetchone()[0]

        valoare_stoc = conn.execute(
            """
            SELECT COALESCE(SUM(Stoc_actual * COALESCE(Pret_achizitie, 0)), 0)
            FROM ARTICOLE_STOC
            """
        ).fetchone()[0]

        if df.empty:
            return {
                "vanzari_azi": 0.0,
                "vanzari_perioada": 0.0,
                "profit_perioada": 0.0,
                "marja_proc": 0.0,
                "bonuri_azi": 0,
                "bonuri_perioada": 0,
                "valoare_medie_bon": 0.0,
                "stoc_critic": int(stoc_critic),
                "valoare_stoc": round(float(valoare_stoc), 2),
                "tva_perioada": 0.0,
            }

        vanzari_azi = _safe_float(df.loc[df["Data"] == today, "Valoare_finala"].sum())
        vanzari_perioada = _safe_float(df["Valoare_finala"].sum())
        vanzari_fara_tva_perioada = _safe_float(df["Valoare_fara_TVA"].sum())
        profit_perioada = _safe_float(df["Profit_estimativ"].sum())
        tva_perioada = _safe_float(df["Valoare_TVA"].sum()) if "Valoare_TVA" in df.columns else 0.0

        bonuri_azi = int(df.loc[df["Data"] == today, "ID_BVE"].nunique())
        bonuri_perioada = int(df["ID_BVE"].nunique())

        valoare_medie_bon = (
            round(vanzari_perioada / bonuri_perioada, 2)
            if bonuri_perioada > 0 else 0.0
        )

        marja_proc = (
            round((profit_perioada / vanzari_fara_tva_perioada) * 100, 2)
            if vanzari_fara_tva_perioada > 0 else 0.0
        )

        return {
            "vanzari_azi": round(vanzari_azi, 2),
            "vanzari_perioada": round(vanzari_perioada, 2),
            "profit_perioada": round(profit_perioada, 2),
            "marja_proc": marja_proc,
            "bonuri_azi": bonuri_azi,
            "bonuri_perioada": bonuri_perioada,
            "valoare_medie_bon": valoare_medie_bon,
            "stoc_critic": int(stoc_critic),
            "valoare_stoc": round(float(valoare_stoc), 2),
            "tva_perioada": round(tva_perioada, 2),
        }

    finally:
        conn.close()


def get_vanzari_pe_zile(n_zile=7, data_start=None, data_sfarsit=None):
    df = _get_vanzari_detaliate(
        n_zile=n_zile,
        data_start=data_start,
        data_sfarsit=data_sfarsit
    )

    if df.empty:
        return pd.DataFrame(columns=["Data", "Total_vanzari", "Profit_estimativ", "Numar_bonuri", "TVA_total"])

    result = (
        df.groupby("Data", as_index=False)
        .agg(
            Total_vanzari=("Valoare_finala", "sum"),
            Profit_estimativ=("Profit_estimativ", "sum"),
            Numar_bonuri=("ID_BVE", "nunique"),
            TVA_total=("Valoare_TVA", "sum"),
        )
        .sort_values("Data")
    )

    result["Total_vanzari"] = result["Total_vanzari"].round(2)
    result["Profit_estimativ"] = result["Profit_estimativ"].round(2)
    result["TVA_total"] = result["TVA_total"].round(2)

    return result


def get_top_produse_vandute(limit=10, n_zile=30, data_start=None, data_sfarsit=None):
    df = _get_vanzari_detaliate(
        n_zile=n_zile,
        data_start=data_start,
        data_sfarsit=data_sfarsit
    )

    if df.empty:
        return pd.DataFrame(
            columns=[
                "Produs",
                "Categorie",
                "Tip_produs",
                "Cantitate_totala",
                "Valoare_totala",
                "Profit_estimativ",
                "TVA_total",
            ]
        )

    result = (
        df.groupby(["Produs", "Categorie", "Tip_produs"], as_index=False)
        .agg(
            Cantitate_totala=("Cantitate_vanduta", "sum"),
            Valoare_totala=("Valoare_finala", "sum"),
            Profit_estimativ=("Profit_estimativ", "sum"),
            TVA_total=("Valoare_TVA", "sum"),
        )
        .sort_values(
            by=["Cantitate_totala", "Valoare_totala"],
            ascending=[False, False]
        )
        .head(limit)
    )

    result["Cantitate_totala"] = result["Cantitate_totala"].round(2)
    result["Valoare_totala"] = result["Valoare_totala"].round(2)
    result["Profit_estimativ"] = result["Profit_estimativ"].round(2)
    result["TVA_total"] = result["TVA_total"].round(2)

    return result


def get_stoc_critic():
    conn = get_connection()

    try:
        result = conn.execute(
            """
            SELECT
                ID,
                Denumire,
                Tip_articol,
                Unitate_de_masura,
                Stoc_actual,
                Stoc_minim,
                (Stoc_minim - Stoc_actual) AS Deficit
            FROM ARTICOLE_STOC
            WHERE Stoc_actual < Stoc_minim
            ORDER BY Deficit DESC, Denumire
            """
        ).fetchdf()

        return result

    finally:
        conn.close()


def get_ultimele_miscari_stoc(limit=10):
    conn = get_connection()

    try:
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
            LIMIT ?
            """,
            (limit,)
        ).fetchdf()

        return result

    finally:
        conn.close()


def get_vanzari_pe_metode_plata(n_zile=30, data_start=None, data_sfarsit=None):
    df = _get_vanzari_detaliate(
        n_zile=n_zile,
        data_start=data_start,
        data_sfarsit=data_sfarsit
    )

    if df.empty:
        return pd.DataFrame(columns=["Metoda_plata", "Numar_bonuri", "Total_incasari", "Profit_estimativ", "TVA_total"])

    result = (
        df.groupby("Metoda_plata", as_index=False)
        .agg(
            Numar_bonuri=("ID_BVE", "nunique"),
            Total_incasari=("Valoare_finala", "sum"),
            Profit_estimativ=("Profit_estimativ", "sum"),
            TVA_total=("Valoare_TVA", "sum"),
        )
        .sort_values("Total_incasari", ascending=False)
    )

    result["Total_incasari"] = result["Total_incasari"].round(2)
    result["Profit_estimativ"] = result["Profit_estimativ"].round(2)
    result["TVA_total"] = result["TVA_total"].round(2)

    return result


def get_consum_ingrediente(n_zile=30, limit=15, data_start=None, data_sfarsit=None):
    conn = get_connection()

    try:
        start_date, end_date = _resolve_interval(
            n_zile=n_zile,
            data_start=data_start,
            data_sfarsit=data_sfarsit
        )

        result = conn.execute(
            """
            SELECT
                AST.Denumire AS Articol,
                AST.Unitate_de_masura AS UM,
                SUM(DV.Cantitate_vanduta * R.Cantitate_necesara) AS Consum_total
            FROM DETALII_VANZARE DV
            JOIN BONURI_VANZARE B ON DV.ID_BVE = B.ID
            JOIN PRODUSE_FINITE P ON DV.ID_PFT = P.ID
            JOIN RETETAR R ON P.ID = R.ID_PFT
            JOIN ARTICOLE_STOC AST ON R.ID_AST = AST.ID
            WHERE CAST(B.Data_ora AS DATE) BETWEEN ? AND ?
              AND P.Tip_produs = 'PreparatFinal'
              AND R.ID_AST IS NOT NULL
            GROUP BY AST.Denumire, AST.Unitate_de_masura
            ORDER BY Consum_total DESC
            LIMIT ?
            """,
            (start_date, end_date, limit)
        ).fetchdf()

        return result

    finally:
        conn.close()


def get_cost_estimativ_preparate(limit=15):
    conn = get_connection()

    try:
        produse = conn.execute(
            """
            SELECT
                P.ID,
                P.Denumire_preparat,
                P.ID_CTE,
                C.Denumire AS Categorie,
                C.Cota_TVA,
                P.Tip_produs
            FROM PRODUSE_FINITE P
            LEFT JOIN CATEGORII C ON P.ID_CTE = C.ID
            WHERE P.Tip_produs IN ('PreparatFinal', 'Marfa')
            ORDER BY P.Denumire_preparat
            """
        ).fetchdf()

        if produse.empty:
            return pd.DataFrame(
                columns=[
                    "Produs",
                    "Categorie",
                    "TVA",
                    "Tip_produs",
                    "Cost_estimativ",
                    "Pret_teoretic",
                    "Marja_bruta",
                    "Marja_proc",
                ]
            )

        rows = []

        for _, row in produse.iterrows():
            id_pft = int(row["ID"])
            cost = _safe_float(calculeaza_cost_produs(id_pft))
            cota_tva = _safe_float(row.get("Cota_TVA", 0.0))
            pret_teoretic = _safe_float(_calculeaza_pret_teoretic_curent(id_pft, cota_tva))

            pret_fara_tva = pret_teoretic / (1 + cota_tva) if cota_tva > 0 else pret_teoretic
            marja_bruta = pret_fara_tva - cost
            marja_proc = (marja_bruta / pret_fara_tva * 100) if pret_fara_tva > 0 else 0.0

            rows.append({
                "Produs": row["Denumire_preparat"],
                "Categorie": row["Categorie"],
                "TVA": round(cota_tva * 100, 2),
                "Tip_produs": row["Tip_produs"],
                "Cost_estimativ": round(cost, 2),
                "Pret_teoretic": round(pret_teoretic, 2),
                "Marja_bruta": round(marja_bruta, 2),
                "Marja_proc": round(marja_proc, 2),
            })

        result = pd.DataFrame(rows)
        result = result.sort_values(
            by=["Marja_bruta", "Produs"],
            ascending=[False, True]
        ).head(limit)

        return result

    finally:
        conn.close()