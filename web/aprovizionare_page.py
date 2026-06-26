import streamlit as st
import pandas as pd
from datetime import date, timedelta

from utils.export_utils import export_csv_curat
from services.aprovizionare_service import (
    get_recomandari_aprovizionare,
    get_indicatori_aprovizionare
)


def _format_styler(styler, coloane_2_zecimale=None, coloane_intregi=None): #pentru formatarea valorilor din tabel
    format_dict = {} #aici se salveaza regulile de formare

    if coloane_2_zecimale:
        for col in coloane_2_zecimale:
            format_dict[col] = "{:.2f}"

    if coloane_intregi:
        for col in coloane_intregi:
            format_dict[col] = "{:.0f}"

    return styler.format(format_dict)


def _style_prioritate(df): #coloreaza valorile din coloana prioritate
    def color_prioritate(val):
        if pd.isna(val): #daca e lipsa nu se aplica niciun stil
            return ""

        val = str(val).strip().lower()

        if val == "ridicată":
            return "background-color: #dc3545; color: white; font-weight: 700;"
        if val == "medie":
            return "background-color: #fff3cd; color: #856404; font-weight: 600;"
        if val == "scăzută":
            return "background-color: #d4edda; color: #155724; font-weight: 600;"

        return ""

    return df.style.map(color_prioritate, subset=["Prioritate"])


def show_aprovizionare_page():
    st.header("Plan aprovizionare")
    st.caption(
        "Recomandări automate de aprovizionare pe baza stocului actual, "
        "stocului minim și forecastului de consum."
    )

    c1, c2 = st.columns(2)

    with c1:
        perioada_selectata = st.selectbox(
            "Perioadă istoric analizată",
            ["Ultimele 7 zile", "Ultimele 30 zile", "Perioadă personalizată"],
            index=1, #implicit este 30 de zile
            key="aprov_perioada_selectata"
        )

    with c2:
        perioada_predictie_selectata = st.selectbox(
            "Perioadă estimare",
            ["Următoarele 3 zile", "Următoarele 7 zile", "Următoarele 14 zile", "Perioadă personalizată"],
            index=1,
            key="aprov_perioada_predictie_selectata"
        )

    azi = date.today()
    data_start = None
    data_sfarsit = None

    if perioada_selectata == "Ultimele 7 zile":
        zile_istoric = 7
        data_start = azi - timedelta(days=6) #include si data curenta
        data_sfarsit = azi

    elif perioada_selectata == "Ultimele 30 zile":
        zile_istoric = 30
        data_start = azi - timedelta(days=29)
        data_sfarsit = azi

    else: #perioada personalizata
        col_data_1, col_data_2 = st.columns(2)

        with col_data_1:
            data_start = st.date_input(
                "Data început",
                value=azi - timedelta(days=29),
                key="aprov_data_start"
            )

        with col_data_2:
            data_sfarsit = st.date_input(
                "Data sfârșit",
                value=azi,
                key="aprov_data_sfarsit"
            )

        if data_start > data_sfarsit:
            st.error("Data de început nu poate fi mai mare decât data de sfârșit.")
            return

        zile_istoric = (data_sfarsit - data_start).days + 1

    data_predictie_start = None
    data_predictie_sfarsit = None

    if perioada_predictie_selectata == "Următoarele 3 zile":
        zile_predictie = 3
        data_predictie_start = azi + timedelta(days=1)
        data_predictie_sfarsit = azi + timedelta(days=3)

    elif perioada_predictie_selectata == "Următoarele 7 zile":
        zile_predictie = 7
        data_predictie_start = azi + timedelta(days=1)
        data_predictie_sfarsit = azi + timedelta(days=7)

    elif perioada_predictie_selectata == "Următoarele 14 zile":
        zile_predictie = 14
        data_predictie_start = azi + timedelta(days=1)
        data_predictie_sfarsit = azi + timedelta(days=14)

    else:
        col_pred_1, col_pred_2 = st.columns(2)

        with col_pred_1:
            data_predictie_start = st.date_input(
                "Data început estimare",
                value=azi + timedelta(days=1),
                key="aprov_predictie_start"
            )

        with col_pred_2:
            data_predictie_sfarsit = st.date_input(
                "Data sfârșit estimare",
                value=azi + timedelta(days=7),
                key="aprov_predictie_sfarsit"
            )

        if data_predictie_start > data_predictie_sfarsit:
            st.error("Data de început a estimării nu poate fi mai mare decât data de sfârșit.")
            return

        zile_predictie = (data_predictie_sfarsit - data_predictie_start).days + 1

    indicatori = get_indicatori_aprovizionare(
        zile_istoric=zile_istoric,
        zile_predictie=zile_predictie,
        data_start=data_start,
        data_sfarsit=data_sfarsit
    )

    recomandari_df = get_recomandari_aprovizionare( #se cere tabelul complet al recomadarilor
        zile_istoric=zile_istoric,
        zile_predictie=zile_predictie,
        data_start=data_start,
        data_sfarsit=data_sfarsit
    )

    if perioada_selectata == "Perioadă personalizată":
        st.info(
            f"Perioada istorică selectată este: **{data_start.strftime('%d-%m-%Y')} - {data_sfarsit.strftime('%d-%m-%Y')}**."
        )
    else:
        st.info(f"Perioada istorică selectată este: **{perioada_selectata}**.")

    if perioada_predictie_selectata == "Perioadă personalizată":
        st.info(
            f"Perioada estimată este: **{data_predictie_start.strftime('%d-%m-%Y')} - {data_predictie_sfarsit.strftime('%d-%m-%Y')}**."
        )
    else:
        st.info(f"Perioada estimată este: **{perioada_predictie_selectata}**.")

    st.markdown("## Indicatori aprovizionare")

    k1, k2, k3 = st.columns(3) #creeaza 3 coloane pt cei 3 indicatori

    with k1:
        st.metric("Articole de comandat", indicatori["articole_de_comandat"])

    with k2:
        st.metric(
            "Cantitate totală recomandată",
            f"{indicatori['cantitate_totala_recomandata']:.2f}"
        )

    with k3:
        st.metric("Prioritate ridicată", indicatori["articole_prioritate_ridicata"])

    st.divider() #adauga o linie de separare

    st.subheader("Recomandări de aprovizionare")

    if recomandari_df.empty:
        st.success("Nu există articole care necesită aprovizionare în perioada selectată.")
        return

