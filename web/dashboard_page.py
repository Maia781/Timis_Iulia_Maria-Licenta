import streamlit as st
import pandas as pd
from datetime import date, timedelta

from utils.export_utils import export_csv_curat
from services.dashboard_service import (
    get_dashboard_kpi,
    get_vanzari_pe_zile,
    get_top_produse_vandute,
    get_stoc_critic,
    get_ultimele_miscari_stoc,
    get_vanzari_pe_metode_plata,
    get_consum_ingrediente,
    get_cost_estimativ_preparate
)


def _format_dataframe_numerice(df, coloane):
    rezultat = df.copy()
    for col in coloane:
        if col in rezultat.columns:
            rezultat[col] = pd.to_numeric(rezultat[col], errors="coerce").round(2)
    return rezultat


def _format_styler(styler, coloane_2_zecimale=None, coloane_intregi=None):
    format_dict = {}

    if coloane_2_zecimale:
        for col in coloane_2_zecimale:
            format_dict[col] = "{:.2f}"

    if coloane_intregi:
        for col in coloane_intregi:
            format_dict[col] = "{:.0f}"

    return styler.format(format_dict)


def _style_stoc_critic(df):
    def highlight_deficit(row):
        deficit = pd.to_numeric(row.get("Deficit", 0), errors="coerce")
        stoc_actual = pd.to_numeric(row.get("Stoc actual", 0), errors="coerce")
        stoc_minim = pd.to_numeric(row.get("Stoc minim", 0), errors="coerce")

        if pd.notna(deficit) and deficit > 0:
            if pd.notna(stoc_minim) and stoc_minim > 0 and stoc_actual <= 0:
                return ["background-color: #f8d7da; color: #721c24; font-weight: 600;"] * len(row)
            return ["background-color: #fff3cd; color: #856404;"] * len(row)

        return [""] * len(row)

    return df.style.apply(highlight_deficit, axis=1)


def _style_marja(df):
    def color_marja(val):
        val = pd.to_numeric(val, errors="coerce")
        if pd.isna(val):
            return ""
        if val < 15:
            return "background-color: #f8d7da; color: #721c24; font-weight: 600;"
        if val < 30:
            return "background-color: #fff3cd; color: #856404;"
        return "background-color: #d4edda; color: #155724; font-weight: 600;"

    def color_profit(val):
        val = pd.to_numeric(val, errors="coerce")
        if pd.isna(val):
            return ""
        if val < 0:
            return "background-color: #f8d7da; color: #721c24; font-weight: 600;"
        if val == 0:
            return "background-color: #fff3cd; color: #856404;"
        return "background-color: #d4edda; color: #155724;"

    style = df.style

    if "Marjă %" in df.columns:
        style = style.map(color_marja, subset=["Marjă %"])

    if "Marjă brută" in df.columns:
        style = style.map(color_profit, subset=["Marjă brută"])

    if "Profit estimativ" in df.columns:
        style = style.map(color_profit, subset=["Profit estimativ"])

    return style


def _style_top_produse(df):
    def color_profit(val):
        val = pd.to_numeric(val, errors="coerce")
        if pd.isna(val):
            return ""
        if val < 0:
            return "background-color: #f8d7da; color: #721c24; font-weight: 600;"
        if val > 0:
            return "background-color: #d4edda; color: #155724;"
        return ""

    def color_cantitate(val):
        val = pd.to_numeric(val, errors="coerce")
        if pd.isna(val):
            return ""
        if val >= 20:
            return "background-color: #d4edda; color: #155724; font-weight: 600;"
        if val >= 10:
            return "background-color: #fff3cd; color: #856404;"
        return ""

    style = df.style

    if "Cantitate totală" in df.columns:
        style = style.map(color_cantitate, subset=["Cantitate totală"])

    if "Profit estimativ" in df.columns:
        style = style.map(color_profit, subset=["Profit estimativ"])

    return style


def _style_miscari(df):
    def color_tip_miscare(val):
        if pd.isna(val):
            return ""
        val = str(val).strip().lower()
        if val == "intrare":
            return "background-color: #d4edda; color: #155724; font-weight: 600;"
        if val == "iesire":
            return "background-color: #fff3cd; color: #856404; font-weight: 600;"
        return ""

    style = df.style
    if "Tip mișcare" in df.columns:
        style = style.map(color_tip_miscare, subset=["Tip mișcare"])

    return style


