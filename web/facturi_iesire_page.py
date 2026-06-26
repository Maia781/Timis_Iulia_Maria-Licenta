import streamlit as st
import pandas as pd

from services.clienti_service import get_all_clienti
from services.bonuri_vanzare_service import get_all_bonuri_vanzare
from services.facturi_iesire_service import (
    get_all_facturi_iesire,
    get_factura_iesire_by_id,
    get_detalii_factura_iesire,
    genereaza_factura_iesire_din_bon,
    genereaza_pdf_factura_iesire,
    genereaza_xml_factura_iesire,
    anuleaza_factura_iesire
)


def format_data(valoare):
    if valoare is None:
        return "-"
    if hasattr(valoare, "date"):
        return str(valoare.date())
    return str(valoare)


def _format_client_label(row):
    tip_client = row["Tip_client"]

    if tip_client == "PersoanaFizica":
        nume = (row["Nume"] or "").strip() if row["Nume"] is not None else ""
        prenume = (row["Prenume"] or "").strip() if row["Prenume"] is not None else ""
        nume_complet = f"{nume} {prenume}".strip()
        return f"{row['ID']} - {nume_complet if nume_complet else 'Client PF'}"

    denumire = row["Denumire"] if row["Denumire"] is not None else "Client PJ"
    cui = row["CUI"] if row["CUI"] is not None else "-"
    return f"{row['ID']} - {denumire} (CUI: {cui})"


def _initialize_state():
    if "foe_selectata_id" not in st.session_state:
        st.session_state.foe_selectata_id = None

    if "foe_form_reset" not in st.session_state:
        st.session_state.foe_form_reset = 0

    if "foe_success_message" not in st.session_state:
        st.session_state.foe_success_message = None


def _format_detalii_factura_pentru_afisare(detalii_df: pd.DataFrame) -> pd.DataFrame:
    if detalii_df.empty:
        return detalii_df

    detalii_afisare = detalii_df.copy()

    detalii_afisare["TVA"] = detalii_afisare["TVA"].apply(lambda x: f"{int(float(x) * 100)}%")
    detalii_afisare["Cantitate"] = detalii_afisare["Cantitate"].round(2)
    detalii_afisare["Pret_fara_TVA"] = detalii_afisare["Pret_fara_TVA"].round(2)
    detalii_afisare["Pret_cu_TVA"] = detalii_afisare["Pret_cu_TVA"].round(2)
    detalii_afisare["Discount_linie"] = detalii_afisare["Discount_linie"].round(2)
    detalii_afisare["Valoare_fara_TVA"] = detalii_afisare["Valoare_fara_TVA"].round(2)
    detalii_afisare["Valoare_TVA"] = detalii_afisare["Valoare_TVA"].round(2)
    detalii_afisare["Valoare_cu_TVA"] = detalii_afisare["Valoare_cu_TVA"].round(2)

    detalii_afisare = detalii_afisare.rename(columns={
        "Tip_produs": "Tip produs",
        "Pret_fara_TVA": "Preț fără TVA",
        "Pret_cu_TVA": "Preț cu TVA",
        "Discount_linie": "Discount linie",
        "Valoare_fara_TVA": "Valoare fără TVA",
        "Valoare_TVA": "Valoare TVA",
        "Valoare_cu_TVA": "Valoare cu TVA"
    })

    detalii_afisare = detalii_afisare.drop(columns=["ID", "ID_PFT"], errors="ignore")
    return detalii_afisare


def _render_totaluri_factura(detalii_df: pd.DataFrame):
    if detalii_df.empty:
        st.info("Factura nu are poziții.")
        return

    total_discount_linii = float(detalii_df["Discount_linie"].sum())
    total_fara_tva = float(detalii_df["Valoare_fara_TVA"].sum())
    total_tva = float(detalii_df["Valoare_TVA"].sum())
    total_cu_tva = float(detalii_df["Valoare_cu_TVA"].sum())

    st.markdown("---")

    if total_discount_linii > 0:
        st.write(f"**Discount total linii:** {total_discount_linii:.2f} lei")

    st.write(f"**Total fără TVA:** {total_fara_tva:.2f} lei")
    st.write(f"**Total TVA:** {total_tva:.2f} lei")
    st.write(f"**Total cu TVA:** {total_cu_tva:.2f} lei")


