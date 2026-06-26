import streamlit as st

from services.retetar_service import (
    get_produse_pentru_retetar,
    get_articole_stoc,
    get_subpreparate,
    get_retetar_pentru_produs,
    adauga_pozitie_retetar,
    update_pozitie_retetar,
    sterge_pozitie_retetar
)


def show_retetar_page():
    st.header("Gestionare rețetar")

    if "edit_retetar_id" not in st.session_state:
        st.session_state["edit_retetar_id"] = None

    if "delete_retetar_id" not in st.session_state:
        st.session_state["delete_retetar_id"] = None

    if "view_reteta_produs_id" not in st.session_state:
        st.session_state["view_reteta_produs_id"] = None

    if st.session_state.get("retetar_adaugat"):
        st.success("Componenta a fost adăugată în rețetă.")
        st.session_state["retetar_adaugat"] = False

    if st.session_state.get("retetar_actualizat"):
        st.success("Poziția din rețetar a fost actualizată.")
        st.session_state["retetar_actualizat"] = False

    if st.session_state.get("retetar_sters"):
        st.success("Poziția a fost ștearsă din rețetar.")
        st.session_state["retetar_sters"] = False

    produse = get_produse_pentru_retetar()
    articole = get_articole_stoc()
    subpreparate = get_subpreparate()

    if produse.empty:
        st.warning("Nu există produse de tip PreparatFinal sau Subpreparat.")
        return

    if articole.empty and subpreparate.empty:
        st.warning("Nu există articole de stoc sau subpreparate.")
        return

    optiuni_produse = {
        f"{row['ID']} - {row['Denumire_preparat']} ({row['Tip_produs']})": row["ID"]
        for _, row in produse.iterrows()
    }

    optiuni_articole = {}
    for _, row in articole.iterrows():
        label = f"{row['ID']} - {row['Denumire']} ({row['Unitate_de_masura']})"
        optiuni_articole[label] = row["ID"]

    optiuni_subpreparate = {}
    for _, row in subpreparate.iterrows():
        label = f"{row['ID']} - {row['Denumire_preparat']} (Subpreparat)"
        optiuni_subpreparate[label] = row["ID"]

    st.subheader("Adaugă componentă în rețetă")

    with st.form("form_adauga_retetar", clear_on_submit=True):
        produs_selectat = st.selectbox(
            "Selectează produsul",
            list(optiuni_produse.keys())
        )

        tip_componenta = st.radio(
            "Tip componentă",
            ["ArticolStoc", "Subpreparat"],
            horizontal=True
        )

        if tip_componenta == "ArticolStoc":
            componenta_selectata = st.selectbox(
                "Selectează articolul de stoc",
                list(optiuni_articole.keys())
            )
            id_ast = optiuni_articole[componenta_selectata]
            id_pft_componenta = None
        else:
            componenta_selectata = st.selectbox(
                "Selectează subpreparatul",
                list(optiuni_subpreparate.keys())
            )
            id_ast = None
            id_pft_componenta = optiuni_subpreparate[componenta_selectata]

        cantitate_necesara = st.number_input(
            "Cantitate necesară",
            min_value=0.001,
            value=1.0,
            step=0.1,
            format="%.3f"
        )

        tip_prelucrare = st.text_input("Tip prelucrare (opțional)")
        adaos_procesare_input = st.number_input(
            "Adaos procesare (%)",
            min_value=0.0,
            value=0.0,
            step=1.0
        )

        submit_adauga = st.form_submit_button("Adaugă în rețetă")

        if submit_adauga:
            id_pft = optiuni_produse[produs_selectat]

            try:
                if tip_componenta == "Subpreparat" and id_pft == id_pft_componenta:
                    st.error("Un produs nu se poate conține pe el însuși în rețetă.")
                else:
                    adauga_pozitie_retetar(
                        id_pft=id_pft,
                        cantitate_necesara=cantitate_necesara,
                        id_ast=id_ast,
                        id_pft_componenta=id_pft_componenta,
                        tip_prelucrare=tip_prelucrare,
                        adaos_procesare=adaos_procesare_input / 100.0
                    )
                    st.session_state["retetar_adaugat"] = True
                    st.session_state["view_reteta_produs_id"] = id_pft
                    st.rerun()
            except ValueError as e:
                st.error(str(e))
            except Exception as e:
                st.error(f"Poziția din rețetar nu a putut fi adăugată. Eroare: {e}")

    st.subheader("Produse și vizualizare rețetă")

    col_filtru_prod_1, col_filtru_prod_2 = st.columns(2)

    with col_filtru_prod_1:
        filtru_tip_produs = st.selectbox(
            "Filtrează după tip produs",
            ["Toate"] + sorted([tip for tip in produse["Tip_produs"].dropna().unique().tolist()])
        )

    with col_filtru_prod_2:
        cautare_produs = st.text_input("Caută după denumire produs").strip().lower()

    produse_filtrate = produse.copy()

    if filtru_tip_produs != "Toate":
        produse_filtrate = produse_filtrate[
            produse_filtrate["Tip_produs"] == filtru_tip_produs
        ]

    if cautare_produs:
        produse_filtrate = produse_filtrate[
            produse_filtrate["Denumire_preparat"].astype(str).str.lower().str.contains(cautare_produs, na=False)
        ]

    st.caption(f"Produse afișate: {len(produse_filtrate)} din {len(produse)}")

    if produse_filtrate.empty:
        st.info("Nu există produse care să corespundă filtrării selectate.")
        return

    header_prod = st.columns([0.7, 2.8, 1.4, 1.3])
    header_prod[0].markdown("**ID**")
    header_prod[1].markdown("**Produs**")
    header_prod[2].markdown("**Tip produs**")
    header_prod[3].markdown("**Vizualizare**")

    st.markdown("")

    for _, produs in produse_filtrate.iterrows():
        id_produs = int(produs["ID"])

        cols_prod = st.columns([0.7, 2.8, 1.4, 1.3])

        with cols_prod[0]:
            st.write(id_produs)

        with cols_prod[1]:
            st.write(produs["Denumire_preparat"] if produs["Denumire_preparat"] is not None else "-")

        with cols_prod[2]:
            st.write(produs["Tip_produs"] if produs["Tip_produs"] is not None else "-")

        with cols_prod[3]:
            if st.button("Vizualizează", key=f"view_reteta_produs_{id_produs}"):
                if st.session_state["view_reteta_produs_id"] == id_produs:
                    st.session_state["view_reteta_produs_id"] = None
                    st.session_state["edit_retetar_id"] = None
                    st.session_state["delete_retetar_id"] = None
                else:
                    st.session_state["view_reteta_produs_id"] = id_produs
                    st.session_state["edit_retetar_id"] = None
                    st.session_state["delete_retetar_id"] = None
                st.rerun()

        if st.session_state["view_reteta_produs_id"] == id_produs:
            reteta_produs = get_retetar_pentru_produs(id_produs)

            st.markdown("**Rețeta produsului**")

            if reteta_produs.empty:
                st.info("Produsul selectat nu are încă componente în rețetă.")
            else:
                col_filtru_1, col_filtru_2 = st.columns(2)

                with col_filtru_1:
                    filtru_tip_componenta = st.selectbox(
                        "Filtrează după tip componentă",
                        ["Toate", "ArticolStoc", "Subpreparat"],
                        key=f"filtru_tip_reteta_{id_produs}"
                    )

                with col_filtru_2:
                    cautare_componenta = st.text_input(
                        "Caută componentă",
                        key=f"filtru_componenta_reteta_{id_produs}"
                    ).strip().lower()

                reteta_filtrata = reteta_produs.copy()

                if filtru_tip_componenta != "Toate":
                    reteta_filtrata = reteta_filtrata[
                        reteta_filtrata["Tip_Componenta"] == filtru_tip_componenta
                    ]

                if cautare_componenta:
                    reteta_filtrata = reteta_filtrata[
                        reteta_filtrata["Componenta"].astype(str).str.lower().str.contains(cautare_componenta, na=False)
                    ]

                st.caption(f"Poziții afișate: {len(reteta_filtrata)} din {len(reteta_produs)}")

                if reteta_filtrata.empty:
                    st.info("Nu există componente care să corespundă filtrării selectate.")
                else:
                    header_reteta = st.columns([0.6, 2.4, 1.2, 0.9, 1.1, 1.4, 1.1, 1.1])
                    header_reteta[0].markdown("**ID**")
                    header_reteta[1].markdown("**Componentă**")
                    header_reteta[2].markdown("**Tip**")
                    header_reteta[3].markdown("**UM**")
                    header_reteta[4].markdown("**Cantitate**")
                    header_reteta[5].markdown("**Adaos %**")
                    header_reteta[6].markdown("**Editare**")
                    header_reteta[7].markdown("**Ștergere**")

                    st.markdown("")

                    for _, row in reteta_filtrata.iterrows():
                        id_retetar = int(row["ID"])

                        adaos_procesare = 0.0
                        if row["Adaos_procesare"] is not None:
                            adaos_procesare = float(row["Adaos_procesare"]) * 100

                        cols = st.columns([0.6, 2.4, 1.2, 0.9, 1.1, 1.4, 1.1, 1.1])

                        with cols[0]:
                            st.write(id_retetar)

                        with cols[1]:
                            st.write(row["Componenta"] if row["Componenta"] is not None else "-")

                        with cols[2]:
                            st.write(row["Tip_Componenta"] if row["Tip_Componenta"] is not None else "-")

                        with cols[3]:
                            st.write(row["UM"] if row["UM"] is not None else "-")

                        with cols[4]:
                            st.write(f"{float(row['Cantitate']):.3f}" if row["Cantitate"] is not None else "-")

                        with cols[5]:
                            st.write(f"{adaos_procesare:.2f}")

                        with cols[6]:
                            if st.button("Editează", key=f"edit_retetar_{id_retetar}"):
                                st.session_state["edit_retetar_id"] = id_retetar
                                st.session_state["delete_retetar_id"] = None
                                st.rerun()

                        with cols[7]:
                            if st.session_state["delete_retetar_id"] == id_retetar:
                                st.write("Confirmi?")
                            else:
                                if st.button("Șterge", key=f"delete_retetar_{id_retetar}"):
                                    st.session_state["delete_retetar_id"] = id_retetar
                                    st.session_state["edit_retetar_id"] = None
                                    st.rerun()

                        if st.session_state["delete_retetar_id"] == id_retetar:
                            col_conf1, col_conf2, col_conf3 = st.columns([5.7, 1.1, 1.1])

                            with col_conf2:
                                if st.button("Confirmă", key=f"confirm_delete_retetar_{id_retetar}"):
                                    try:
                                        sterge_pozitie_retetar(id_retetar)
                                        st.session_state["retetar_sters"] = True
                                        st.session_state["delete_retetar_id"] = None
                                        if st.session_state["edit_retetar_id"] == id_retetar:
                                            st.session_state["edit_retetar_id"] = None
                                        st.rerun()
                                    except Exception as e:
                                        st.error(f"Poziția nu a putut fi ștearsă. Eroare: {e}")

                            with col_conf3:
                                if st.button("Renunță", key=f"cancel_delete_retetar_{id_retetar}"):
                                    st.session_state["delete_retetar_id"] = None
                                    st.rerun()

                        if st.session_state["edit_retetar_id"] == id_retetar:
                            st.markdown("**Editare poziție rețetar**")

                            tip_componenta_edit = "ArticolStoc" if row["ID_AST"] is not None else "Subpreparat"

                            with st.form(f"form_editare_retetar_{id_retetar}"):
                                tip_componenta_nou = st.radio(
                                    "Tip componentă nou",
                                    ["ArticolStoc", "Subpreparat"],
                                    index=0 if tip_componenta_edit == "ArticolStoc" else 1,
                                    horizontal=True,
                                    key=f"tip_componenta_edit_{id_retetar}"
                                )

                                if tip_componenta_nou == "ArticolStoc":
                                    componenta_options = list(optiuni_articole.keys())
                                    componenta_index = 0

                                    for i, label in enumerate(componenta_options):
                                        if optiuni_articole[label] == row["ID_AST"]:
                                            componenta_index = i
                                            break

                                    componenta_edit = st.selectbox(
                                        "Articol de stoc nou",
                                        componenta_options,
                                        index=componenta_index,
                                        key=f"componenta_ast_edit_{id_retetar}"
                                    )

                                    id_ast_edit = optiuni_articole[componenta_edit]
                                    id_pft_componenta_edit = None

                                else:
                                    componenta_options = list(optiuni_subpreparate.keys())
                                    componenta_index = 0

                                    for i, label in enumerate(componenta_options):
                                        if optiuni_subpreparate[label] == row["ID_PFT_COMPONENTA"]:
                                            componenta_index = i
                                            break

                                    componenta_edit = st.selectbox(
                                        "Subpreparat nou",
                                        componenta_options,
                                        index=componenta_index,
                                        key=f"componenta_sub_edit_{id_retetar}"
                                    )

                                    id_ast_edit = None
                                    id_pft_componenta_edit = optiuni_subpreparate[componenta_edit]

                                cantitate_edit = st.number_input(
                                    "Cantitate nouă",
                                    min_value=0.001,
                                    value=float(row["Cantitate"]),
                                    step=0.1,
                                    format="%.3f",
                                    key=f"cantitate_edit_retetar_{id_retetar}"
                                )

                                tip_prelucrare_edit = st.text_input(
                                    "Tip prelucrare nou (opțional)",
                                    value=row["Tip_prelucrare"] if row["Tip_prelucrare"] is not None else "",
                                    key=f"tip_prelucrare_edit_retetar_{id_retetar}"
                                )

                                adaos_edit_curent = 0.0
                                if row["Adaos_procesare"] is not None:
                                    adaos_edit_curent = float(row["Adaos_procesare"]) * 100

                                adaos_procesare_edit_input = st.number_input(
                                    "Adaos procesare nou (%)",
                                    min_value=0.0,
                                    value=float(adaos_edit_curent),
                                    step=1.0,
                                    key=f"adaos_edit_retetar_{id_retetar}"
                                )

                                col_a, col_b = st.columns(2)
                                submit_edit = col_a.form_submit_button("Salvează modificările")
                                cancel_edit = col_b.form_submit_button("Renunță")

                                if submit_edit:
                                    try:
                                        if tip_componenta_nou == "Subpreparat" and id_produs == id_pft_componenta_edit:
                                            st.error("Un produs nu se poate conține pe el însuși în rețetă.")
                                        else:
                                            update_pozitie_retetar(
                                                id_retetar=id_retetar,
                                                id_pft=id_produs,
                                                cantitate_necesara=cantitate_edit,
                                                id_ast=id_ast_edit,
                                                id_pft_componenta=id_pft_componenta_edit,
                                                tip_prelucrare=tip_prelucrare_edit,
                                                adaos_procesare=adaos_procesare_edit_input / 100.0
                                            )
                                            st.session_state["retetar_actualizat"] = True
                                            st.session_state["edit_retetar_id"] = None
                                            st.rerun()
                                    except ValueError as e:
                                        st.error(str(e))
                                    except Exception as e:
                                        st.error(f"Poziția nu a putut fi actualizată. Eroare: {e}")

                                if cancel_edit:
                                    st.session_state["edit_retetar_id"] = None
                                    st.rerun()

                        st.markdown("---")

            st.markdown("---")