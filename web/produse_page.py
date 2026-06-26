import os
import uuid
import pandas as pd
import streamlit as st
from services.produse_service import (
    get_all_produse,
    adauga_produs,
    update_produs,
    sterge_produs,
    actualizeaza_pret_lista_manual
)
from services.categorii_service import get_all_categorii


def salveaza_imagine_produs(fisier_uploadat):
    if fisier_uploadat is None:
        return None

    folder_imagini = os.path.join("assets", "produse") #construiește calea
    os.makedirs(folder_imagini, exist_ok=True) #creaza folderul daca nu exista

    extensie = os.path.splitext(fisier_uploadat.name)[1].lower()
    nume_unic = f"{uuid.uuid4().hex}{extensie}"
    cale_fisier = os.path.join(folder_imagini, nume_unic)

    with open(cale_fisier, "wb") as f:
        f.write(fisier_uploadat.getbuffer())

    return cale_fisier


def show_produse_page():
    st.header("Gestionare produse finite")

    if "edit_produs_id" not in st.session_state:
        st.session_state["edit_produs_id"] = None

    if "delete_produs_id" not in st.session_state:
        st.session_state["delete_produs_id"] = None

    if st.session_state.get("produs_adaugat"):
        st.success("Produs adăugat cu succes!")
        st.session_state["produs_adaugat"] = False

    if st.session_state.get("produs_actualizat"):
        st.success("Produs actualizat cu succes!")
        st.session_state["produs_actualizat"] = False

    if st.session_state.get("produs_sters"):
        st.success("Produs șters cu succes!")
        st.session_state["produs_sters"] = False

    categorii = get_all_categorii()

    if categorii.empty:
        st.error("Nu există categorii definite în baza de date.")
        st.stop()

    optiuni_categorii = {
        f"{row['Denumire']} (TVA {int(row['Cota_TVA'] * 100)}%)": row["ID"] #afiseaza categoriile impreuna cu TVA-ul
        for _, row in categorii.iterrows()
    }

    st.subheader("Adaugă produs")

    with st.form("form_adauga_produs", clear_on_submit=True):
        denumire_preparat = st.text_input("Denumire produs / preparat")

        tip_produs = st.selectbox(
            "Tip produs",
            ["PreparatFinal", "Marfa", "Subpreparat"]
        )

        categorie_selectata = st.selectbox(
            "Categorie",
            list(optiuni_categorii.keys())
        )

        adaos_comercial_input = st.number_input(
            "Adaos comercial (%)",
            min_value=0.0,
            value=0.0,
            step=1.0
        )

        if tip_produs == "Subpreparat":
            st.info("Subpreparatele nu se vând direct. Pentru ele se calculează costul, nu prețul final de vânzare.")

        imagine_file = st.file_uploader(
            "Imagine produs (opțional)",
            type=["png", "jpg", "jpeg", "webp"],
            key="upload_imagine_produs"
        )

        submit_adauga = st.form_submit_button("Adaugă produs")

        if submit_adauga:
            denumire_preparat = denumire_preparat.strip()
            imagine_path = salveaza_imagine_produs(imagine_file)

            if not denumire_preparat:
                st.error("Denumirea produsului este obligatorie.")
            else:
                try:
                    adaos_comercial = adaos_comercial_input / 100.0 #transforma procentul in valoare zicimala
                    id_cte = optiuni_categorii[categorie_selectata]

                    adauga_produs(
                        denumire_preparat,
                        id_cte,
                        tip_produs,
                        adaos_comercial,
                        imagine_path
                    )
                    st.session_state["produs_adaugat"] = True
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
                except Exception:
                    st.error("Produsul nu a putut fi adăugat.")

    st.subheader("Listă produse finite")

    produse_lista = get_all_produse().copy()

    if produse_lista.empty:
        st.info("Nu există produse înregistrate.")
    else:
        st.markdown("### Filtre listă produse")

        col_f1, col_f2, col_f3 = st.columns(3)

        with col_f1:
            tipuri_unice = sorted(produse_lista["Tip_produs"].dropna().unique())
            tip_selectat = st.selectbox(
                "Tip produs",
                ["Toate"] + list(tipuri_unice),
                key="filtru_tip_produs_lista"
            )

        with col_f2:
            categorii_unice = sorted(
                [c for c in produse_lista["Categorie"].dropna().unique() if str(c).strip() != ""]
            )
            categorie_selectata_filtru = st.selectbox(
                "Categorie",
                ["Toate"] + list(categorii_unice),
                key="filtru_categorie_produs_lista"
            )

        with col_f3:
            cautare_denumire = st.text_input(
                "Caută după denumire",
                key="filtru_denumire_produs_lista"
            ).strip().lower()

        produse_filtrate = produse_lista.copy()

        if tip_selectat != "Toate":
            produse_filtrate = produse_filtrate[
                produse_filtrate["Tip_produs"] == tip_selectat
            ]

        if categorie_selectata_filtru != "Toate":
            produse_filtrate = produse_filtrate[
                produse_filtrate["Categorie"] == categorie_selectata_filtru
            ]

        if cautare_denumire:
            produse_filtrate = produse_filtrate[
                produse_filtrate["Denumire_preparat"].astype(str).str.lower().str.contains(cautare_denumire, na=False)
            ]

        st.caption(f"Produse afișate: {len(produse_filtrate)} din {len(produse_lista)}")

        header = st.columns([0.6, 2.2, 1.4, 1.5, 1.0, 1.4, 1.4, 1.2, 1.2])
        header[0].markdown("**ID**")
        header[1].markdown("**Denumire**")
        header[2].markdown("**Tip**")
        header[3].markdown("**Categorie**")
        header[4].markdown("**TVA**")
        header[5].markdown("**Preț calculat**")
        header[6].markdown("**Preț listă**")
        header[7].markdown("**Editare**")
        header[8].markdown("**Ștergere**")

        st.markdown("")

        for _, row in produse_filtrate.iterrows():
            id_produs = int(row["ID"])

            pret_calculat = 0.0
            if "Pret_vanzare_calculat" in row and pd.notna(row["Pret_vanzare_calculat"]):
                pret_calculat = float(row["Pret_vanzare_calculat"])

            pret_lista_activ = None
            if "Pret_lista_activ" in row and pd.notna(row["Pret_lista_activ"]):
                pret_lista_activ = float(row["Pret_lista_activ"])

            tva_text = "-"
            if "Cota_TVA" in row and pd.notna(row["Cota_TVA"]):
                tva_text = f"{int(float(row['Cota_TVA']) * 100)}%"

            cols = st.columns([0.6, 2.2, 1.4, 1.5, 1.0, 1.4, 1.4, 1.2, 1.2])

            with cols[0]:
                st.write(id_produs)

            with cols[1]:
                st.write(row["Denumire_preparat"] if pd.notna(row["Denumire_preparat"]) else "-")

            with cols[2]:
                st.write(row["Tip_produs"] if pd.notna(row["Tip_produs"]) else "-")

            with cols[3]:
                st.write(row["Categorie"] if pd.notna(row["Categorie"]) else "-")

            with cols[4]:
                st.write(tva_text)

            with cols[5]:
                if pd.notna(row["Pret_vanzare_calculat"]):
                    st.write(f"{pret_calculat:.2f} lei")
                else:
                    st.write("-")

            with cols[6]:
                if row["Tip_produs"] == "Subpreparat":
                    st.write("-")
                else:
                    if pret_lista_activ is None:
                        st.write("-")
                    else:
                        st.write(f"{pret_lista_activ:.2f} lei")

            with cols[7]:
                if st.button("Editează", key=f"edit_produs_{id_produs}"):
                    st.session_state["edit_produs_id"] = id_produs
                    st.session_state["delete_produs_id"] = None
                    st.rerun()

            with cols[8]:
                if st.session_state["delete_produs_id"] == id_produs:
                    st.write("Confirmi?")
                else:
                    if st.button("Șterge", key=f"delete_produs_{id_produs}"):
                        st.session_state["delete_produs_id"] = id_produs
                        st.session_state["edit_produs_id"] = None
                        st.rerun()

            if st.session_state["delete_produs_id"] == id_produs:
                col_conf1, col_conf2, col_conf3 = st.columns([8.1, 1.2, 1.2])

                with col_conf2:
                    if st.button("Confirmă", key=f"confirm_delete_produs_{id_produs}"):
                        try:
                            sterge_produs(id_produs)
                            st.session_state["produs_sters"] = True
                            st.session_state["delete_produs_id"] = None
                            if st.session_state["edit_produs_id"] == id_produs:
                                st.session_state["edit_produs_id"] = None
                            st.rerun()
                        except Exception as e:
                            st.error(str(e))

                with col_conf3:
                    if st.button("Renunță", key=f"cancel_delete_produs_{id_produs}"):
                        st.session_state["delete_produs_id"] = None
                        st.rerun()

            if st.session_state["edit_produs_id"] == id_produs:
                st.markdown("**Editare produs**")

                tip_produs_options = ["PreparatFinal", "Marfa", "Subpreparat"]
                tip_produs_index = (
                    tip_produs_options.index(row["Tip_produs"])
                    if row["Tip_produs"] in tip_produs_options else 0
                )

                adaos_curent = 0.0
                if pd.notna(row["Adaos_comercial"]):
                    adaos_curent = float(row["Adaos_comercial"]) * 100

                categorie_curenta_id = int(row["ID_CTE"]) if pd.notna(row["ID_CTE"]) else None
                chei_categorii = list(optiuni_categorii.keys())
                valori_categorii = list(optiuni_categorii.values())

                if categorie_curenta_id in valori_categorii:
                    categorie_index = valori_categorii.index(categorie_curenta_id)
                else:
                    categorie_index = 0

                pret_lista_curent = 0.0
                if "Pret_lista_activ" in row and pd.notna(row["Pret_lista_activ"]):
                    pret_lista_curent = float(row["Pret_lista_activ"])

                pret_calculat_curent = None
                if "Pret_vanzare_calculat" in row and pd.notna(row["Pret_vanzare_calculat"]):
                    pret_calculat_curent = float(row["Pret_vanzare_calculat"])

                with st.form(f"form_editare_produs_{id_produs}"):
                    denumire_edit = st.text_input(
                        "Denumire nouă",
                        value=row["Denumire_preparat"] if pd.notna(row["Denumire_preparat"]) else ""
                    )

                    tip_produs_edit = st.selectbox(
                        "Tip produs nou",
                        tip_produs_options,
                        index=tip_produs_index
                    )

                    categorie_edit = st.selectbox(
                        "Categorie nouă",
                        chei_categorii,
                        index=categorie_index
                    )

                    adaos_comercial_edit_input = st.number_input(
                        "Adaos comercial nou (%)",
                        min_value=0.0,
                        value=float(adaos_curent),
                        step=1.0
                    )

                    if pret_calculat_curent is not None:
                        st.caption(f"Preț calculat curent: {pret_calculat_curent:.2f} lei")

                    pret_lista_edit_input = None
                    if row["Tip_produs"] != "Subpreparat":
                        pret_lista_edit_input = st.number_input(
                            "Preț de listă nou (lei)",
                            min_value=0.0,
                            value=float(pret_lista_curent),
                            step=0.1
                        )

                    imagine_curenta = row["Imagine_path"] if pd.notna(row["Imagine_path"]) else None

                    if imagine_curenta:
                        st.caption(f"Imagine curentă: {imagine_curenta}")

                    imagine_file_edit = st.file_uploader(
                        "Încarcă imagine nouă (opțional)",
                        type=["png", "jpg", "jpeg", "webp"],
                        key=f"upload_edit_imagine_{id_produs}"
                    )

                    col_a, col_b = st.columns(2)
                    submit_edit = col_a.form_submit_button("Salvează modificările")
                    cancel_edit = col_b.form_submit_button("Renunță")

                    if submit_edit:
                        denumire_edit = denumire_edit.strip()

                        imagine_path_nou = salveaza_imagine_produs(imagine_file_edit)

                        if imagine_path_nou is not None:
                            imagine_path_edit = imagine_path_nou
                        else:
                            imagine_path_edit = row["Imagine_path"] if pd.notna(row["Imagine_path"]) else None

                        if not denumire_edit:
                            st.error("Denumirea produsului este obligatorie.")
                        else:
                            try:
                                adaos_comercial_edit = adaos_comercial_edit_input / 100.0
                                id_cte_edit = optiuni_categorii[categorie_edit]

                                update_produs(
                                    id_produs,
                                    denumire_edit,
                                    id_cte_edit,
                                    tip_produs_edit,
                                    adaos_comercial_edit,
                                    imagine_path_edit
                                )

                                if tip_produs_edit != "Subpreparat" and pret_lista_edit_input is not None:
                                    if float(pret_lista_edit_input) > 0:
                                        actualizeaza_pret_lista_manual(
                                            id_produs=id_produs,
                                            pret_nou=float(pret_lista_edit_input)
                                        )

                                st.session_state["produs_actualizat"] = True
                                st.session_state["edit_produs_id"] = None
                                st.rerun()
                            except ValueError as e:
                                st.error(str(e))
                            except Exception as e:
                                st.error(f"Modificarea nu a putut fi salvată. Eroare: {e}")

                    if cancel_edit:
                        st.session_state["edit_produs_id"] = None
                        st.rerun()

            st.markdown("---")