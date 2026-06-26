import streamlit as st
import pandas as pd
from services.bonuri_vanzare_service import (
    get_all_bonuri_vanzare,
    get_bon_vanzare_by_id,
    get_detalii_bon_vanzare,
    genereaza_pdf_bon_vanzare
)


def format_data_ora(valoare):
    if valoare is None:
        return "-"
    val = pd.to_datetime(valoare, errors="coerce")
    if pd.isna(val):
        return str(valoare)
    return val.strftime("%d-%m-%Y %H:%M")


def _initialize_state():
    if "bon_selectat_id" not in st.session_state:
        st.session_state.bon_selectat_id = None


def show_bonuri_vanzare_page():
    _initialize_state()

    st.header("Bonuri vânzare")

    bonuri_df = get_all_bonuri_vanzare()

    if bonuri_df.empty:
        st.info("Nu există bonuri de vânzare.")
        return

    st.subheader("Filtre")

    bonuri_df["Data_ora"] = pd.to_datetime(bonuri_df["Data_ora"], errors="coerce")

    col_f1, col_f2, col_f3, col_f4 = st.columns(4)

    with col_f1:
        utilizatori_unici = sorted(bonuri_df["Username"].dropna().unique())
        utilizator_selectat = st.selectbox(
            "Utilizator",
            ["Toți"] + list(utilizatori_unici)
        )

    with col_f2:
        metode_plata_unice = sorted(bonuri_df["Metoda_plata"].dropna().unique())
        metoda_plata_selectata = st.selectbox(
            "Metodă plată",
            ["Toate"] + list(metode_plata_unice)
        )

    with col_f3:
        data_start = st.date_input("De la", value=None, key="bonuri_data_start")

    with col_f4:
        data_end = st.date_input("Până la", value=None, key="bonuri_data_end")

    bonuri_filtrate = bonuri_df.copy()

    if utilizator_selectat != "Toți":
        bonuri_filtrate = bonuri_filtrate[
            bonuri_filtrate["Username"] == utilizator_selectat
        ]

    if metoda_plata_selectata != "Toate":
        bonuri_filtrate = bonuri_filtrate[
            bonuri_filtrate["Metoda_plata"] == metoda_plata_selectata
        ]

    if data_start:
        bonuri_filtrate = bonuri_filtrate[
            bonuri_filtrate["Data_ora"].dt.date >= data_start
        ]

    if data_end:
        bonuri_filtrate = bonuri_filtrate[
            bonuri_filtrate["Data_ora"].dt.date <= data_end
        ]

    st.caption(f"Bonuri afișate: {len(bonuri_filtrate)} din {len(bonuri_df)}")

    st.subheader("Listă bonuri")

    if bonuri_filtrate.empty:
        st.info("Nu există bonuri care să corespundă filtrelor selectate.")
        return

    afisare_bonuri = bonuri_filtrate.copy()
    afisare_bonuri["Data_ora"] = afisare_bonuri["Data_ora"].apply(
        lambda x: x.strftime("%d-%m-%Y %H:%M") if pd.notnull(x) else "-"
    )
    afisare_bonuri["Total_calculat"] = afisare_bonuri["Total_calculat"].apply(
        lambda x: round(float(x), 2) if pd.notna(x) else 0.0
    )

    afisare_bonuri = afisare_bonuri.rename(columns={
        "Data_ora": "Data/Ora",
        "Username": "Utilizator",
        "Nume_complet": "Nume complet",
        "Metoda_plata": "Metodă plată",
        "Total_calculat": "Total"
    })

    st.dataframe(
        afisare_bonuri,
        use_container_width=True,
        hide_index=True
    )

    optiuni_bonuri = {
        f"Bon #{row['ID']} | {format_data_ora(row['Data_ora'])} | {row['Username']} | {float(row['Total_calculat']):.2f} lei": int(row["ID"])
        for _, row in bonuri_filtrate.iterrows()
    }

    st.subheader("Selectează bonul")

    lista_iduri = list(optiuni_bonuri.values())
    selectie_initiala = 0

    if st.session_state.bon_selectat_id in lista_iduri:
        selectie_initiala = lista_iduri.index(st.session_state.bon_selectat_id)

    bon_selectat = st.selectbox(
        "Bon",
        list(optiuni_bonuri.keys()),
        index=selectie_initiala,
        key="bonuri_selectbox_bon"
    )

    id_bon = optiuni_bonuri[bon_selectat]

    col_btn1, col_btn2 = st.columns(2)

    with col_btn1:
        if st.button("Vezi bonul"):
            st.session_state.bon_selectat_id = id_bon
            st.rerun()

    with col_btn2:
        if st.button(
            "Ascunde bonul",
            disabled=st.session_state.get("bon_selectat_id") != id_bon
        ):
            st.session_state.bon_selectat_id = None
            st.rerun()

    if st.session_state.get("bon_selectat_id") != id_bon:
        return

    bon = get_bon_vanzare_by_id(id_bon)
    detalii = get_detalii_bon_vanzare(id_bon)

    if bon is None:
        st.error("Bonul selectat nu a fost găsit.")
        return

    st.subheader("Detalii bon")

    col1, col2 = st.columns(2)

    with col1:
        st.write(f"**ID bon:** {bon['ID']}")
        st.write(f"**Data/Ora:** {format_data_ora(bon['Data_ora'])}")
        st.write(f"**Metodă plată:** {bon['Metoda_plata']}")

    with col2:
        st.write(f"**Utilizator:** {bon['Username']}")
        st.write(f"**Nume complet:** {bon['Nume_complet']}")
        st.write(f"**Rol:** {bon['Rol']}")

    st.subheader("Poziții bon")

    if detalii.empty:
        st.info("Bonul nu are poziții.")
    else:
        detalii_afisare = detalii.copy()

        exista_discount = False
        if "Discount_linie" in detalii.columns:
            exista_discount = any(float(x) > 0 for x in detalii["Discount_linie"])

        detalii_afisare["Cantitate_vanduta"] = detalii_afisare["Cantitate_vanduta"].apply(
            lambda x: round(float(x), 2) if pd.notna(x) else 0.0
        )

        detalii_afisare["Pret_vanzare_calculat"] = detalii_afisare["Pret_vanzare_calculat"].apply(
            lambda x: round(float(x), 2) if pd.notna(x) else 0.0
        )

        detalii_afisare["Valoare"] = detalii_afisare["Valoare"].apply(
            lambda x: round(float(x), 2) if pd.notna(x) else 0.0
        )

        if "Valoare_fara_TVA" in detalii_afisare.columns:
            detalii_afisare["Valoare_fara_TVA"] = detalii_afisare["Valoare_fara_TVA"].apply(
                lambda x: round(float(x), 2) if pd.notna(x) else 0.0
            )

        if "Valoare_TVA" in detalii_afisare.columns:
            detalii_afisare["Valoare_TVA"] = detalii_afisare["Valoare_TVA"].apply(
                lambda x: round(float(x), 2) if pd.notna(x) else 0.0
            )

        if "Cota_TVA" in detalii_afisare.columns:
            detalii_afisare["Cota_TVA"] = detalii_afisare["Cota_TVA"].apply(
                lambda x: f"{int(float(x) * 100)}%" if pd.notna(x) else "-"
            )

        if exista_discount:
            detalii_afisare["Discount_linie"] = detalii_afisare["Discount_linie"].apply(
                lambda x: round(float(x), 2) if pd.notna(x) and float(x) > 0 else "-"
            )

            detalii_afisare = detalii_afisare.rename(columns={
                "Denumire_preparat": "Produs",
                "Tip_produs": "Tip produs",
                "Categorie": "Categorie",
                "Cota_TVA": "TVA",
                "Cantitate_vanduta": "Cantitate",
                "Pret_vanzare_calculat": "Preț",
                "Discount_linie": "Discount",
                "Valoare_fara_TVA": "Valoare fără TVA",
                "Valoare_TVA": "Valoare TVA",
                "Valoare": "Valoare"
            })
        else:
            detalii_afisare = detalii_afisare.rename(columns={
                "Denumire_preparat": "Produs",
                "Tip_produs": "Tip produs",
                "Categorie": "Categorie",
                "Cota_TVA": "TVA",
                "Cantitate_vanduta": "Cantitate",
                "Pret_vanzare_calculat": "Preț",
                "Valoare_fara_TVA": "Valoare fără TVA",
                "Valoare_TVA": "Valoare TVA",
                "Valoare": "Valoare"
            })

            detalii_afisare = detalii_afisare.drop(columns=["Discount_linie"], errors="ignore")

        detalii_afisare = detalii_afisare.drop(columns=["ID", "ID_PFT", "ID_CTE"], errors="ignore")

        st.dataframe(
            detalii_afisare,
            use_container_width=True,
            hide_index=True
        )

    total_discount = 0.0
    total_tva = 0.0

    if not detalii.empty and "Discount_linie" in detalii.columns:
        total_discount = float(detalii["Discount_linie"].sum())

    if not detalii.empty and "Valoare_TVA" in detalii.columns:
        total_tva = float(detalii["Valoare_TVA"].sum())

    if total_discount > 0:
        st.write(f"**Discount total:** {total_discount:.2f} lei")

    if total_tva > 0:
        st.write(f"**TVA total:** {total_tva:.2f} lei")

    st.metric("Total bon", f"{float(bon['Total_calculat']):.2f} lei")

    st.subheader("Export PDF")

    pdf_buffer = genereaza_pdf_bon_vanzare(id_bon)

    if pdf_buffer is not None:
        st.download_button(
            label="Descarcă bonul în PDF",
            data=pdf_buffer,
            file_name=f"bon_vanzare_{id_bon}.pdf",
            mime="application/pdf"
        )
    else:
        st.error("PDF-ul nu a putut fi generat.")