import streamlit as st
from services.receptii_service import (
    get_all_furnizori_pentru_receptie,
    get_all_articole_pentru_receptie,
    calculeaza_totaluri_factura,
    salveaza_receptie
)


def calculeaza_discount_din_input(baza, tip_discount, valoare_input):
    baza = float(baza or 0.0)
    valoare_input = float(valoare_input or 0.0)

    if baza <= 0 or valoare_input <= 0:
        return 0.0, 0.0

    if tip_discount == "Procent (%)":
        discount_procent = min(valoare_input, 100.0)
        discount_lei = baza * (discount_procent / 100.0)
    else:
        discount_lei = min(valoare_input, baza)
        discount_procent = (discount_lei / baza) * 100 if baza > 0 else 0.0

    return round(discount_lei, 2), round(discount_procent, 2)


def show_receptii_page():
    st.header("Recepții")

    furnizori = get_all_furnizori_pentru_receptie()
    articole = get_all_articole_pentru_receptie()

    if furnizori.empty:
        st.warning("Nu există furnizori înregistrați.")
        return

    if articole.empty:
        st.warning("Nu există articole de stoc înregistrate.")
        return

    if "pozitii_factura" not in st.session_state:
        st.session_state.pozitii_factura = []

    if "articol_selectat_anterior_receptie" not in st.session_state:
        st.session_state.articol_selectat_anterior_receptie = None

    if "pret_achizitie_receptie" not in st.session_state:
        st.session_state.pret_achizitie_receptie = 0.0

    if "total_articol_fara_tva_receptie" not in st.session_state:
        st.session_state.total_articol_fara_tva_receptie = 0.0

    if "ultim_pret_achizitie_receptie" not in st.session_state:
        st.session_state.ultim_pret_achizitie_receptie = None

    if "ultim_total_articol_fara_tva_receptie" not in st.session_state:
        st.session_state.ultim_total_articol_fara_tva_receptie = None

    st.subheader("Date factură")

    nr_factura = st.text_input("Număr factură")
    data_factura = st.date_input("Data facturii")
    data_receptie = st.date_input("Data recepției")

    optiuni_furnizori = {
        f"{row['ID']} - {row['Nume']} ({row['Cui']})": row["ID"]
        for _, row in furnizori.iterrows()
    }

    furnizor_selectat = st.selectbox(
        "Selectează furnizorul",
        list(optiuni_furnizori.keys())
    )

    with st.expander("Discount total factură", expanded=False):
        aplica_discount_total = st.checkbox("Aplică discount total factură", value=False)

        discount_total = 0.0
        discount_total_procent = 0.0

        if aplica_discount_total:
            tip_discount_total = st.radio(
                "Tip discount total",
                ["Procent (%)", "Valoare (lei)"],
                horizontal=True
            )

            valoare_discount_total_input = st.number_input(
                "Valoare discount total",
                min_value=0.0,
                value=0.0,
                step=0.1,
                key="valoare_discount_total_input"
            )

            totaluri_fara_discount_total = calculeaza_totaluri_factura(
                st.session_state.pozitii_factura,
                discount_total=0.0
            )
            baza_discount_total = totaluri_fara_discount_total["total_dupa_discount_linii_fara_tva"]

            discount_total, discount_total_procent = calculeaza_discount_din_input(
                baza_discount_total,
                tip_discount_total,
                valoare_discount_total_input
            )

            st.caption(
                f"Discount total aplicat: {discount_total:.2f} lei "
                f"({discount_total_procent:.2f}%)"
            )

    st.subheader("Adaugă poziție pe factură")

    optiuni_articole = {}
    detalii_articole = {}

    for _, row in articole.iterrows():
        label = (
            f"{row['ID']} - {row['Denumire']} "
            f"({row['Unitate_de_masura']}) | "
            f"Preț: {float(row['Pret_achizitie']):.2f} lei | "
            f"TVA: {int(float(row['Cota_TVA']) * 100)}%"
        )
        optiuni_articole[label] = row["ID"]
        detalii_articole[row["ID"]] = {
            "denumire": row["Denumire"],
            "unitate_de_masura": row["Unitate_de_masura"],
            "pret_achizitie": float(row["Pret_achizitie"]),
            "cota_tva": float(row["Cota_TVA"]),
            "categorie": row["Denumire_categorie"]
        }

    articol_selectat = st.selectbox(
        "Articol",
        list(optiuni_articole.keys())
    )

    id_articol_selectat = optiuni_articole[articol_selectat]
    articol_curent = detalii_articole[id_articol_selectat]

    if st.session_state.articol_selectat_anterior_receptie != id_articol_selectat:
        pret_initial = float(articol_curent["pret_achizitie"])
        st.session_state.pret_achizitie_receptie = pret_initial
        st.session_state.total_articol_fara_tva_receptie = 0.0
        st.session_state.ultim_pret_achizitie_receptie = pret_initial
        st.session_state.ultim_total_articol_fara_tva_receptie = 0.0
        st.session_state.articol_selectat_anterior_receptie = id_articol_selectat

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        cantitate = st.number_input(
            "Cantitate",
            min_value=0.0,
            step=1.0,
            key="cantitate_receptie"
        )

    with col2:
        st.text_input(
            "UM",
            value=articol_curent["unitate_de_masura"],
            disabled=True
        )

    if cantitate > 0:
        pret_curent = float(st.session_state.pret_achizitie_receptie)
        total_curent = float(st.session_state.total_articol_fara_tva_receptie)

        ultim_pret = st.session_state.ultim_pret_achizitie_receptie
        ultim_total = st.session_state.ultim_total_articol_fara_tva_receptie

        pret_modificat = ultim_pret is not None and pret_curent != ultim_pret
        total_modificat = ultim_total is not None and total_curent != ultim_total

        if total_modificat and not pret_modificat:
            st.session_state.pret_achizitie_receptie = round(total_curent / cantitate, 2)
        else:
            st.session_state.total_articol_fara_tva_receptie = round(pret_curent * cantitate, 2)

    with col3:
        pret_achizitie = st.number_input(
            "Preț unitar fără TVA",
            min_value=0.0,
            step=0.1,
            format="%.2f",
            key="pret_achizitie_receptie"
        )

    with col4:
        total_articol_fara_tva = st.number_input(
            "Total articol fără TVA",
            min_value=0.0,
            step=0.1,
            format="%.2f",
            key="total_articol_fara_tva_receptie"
        )

    st.session_state.ultim_pret_achizitie_receptie = st.session_state.pret_achizitie_receptie
    st.session_state.ultim_total_articol_fara_tva_receptie = st.session_state.total_articol_fara_tva_receptie

    cota_tva = articol_curent["cota_tva"]
    valoare_bruta = total_articol_fara_tva

    st.info(
        f"Articol selectat: **{articol_curent['denumire']}** | "
        f"Categorie: **{articol_curent['categorie']}** | "
        f"TVA: **{int(cota_tva * 100)}%**"
    )

    with st.expander("Discount pe linie", expanded=False):
        aplica_discount_linie = st.checkbox("Aplică discount pe această linie", value=False)

        discount_linie = 0.0
        discount_linie_procent = 0.0

        if aplica_discount_linie:
            tip_discount_linie = st.radio(
                "Tip discount linie",
                ["Procent (%)", "Valoare (lei)"],
                horizontal=True,
                key="tip_discount_linie"
            )

            valoare_discount_linie_input = st.number_input(
                "Valoare discount linie",
                min_value=0.0,
                value=0.0,
                step=0.1,
                key="valoare_discount_linie_input"
            )

            discount_linie, discount_linie_procent = calculeaza_discount_din_input(
                valoare_bruta,
                tip_discount_linie,
                valoare_discount_linie_input
            )

            st.caption(
                f"Discount linie aplicat: {discount_linie:.2f} lei "
                f"({discount_linie_procent:.2f}%)"
            )

    valoare_dupa_discount = max(valoare_bruta - discount_linie, 0.0)
    valoare_tva = valoare_dupa_discount * cota_tva
    valoare_cu_tva = valoare_dupa_discount + valoare_tva

    st.write(f"**Valoare brută fără TVA:** {valoare_bruta:.2f} lei")

    if discount_linie > 0:
        st.write(f"**Discount linie:** {discount_linie:.2f} lei ({discount_linie_procent:.2f}%)")
        st.write(f"**Valoare după discount linie:** {valoare_dupa_discount:.2f} lei")

    st.write(f"**TVA:** {valoare_tva:.2f} lei")
    st.write(f"**Valoare cu TVA:** {valoare_cu_tva:.2f} lei")

    if st.button("Adaugă poziție"):
        if cantitate <= 0:
            st.error("Cantitatea trebuie să fie mai mare decât 0.")
        elif pret_achizitie <= 0:
            st.error("Prețul de achiziție trebuie să fie mai mare decât 0.")
        elif total_articol_fara_tva <= 0:
            st.error("Totalul articolului fără TVA trebuie să fie mai mare decât 0.")
        elif discount_linie > valoare_bruta:
            st.error("Discountul pe linie nu poate fi mai mare decât valoarea brută a liniei.")
        else:
            st.session_state.pozitii_factura.append({
                "articol_label": articol_selectat,
                "id_ast": id_articol_selectat,
                "cantitate": cantitate,
                "pret_achizitie": pret_achizitie,
                "cota_tva": cota_tva,
                "discount_linie": discount_linie,
                "discount_linie_procent": discount_linie_procent
            })
            st.rerun()

    st.subheader("Poziții factură")

    if len(st.session_state.pozitii_factura) == 0:
        st.info("Nu există poziții adăugate.")
    else:
        header_cols = st.columns([3.2, 0.9, 1.2, 1.2, 0.9, 1.2, 1.1, 1.2, 0.9])
        header_cols[0].markdown("**Articol**")
        header_cols[1].markdown("**Cant.**")
        header_cols[2].markdown("**Preț unitar**")
        header_cols[3].markdown("**Discount**")
        header_cols[4].markdown("**TVA %**")
        header_cols[5].markdown("**Total fără TVA**")
        header_cols[6].markdown("**TVA**")
        header_cols[7].markdown("**Total cu TVA**")
        header_cols[8].markdown("**Ștergere**")

        st.markdown("")

        for i, poz in enumerate(st.session_state.pozitii_factura):
            cant = float(poz["cantitate"])
            pret = float(poz["pret_achizitie"])
            tva = float(poz["cota_tva"])
            discount = float(poz.get("discount_linie", 0.0))
            discount_proc = float(poz.get("discount_linie_procent", 0.0))

            val_bruta = cant * pret
            val_dupa_discount = max(val_bruta - discount, 0.0)
            val_tva = val_dupa_discount * tva
            val_cu_tva = val_dupa_discount + val_tva

            col1, col2, col3, col4, col5, col6, col7, col8, col9 = st.columns(
                [3.2, 0.9, 1.2, 1.2, 0.9, 1.2, 1.1, 1.2, 0.9]
            )

            with col1:
                st.write(poz["articol_label"])
            with col2:
                st.write(f"{cant:.2f}")
            with col3:
                st.write(f"{pret:.2f} lei")
            with col4:
                if discount > 0:
                    st.write(f"{discount:.2f} lei")
                    st.caption(f"{discount_proc:.2f}%")
                else:
                    st.write("-")
            with col5:
                st.write(f"{int(tva * 100)}%")
            with col6:
                st.write(f"{val_dupa_discount:.2f} lei")
            with col7:
                st.write(f"{val_tva:.2f} lei")
            with col8:
                st.write(f"{val_cu_tva:.2f} lei")
            with col9:
                if st.button("Șterge", key=f"del_{i}"):
                    st.session_state.pozitii_factura.pop(i)
                    st.rerun()

        totaluri = calculeaza_totaluri_factura(
            st.session_state.pozitii_factura,
            discount_total=discount_total
        )

        st.markdown("---")
        st.write(f"**Total brut fără TVA:** {totaluri['total_brut_fara_tva']:.2f} lei")

        if totaluri["total_discount_linii"] > 0:
            st.write(f"**Discount total linii:** {totaluri['total_discount_linii']:.2f} lei")
            st.write(
                f"**Total după discounturi pe linii (fără TVA):** "
                f"{totaluri['total_dupa_discount_linii_fara_tva']:.2f} lei"
            )

        if discount_total > 0:
            st.write(
                f"**Discount total factură:** {discount_total:.2f} lei "
                f"({discount_total_procent:.2f}%)"
            )

        st.write(f"**Total final fără TVA:** {totaluri['total_fara_tva']:.2f} lei")
        st.write(f"**TVA total:** {totaluri['total_tva']:.2f} lei")
        st.write(f"**Total final cu TVA:** {totaluri['total_cu_tva']:.2f} lei")

    if st.button("Salvează recepția"):
        if not nr_factura.strip():
            st.error("Numărul facturii este obligatoriu.")
            return

        if len(st.session_state.pozitii_factura) == 0:
            st.error("Factura trebuie să conțină cel puțin o poziție.")
            return

        totaluri = calculeaza_totaluri_factura(
            st.session_state.pozitii_factura,
            discount_total=discount_total
        )

        if discount_total > totaluri["total_dupa_discount_linii_fara_tva"]:
            st.error("Discountul total nu poate depăși baza rămasă după discounturile pe linii.")
            return

        try:
            factura_id = salveaza_receptie(
                nr_factura=nr_factura.strip(),
                data_factura=str(data_factura),
                data_receptie=str(data_receptie),
                id_furnizor=optiuni_furnizori[furnizor_selectat],
                discount_total=discount_total,
                pozitii_factura=st.session_state.pozitii_factura
            )

            st.success(f"Recepția a fost salvată cu succes. ID factură: {factura_id}")
            st.session_state.pozitii_factura = []
            st.rerun()

        except Exception as e:
            st.error(f"Recepția nu a putut fi salvată: {e}")