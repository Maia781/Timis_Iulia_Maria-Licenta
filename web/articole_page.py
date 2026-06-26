import streamlit as st
import pandas as pd
from services.articole_service import (
    get_all_articole,
    get_categorii_articole,
    adauga_articol,
    update_articol,
    sterge_articol
)
from services.stocuri_pdf_service import genereaza_pdf_stoc


def show_articole_page():
    st.header("Gestionare articole stoc")

    if "edit_articol_id" not in st.session_state:
        st.session_state["edit_articol_id"] = None

    if "delete_articol_id" not in st.session_state:
        st.session_state["delete_articol_id"] = None

    if st.session_state.get("articol_adaugat"):
        st.success("Articol adăugat cu succes!")
        st.session_state["articol_adaugat"] = False

    if st.session_state.get("articol_actualizat"):
        st.success("Articol actualizat cu succes!")
        st.session_state["articol_actualizat"] = False

    if st.session_state.get("articol_sters"):
        st.success("Articol șters cu succes!")
        st.session_state["articol_sters"] = False

    categorii = get_categorii_articole()

    if categorii.empty:
        st.error("Nu există categorii definite în baza de date.")
        st.stop()

    optiuni_categorii = {
        f"{row['Denumire']} (TVA {int(row['Cota_TVA'] * 100)}%)": row["ID"]
        for _, row in categorii.iterrows()
    }

    st.subheader("Adaugă articol")

    with st.form("form_adauga_articol", clear_on_submit=True): #cream formular pt ca avlorile sa fie trimise toate odata
        denumire = st.text_input("Denumire articol")
        tip_articol = st.selectbox(
            "Tip articol",
            ["MateriePrima", "Marfă"]
        )
        unitate_de_masura = st.selectbox(
            "Unitate de masura",
            ["kg", "g", "l", "ml", "buc"]
        )

        categorie_selectata = st.selectbox(
            "Categorie articol",
            list(optiuni_categorii.keys())
        )

        pret_achizitie = st.number_input(
            "Preț achiziție",
            min_value=0.0,
            value=0.0,
            step=0.1
        )

        stoc_actual = st.number_input(
            "Stoc actual",
            min_value=0.0,
            value=0.0,
            step=1.0
        )

        stoc_minim = st.number_input(
            "Stoc minim",
            min_value=0.0,
            value=0.0,
            step=1.0
        )

        submit_adauga = st.form_submit_button("Adaugă articol")

        if submit_adauga:
            denumire = denumire.strip()

            if not denumire:
                st.error("Denumirea articolului este obligatorie.")
            else:
                try:
                    id_cte = optiuni_categorii[categorie_selectata]

                    adauga_articol(
                        denumire,
                        tip_articol,
                        unitate_de_masura,
                        stoc_actual,
                        stoc_minim,
                        id_cte,
                        pret_achizitie
                    )
                    st.session_state["articol_adaugat"] = True
                    st.rerun()
                except Exception as e:
                    st.error(str(e))

    st.subheader("Listă articole stoc")

    articole_lista = get_all_articole().copy()

    if articole_lista.empty:
        st.info("Nu există articole înregistrate.")
    else:
        st.markdown("### Filtre listă articole")

        col_f1, col_f2, col_f3, col_f4 = st.columns(4)

        with col_f1:
            tipuri_unice = sorted(articole_lista["Tip_articol"].dropna().unique())
            tip_selectat = st.selectbox(
                "Tip articol",
                ["Toate"] + list(tipuri_unice),
                key="filtru_tip_articol_lista"
            )

        with col_f2:
            um_unice = sorted(articole_lista["Unitate_de_masura"].dropna().unique())
            um_selectata = st.selectbox(
                "Unitate de măsură",
                ["Toate"] + list(um_unice),
                key="filtru_um_articol_lista"
            )

        with col_f3:
            filtru_stoc = st.selectbox(
                "Situație stoc",
                ["Toate", "Doar stoc critic", "Doar stoc normal"],
                key="filtru_stoc_articol_lista"
            )

        with col_f4:
            cautare_denumire = st.text_input(
                "Caută după denumire",
                key="filtru_denumire_articol_lista"
            ).strip().lower()

        articole_filtrate = articole_lista.copy()

        if tip_selectat != "Toate":
            articole_filtrate = articole_filtrate[
                articole_filtrate["Tip_articol"] == tip_selectat
            ]

        if um_selectata != "Toate":
            articole_filtrate = articole_filtrate[
                articole_filtrate["Unitate_de_masura"] == um_selectata
            ]

        if filtru_stoc == "Doar stoc critic":
            articole_filtrate = articole_filtrate[
                (articole_filtrate["Stoc_actual"] < articole_filtrate["Stoc_minim"]) &
                ~((articole_filtrate["Stoc_actual"] == 0) & (articole_filtrate["Stoc_minim"] == 0))
            ]
        elif filtru_stoc == "Doar stoc normal":
            articole_filtrate = articole_filtrate[
                (articole_filtrate["Stoc_actual"] >= articole_filtrate["Stoc_minim"]) |
                ((articole_filtrate["Stoc_actual"] == 0) & (articole_filtrate["Stoc_minim"] == 0))
            ]

        if cautare_denumire:
            articole_filtrate = articole_filtrate[
                articole_filtrate["Denumire"].astype(str).str.lower().str.contains(cautare_denumire, na=False)
            ]

        st.caption(f"Articole afișate: {len(articole_filtrate)} din {len(articole_lista)}")

        header = st.columns([0.6, 2.2, 1.3, 1.2, 1, 1, 1.5, 1.1, 1.1])
        header[0].markdown("**ID**")
        header[1].markdown("**Denumire**")
        header[2].markdown("**Tip**")
        header[3].markdown("**UM**")
        header[4].markdown("**Stoc**")
        header[5].markdown("**Minim**")
        header[6].markdown("**Categorie**")
        header[7].markdown("**Editare**")
        header[8].markdown("**Ștergere**")

        st.markdown("")

        for _, row in articole_filtrate.iterrows():
            id_articol = int(row["ID"])

            cols = st.columns([0.6, 2.2, 1.3, 1.2, 1, 1, 1.5, 1.1, 1.1])

            with cols[0]:
                st.write(id_articol)

            with cols[1]:
                st.write(row["Denumire"] if pd.notna(row["Denumire"]) else "-")

            with cols[2]:
                st.write(row["Tip_articol"] if pd.notna(row["Tip_articol"]) else "-")

            with cols[3]:
                st.write(row["Unitate_de_masura"] if pd.notna(row["Unitate_de_masura"]) else "-")

            with cols[4]:
                valoare_stoc = float(row["Stoc_actual"]) if pd.notna(row["Stoc_actual"]) else 0.0
                st.write(f"{valoare_stoc:.2f}")

            with cols[5]:
                valoare_minim = float(row["Stoc_minim"]) if pd.notna(row["Stoc_minim"]) else 0.0
                st.write(f"{valoare_minim:.2f}")

            with cols[6]:
                st.write(row["Denumire_categorie"] if pd.notna(row["Denumire_categorie"]) else "-")

            with cols[7]:
                if st.button("Editează", key=f"edit_articol_{id_articol}"):
                    st.session_state["edit_articol_id"] = id_articol
                    st.session_state["delete_articol_id"] = None
                    st.rerun()

            with cols[8]:
                if st.session_state["delete_articol_id"] == id_articol:
                    st.write("Confirmi?")
                else:
                    if st.button("Șterge", key=f"delete_articol_{id_articol}"):
                        st.session_state["delete_articol_id"] = id_articol
                        st.session_state["edit_articol_id"] = None
                        st.rerun()

            if st.session_state["delete_articol_id"] == id_articol:
                col_conf1, col_conf2, col_conf3 = st.columns([6.8, 1.1, 1.1])

                with col_conf2:
                    if st.button("Confirmă", key=f"confirm_delete_articol_{id_articol}"):
                        try:
                            sterge_articol(id_articol)
                            st.session_state["articol_sters"] = True
                            st.session_state["delete_articol_id"] = None
                            if st.session_state["edit_articol_id"] == id_articol:
                                st.session_state["edit_articol_id"] = None
                            st.rerun()
                        except Exception:
                            st.error("Articolul nu a putut fi șters.")

                with col_conf3:
                    if st.button("Renunță", key=f"cancel_delete_articol_{id_articol}"):
                        st.session_state["delete_articol_id"] = None
                        st.rerun()

            if st.session_state["edit_articol_id"] == id_articol:
                st.markdown("**Editare articol**")

                tip_articol_options = ["MateriePrima", "Marfă"]
                tip_articol_index = (
                    tip_articol_options.index(row["Tip_articol"])
                    if row["Tip_articol"] in tip_articol_options else 0
                )

                um_options = ["kg", "g", "l", "ml", "buc"]
                um_index = (
                    um_options.index(row["Unitate_de_masura"])
                    if row["Unitate_de_masura"] in um_options else 0
                )

                categorie_curenta_id = int(row["ID_CTE"]) if pd.notna(row["ID_CTE"]) else None
                chei_categorii = list(optiuni_categorii.keys())
                valori_categorii = list(optiuni_categorii.values())

                if categorie_curenta_id in valori_categorii:
                    categorie_index = valori_categorii.index(categorie_curenta_id)
                else:
                    categorie_index = 0

                with st.form(f"form_editare_articol_{id_articol}"):
                    denumire_edit = st.text_input(
                        "Denumire nouă",
                        value=row["Denumire"] if pd.notna(row["Denumire"]) else ""
                    )

                    tip_articol_edit = st.selectbox(
                        "Tip articol nou",
                        tip_articol_options,
                        index=tip_articol_index
                    )

                    unitate_de_masura_edit = st.selectbox(
                        "Unitate de masura nouă",
                        um_options,
                        index=um_index
                    )

                    categorie_edit = st.selectbox(
                        "Categorie articol nouă",
                        chei_categorii,
                        index=categorie_index
                    )

                    pret_achizitie_edit = st.number_input(
                        "Preț achiziție nou",
                        min_value=0.0,
                        value=float(row["Pret_achizitie"]) if pd.notna(row["Pret_achizitie"]) else 0.0,
                        step=0.1
                    )

                    stoc_actual_edit = st.number_input(
                        "Stoc actual nou",
                        min_value=0.0,
                        value=float(row["Stoc_actual"]) if pd.notna(row["Stoc_actual"]) else 0.0,
                        step=1.0
                    )

                    stoc_minim_edit = st.number_input(
                        "Stoc minim nou",
                        min_value=0.0,
                        value=float(row["Stoc_minim"]) if pd.notna(row["Stoc_minim"]) else 0.0,
                        step=1.0
                    )

                    col_a, col_b = st.columns(2)
                    submit_edit = col_a.form_submit_button("Salvează modificările")
                    cancel_edit = col_b.form_submit_button("Renunță")

                    if submit_edit:
                        denumire_edit = denumire_edit.strip()

                        if not denumire_edit:
                            st.error("Denumirea articolului este obligatorie.")
                        else:
                            try:
                                id_cte_edit = optiuni_categorii[categorie_edit]

                                update_articol(
                                    id_articol,
                                    denumire_edit,
                                    tip_articol_edit,
                                    unitate_de_masura_edit,
                                    stoc_actual_edit,
                                    stoc_minim_edit,
                                    id_cte_edit,
                                    pret_achizitie_edit
                                )
                                st.session_state["articol_actualizat"] = True
                                st.session_state["edit_articol_id"] = None
                                st.rerun()
                            except Exception:
                                st.error("Modificarea nu a putut fi salvată.")

                    if cancel_edit:
                        st.session_state["edit_articol_id"] = None
                        st.rerun()

            st.markdown("---")

    st.subheader("Export rapoarte stoc PDF")

    col_pdf_1, col_pdf_2 = st.columns(2)

    with col_pdf_1:
        pdf_materii_prime = genereaza_pdf_stoc("MateriePrima")
        st.download_button(
            label="Descarcă PDF stoc Materie primă",
            data=pdf_materii_prime,
            file_name="stoc_materie_prima.pdf",
            mime="application/pdf"
        )

    with col_pdf_2:
        pdf_marfa = genereaza_pdf_stoc("Marfă")
        st.download_button(
            label="Descarcă PDF stoc Marfă",
            data=pdf_marfa,
            file_name="stoc_marfa.pdf",
            mime="application/pdf"
        )