from datetime import date, timedelta
from db.db_connection import get_connection


def get_forecast_consum_ingrediente(zile_istoric=30, zile_predictie=7, data_start=None, data_sfarsit=None):
    conn = get_connection()

    try:
        if data_start is not None and data_sfarsit is not None:
            start_date = data_start
            today = data_sfarsit
        else:
            today = date.today()
            start_date = today - timedelta(days=zile_istoric - 1)

        result = conn.execute(
            """
            WITH RECURSIVE retetar_extins AS (
                -- nivel 1: retetar direct
                SELECT
                    R.ID_PFT,
                    R.ID_AST,
                    R.ID_PFT_COMPONENTA,
                    R.Cantitate_necesara
                FROM RETETAR R

                UNION ALL

                -- nivel recursiv: subpreparate
                SELECT
                    RE.ID_PFT,
                    R2.ID_AST,
                    R2.ID_PFT_COMPONENTA,
                    RE.Cantitate_necesara * R2.Cantitate_necesara
                FROM retetar_extins RE
                JOIN RETETAR R2
                    ON RE.ID_PFT_COMPONENTA = R2.ID_PFT
            ),

            consum_total AS (
                SELECT
                    AST.ID,
                    AST.Denumire,
                    AST.Unitate_de_masura,
                    AST.Stoc_actual,
                    AST.Stoc_minim,
                    CAST(B.Data_ora AS DATE) AS zi,
                    SUM(DV.Cantitate_vanduta * RE.Cantitate_necesara) AS consum
                FROM DETALII_VANZARE DV
                JOIN BONURI_VANZARE B ON DV.ID_BVE = B.ID
                JOIN retetar_extins RE ON DV.ID_PFT = RE.ID_PFT
                JOIN ARTICOLE_STOC AST ON RE.ID_AST = AST.ID
                WHERE CAST(B.Data_ora AS DATE) BETWEEN ? AND ?
                GROUP BY
                    AST.ID,
                    AST.Denumire,
                    AST.Unitate_de_masura,
                    AST.Stoc_actual,
                    AST.Stoc_minim,
                    zi
            ),

            consum_istoric AS (
                SELECT
                    ID,
                    Denumire,
                    Unitate_de_masura,
                    Stoc_actual,
                    Stoc_minim,
                    ROUND(SUM(consum), 4) AS Consum_total_istoric,
                    ROUND(AVG(consum), 4) AS Consum_mediu_zilnic
                FROM consum_total
                GROUP BY
                    ID,
                    Denumire,
                    Unitate_de_masura,
                    Stoc_actual,
                    Stoc_minim
            )

            SELECT
                ID,
                Denumire,
                Unitate_de_masura,
                Stoc_actual,
                Stoc_minim,
                Consum_total_istoric,
                Consum_mediu_zilnic,
                ROUND(Consum_mediu_zilnic * ?, 4) AS Consum_estimat,
                ROUND(Stoc_actual - (Consum_mediu_zilnic * ?), 4) AS Stoc_estimat_dupa_predictie,
                CASE
                    WHEN Stoc_actual - (Consum_mediu_zilnic * ?) < Stoc_minim THEN 'Risc'
                    ELSE 'OK'
                END AS Status_stoc
            FROM consum_istoric
            ORDER BY Consum_estimat DESC, Denumire
            """,
            (
                start_date,
                today,
                zile_predictie,
                zile_predictie,
                zile_predictie
            )
        ).fetchdf()

        return result

    finally:
        conn.close()


def get_top_risc_stoc_forecast(zile_istoric=30, zile_predictie=7, limit=15, data_start=None, data_sfarsit=None):
    df = get_forecast_consum_ingrediente(
        zile_istoric=zile_istoric,
        zile_predictie=zile_predictie,
        data_start=data_start,
        data_sfarsit=data_sfarsit
    )

    if df.empty:
        return df

    df_risc = df[df["Status_stoc"] == "Risc"].copy()
    df_risc = df_risc.sort_values(
        by=["Stoc_estimat_dupa_predictie", "Consum_estimat"],
        ascending=[True, False]
    )

    return df_risc.head(limit)