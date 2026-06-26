import streamlit as st
import pandas as pd
from services.facturi_intrare_service import (
    get_all_facturi_intrare,
    get_factura_intrare_by_id,
    get_detalii_factura_intrare,
    genereaza_pdf_factura_intrare,
    anuleaza_factura_intrare
)


def format_data(valoare):
    if valoare is None or pd.isna(valoare):
        return "-"
    if hasattr(valoare, "date"):
        return str(valoare.date())
    return str(valoare)


def bool_safe(valoare):
    if valoare is None or pd.isna(valoare):
        return False
    return bool(valoare)


def show_facturi_intrare_page():
    st.header("Facturi intrare")

    facturi = get_all_facturi_intrare()

    if facturi.empty:
        st.warning("Nu există facturi de intrare înregistrate.")
        return

    st.subheader("Filtre")

    col_f1, col_f2, col_f3 = st.columns(3)

    with col_f1:
        furnizori_unici = sorted(facturi["Furnizor"].dropna().unique())
        furnizor_selectat = st.selectbox(
            "Furnizor",
            ["Toți"] + list(furnizori_unici)
        )

    with col_f2:
        data_start = st.date_input("De la", value=None)

    with col_f3:
        data_end = st.date_input("Până la", value=None)

    facturi_filtrate = facturi.copy()

    if furnizor_selectat != "Toți":
        facturi_filtrate = facturi_filtrate[
            facturi_filtrate["Furnizor"] == furnizor_selectat
        ]

    if data_start:
        facturi_filtrate = facturi_filtrate[
            pd.to_datetime(facturi_filtrate["Data_factura"], errors="coerce").dt.date >= data_start
        ]

    if data_end:
        facturi_filtrate = facturi_filtrate[
            pd.to_datetime(facturi_filtrate["Data_factura"], errors="coerce").dt.date <= data_end
        ]

    st.caption(f"Facturi afișate: {len(facturi_filtrate)} din {len(facturi)}")

    st.subheader("Lista facturilor de intrare")

    facturi_afisare = facturi_filtrate.copy()

    facturi_afisare["Data_factura"] = pd.to_datetime(
        facturi_afisare["Data_factura"], errors="coerce"
    ).apply(lambda x: x.date() if pd.notnull(x) else None)

    facturi_afisare["Data_receptie"] = pd.to_datetime(
        facturi_afisare["Data_receptie"], errors="coerce"
    ).apply(lambda x: x.date() if pd.notnull(x) else None)

    facturi_afisare["Total_calculat"] = facturi_afisare["Total_calculat"].fillna(0.0).round(2)

    facturi_afisare["Este_anulata"] = facturi_afisare["Este_anulata"].apply(
        lambda x: "Da" if bool_safe(x) else "Nu"
    )

    facturi_afisare = facturi_afisare.rename(columns={
        "Nr_factura": "Nr Factură",
        "Data_factura": "Data Factură",
        "Data_receptie": "Data Recepție",
        "Total_calculat": "Total",
        "Este_anulata": "Anulată"
    })

    facturi_afisare = facturi_afisare.drop(columns=["Discount_total"], errors="ignore")

    st.dataframe(
        facturi_afisare,
        width="stretch",
        hide_index=True
    )

    if facturi_filtrate.empty:
        st.info("Nu există facturi care corespund filtrelor selectate.")
        return

    optiuni_facturi = {
        f"{row['ID']} - {row['Nr_factura']} / {row['Furnizor']}": row["ID"]
        for _, row in facturi_filtrate.iterrows()
    }

    st.subheader("Selectează factura")

    factura_selectata = st.selectbox(
        "Factura",
        list(optiuni_facturi.keys())
    )

    id_factura_selectata = optiuni_facturi[factura_selectata]

    factura_df = get_factura_intrare_by_id(id_factura_selectata)
    detalii_df = get_detalii_factura_intrare(id_factura_selectata)

    if factura_df.empty:
        st.error("Factura nu a fost găsită.")
        return

    factura = factura_df.iloc[0]

    col_btn1, col_btn2 = st.columns(2)

    with col_btn1:
        if st.button("Vezi factura"):
            st.session_state["factura_selectata_id"] = id_factura_selectata

    with col_btn2:
        if st.button(
            "Ascunde factura",
            disabled=st.session_state.get("factura_selectata_id") != id_factura_selectata
        ):
            st.session_state["factura_selectata_id"] = None
            st.rerun()

    if st.session_state.get("factura_selectata_id") == id_factura_selectata:
        st.subheader("Antet factură")

        col1, col2 = st.columns(2)

        with col1:
            st.write(f"**ID factură:** {factura['ID']}")
            st.write(f"**Nr. factură:** {factura['Nr_factura']}")
            st.write(f"**Data facturii:** {format_data(factura['Data_factura'])}")
            st.write(f"**Data recepției:** {format_data(factura['Data_receptie'])}")

        with col2:
            st.write(f"**Furnizor:** {factura['Furnizor']}")
            st.write(f"**CUI:** {factura['Cui']}")
            st.write(f"**Adresă:** {factura['Adresa'] if factura['Adresa'] is not None and pd.notna(factura['Adresa']) else '-'}")
            st.write(f"**Telefon:** {factura['Telefon'] if factura['Telefon'] is not None and pd.notna(factura['Telefon']) else '-'}")

        este_anulata = bool_safe(factura["Este_anulata"])
        status_anulare = "Da" if este_anulata else "Nu"

        discount_total_factura = (
            float(factura["Discount_total"])
            if factura["Discount_total"] is not None and pd.notna(factura["Discount_total"])
            else 0.0
        )

        st.write(f"**Anulată:** {status_anulare}")

        if discount_total_factura > 0 and not detalii_df.empty:
            baza_dupa_discount_linii = float(
                (detalii_df["Valoare_fara_TVA"] + detalii_df["Discount_total_alocat"]).sum()
            )

            discount_total_procent = (
                (discount_total_factura / baza_dupa_discount_linii) * 100
                if baza_dupa_discount_linii > 0
                else 0.0
            )

            st.write(
                f"**Discount total factură:** {discount_total_procent:.2f}% "
                f"({discount_total_factura:.2f} lei)"
            )

        st.subheader("Poziții factură")

        if detalii_df.empty:
            st.info("Factura nu are poziții.")
        else:
            detalii_afisare = detalii_df.copy()

            total_discount_linii = float(detalii_df["Discount_linie"].fillna(0).sum())
            total_discount_total_alocat = float(detalii_df["Discount_total_alocat"].fillna(0).sum())
            exista_discount = (total_discount_linii > 0) or (total_discount_total_alocat > 0)

            detalii_afisare["TVA"] = detalii_afisare["TVA"].fillna(0).apply(lambda x: f"{int(float(x) * 100)}%")
            detalii_afisare["Cantitate"] = detalii_afisare["Cantitate"].fillna(0).round(2)
            detalii_afisare["Pret_fara_TVA"] = detalii_afisare["Pret_fara_TVA"].fillna(0).round(2)
            detalii_afisare["Discount_linie"] = detalii_afisare["Discount_linie"].fillna(0).round(2)
            detalii_afisare["Discount_total_alocat"] = detalii_afisare["Discount_total_alocat"].fillna(0).round(2)
            detalii_afisare["Valoare_fara_TVA"] = detalii_afisare["Valoare_fara_TVA"].fillna(0).round(2)
            detalii_afisare["Valoare_TVA"] = detalii_afisare["Valoare_TVA"].fillna(0).round(2)
            detalii_afisare["Valoare_cu_TVA"] = detalii_afisare["Valoare_cu_TVA"].fillna(0).round(2)

            detalii_afisare = detalii_afisare.rename(columns={
                "Articol": "Articol",
                "UM": "UM",
                "Cantitate": "Cantitate",
                "Pret_fara_TVA": "Preț fără TVA",
                "TVA": "TVA",
                "Discount_linie": "Discount linie",
                "Discount_total_alocat": "Discount total alocat",
                "Valoare_fara_TVA": "Valoare fără TVA",
                "Valoare_TVA": "Valoare TVA",
                "Valoare_cu_TVA": "Valoare cu TVA"
            })

            detalii_afisare = detalii_afisare.drop(
                columns=[col for col in ["ID", "ID_AST"] if col in detalii_afisare.columns],
                errors="ignore"
            )

            if not exista_discount:
                detalii_afisare = detalii_afisare.drop(
                    columns=["Discount linie", "Discount total alocat"],
                    errors="ignore"
                )

            st.dataframe(
                detalii_afisare,
                width="stretch",
                hide_index=True
            )

            total_fara_tva = float(detalii_df["Valoare_fara_TVA"].fillna(0).sum())
            total_tva = float(detalii_df["Valoare_TVA"].fillna(0).sum())
            total_cu_tva = float(detalii_df["Valoare_cu_TVA"].fillna(0).sum())

            st.markdown("---")

            if total_discount_linii > 0:
                st.write(f"**Discount total linii:** {total_discount_linii:.2f} lei")

            if total_discount_total_alocat > 0:
                st.write(f"**Discount total factură aplicat:** {total_discount_total_alocat:.2f} lei")

            st.write(f"**Total fără TVA:** {total_fara_tva:.2f} lei")
            st.write(f"**Total TVA:** {total_tva:.2f} lei")
            st.write(f"**Total cu TVA:** {total_cu_tva:.2f} lei")

            pdf_buffer = genereaza_pdf_factura_intrare(factura, detalii_df)

            st.download_button(
                label="Descarcă PDF",
                data=pdf_buffer,
                file_name=f"NIR_Factura_{factura['Nr_factura']}.pdf",
                mime="application/pdf"
            )

            st.markdown("---")

            if este_anulata:
                st.info("Această factură este deja anulată.")
            else:
                if st.button("Anulează factura"):
                    try:
                        anuleaza_factura_intrare(int(factura["ID"]))
                        st.success("Factura a fost anulată, iar stocul a fost actualizat.")
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))
                    except Exception as e:
                        st.error(f"Factura nu a putut fi anulată. Eroare: {e}")