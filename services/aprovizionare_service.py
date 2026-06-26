from services.forecast_service import get_forecast_consum_ingrediente


def get_recomandari_aprovizionare(zile_istoric=30, zile_predictie=7, data_start=None, data_sfarsit=None):
    df = get_forecast_consum_ingrediente(
        zile_istoric=zile_istoric,
        zile_predictie=zile_predictie,
        data_start=data_start,
        data_sfarsit=data_sfarsit
    )

    if df.empty:
        return df

    recomandari_df = df.copy()

    buffer = 1.2 #coeficient de siguranta, calculul este marit cu 20%

    recomandari_df["Cantitate_recomandata"] = (
        (recomandari_df["Stoc_minim"] - recomandari_df["Stoc_estimat_dupa_predictie"]) * buffer
    ).clip(lower=0)

    recomandari_df["Cantitate_recomandata"] = recomandari_df["Cantitate_recomandata"].round(2)

    recomandari_df = recomandari_df[recomandari_df["Cantitate_recomandata"] > 0].copy() #pastram doar articolele ce au cantitatea mai amare decat 0

    if recomandari_df.empty:
        return recomandari_df

    def calculeaza_prioritate(row):
        stoc_estimat = float(row["Stoc_estimat_dupa_predictie"])
        stoc_minim = float(row["Stoc_minim"])

        if stoc_estimat < 0:
            return "Ridicată"
        if stoc_estimat < stoc_minim:
            return "Medie"
        return "Scăzută"

    recomandari_df["Prioritate"] = recomandari_df.apply(calculeaza_prioritate, axis=1) #se calculeaza prioritatea pe fiecare rand

    recomandari_df = recomandari_df.sort_values(
        by=["Stoc_estimat_dupa_predictie", "Cantitate_recomandata", "Consum_estimat"],  #lista incepe cu articolele cele mai urgente
        ascending=[True, False, False]
    )

    return recomandari_df.reset_index(drop=True)


def get_indicatori_aprovizionare(zile_istoric=30, zile_predictie=7, data_start=None, data_sfarsit=None):
    df = get_recomandari_aprovizionare(
        zile_istoric=zile_istoric,
        zile_predictie=zile_predictie,
        data_start=data_start,
        data_sfarsit=data_sfarsit
    )

    if df.empty:
        return {
            "articole_de_comandat": 0,
            "cantitate_totala_recomandata": 0.0,
            "articole_prioritate_ridicata": 0
        }

    return {
        "articole_de_comandat": int(len(df)),
        "cantitate_totala_recomandata": round(float(df["Cantitate_recomandata"].sum()), 2),
        "articole_prioritate_ridicata": int((df["Prioritate"] == "Ridicată").sum())
    }