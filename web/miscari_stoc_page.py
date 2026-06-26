import streamlit as st
import pandas as pd
from services.miscari_stoc_service import get_all_miscari_stoc


def show_miscari_stoc_page():
    st.header("Mișcări stoc")

    miscari = get_all_miscari_stoc()

    if miscari.empty:
        st.info("Nu există mișcări de stoc înregistrate.")
        return

    # =========================
    # FILTRE
    # =========================
    st.subheader("Filtre")

    miscari["Data_miscare"] = pd.to_datetime(miscari["Data_miscare"])

    col_f1, col_f2, col_f3, col_f4 = st.columns(4)

    with col_f1:
        articole = sorted(miscari["Articol"].dropna().unique())
        articol_selectat = st.selectbox("Articol", ["Toate"] + list(articole))

    with col_f2:
        tipuri = sorted(miscari["Tip_miscare"].dropna().unique())
        tip_selectat = st.selectbox("Tip mișcare", ["Toate"] + list(tipuri))

    with col_f3:
        surse = sorted(miscari["Sursa_tip"].dropna().unique())
        sursa_selectata = st.selectbox("Sursă", ["Toate"] + list(surse))

    with col_f4:
        data_start = st.date_input("De la", value=None, key="miscari_start")

    data_end = st.date_input("Până la", value=None, key="miscari_end")


    miscari_filtrate = miscari.copy()

    if articol_selectat != "Toate":
        miscari_filtrate = miscari_filtrate[
            miscari_filtrate["Articol"] == articol_selectat
        ]

    if tip_selectat != "Toate":
        miscari_filtrate = miscari_filtrate[
            miscari_filtrate["Tip_miscare"] == tip_selectat
        ]

    if sursa_selectata != "Toate":
        miscari_filtrate = miscari_filtrate[
            miscari_filtrate["Sursa_tip"] == sursa_selectata
        ]

    if data_start:
        miscari_filtrate = miscari_filtrate[
            miscari_filtrate["Data_miscare"].dt.date >= data_start
        ]

    if data_end:
        miscari_filtrate = miscari_filtrate[
            miscari_filtrate["Data_miscare"].dt.date <= data_end
        ]

    st.caption(f"Mișcări afișate: {len(miscari_filtrate)} din {len(miscari)}")

    miscari_afisare = miscari_filtrate.copy()

    # format dată/oră
    miscari_afisare["Data_miscare"] = miscari_afisare["Data_miscare"].dt.strftime("%Y-%m-%d %H:%M:%S")

    # redenumire coloane pentru UI
    miscari_afisare = miscari_afisare.rename(columns={
        "Tip_miscare": "Tip mișcare",
        "Cantitate": "Cantitate",
        "Data_miscare": "Data mișcare",
        "Sursa_tip": "Sursă",
        "Sursa_id": "ID sursă",
        "Observatii": "Observații"
    })

    st.subheader("Istoric mișcări stoc")

    st.dataframe(
        miscari_afisare,
        width="stretch",
        hide_index=True
    )