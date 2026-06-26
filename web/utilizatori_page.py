import streamlit as st
from services.utilizatori_service import (
    get_all_utilizatori,
    add_utilizator,
    delete_utilizator,
    update_utilizator,
    utilizator_este_referit
)


def show_utilizatori_page():
    st.header("Gestionare utilizatori")

    if "edit_utilizator_id" not in st.session_state:
        st.session_state["edit_utilizator_id"] = None

    if "delete_utilizator_id" not in st.session_state:
        st.session_state["delete_utilizator_id"] = None

    if "mesaj_success_utilizatori" in st.session_state:
        st.success(st.session_state["mesaj_success_utilizatori"])
        del st.session_state["mesaj_success_utilizatori"]

    # -------------------------
    # ADAUGARE UTILIZATOR
    # -------------------------
    st.subheader("Adaugă utilizator")

    with st.form("form_adauga_utilizator", clear_on_submit=True):
        username = st.text_input("Username")
        parola = st.text_input("Parola", type="password")
        nume_complet = st.text_input("Nume complet")
        rol = st.selectbox("Rol", ["Admin", "Utilizator"])
        status = st.selectbox("Status", ["Activ", "Inactiv"])

        submit_adauga = st.form_submit_button("Adaugă utilizator")

        if submit_adauga:
            username = username.strip()
            parola = parola.strip()
            nume_complet = nume_complet.strip()

            if not username:
                st.error("Username-ul este obligatoriu.")
            elif not parola:
                st.error("Parola este obligatorie.")
            elif not nume_complet:
                st.error("Numele complet este obligatoriu.")
            else:
                try:
                    add_utilizator(username, parola, nume_complet, rol, status)
                    st.session_state["mesaj_success_utilizatori"] = "Utilizator adăugat."
                    st.rerun() #reruleaza pagina pt actualizarea listei
                except Exception as e:
                    st.error(f"Utilizatorul nu a putut fi adăugat: {str(e)}")

    # -------------------------
    # LISTA UTILIZATORI
    # -------------------------
    st.markdown("---")
    st.subheader("Listă utilizatori")

    utilizatori = get_all_utilizatori()

    if utilizatori.empty:
        st.info("Nu există utilizatori.")
        return

    st.markdown("### Filtre listă utilizatori")
    col_filtru_1, col_filtru_2 = st.columns(2)

    with col_filtru_1:
        filtru_status = st.selectbox(
            "Filtrează după status",
            ["Toți", "Activ", "Inactiv"]
        )

    with col_filtru_2:
        filtru_rol = st.selectbox(
            "Filtrează după rol",
            ["Toți", "Admin", "Utilizator"]
        )

    utilizatori_filtrati = utilizatori.copy()

    if filtru_status != "Toți":
        utilizatori_filtrati = utilizatori_filtrati[
            utilizatori_filtrati["Status"] == filtru_status
        ]

    if filtru_rol != "Toți":
        utilizatori_filtrati = utilizatori_filtrati[
            utilizatori_filtrati["Rol"] == filtru_rol
        ]

    st.caption(f"Utilizatori afișați: {len(utilizatori_filtrati)} din {len(utilizatori)}")

    if utilizatori_filtrati.empty:
        st.info("Nu există utilizatori care să corespundă filtrării selectate.")
        return

    header_cols = st.columns([0.7, 2.0, 2.4, 1.5, 1.2, 1.2, 1.2])
    header_cols[0].markdown("**ID**")
    header_cols[1].markdown("**Username**")
    header_cols[2].markdown("**Nume complet**")
    header_cols[3].markdown("**Rol**")
    header_cols[4].markdown("**Status**")
    header_cols[5].markdown("**Editare**")
    header_cols[6].markdown("**Ștergere**")

    st.markdown("")

    for _, row in utilizatori_filtrati.iterrows():
        id_utilizator = int(row["ID"])
        este_referit = utilizator_este_referit(id_utilizator)

        col1, col2, col3, col4, col5, col6, col7 = st.columns([0.7, 2.0, 2.4, 1.5, 1.2, 1.2, 1.2])

        with col1:
            st.write(id_utilizator)

        with col2:
            st.write(row["Username"] if row["Username"] is not None else "-")

        with col3:
            st.write(row["Nume_complet"] if row["Nume_complet"] is not None else "-")

        with col4:
            st.write(row["Rol"] if row["Rol"] is not None else "-")

        with col5:
            st.write(row["Status"] if row["Status"] is not None else "-")

        with col6:
            if st.button("Editează", key=f"edit_utilizator_{id_utilizator}"):
                st.session_state["edit_utilizator_id"] = id_utilizator
                st.session_state["delete_utilizator_id"] = None
                st.rerun()

        with col7:
            if este_referit:
                st.write("—")
            else:
                if st.session_state["delete_utilizator_id"] == id_utilizator:
                    st.write("Confirmi?")
                else:
                    if st.button("Șterge", key=f"delete_utilizator_{id_utilizator}"):
                        st.session_state["delete_utilizator_id"] = id_utilizator
                        st.session_state["edit_utilizator_id"] = None
                        st.rerun()

        if este_referit:
            st.info(
                "Acest utilizator este deja folosit în bonuri de vânzare sau pierderi de stoc. "
                "Poate fi editat, dar nu poate fi șters."
            )

        if st.session_state["delete_utilizator_id"] == id_utilizator and not este_referit:
            col_conf1, col_conf2, col_conf3 = st.columns([4.8, 1.2, 1.2])

            with col_conf2:
                if st.button("Confirmă", key=f"confirm_delete_utilizator_{id_utilizator}"):
                    try:
                        delete_utilizator(id_utilizator)
                        st.session_state["delete_utilizator_id"] = None
                        if st.session_state["edit_utilizator_id"] == id_utilizator:
                            st.session_state["edit_utilizator_id"] = None
                        st.session_state["mesaj_success_utilizatori"] = "Utilizator șters."
                        st.rerun()
                    except Exception as e:
                        st.error(f"Utilizatorul nu a putut fi șters: {str(e)}")

            with col_conf3:
                if st.button("Renunță", key=f"cancel_delete_utilizator_{id_utilizator}"):
                    st.session_state["delete_utilizator_id"] = None
                    st.rerun()

        if st.session_state["edit_utilizator_id"] == id_utilizator:
            st.markdown("**Editare utilizator**")

            roluri = ["Admin", "Utilizator"]
            index_rol = roluri.index(row["Rol"]) if row["Rol"] in roluri else 0

            statusuri = ["Activ", "Inactiv"]
            index_status = statusuri.index(row["Status"]) if row["Status"] in statusuri else 0

            with st.form(f"form_editare_utilizator_{id_utilizator}"):
                username_edit = st.text_input(
                    "Username nou",
                    value=row["Username"] if row["Username"] is not None else ""
                )

                nume_edit = st.text_input(
                    "Nume complet nou",
                    value=row["Nume_complet"] if row["Nume_complet"] is not None else ""
                )

                parola_noua = st.text_input(
                    "Parolă nouă",
                    type="password",
                    help="Lasă gol dacă nu vrei să schimbi parola."
                )

                rol_edit = st.selectbox(
                    "Rol nou",
                    roluri,
                    index=index_rol
                )

                status_edit = st.selectbox(
                    "Status",
                    statusuri,
                    index=index_status
                )

                col_a, col_b = st.columns(2)
                submit_edit = col_a.form_submit_button("Salvează modificările")
                cancel_edit = col_b.form_submit_button("Renunță")

                if submit_edit:
                    username_edit = username_edit.strip()
                    nume_edit = nume_edit.strip()
                    parola_noua = parola_noua.strip()

                    if not username_edit:
                        st.error("Username-ul este obligatoriu.")
                    elif not nume_edit:
                        st.error("Numele complet este obligatoriu.")
                    else:
                        try:
                            update_utilizator(
                                id_utilizator,
                                username_edit,
                                nume_edit,
                                rol_edit,
                                status_edit,
                                parola_noua if parola_noua else None
                            )
                            st.session_state["edit_utilizator_id"] = None
                            st.session_state["mesaj_success_utilizatori"] = "Utilizator actualizat."
                            st.rerun()
                        except Exception as e:
                            st.error(f"Modificarea nu a putut fi salvată: {str(e)}")

                if cancel_edit:
                    st.session_state["edit_utilizator_id"] = None
                    st.rerun()

        st.markdown("---")