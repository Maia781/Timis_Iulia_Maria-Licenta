import pandas as pd


def export_csv_curat(df, coloane_numerice=None):
    export_df = df.copy()

    # Dacă nu specifici coloane, le ia automat pe toate numerice
    if coloane_numerice is None:
        coloane_numerice = export_df.select_dtypes(include=["number"]).columns

    for col in coloane_numerice:
        if col in export_df.columns:
            export_df[col] = pd.to_numeric(export_df[col], errors="coerce").round(2)

    return export_df.to_csv(
        index=False,
        sep=";",
        decimal=","
    ).encode("utf-8-sig")  #pt ca fisierul să fie deschis corect cu diacritice