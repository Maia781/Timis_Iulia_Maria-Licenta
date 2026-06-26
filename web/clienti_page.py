import streamlit as st
from services.clienti_service import (
    get_all_clienti,
    adauga_client,
    update_client,
    sterge_client
)


def _nume_client_afisare(row):
    if row["Tip_client"] == "PersoanaFizica":
        nume = row["Nume"] if row["Nume"] is not None else ""
        prenume = row["Prenume"] if row["Prenume"] is not None else ""
        return f"{nume} {prenume}".strip()
    else:
        return row["Denumire"] if row["Denumire"] is not None else "-"


def show_clienti_page():
    st.header("Gestionare clienți")

    if "edit_client_id" not in st.session_state:
        st.session_state.edit_client_id = None

    if "delete_client_id" not in st.session_state:
        st.session_state.delete_client_id = None

    if "mesaj_clienti" not in st.session_state:
        st.session_state.mesaj_clienti = None

    if "tip_client_adaugare" not in st.session_state:
        st.session_state.tip_client_adaugare = "PersoanaFizica"

    if st.session_state.mesaj_clienti:
        tip_mesaj, continut = st.session_state.mesaj_clienti
        if tip_mesaj == "success":
            st.success(continut)
        elif tip_mesaj == "error":
            st.error(continut)
        st.session_state.mesaj_clienti = None

    st.subheader("Adaugă client")

    tip_client = st.selectbox(
        "Tip client",
        ["PersoanaFizica", "PersoanaJuridica"],
        key="tip_client_adaugare"
    )

    with st.form("form_adauga_client", clear_on_submit=True):
        if tip_client == "PersoanaFizica":
            nume = st.text_input("Nume")
            prenume = st.text_input("Prenume")
            denumire = ""
            cui = ""
        else:
            denumire = st.text_input("Denumire")
            cui = st.text_input("CUI")
            nume = ""
            prenume = ""

        adresa = st.text_input("Adresă")
        telefon = st.text_input("Telefon")
        email = st.text_input("Email")

        submit = st.form_submit_button("Adaugă client")

        if submit:
            try:
                adauga_client(
                    tip_client,
                    nume,
                    prenume,
                    denumire,
                    cui,
                    adresa,
                    telefon,
                    email
                )
                st.session_state.mesaj_clienti = ("success", "Client adăugat cu succes.")
                st.rerun()
            except ValueError as e:
                st.error(str(e))
            except Exception as e:
                st.error(f"Clientul nu a putut fi adăugat. Eroare: {e}")

    st.markdown("---")
    st.subheader("Listă clienți")

    clienti = get_all_clienti()

    if clienti.empty:
        st.info("Nu există clienți înregistrați.")
        return

    st.markdown("### Filtre listă clienți")
    col_filtru_1, col_filtru_2, col_filtru_3 = st.columns(3)

    with col_filtru_1:
        filtru_tip = st.selectbox(
            "Filtru tip client",
            ["Toți", "PersoanaFizica", "PersoanaJuridica"]
        )

    with col_filtru_2:
        filtru_nume = st.text_input("Caută după nume / denumire")

    with col_filtru_3:
        filtru_cui = st.text_input("Caută după CUI")

    clienti_filtrati = clienti.copy()

    if filtru_tip != "Toți":
        clienti_filtrati = clienti_filtrati[
            clienti_filtrati["Tip_client"] == filtru_tip
        ]

    if filtru_nume.strip():
        mask_nume = clienti_filtrati.apply(
            lambda row: filtru_nume.strip().lower() in _nume_client_afisare(row).lower(),
            axis=1
        )
        clienti_filtrati = clienti_filtrati[mask_nume]

    if filtru_cui.strip():
        clienti_filtrati = clienti_filtrati[
            clienti_filtrati["CUI"].fillna("").astype(str).str.contains(filtru_cui.strip(), case=False, na=False)
        ]

    st.caption(f"Clienți afișați: {len(clienti_filtrati)} din {len(clienti)}")

    if clienti_filtrati.empty:
        st.info("Nu există clienți care să corespundă filtrelor selectate.")
        return

    header_cols = st.columns([0.6, 1.8, 2.4, 1.6, 1.8, 1.8, 1.2, 1.2])
    header_cols[0].markdown("**ID**")
    header_cols[1].markdown("**Tip**")
    header_cols[2].markdown("**Nume / Denumire**")
    header_cols[3].markdown("**CUI**")
    header_cols[4].markdown("**Telefon**")
    header_cols[5].markdown("**Email**")
    header_cols[6].markdown("**Editare**")
    header_cols[7].markdown("**Ștergere**")

    st.markdown("")

    for _, row in clienti_filtrati.iterrows():
        id_client = int(row["ID"])
        nume_afisat = _nume_client_afisare(row)

        col1, col2, col3, col4, col5, col6, col7, col8 = st.columns([0.6, 1.8, 2.4, 1.6, 1.8, 1.8, 1.2, 1.2])

        with col1:
            st.write(id_client)

        with col2:
            st.write(row["Tip_client"] if row["Tip_client"] is not None else "-")

        with col3:
            st.write(nume_afisat if nume_afisat else "-")

        with col4:
            st.write(row["CUI"] if row["CUI"] is not None and str(row["CUI"]).strip() != "" else "-")

        with col5:
            st.write(row["Telefon"] if row["Telefon"] is not None else "-")

        with col6:
            st.write(row["Email"] if row["Email"] is not None else "-")

        with col7:
            if st.button("Editează", key=f"edit_client_{id_client}"):
                st.session_state.edit_client_id = id_client
                st.session_state.delete_client_id = None
                st.rerun()

        with col8:
            if st.session_state.delete_client_id == id_client:
                st.write("Confirmi?")
            else:
                if st.button("Șterge", key=f"delete_client_{id_client}"):
                    st.session_state.delete_client_id = id_client
                    st.session_state.edit_client_id = None
                    st.rerun()

        if st.session_state.delete_client_id == id_client:
            col_conf1, col_conf2, col_conf3 = st.columns([5.8, 1.2, 1.2])

            with col_conf2:
                if st.button("Confirmă", key=f"confirm_delete_client_{id_client}"):
                    try:
                        sterge_client(id_client)
                        st.session_state.delete_client_id = None
                        if st.session_state.edit_client_id == id_client:
                            st.session_state.edit_client_id = None
                        st.session_state.mesaj_clienti = ("success", "Client șters cu succes.")
                        st.rerun()
                    except ValueError as e:
                        st.session_state.delete_client_id = None
                        st.session_state.mesaj_clienti = ("error", str(e))
                        st.rerun()
                    except Exception as e:
                        st.session_state.delete_client_id = None
                        st.session_state.mesaj_clienti = ("error", f"Clientul nu a putut fi șters. Eroare: {e}")
                        st.rerun()

            with col_conf3:
                if st.button("Renunță", key=f"cancel_delete_client_{id_client}"):
                    st.session_state.delete_client_id = None
                    st.rerun()

        if st.session_state.edit_client_id == id_client:
            st.markdown("**Editare client**")

            tip_curent = row["Tip_client"] if row["Tip_client"] is not None else "PersoanaFizica"

            tip_client_edit = st.selectbox(
                "Tip client",
                ["PersoanaFizica", "PersoanaJuridica"],
                index=0 if tip_curent == "PersoanaFizica" else 1,
                key=f"tip_client_edit_{id_client}"
            )

            with st.form(f"form_editare_client_{id_client}"):
                if tip_client_edit == "PersoanaFizica":
                    nume_edit = st.text_input(
                        "Nume",
                        value=row["Nume"] if row["Nume"] is not None else ""
                    )
                    prenume_edit = st.text_input(
                        "Prenume",
                        value=row["Prenume"] if row["Prenume"] is not None else ""
                    )
                    denumire_edit = ""
                    cui_edit = ""
                else:
                    denumire_edit = st.text_input(
                        "Denumire",
                        value=row["Denumire"] if row["Denumire"] is not None else ""
                    )
                    cui_edit = st.text_input(
                        "CUI",
                        value=row["CUI"] if row["CUI"] is not None else ""
                    )
                    nume_edit = ""
                    prenume_edit = ""

                adresa_edit = st.text_input(
                    "Adresă",
                    value=row["Adresa"] if row["Adresa"] is not None else ""
                )
                telefon_edit = st.text_input(
                    "Telefon",
                    value=row["Telefon"] if row["Telefon"] is not None else ""
                )
                email_edit = st.text_input(
                    "Email",
                    value=row["Email"] if row["Email"] is not None else ""
                )

                col_a, col_b = st.columns(2)
                submit_edit = col_a.form_submit_button("Salvează modificările")
                cancel_edit = col_b.form_submit_button("Renunță")

                if submit_edit:
                    try:
                        update_client(
                            id_client,
                            tip_client_edit,
                            nume_edit,
                            prenume_edit,
                            denumire_edit,
                            cui_edit,
                            adresa_edit,
                            telefon_edit,
                            email_edit
                        )
                        st.session_state.edit_client_id = None
                        st.session_state.mesaj_clienti = ("success", "Client actualizat cu succes.")
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))
                    except Exception as e:
                        st.error(f"Modificarea nu a putut fi salvată. Eroare: {e}")

                if cancel_edit:
                    st.session_state.edit_client_id = None
                    st.rerun()

        st.markdown("---")