def _render_generare_din_bon():
    st.subheader("Generează factură din bon")

    if st.session_state.get("foe_success_message"):
        st.success(st.session_state.foe_success_message)
        st.session_state.foe_success_message = None

    clienti = get_all_clienti()
    bonuri = get_all_bonuri_vanzare()
    facturi_existente = get_all_facturi_iesire()

    if clienti.empty:
        st.warning("Nu există clienți înregistrați. Adaugă mai întâi cel puțin un client.")
        return

    if bonuri.empty:
        st.warning("Nu există bonuri de vânzare înregistrate.")
        return

    bonuri_disponibile = bonuri.copy()

    if not facturi_existente.empty and "ID_BVE" in facturi_existente.columns:
        bonuri_deja_facturate = set(
            facturi_existente["ID_BVE"].dropna().astype(int).tolist()
        )
        bonuri_disponibile = bonuri_disponibile[
            ~bonuri_disponibile["ID"].astype(int).isin(bonuri_deja_facturate)
        ]

    if bonuri_disponibile.empty:
        st.info("Toate bonurile existente au deja factură asociată.")
        return

    optiuni_clienti = {
        _format_client_label(row): int(row["ID"])
        for _, row in clienti.iterrows()
    }

    optiuni_bonuri = {
        f"{row['ID']} - {row['Username']} / {row['Data_ora']} / {row['Total_calculat']:.2f} lei": int(row["ID"])
        for _, row in bonuri_disponibile.iterrows()
    }

    reset_key = st.session_state.foe_form_reset

    with st.form(f"form_genereaza_factura_din_bon_{reset_key}"):
        col1, col2 = st.columns(2)

        with col1:
            nr_factura = st.text_input("Nr. factură", key=f"foe_nr_factura_{reset_key}")
            data_factura = st.date_input("Data facturii", key=f"foe_bon_data_factura_{reset_key}")
            bon_selectat = st.selectbox(
                "Bon de vânzare",
                list(optiuni_bonuri.keys()),
                key=f"foe_bon_selectat_{reset_key}"
            )

        with col2:
            data_scadenta = st.date_input("Data scadenței", key=f"foe_bon_data_scadenta_{reset_key}")
            client_selectat = st.selectbox(
                "Client",
                list(optiuni_clienti.keys()),
                key=f"foe_client_selectat_{reset_key}"
            )

        observatii = st.text_area("Observații", key=f"foe_observatii_{reset_key}")

        submitted = st.form_submit_button("Generează factura din bon")

        if submitted:
            try:
                id_bon = optiuni_bonuri[bon_selectat]
                id_clt = optiuni_clienti[client_selectat]

                id_factura = genereaza_factura_iesire_din_bon(
                    id_bon=id_bon,
                    nr_factura=nr_factura,
                    data_factura=data_factura,
                    data_scadenta=data_scadenta,
                    id_clt=id_clt,
                    observatii=observatii
                )

                st.session_state.foe_selectata_id = id_factura
                st.session_state.foe_success_message = (
                    f"Factura de ieșire nr. {nr_factura} a fost generată cu succes."
                )
                st.session_state.foe_form_reset += 1
                st.rerun()

            except ValueError as e:
                st.error(str(e))
            except Exception as e:
                st.error(f"Factura nu a putut fi generată din bon. Eroare: {e}")