def show_dashboard_page():
    st.header("Dashboard BI")
    st.caption("Analiză operațională și comercială pentru gestiunea restaurantului")

    st.markdown("### Filtru analiză")

    col_filtru_1, col_filtru_2, col_filtru_3 = st.columns([1.2, 2, 2])

    with col_filtru_1:
        perioada_selectata = st.selectbox(
            "Perioadă",
            ["Ultimele 7 zile", "Ultimele 30 zile", "Perioadă personalizată"],
            index=0
        )

    azi = date.today()

    data_start = None
    data_sfarsit = None

    if perioada_selectata == "Ultimele 7 zile":
        n_zile = 7
        data_start = azi - timedelta(days=6)
        data_sfarsit = azi

    elif perioada_selectata == "Ultimele 30 zile":
        n_zile = 30
        data_start = azi - timedelta(days=29)
        data_sfarsit = azi

    else:
        col_data_1, col_data_2 = st.columns(2)

        with col_data_1:
            data_start = st.date_input(
                "Data început",
                value=azi - timedelta(days=6),
                key="dashboard_data_start"
            )

        with col_data_2:
            data_sfarsit = st.date_input(
                "Data sfârșit",
                value=azi,
                key="dashboard_data_sfarsit"
            )

        if data_start > data_sfarsit:
            st.error("Data de început nu poate fi mai mare decât data de sfârșit.")
            return

        n_zile = (data_sfarsit - data_start).days + 1

    kpi = get_dashboard_kpi(
        n_zile=n_zile,
        data_start=data_start,
        data_sfarsit=data_sfarsit
    )
    vanzari_zile_df = get_vanzari_pe_zile(
        n_zile=n_zile,
        data_start=data_start,
        data_sfarsit=data_sfarsit
    )
    top_produse_df = get_top_produse_vandute(
        limit=10,
        n_zile=n_zile,
        data_start=data_start,
        data_sfarsit=data_sfarsit
    )
    stoc_critic_df = get_stoc_critic()
    miscari_df = get_ultimele_miscari_stoc(limit=10)
    metode_plata_df = get_vanzari_pe_metode_plata(
        n_zile=n_zile,
        data_start=data_start,
        data_sfarsit=data_sfarsit
    )
    consum_df = get_consum_ingrediente(
        n_zile=n_zile,
        limit=15,
        data_start=data_start,
        data_sfarsit=data_sfarsit
    )
    costuri_df = get_cost_estimativ_preparate(limit=15)

    with col_filtru_2:
        if perioada_selectata == "Perioadă personalizată":
            st.info(
                f"Perioada selectată pentru analiză este: **{data_start.strftime('%d-%m-%Y')} - {data_sfarsit.strftime('%d-%m-%Y')}**."
            )
        else:
            st.info(f"Perioada selectată pentru analiză este: **{perioada_selectata}**.")

    if kpi["stoc_critic"] > 0:
        st.warning(
            f"Există **{kpi['stoc_critic']} articole** aflate sub stocul minim. "
            f"Se recomandă verificarea aprovizionării."
        )

    if kpi["profit_perioada"] < 0:
        st.error(
            "Profitul estimativ al perioadei este negativ. Verifică prețurile, discounturile și costurile produselor."
        )

    st.divider()

    st.markdown("## Indicatori principali")

    k1, k2, k3, k4 = st.columns(4)

    with k1:
        st.metric("Vânzări azi", f"{kpi['vanzari_azi']:.2f} lei")

    with k2:
        if perioada_selectata == "Perioadă personalizată":
            st.metric("Vânzări în perioada selectată", f"{kpi['vanzari_perioada']:.2f} lei")
        else:
            st.metric(f"Vânzări ultimele {n_zile} zile", f"{kpi['vanzari_perioada']:.2f} lei")

    with k3:
        st.metric("Profit perioadă", f"{kpi['profit_perioada']:.2f} lei")

    with k4:
        st.metric("Marjă perioadă", f"{kpi['marja_proc']:.2f}%")

    k5, k6, k7, k8 = st.columns(4)

    with k5:
        st.metric("Bonuri azi", f"{kpi['bonuri_azi']}")

    with k6:
        if perioada_selectata == "Perioadă personalizată":
            st.metric("Bonuri în perioada selectată", f"{kpi['bonuri_perioada']}")
        else:
            st.metric(f"Bonuri ultimele {n_zile} zile", f"{kpi['bonuri_perioada']}")

    with k7:
        st.metric("Valoare medie bon", f"{kpi['valoare_medie_bon']:.2f} lei")

    with k8:
        st.metric("Articole în stoc critic", f"{kpi['stoc_critic']}")

    k9, k10 = st.columns(2)

    with k9:
        st.metric("TVA perioadă", f"{kpi.get('tva_perioada', 0.0):.2f} lei")

    with k10:
        st.metric("Valoare stoc curent", f"{kpi['valoare_stoc']:.2f} lei")

    st.caption(
        "Indicatorii financiari ai vânzărilor sunt reconstruiți dinamic pe baza costului și prețului istoric "
        "valabile la momentul bonului. Analiza estimativă a produselor folosește costul curent și prețul teoretic "
        "calculat din formula economică. Subpreparatele nu sunt incluse în analiza comercială, deoarece contribuie "
        "indirect la costul produselor finale."
    )

    st.divider()

    st.markdown("## Analiză vânzări")

    g1, g2 = st.columns(2)

    with g1:
        st.subheader("Evoluția vânzărilor")

        if vanzari_zile_df.empty:
            st.info("Nu există vânzări în perioada selectată.")
        else:
            vanzari_chart_df = vanzari_zile_df.copy()
            vanzari_chart_df["Data"] = pd.to_datetime(vanzari_chart_df["Data"])
            vanzari_chart_df = vanzari_chart_df.set_index("Data")

            st.line_chart(
                vanzari_chart_df[["Total_vanzari"]],
                use_container_width=True
            )

            afisare_vanzari = vanzari_zile_df.copy()
            afisare_vanzari["Data"] = pd.to_datetime(afisare_vanzari["Data"]).dt.date
            afisare_vanzari = _format_dataframe_numerice(
                afisare_vanzari,
                ["Total_vanzari", "Profit_estimativ", "TVA_total"]
            )

            afisare_vanzari = afisare_vanzari.rename(columns={
                "Data": "Data",
                "Total_vanzari": "Total vânzări",
                "Profit_estimativ": "Profit estimativ",
                "Numar_bonuri": "Număr bonuri",
                "TVA_total": "TVA total"
            })

            styled_vanzari = _style_marja(afisare_vanzari)
            styled_vanzari = _format_styler(
                styled_vanzari,
                coloane_2_zecimale=["Total vânzări", "Profit estimativ", "TVA total"],
                coloane_intregi=["Număr bonuri"]
            )

            st.dataframe(
                styled_vanzari,
                use_container_width=True,
                hide_index=True
            )

    with g2:
        st.subheader("Top produse vândute")

        if top_produse_df.empty:
            st.info("Nu există produse vândute în perioada selectată.")
        else:
            top_chart_df = top_produse_df.copy().set_index("Produs")

            st.bar_chart(
                top_chart_df[["Cantitate_totala"]],
                use_container_width=True
            )

            afisare_top = _format_dataframe_numerice(
                top_produse_df,
                ["Cantitate_totala", "Valoare_totala", "Profit_estimativ", "TVA_total"]
            )

            afisare_top = afisare_top.rename(columns={
                "Produs": "Produs",
                "Categorie": "Categorie",
                "Tip_produs": "Tip produs",
                "Cantitate_totala": "Cantitate totală",
                "Valoare_totala": "Valoare totală",
                "Profit_estimativ": "Profit estimativ",
                "TVA_total": "TVA total"
            })

            styled_top = _style_top_produse(afisare_top)
            styled_top = _format_styler(
                styled_top,
                coloane_2_zecimale=["Cantitate totală", "Valoare totală", "Profit estimativ", "TVA total"]
            )

            st.dataframe(
                styled_top,
                use_container_width=True,
                hide_index=True
            )

            csv_top = export_csv_curat(top_produse_df)
            st.download_button(
                label="Descarcă Top produse CSV",
                data=csv_top,
                file_name="top_produse_vandute.csv",
                mime="text/csv"
            )

    st.divider()

    st.markdown("## Analiză comercială și financiară")

    f1, f2 = st.columns(2)

    with f1:
        st.subheader("Încasări pe metode de plată")

        if metode_plata_df.empty:
            st.info("Nu există încasări în perioada selectată.")
        else:
            chart_plata_df = metode_plata_df.copy().set_index("Metoda_plata")

            st.bar_chart(
                chart_plata_df[["Total_incasari"]],
                use_container_width=True
            )

            afisare_plata = _format_dataframe_numerice(
                metode_plata_df,
                ["Total_incasari", "Profit_estimativ", "TVA_total"]
            )

            afisare_plata = afisare_plata.rename(columns={
                "Metoda_plata": "Metodă plată",
                "Numar_bonuri": "Număr bonuri",
                "Total_incasari": "Total încasări",
                "Profit_estimativ": "Profit estimativ",
                "TVA_total": "TVA total"
            })

            styled_plata = _style_marja(afisare_plata)
            styled_plata = _format_styler(
                styled_plata,
                coloane_2_zecimale=["Total încasări", "Profit estimativ", "TVA total"],
                coloane_intregi=["Număr bonuri"]
            )

            st.dataframe(
                styled_plata,
                use_container_width=True,
                hide_index=True
            )

            csv_plata = export_csv_curat(metode_plata_df)
            st.download_button(
                label="Descarcă Încasări pe metode de plată CSV",
                data=csv_plata,
                file_name="incasari_metode_plata.csv",
                mime="text/csv"
            )

    with f2:
        st.subheader("Cost estimativ și marjă produse")

        if costuri_df.empty:
            st.info("Nu există suficiente date pentru calculul costurilor estimative.")
        else:
            afisare_costuri = _format_dataframe_numerice(
                costuri_df,
                ["TVA", "Cost_estimativ", "Pret_teoretic", "Marja_bruta", "Marja_proc"]
            )

            afisare_costuri = afisare_costuri.rename(columns={
                "Produs": "Produs",
                "Categorie": "Categorie",
                "TVA": "TVA %",
                "Tip_produs": "Tip produs",
                "Cost_estimativ": "Cost estimativ",
                "Pret_teoretic": "Preț teoretic",
                "Marja_bruta": "Marjă brută",
                "Marja_proc": "Marjă %"
            })

            styled_costuri = _style_marja(afisare_costuri)
            styled_costuri = _format_styler(
                styled_costuri,
                coloane_2_zecimale=["TVA %", "Cost estimativ", "Preț teoretic", "Marjă brută", "Marjă %"]
            )

            st.dataframe(
                styled_costuri,
                use_container_width=True,
                hide_index=True
            )

    st.divider()

    st.markdown("## Analiză operațională")

    o1, o2 = st.columns(2)

    with o1:
        st.subheader("Consum ingrediente")

        if consum_df.empty:
            st.info("Nu există consum de ingrediente pentru perioada selectată.")
        else:
            consum_chart_df = consum_df.copy().set_index("Articol")

            st.bar_chart(
                consum_chart_df[["Consum_total"]],
                use_container_width=True
            )

            afisare_consum = _format_dataframe_numerice(consum_df, ["Consum_total"])

            afisare_consum = afisare_consum.rename(columns={
                "Articol": "Articol",
                "UM": "UM",
                "Consum_total": "Consum total"
            })

            styled_consum = _format_styler(
                afisare_consum.style,
                coloane_2_zecimale=["Consum total"]
            )

            st.dataframe(
                styled_consum,
                use_container_width=True,
                hide_index=True
            )

    with o2:
        st.subheader("Stoc critic")

        if stoc_critic_df.empty:
            st.success("Nu există articole sub stocul minim.")
        else:
            afisare_stoc = _format_dataframe_numerice(
                stoc_critic_df,
                ["Stoc_actual", "Stoc_minim", "Deficit"]
            )

            afisare_stoc = afisare_stoc.rename(columns={
                "Denumire": "Articol",
                "Tip_articol": "Tip articol",
                "Unitate_de_masura": "UM",
                "Stoc_actual": "Stoc actual",
                "Stoc_minim": "Stoc minim",
                "Deficit": "Deficit"
            })

            styled_stoc = _style_stoc_critic(
                afisare_stoc[["Articol", "Tip articol", "UM", "Stoc actual", "Stoc minim", "Deficit"]]
            )
            styled_stoc = _format_styler(
                styled_stoc,
                coloane_2_zecimale=["Stoc actual", "Stoc minim", "Deficit"]
            )

            st.dataframe(
                styled_stoc,
                use_container_width=True,
                hide_index=True
            )

            stoc_export = stoc_critic_df.copy()

            coloane_numerice = [
                "Stoc_actual",
                "Stoc_minim",
                "Deficit"
            ]

            for col in coloane_numerice:
                if col in stoc_export.columns:
                    stoc_export[col] = stoc_export[col].round(2)

            csv_stoc = export_csv_curat(stoc_critic_df)
            st.download_button(
                label="Descarcă Stoc critic CSV",
                data=csv_stoc,
                file_name="stoc_critic.csv",
                mime="text/csv"
            )

    st.divider()

    st.markdown("## Trasabilitate operațională")

    st.subheader("Ultimele mișcări de stoc")

    if miscari_df.empty:
        st.info("Nu există mișcări de stoc înregistrate.")
    else:
        afisare_miscari = miscari_df.copy()

        if "Data_miscare" in afisare_miscari.columns:
            afisare_miscari["Data_miscare"] = pd.to_datetime(
                afisare_miscari["Data_miscare"]
            ).dt.strftime("%d-%m-%Y %H:%M")

        afisare_miscari = _format_dataframe_numerice(afisare_miscari, ["Cantitate"])

        afisare_miscari = afisare_miscari.rename(columns={
            "Articol": "Articol",
            "UM": "UM",
            "Tip_miscare": "Tip mișcare",
            "Cantitate": "Cantitate",
            "Data_miscare": "Data mișcării",
            "Sursa_tip": "Sursă",
            "Sursa_id": "ID sursă",
            "Observatii": "Observații"
        })

        styled_miscari = _style_miscari(
            afisare_miscari[["Articol", "UM", "Tip mișcare", "Cantitate", "Data mișcării", "Sursă", "ID sursă", "Observații"]]
        )
        styled_miscari = _format_styler(
            styled_miscari,
            coloane_2_zecimale=["Cantitate"],
            coloane_intregi=["ID sursă"]
        )

        st.dataframe(
            styled_miscari,
            use_container_width=True,
            hide_index=True
        )

    st.divider()

    st.markdown("## Concluzii rapide")

    concluzii = []

    if kpi["stoc_critic"] > 0:
        concluzii.append(f"Există **{kpi['stoc_critic']}** articole aflate sub stocul minim.")

    if kpi["bonuri_perioada"] > 0:
        concluzii.append(
            f"În perioada analizată s-au înregistrat **{kpi['bonuri_perioada']} bonuri**, "
            f"cu o valoare medie de **{kpi['valoare_medie_bon']:.2f} lei**."
        )

    if kpi["vanzari_perioada"] > 0:
        concluzii.append(
            f"Totalul vânzărilor din perioada selectată este de **{kpi['vanzari_perioada']:.2f} lei**, "
            f"iar profitul estimativ este de **{kpi['profit_perioada']:.2f} lei**."
        )

    if kpi.get("tva_perioada", 0) > 0:
        concluzii.append(
            f"TVA-ul estimat aferent perioadei selectate este de **{kpi['tva_perioada']:.2f} lei**."
        )

    if kpi["marja_proc"] > 0:
        concluzii.append(
            f"Marja estimativă a perioadei este de **{kpi['marja_proc']:.2f}%**."
        )

    if costuri_df is not None and not costuri_df.empty:
        produse_marja_mica = costuri_df[pd.to_numeric(costuri_df["Marja_proc"], errors="coerce") < 15]
        if not produse_marja_mica.empty:
            concluzii.append(
                f"Există **{len(produse_marja_mica)} produse** cu marjă estimativă sub 15%, care merită reevaluate."
            )

    if top_produse_df is not None and not top_produse_df.empty:
        top1 = top_produse_df.iloc[0]
        concluzii.append(
            f"Cel mai bine vândut produs din perioada selectată este **{top1['Produs']}**, "
            f"cu o cantitate totală de **{float(top1['Cantitate_totala']):.2f}**."
        )

    if not concluzii:
        st.info("Nu există încă suficiente date pentru formularea unor concluzii relevante.")
    else:
        for concluzie in concluzii:
            st.markdown(f"- {concluzie}")