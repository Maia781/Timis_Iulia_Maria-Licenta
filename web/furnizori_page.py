import streamlit as st
from services.furnizori_service import (
    get_all_furnizori,
    adauga_furnizor,
    update_furnizor,
    sterge_furnizor
)


def show_furnizori_page():
    st.header("Gestionare furnizori")

    if "edit_furnizor_id" not in st.session_state:
        st.session_state.edit_furnizor_id = None

    if "delete_furnizor_id" not in st.session_state:
        st.session_state.delete_furnizor_id = None

    if "mesaj_furnizori" not in st.session_state:
        st.session_state.mesaj_furnizori = None

    if st.session_state.mesaj_furnizori:
        tip_mesaj, continut = st.session_state.mesaj_furnizori
        if tip_mesaj == "success":
            st.success(continut)
        elif tip_mesaj == "error":
            st.error(continut)
        st.session_state.mesaj_furnizori = None

    st.subheader("Adaugă furnizor")

    with st.form("form_adauga_furnizor", clear_on_submit=True):
        nume = st.text_input("Nume furnizor")
        cui = st.text_input("CUI")
        adresa = st.text_input("Adresă")
        telefon = st.text_input("Telefon")

        submit_adauga = st.form_submit_button("Adaugă furnizor")

        if submit_adauga:
            nume = nume.strip()
            cui = cui.strip()
            adresa = adresa.strip()
            telefon = telefon.strip()

            if not nume:
                st.error("Numele furnizorului este obligatoriu.")
            elif not cui:
                st.error("CUI este obligatoriu.")
            else:
                try:
                    adauga_furnizor(nume, cui, adresa, telefon)
                    st.session_state.mesaj_furnizori = ("success", "Furnizor adăugat cu succes.")
                    st.rerun()
                except Exception:
                    st.error("Există deja un furnizor cu acest CUI.")

    st.markdown("---")
    st.subheader("Listă furnizori")

    furnizori = get_all_furnizori()

    if furnizori.empty:
        st.info("Nu există furnizori înregistrați.")
        return

    st.markdown("### Filtre listă furnizori")
    col_filtru_1, col_filtru_2 = st.columns(2)

    with col_filtru_1:
        filtru_nume = st.text_input("Caută după nume")

    with col_filtru_2:
        filtru_cui = st.text_input("Caută după CUI")

    furnizori_filtrati = furnizori.copy()

    if filtru_nume.strip():
        furnizori_filtrati = furnizori_filtrati[
            furnizori_filtrati["Nume"].fillna("").str.contains(filtru_nume.strip(), case=False, na=False)
        ]

    if filtru_cui.strip():
        furnizori_filtrati = furnizori_filtrati[
            furnizori_filtrati["Cui"].fillna("").str.contains(filtru_cui.strip(), case=False, na=False)
        ]

    st.caption(f"Furnizori afișați: {len(furnizori_filtrati)} din {len(furnizori)}")

    if furnizori_filtrati.empty:
        st.info("Nu există furnizori care să corespundă filtrelor selectate.")
        return

    header_cols = st.columns([0.7, 2.5, 1.5, 2.2, 1.5, 1.2, 1.2])
    header_cols[0].markdown("**ID**")
    header_cols[1].markdown("**Nume**")
    header_cols[2].markdown("**CUI**")
    header_cols[3].markdown("**Adresă**")
    header_cols[4].markdown("**Telefon**")
    header_cols[5].markdown("**Editare**")
    header_cols[6].markdown("**Ștergere**")

    st.markdown("")

    for _, row in furnizori_filtrati.iterrows():
        id_furnizor = int(row["ID"])

        col1, col2, col3, col4, col5, col6, col7 = st.columns([0.7, 2.5, 1.5, 2.2, 1.5, 1.2, 1.2])

        with col1:
            st.write(id_furnizor)
        with col2:
            st.write(row["Nume"] if row["Nume"] is not None else "-")
        with col3:
            st.write(row["Cui"] if row["Cui"] is not None else "-")
        with col4:
            st.write(row["Adresa"] if row["Adresa"] is not None else "-")
        with col5:
            st.write(row["Telefon"] if row["Telefon"] is not None else "-")
        with col6:
            if st.button(" Editează", key=f"edit_furnizor_{id_furnizor}"):
                st.session_state.edit_furnizor_id = id_furnizor
                st.session_state.delete_furnizor_id = None
                st.rerun()
        with col7:
            if st.session_state.delete_furnizor_id == id_furnizor:
                st.write("Confirmi?")
            else:
                if st.button("Șterge", key=f"delete_furnizor_{id_furnizor}"):
                    st.session_state.delete_furnizor_id = id_furnizor
                    st.session_state.edit_furnizor_id = None
                    st.rerun()

        if st.session_state.delete_furnizor_id == id_furnizor:
            col_conf1, col_conf2, col_conf3 = st.columns([5.9, 1.2, 1.2])

            with col_conf2:
                if st.button("Confirmă", key=f"confirm_delete_furnizor_{id_furnizor}"):
                    try:
                        sterge_furnizor(id_furnizor)
                        st.session_state.delete_furnizor_id = None
                        if st.session_state.edit_furnizor_id == id_furnizor:
                            st.session_state.edit_furnizor_id = None
                        st.session_state.mesaj_furnizori = ("success", "Furnizor șters cu succes.")
                        st.rerun()
                    except Exception:
                        st.session_state.delete_furnizor_id = None
                        st.session_state.mesaj_furnizori = ("error", "Furnizorul nu a putut fi șters.")
                        st.rerun()

            with col_conf3:
                if st.button("Renunță", key=f"cancel_delete_furnizor_{id_furnizor}"):
                    st.session_state.delete_furnizor_id = None
                    st.rerun()

        if st.session_state.edit_furnizor_id == id_furnizor:
            st.markdown(
                """
                <div style="padding: 0.5rem 0 1rem 0;">
                    <strong>Editare furnizor</strong>
                </div>
                """,
                unsafe_allow_html=True
            )

            with st.form(f"form_editare_furnizor_{id_furnizor}"):
                nume_edit = st.text_input(
                    "Nume furnizor",
                    value=row["Nume"] if row["Nume"] is not None else ""
                )
                cui_edit = st.text_input(
                    "CUI",
                    value=row["Cui"] if row["Cui"] is not None else ""
                )
                adresa_edit = st.text_input(
                    "Adresă",
                    value=row["Adresa"] if row["Adresa"] is not None else ""
                )
                telefon_edit = st.text_input(
                    "Telefon",
                    value=row["Telefon"] if row["Telefon"] is not None else ""
                )

                col_a, col_b = st.columns(2)
                submit_edit = col_a.form_submit_button("Salvează modificările")
                cancel_edit = col_b.form_submit_button("Renunță")

                if submit_edit:
                    nume_edit = nume_edit.strip()
                    cui_edit = cui_edit.strip()
                    adresa_edit = adresa_edit.strip()
                    telefon_edit = telefon_edit.strip()

                    if not nume_edit:
                        st.error("Numele furnizorului este obligatoriu.")
                    elif not cui_edit:
                        st.error("CUI este obligatoriu.")
                    else:
                        try:
                            update_furnizor(
                                id_furnizor,
                                nume_edit,
                                cui_edit,
                                adresa_edit,
                                telefon_edit
                            )
                            st.session_state.edit_furnizor_id = None
                            st.session_state.mesaj_furnizori = (
                                "success",
                                "Furnizor actualizat cu succes."
                            )
                            st.rerun()
                        except Exception:
                            st.error("Modificarea nu a putut fi salvată. Verifică CUI-ul.")

                if cancel_edit:
                    st.session_state.edit_furnizor_id = None
                    st.rerun()

        st.markdown("---")