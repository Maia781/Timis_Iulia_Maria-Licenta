import streamlit as st
import pandas as pd
from datetime import date, timedelta

from utils.export_utils import export_csv_curat
from services.forecast_service import (
    get_forecast_consum_ingrediente,
    get_top_risc_stoc_forecast
)


def _format_styler(styler, coloane_2_zecimale=None, coloane_intregi=None):
    format_dict = {}

    if coloane_2_zecimale:
        for col in coloane_2_zecimale:
            format_dict[col] = "{:.2f}"

    if coloane_intregi:
        for col in coloane_intregi:
            format_dict[col] = "{:.0f}"

    return styler.format(format_dict)


def show_forecast_page():
    st.header("Forecast consum și stoc")
    st.caption("Estimare a consumului de ingrediente pe baza istoricului vânzărilor și a rețetarului extins.")

    c1, c2 = st.columns(2)

    with c1:
        perioada_selectata = st.selectbox(
            "Perioadă istoric analizată",
            ["Ultimele 7 zile", "Ultimele 30 zile", "Perioadă personalizată"],
            index=1
        )

    with c2:
        perioada_predictie_selectata = st.selectbox(
            "Perioadă estimare",
            ["Următoarele 3 zile", "Următoarele 7 zile", "Următoarele 14 zile", "Perioadă personalizată"],
            index=1
        )

    azi = date.today()
    data_start = None
    data_sfarsit = None

    if perioada_selectata == "Ultimele 7 zile":
        zile_istoric = 7
        data_start = azi - timedelta(days=6)
        data_sfarsit = azi

    elif perioada_selectata == "Ultimele 30 zile":
        zile_istoric = 30
        data_start = azi - timedelta(days=29)
        data_sfarsit = azi

    else:
        col_data_1, col_data_2 = st.columns(2)

        with col_data_1:
            data_start = st.date_input(
                "Data început",
                value=azi - timedelta(days=29),
                key="forecast_data_start"
            )

        with col_data_2:
            data_sfarsit = st.date_input(
                "Data sfârșit",
                value=azi,
                key="forecast_data_sfarsit"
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
                "Data început predicție",
                value=azi + timedelta(days=1),
                key="forecast_predictie_start"
            )

        with col_pred_2:
            data_predictie_sfarsit = st.date_input(
                "Data sfârșit predicție",
                value=azi + timedelta(days=7),
                key="forecast_predictie_sfarsit"
            )

        if data_predictie_start > data_predictie_sfarsit:
            st.error("Data de început a predicției nu poate fi mai mare decât data de sfârșit.")
            return

        zile_predictie = (data_predictie_sfarsit - data_predictie_start).days + 1

    forecast_df = get_forecast_consum_ingrediente(
        zile_istoric=zile_istoric,
        zile_predictie=zile_predictie,
        data_start=data_start,
        data_sfarsit=data_sfarsit
    )

    risc_df = get_top_risc_stoc_forecast(
        zile_istoric=zile_istoric,
        zile_predictie=zile_predictie,
        limit=15,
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

    st.markdown("## Indicatori forecast")

    total_articole = len(forecast_df)
    articole_cu_risc = len(risc_df)

    if not forecast_df.empty:
        consum_total_estimativ = round(float(forecast_df["Consum_estimat"].sum()), 2)
    else:
        consum_total_estimativ = 0.0

    k1, k2, k3 = st.columns(3)

    with k1:
        st.metric("Articole analizate", total_articole)

    with k2:
        st.metric("Articole cu risc", articole_cu_risc)

    with k3:
        if perioada_predictie_selectata == "Perioadă personalizată":
            st.metric(
                "Consum estimat în perioada selectată",
                f"{consum_total_estimativ:.2f}"
            )
        else:
            st.metric(
                f"Consum estimat în {zile_predictie} zile",
                f"{consum_total_estimativ:.2f}"
            )

    st.divider()

    st.subheader("Articole cu risc de lipsă stoc")

    if risc_df.empty:
        st.success("Nu există articole estimate sub stocul minim în perioada selectată.")
    else:
        risc_afisare = risc_df.copy()

        for col in [
            "Stoc_actual", "Stoc_minim", "Consum_total_istoric",
            "Consum_mediu_zilnic", "Consum_estimat", "Stoc_estimat_dupa_predictie"
        ]:
            if col in risc_afisare.columns:
                risc_afisare[col] = risc_afisare[col].round(2)

        risc_afisare = risc_afisare.rename(columns={
            "Denumire": "Articol",
            "Unitate_de_masura": "UM",
            "Stoc_actual": "Stoc actual",
            "Stoc_minim": "Stoc minim",
            "Consum_total_istoric": "Consum istoric",
            "Consum_mediu_zilnic": "Consum mediu/zi",
            "Consum_estimat": f"Consum estimat {zile_predictie} zile",
            "Stoc_estimat_dupa_predictie": "Stoc estimat după forecast",
            "Status_stoc": "Status"
        })

        styled_risc = risc_afisare[[
            "Articol", "UM", "Stoc actual", "Stoc minim",
            "Consum mediu/zi", f"Consum estimat {zile_predictie} zile",
            "Stoc estimat după forecast", "Status"
        ]].style

        styled_risc = _format_styler(
            styled_risc,
            coloane_2_zecimale=[
                "Stoc actual",
                "Stoc minim",
                "Consum mediu/zi",
                f"Consum estimat {zile_predictie} zile",
                "Stoc estimat după forecast"
            ]
        )

        st.dataframe(
            styled_risc,
            use_container_width=True,
            hide_index=True
        )

    st.divider()

    st.subheader("Forecast complet ingrediente")

    if forecast_df.empty:
        st.info("Nu există suficiente date pentru forecast.")
    else:
        chart_df = forecast_df.copy()
        chart_df = chart_df.sort_values(by="Consum_estimat", ascending=False)
        chart_df = chart_df[chart_df["Consum_estimat"] > 0.1].head(15)
        chart_df = chart_df.set_index("Denumire")

        st.bar_chart(
            chart_df[["Consum_estimat"]],
            use_container_width=True
        )

        forecast_afisare = forecast_df.copy()

        for col in [
            "Stoc_actual", "Stoc_minim", "Consum_total_istoric",
            "Consum_mediu_zilnic", "Consum_estimat", "Stoc_estimat_dupa_predictie"
        ]:
            if col in forecast_afisare.columns:
                forecast_afisare[col] = forecast_afisare[col].round(2)

        forecast_afisare = forecast_afisare.rename(columns={
            "Denumire": "Articol",
            "Unitate_de_masura": "UM",
            "Stoc_actual": "Stoc actual",
            "Stoc_minim": "Stoc minim",
            "Consum_total_istoric": "Consum istoric",
            "Consum_mediu_zilnic": "Consum mediu/zi",
            "Consum_estimat": f"Consum estimat {zile_predictie} zile",
            "Stoc_estimat_dupa_predictie": "Stoc estimat după forecast",
            "Status_stoc": "Status"
        })

        def highlight_risc(val):
            if val == "Risc":
                return "background-color: #dc3545; color: white; font-weight: 700;"
            return ""

        styled_forecast = forecast_afisare[[
            "Articol", "UM", "Stoc actual", "Stoc minim",
            "Consum istoric", "Consum mediu/zi",
            f"Consum estimat {zile_predictie} zile",
            "Stoc estimat după forecast", "Status"
        ]].style.map(
            highlight_risc,
            subset=["Status"]
        )

        styled_forecast = _format_styler(
            styled_forecast,
            coloane_2_zecimale=[
                "Stoc actual",
                "Stoc minim",
                "Consum istoric",
                "Consum mediu/zi",
                f"Consum estimat {zile_predictie} zile",
                "Stoc estimat după forecast"
            ]
        )

        st.dataframe(
            styled_forecast,
            use_container_width=True,
            hide_index=True
        )

        forecast_export = forecast_df.copy()

        for col in forecast_export.columns:
            if pd.api.types.is_numeric_dtype(forecast_export[col]):
                forecast_export[col] = forecast_export[col].round(2)

        forecast_export = forecast_df.copy()

        coloane_numerice = [
            "Stoc_actual", "Stoc_minim",
            "Consum_total_istoric", "Consum_mediu_zilnic",
            "Consum_estimat", "Stoc_estimat_dupa_predictie"
        ]

        for col in coloane_numerice:
            if col in forecast_export.columns:
                forecast_export[col] = forecast_export[col].round(2)

        csv_forecast = export_csv_curat(forecast_df)

        st.download_button(
            label="Descarcă Forecast CSV",
            data=csv_forecast,
            file_name="forecast_consum_ingrediente.csv",
            mime="text/csv"
        )

    st.info(
        "Forecastul este calculat prin metoda consumului mediu zilnic pe baza "
        "vânzărilor istorice și a rețetarului extins, incluzând și componentele provenite din subpreparate."
    )