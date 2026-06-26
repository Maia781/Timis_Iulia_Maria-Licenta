import streamlit as st
import pandas as pd
from services.categorii_service import (
    get_all_categorii,
    adauga_categorie,
    update_categorie,
    sterge_categorie
)


def show_categorii_page():
    st.header("Gestionare categorii")

    if "edit_categorie_id" not in st.session_state:
        st.session_state["edit_categorie_id"] = None

    if "delete_categorie_id" not in st.session_state:
        st.session_state["delete_categorie_id"] = None

    if st.session_state.get("categorie_adaugata"):
        st.success("Categoria a fost adăugată cu succes!")
        st.session_state["categorie_adaugata"] = False

    if st.session_state.get("categorie_actualizata"):
        st.success("Categoria a fost actualizată cu succes!")
        st.session_state["categorie_actualizata"] = False

    if st.session_state.get("categorie_stearsa"):
        st.success("Categoria a fost ștearsă cu succes!")
        st.session_state["categorie_stearsa"] = False

    # -------------------------
    # ADAUGARE CATEGORIE
    # -------------------------
    st.subheader("Adaugă categorie")

    with st.form("form_adauga_categorie", clear_on_submit=True):
        denumire = st.text_input("Denumire categorie")

        cota_tva_label = st.selectbox(
            "Cota TVA",
            ["11%", "21%"]
        )

        submit_adauga = st.form_submit_button("Adaugă categorie")

        if submit_adauga:
            denumire = denumire.strip()
            cota_tva = 0.11 if cota_tva_label == "11%" else 0.21

            if not denumire:
                st.error("Denumirea categoriei este obligatorie.")
            else:
                try:
                    adauga_categorie(denumire, cota_tva)
                    st.session_state["categorie_adaugata"] = True
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
                except Exception:
                    st.error("Categoria nu a putut fi adăugată.")

    # -------------------------
    # LISTA CATEGORII
    # -------------------------
    st.subheader("Listă categorii")

    categorii_lista = get_all_categorii().copy()

    if categorii_lista.empty:
        st.info("Nu există categorii înregistrate.")
        return

    st.markdown("### Filtre listă categorii")

    col_f1, col_f2 = st.columns(2)

    with col_f1:
        filtru_tva = st.selectbox(
            "Filtru TVA",
            ["Toate", "11%", "21%"],
            key="filtru_tva_categorii"
        )

    with col_f2:
        cautare_denumire = st.text_input(
            "Caută după denumire",
            key="filtru_denumire_categorie"
        ).strip().lower()

    categorii_filtrate = categorii_lista.copy()

    if filtru_tva != "Toate":
        valoare_tva_filtru = 0.11 if filtru_tva == "11%" else 0.21
        categorii_filtrate = categorii_filtrate[
            categorii_filtrate["Cota_TVA"] == valoare_tva_filtru
        ]

    if cautare_denumire:
        categorii_filtrate = categorii_filtrate[
            categorii_filtrate["Denumire"].astype(str).str.lower().str.contains(cautare_denumire, na=False)
        ]

    st.caption(f"Categorii afișate: {len(categorii_filtrate)} din {len(categorii_lista)}")

    header = st.columns([0.8, 3.2, 1.2, 1.2, 1.2])
    header[0].markdown("**ID**")
    header[1].markdown("**Denumire**")
    header[2].markdown("**TVA**")
    header[3].markdown("**Editare**")
    header[4].markdown("**Ștergere**")

    st.markdown("")

    for _, row in categorii_filtrate.iterrows():
        id_categorie = int(row["ID"])
        tva_label = "11%" if float(row["Cota_TVA"]) == 0.11 else "21%"

        cols = st.columns([0.8, 3.2, 1.2, 1.2, 1.2])

        with cols[0]:
            st.write(id_categorie)

        with cols[1]:
            st.write(row["Denumire"] if pd.notna(row["Denumire"]) else "-")

        with cols[2]:
            st.write(tva_label)

        with cols[3]:
            if st.button("Editează", key=f"edit_categorie_{id_categorie}"):
                st.session_state["edit_categorie_id"] = id_categorie
                st.session_state["delete_categorie_id"] = None
                st.rerun()

        with cols[4]:
            if st.session_state["delete_categorie_id"] == id_categorie:
                st.write("Confirmi?")
            else:
                if st.button("Șterge", key=f"delete_categorie_{id_categorie}"):
                    st.session_state["delete_categorie_id"] = id_categorie
                    st.session_state["edit_categorie_id"] = None
                    st.rerun()

        if st.session_state["delete_categorie_id"] == id_categorie:
            col_conf1, col_conf2, col_conf3 = st.columns([4.8, 1.2, 1.2])

            with col_conf2:
                if st.button("Confirmă", key=f"confirm_delete_categorie_{id_categorie}"):
                    try:
                        sterge_categorie(id_categorie)
                        st.session_state["categorie_stearsa"] = True
                        st.session_state["delete_categorie_id"] = None
                        if st.session_state["edit_categorie_id"] == id_categorie:
                            st.session_state["edit_categorie_id"] = None
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))
                    except Exception:
                        st.error("Categoria nu a putut fi ștearsă.")

            with col_conf3:
                if st.button("Renunță", key=f"cancel_delete_categorie_{id_categorie}"):
                    st.session_state["delete_categorie_id"] = None
                    st.rerun()

        if st.session_state["edit_categorie_id"] == id_categorie:
            st.markdown("**Editare categorie**")

            tva_options = ["11%", "21%"]
            tva_index = 0 if float(row["Cota_TVA"]) == 0.11 else 1

            with st.form(f"form_editare_categorie_{id_categorie}"):
                denumire_edit = st.text_input(
                    "Denumire nouă",
                    value=row["Denumire"] if pd.notna(row["Denumire"]) else ""
                )

                cota_tva_edit_label = st.selectbox(
                    "Cota TVA nouă",
                    tva_options,
                    index=tva_index
                )

                col_a, col_b = st.columns(2)
                submit_edit = col_a.form_submit_button("Salvează modificările")
                cancel_edit = col_b.form_submit_button("Renunță")

                if submit_edit:
                    denumire_edit = denumire_edit.strip()
                    cota_tva_edit = 0.11 if cota_tva_edit_label == "11%" else 0.21

                    if not denumire_edit:
                        st.error("Denumirea categoriei este obligatorie.")
                    else:
                        try:
                            update_categorie(
                                id_categorie,
                                denumire_edit,
                                cota_tva_edit
                            )
                            st.session_state["categorie_actualizata"] = True
                            st.session_state["edit_categorie_id"] = None
                            st.rerun()
                        except ValueError as e:
                            st.error(str(e))
                        except Exception:
                            st.error("Modificarea nu a putut fi salvată.")

                if cancel_edit:
                    st.session_state["edit_categorie_id"] = None
                    st.rerun()

        st.markdown("---")