#Construim graficul
    chart_df = recomandari_df.copy()
    chart_df = chart_df.sort_values(by="Cantitate_recomandata", ascending=False).head(15)
    chart_df = chart_df.set_index("Denumire")

    st.bar_chart(
        chart_df[["Cantitate_recomandata"]],
        use_container_width=True
    )

    afisare_df = recomandari_df.copy()

    for col in [
        "Stoc_actual",
        "Stoc_minim",
        "Consum_mediu_zilnic",
        "Consum_estimat",
        "Stoc_estimat_dupa_predictie",
        "Cantitate_recomandata"
    ]:
        if col in afisare_df.columns:
            afisare_df[col] = afisare_df[col].round(2)

    afisare_df = afisare_df.rename(columns={
        "Denumire": "Articol",
        "Unitate_de_masura": "UM",
        "Stoc_actual": "Stoc actual",
        "Stoc_minim": "Stoc minim",
        "Consum_mediu_zilnic": "Consum mediu/zi",
        "Consum_estimat": f"Consum estimat {zile_predictie} zile",
        "Stoc_estimat_dupa_predictie": "Stoc estimat după forecast",
        "Cantitate_recomandata": "Cantitate recomandată",
        "Prioritate": "Prioritate"
    })

    tabel_afisare = afisare_df[[
        "Articol",
        "UM",
        "Stoc actual",
        "Stoc minim",
        "Consum mediu/zi",
        f"Consum estimat {zile_predictie} zile",
        "Stoc estimat după forecast",
        "Cantitate recomandată",
        "Prioritate"
    ]]

    styled_tabel = _style_prioritate(tabel_afisare)
    styled_tabel = _format_styler(
        styled_tabel,
        coloane_2_zecimale=[
            "Stoc actual",
            "Stoc minim",
            "Consum mediu/zi",
            f"Consum estimat {zile_predictie} zile",
            "Stoc estimat după forecast",
            "Cantitate recomandată"
        ]
    )

    st.dataframe(
        styled_tabel,
        use_container_width=True,
        hide_index=True
    )

    export_df = recomandari_df.copy()

    coloane_numerice = [
        "Stoc_actual",
        "Stoc_minim",
        "Consum_mediu_zilnic",
        "Consum_estimat",
        "Stoc_estimat_dupa_predictie",
        "Cantitate_recomandata"
    ]

    for col in coloane_numerice:
        if col in export_df.columns:
            export_df[col] = export_df[col].round(2)

    csv_aprov = export_csv_curat(recomandari_df)

    st.download_button(
        label="Descarcă Plan aprovizionare CSV",
        data=csv_aprov,
        file_name="plan_aprovizionare.csv",
        mime="text/csv"
    )

    st.info(
        "Cantitatea recomandată este calculată astfel: "
        "diferența dintre stocul minim și stocul estimat după perioada de forecast, "
        "ajustată cu un buffer de siguranță. "
        "Dacă rezultatul este pozitiv, articolul este propus pentru aprovizionare."
    )