def show_facturi_iesire_page():
    _initialize_state()

    st.header("Facturi ieșire")

    tab1, tab2 = st.tabs([
        "Listă și vizualizare",
        "Generare din bon"
    ])

    with tab2:
        _render_generare_din_bon()

    with tab1:
        facturi = get_all_facturi_iesire()

        if facturi.empty:
            st.warning("Nu există facturi de ieșire înregistrate.")
            return

        st.subheader("Filtre")

        col_f1, col_f2, col_f3 = st.columns(3)

        with col_f1:
            clienti_unici = sorted(facturi["Client"].dropna().unique())
            client_selectat = st.selectbox(
                "Client",
                ["Toți"] + list(clienti_unici),
                key="foe_filtru_client"
            )

        with col_f2:
            data_start = st.date_input("De la", value=None, key="foe_data_start_lista")

        with col_f3:
            data_end = st.date_input("Până la", value=None, key="foe_data_end_lista")

        facturi_filtrate = facturi.copy()

        if client_selectat != "Toți":
            facturi_filtrate = facturi_filtrate[
                facturi_filtrate["Client"] == client_selectat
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

        st.subheader("Lista facturilor de ieșire")

        if facturi_filtrate.empty:
            st.info("Nu există facturi care corespund filtrelor selectate.")
            return

        facturi_afisare = facturi_filtrate.copy()
        facturi_afisare["Data_factura"] = pd.to_datetime(
            facturi_afisare["Data_factura"], errors="coerce"
        ).apply(lambda x: x.date() if pd.notnull(x) else None)

        facturi_afisare["Data_scadenta"] = pd.to_datetime(
            facturi_afisare["Data_scadenta"], errors="coerce"
        ).apply(lambda x: x.date() if pd.notnull(x) else None)

        facturi_afisare["Total_calculat"] = facturi_afisare["Total_calculat"].fillna(0.0).round(2)
        facturi_afisare["Este_anulata"] = facturi_afisare["Este_anulata"].apply(
            lambda x: "Da" if bool(x) else "Nu"
        )

        facturi_afisare = facturi_afisare.rename(columns={
            "Nr_factura": "Nr Factură",
            "Data_factura": "Data Factură",
            "Data_scadenta": "Data Scadență",
            "Total_calculat": "Total",
            "Este_anulata": "Anulată",
            "ID_BVE": "Bon asociat"
        })

        st.dataframe(
            facturi_afisare,
            width="stretch",
            hide_index=True
        )

        optiuni_facturi = {
            f"{row['ID']} - {row['Nr_factura']} / {row['Client']}": int(row["ID"])
            for _, row in facturi_filtrate.iterrows()
        }

        st.subheader("Selectează factura")

        lista_iduri = list(optiuni_facturi.values())
        selectie_initiala = 0

        if st.session_state.foe_selectata_id in lista_iduri:
            selectie_initiala = lista_iduri.index(st.session_state.foe_selectata_id)

        factura_selectata = st.selectbox(
            "Factura",
            list(optiuni_facturi.keys()),
            index=selectie_initiala
        )

        id_factura_selectata = optiuni_facturi[factura_selectata]

        col_btn1, col_btn2 = st.columns(2)

        with col_btn1:
            if st.button("Vezi factura"):
                st.session_state.foe_selectata_id = id_factura_selectata
                st.rerun()

        with col_btn2:
            if st.button(
                "Ascunde factura",
                disabled=st.session_state.get("foe_selectata_id") != id_factura_selectata
            ):
                st.session_state.foe_selectata_id = None
                st.rerun()

        if st.session_state.get("foe_selectata_id") != id_factura_selectata:
            return

        factura_df = get_factura_iesire_by_id(id_factura_selectata)
        detalii_df = get_detalii_factura_iesire(id_factura_selectata)

        if factura_df.empty:
            st.error("Factura nu a fost găsită.")
            return

        factura = factura_df.iloc[0]

        st.subheader("Antet factură")

        col1, col2 = st.columns(2)

        with col1:
            st.write(f"**ID factură:** {factura['ID']}")
            st.write(f"**Nr. factură:** {factura['Nr_factura']}")
            st.write(f"**Data facturii:** {format_data(factura['Data_factura'])}")

            if factura["Data_scadenta"] is not None:
                st.write(f"**Data scadenței:** {format_data(factura['Data_scadenta'])}")
            else:
                st.write("**Data scadenței:** -")

        with col2:
            if factura["Tip_client"] == "PersoanaFizica":
                client_nume = f"{factura['Nume'] or ''} {factura['Prenume'] or ''}".strip()
            else:
                client_nume = factura["Denumire"] if factura["Denumire"] is not None else "-"

            st.write(f"**Client:** {client_nume}")
            st.write(f"**CUI:** {factura['CUI'] if factura['CUI'] is not None else '-'}")
            st.write(f"**Adresă:** {factura['Adresa'] if factura['Adresa'] is not None else '-'}")
            st.write(f"**Telefon:** {factura['Telefon'] if factura['Telefon'] is not None else '-'}")

        status_anulare = "Da" if bool(factura["Este_anulata"]) else "Nu"

        st.write(f"**Anulată:** {status_anulare}")

        if factura["Email"] is not None and str(factura["Email"]).strip() != "":
            st.write(f"**Email:** {factura['Email']}")

        if factura["ID_BVE"] is not None:
            st.write(f"**Bon asociat:** {factura['ID_BVE']}")

        if factura["Observatii"] is not None and str(factura["Observatii"]).strip() != "":
            st.write(f"**Observații:** {factura['Observatii']}")

        st.subheader("Poziții factură")

        if detalii_df.empty:
            st.info("Factura nu are poziții.")
        else:
            detalii_afisare = _format_detalii_factura_pentru_afisare(detalii_df)

            st.dataframe(
                detalii_afisare,
                width="stretch",
                hide_index=True
            )

            _render_totaluri_factura(detalii_df)

            pdf_buffer = genereaza_pdf_factura_iesire(factura, detalii_df)
            xml_buffer = genereaza_xml_factura_iesire(factura, detalii_df)

            col_pdf, col_xml = st.columns(2)

            with col_pdf:
                st.download_button(
                    label="Descarcă PDF",
                    data=pdf_buffer,
                    file_name=f"Factura_Iesire_{factura['Nr_factura']}.pdf",
                    mime="application/pdf"
                )

            with col_xml:
                st.download_button(
                    label="Descarcă XML",
                    data=xml_buffer,
                    file_name=f"Factura_Iesire_{factura['Nr_factura']}.xml",
                    mime="application/xml"
                )

        st.markdown("---")

        if bool(factura["Este_anulata"]):
            st.info("Această factură este deja anulată.")
        else:
            if st.button("Anulează factura"):
                try:
                    anuleaza_factura_iesire(int(factura["ID"]))
                    st.success("Factura a fost anulată.")
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
                except Exception as e:
                    st.error(f"Factura nu a putut fi anulată. Eroare: {e}")