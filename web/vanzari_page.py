import os
import streamlit as st
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

from services.vanzari_service import (
    get_all_produse_pentru_vanzare,
    calculeaza_total_bon,
    verifica_stoc_pentru_pozitii,
    salveaza_bon_vanzare
)


def creeaza_placeholder_imagine(latime=300, inaltime=180):
    imagine = Image.new("RGB", (latime, inaltime), "white")
    draw = ImageDraw.Draw(imagine)

    draw.rounded_rectangle(
        [(0, 0), (latime - 1, inaltime - 1)],
        radius=12,
        outline="#d9d9d9",
        width=2
    )

    text = "Fără imagine"

    try:
        font = ImageFont.truetype("arial.ttf", 20)
    except Exception:
        font = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), text, font=font)
    text_latime = bbox[2] - bbox[0]
    text_inaltime = bbox[3] - bbox[1]

    x = (latime - text_latime) // 2
    y = (inaltime - text_inaltime) // 2

    draw.text((x, y), text, fill="#888888", font=font)

    return imagine


def pregateste_imagine_uniforma(cale_imagine, latime=300, inaltime=180):
    if not cale_imagine or not os.path.exists(cale_imagine):
        return creeaza_placeholder_imagine(latime=latime, inaltime=inaltime)

    imagine = Image.open(cale_imagine).convert("RGB")
    imagine.thumbnail((latime - 20, inaltime - 20))

    canvas = Image.new("RGB", (latime, inaltime), "white")

    x = (latime - imagine.width) // 2
    y = (inaltime - imagine.height) // 2

    canvas.paste(imagine, (x, y))
    return canvas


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


def show_vanzari_page():
    st.header("Vânzări / POS")

    if "user" not in st.session_state or st.session_state.user is None:
        st.error("Trebuie să fii autentificat.")
        return

    user = st.session_state.user
    produse_df = get_all_produse_pentru_vanzare()

    if produse_df.empty:
        st.warning("Nu există produse disponibile pentru vânzare.")
        return

    if "pozitii_bon" not in st.session_state:
        st.session_state.pozitii_bon = []

    st.subheader("Date bon")
    col_top_1, col_top_2 = st.columns(2)

    with col_top_1:
        st.text_input(
            "Utilizator / Casier",
            value=f"{user['username']} ({user['rol']})",
            disabled=True
        )

    with col_top_2:
        metoda_plata = st.selectbox(
            "Metodă plată",
            ["Numerar", "Card", "Voucher"],
            key="select_metoda_plata_bon"
        )

    id_utr = int(user["id"])

    st.divider()

    col_stanga, col_dreapta = st.columns([1.25, 1.0])

    with col_stanga:
        st.subheader("Selectare produse")

        cautare_produs = st.text_input(
            "Caută produs",
            placeholder="ex: salata, cola, burger...",
            key="search_pos"
        )

        categorii = sorted([
            c for c in produse_df["Categorie"].dropna().unique().tolist()
            if str(c).strip()
        ])

        if categorii:
            categorie_selectata = st.selectbox(
                "Categorie",
                categorii,
                key="categorie_pos"
            )

            nr_produse_categorie = len(
                produse_df[produse_df["Categorie"] == categorie_selectata]
            )

            st.caption(f"{nr_produse_categorie} produse în această categorie")

            produse_filtrate = produse_df[
                produse_df["Categorie"] == categorie_selectata
            ].copy()

            if cautare_produs:
                produse_filtrate = produse_filtrate[
                    produse_filtrate["Denumire_preparat"]
                    .astype(str)
                    .str.lower()
                    .str.contains(cautare_produs.lower(), na=False)
                ]
        else:
            st.info("Produsele nu au categorii definite. Se afișează toate produsele.")
            produse_filtrate = produse_df.copy()

            if cautare_produs:
                produse_filtrate = produse_filtrate[
                    produse_filtrate["Denumire_preparat"]
                    .astype(str)
                    .str.lower()
                    .str.contains(cautare_produs.lower(), na=False)
                ]

        if produse_filtrate.empty:
            st.warning("Nu există produse în categoria selectată.")
        else:
            nr_coloane = 4
            cols = st.columns(nr_coloane)

            for i, (_, produs) in enumerate(produse_filtrate.iterrows()):
                with cols[i % nr_coloane]:
                    with st.container(border=True):
                        imagine_path = produs["Imagine_path"] if "Imagine_path" in produse_filtrate.columns else None

                        imagine_uniforma = pregateste_imagine_uniforma(
                            str(imagine_path) if imagine_path is not None else None,
                            latime=300,
                            inaltime=180
                        )

                        st.image(imagine_uniforma, use_container_width=True)

                        st.markdown(
                            f"""
                            <div style="
                                height: 56px;
                                font-weight: 700;
                                font-size: 18px;
                                line-height: 1.2;
                                margin-top: 8px;
                                margin-bottom: 6px;
                                overflow: hidden;
                            ">
                                {produs['Denumire_preparat']}
                            </div>
                            """,
                            unsafe_allow_html=True
                        )

                        tva_text = "-"
                        if "Cota_TVA" in produs and pd.notna(produs["Cota_TVA"]):
                            tva_text = f"TVA {int(float(produs['Cota_TVA']) * 100)}%"

                        st.markdown(
                            f"""
                            <div style="
                                height: 26px;
                                color: #9aa0a6;
                                margin-bottom: 6px;
                                overflow: hidden;
                            ">
                                {produs['Tip_produs']} • {produs['Categorie']} • {tva_text}
                            </div>
                            """,
                            unsafe_allow_html=True
                        )

                        pret_produs = float(produs["Pret_vanzare_calculat"]) if produs["Pret_vanzare_calculat"] is not None else 0.0

                        st.markdown(
                            f"""
                            <div style="
                                height: 32px;
                                font-weight: 700;
                                font-size: 16px;
                                margin-bottom: 10px;
                            ">
                                {pret_produs:.2f} lei
                            </div>
                            """,
                            unsafe_allow_html=True
                        )

                        cantitate_produs = st.number_input(
                            "Cantitate",
                            min_value=0.01,
                            value=1.0,
                            step=1.0,
                            key=f"cantitate_produs_{int(produs['ID'])}"
                        )

                        aplica_discount = st.checkbox(
                            "Discount",
                            value=False,
                            key=f"discount_toggle_{int(produs['ID'])}"
                        )

                        discount_linie = 0.0
                        discount_procent = 0.0
                        valoare_pozitie_bruta = round(float(cantitate_produs) * pret_produs, 2)

                        if aplica_discount:
                            tip_discount = st.radio(
                                "Tip discount",
                                ["Procent (%)", "Valoare (lei)"],
                                horizontal=True,
                                key=f"tip_discount_{int(produs['ID'])}"
                            )

                            valoare_discount_input = st.number_input(
                                "Valoare discount",
                                min_value=0.0,
                                value=0.0,
                                step=0.1,
                                key=f"valoare_discount_{int(produs['ID'])}"
                            )

                            discount_linie, discount_procent = calculeaza_discount_din_input(
                                valoare_pozitie_bruta,
                                tip_discount,
                                valoare_discount_input
                            )

                            st.caption(
                                f"Discount aplicat: {discount_linie:.2f} lei ({discount_procent:.2f}%)"
                            )

                        valoare_finala_pozitie = max(valoare_pozitie_bruta - discount_linie, 0.0)
                        st.caption(f"Valoare: {valoare_finala_pozitie:.2f} lei")

                        if st.button(
                            "Adaugă",
                            key=f"adauga_produs_{int(produs['ID'])}",
                            use_container_width=True
                        ):
                            if float(cantitate_produs) <= 0:
                                st.error("Cantitatea trebuie să fie mai mare decât 0.")
                            else:
                                pozitie = {
                                    "id_pft": int(produs["ID"]),
                                    "id_cte": int(produs["ID_CTE"]) if pd.notna(produs["ID_CTE"]) else None,
                                    "produs_label": str(produs["Denumire_preparat"]),
                                    "categorie": str(produs["Categorie"]) if pd.notna(produs["Categorie"]) else "",
                                    "cota_tva": float(produs["Cota_TVA"]) if pd.notna(produs["Cota_TVA"]) else 0.0,
                                    "tip_produs": str(produs["Tip_produs"]),
                                    "cantitate": float(cantitate_produs),
                                    "pret_vanzare": pret_produs,
                                    "discount_linie": discount_linie,
                                    "discount_linie_procent": discount_procent
                                }

                                st.session_state.pozitii_bon.append(pozitie)
                                st.success(f"{produs['Denumire_preparat']} a fost adăugat în bon.")
                                st.rerun()

        st.divider()

        st.markdown("### Verificare stoc")
        if st.button("Verifică stoc disponibil", use_container_width=True):
            try:
                lipsuri = verifica_stoc_pentru_pozitii(st.session_state.pozitii_bon)

                if len(lipsuri) == 0:
                    st.success("Stoc suficient pentru toate pozițiile din bon.")
                else:
                    df_lipsuri = pd.DataFrame(lipsuri)
                    st.error("Există articole cu stoc insuficient.")
                    st.dataframe(df_lipsuri, use_container_width=True, hide_index=True)

            except Exception as e:
                st.error(f"Eroare la verificarea stocului: {str(e)}")

    with col_dreapta:
        st.subheader("Bon curent")

        pozitii_bon = st.session_state.pozitii_bon

        if len(pozitii_bon) == 0:
            st.info("Bonul este gol.")
        else:
            linii_afisare = []
            for idx, poz in enumerate(pozitii_bon, start=1):
                valoare_bruta = float(poz["cantitate"]) * float(poz["pret_vanzare"])
                discount_linie = float(poz.get("discount_linie", 0.0))
                valoare_finala = max(valoare_bruta - discount_linie, 0.0)

                tva_text = "-"
                if float(poz.get("cota_tva", 0.0)) > 0:
                    tva_text = f"{int(float(poz['cota_tva']) * 100)}%"

                linii_afisare.append({
                    "Nr.": idx,
                    "Produs": poz["produs_label"],
                    "Categorie": poz.get("categorie", "-"),
                    "TVA": tva_text,
                    "Tip": poz["tip_produs"],
                    "Cantitate": poz["cantitate"],
                    "Preț": round(float(poz["pret_vanzare"]), 2),
                    "Discount": round(discount_linie, 2) if discount_linie > 0 else "-",
                    "Valoare": round(valoare_finala, 2)
                })

            df_pozitii = pd.DataFrame(linii_afisare)
            st.dataframe(df_pozitii, use_container_width=True, hide_index=True)

            st.markdown("### Gestionare bon")

            optiuni_stergere = {
                f"{i + 1}. {poz['produs_label']} | cantitate {poz['cantitate']} | {round(max(float(poz['cantitate']) * float(poz['pret_vanzare']) - float(poz.get('discount_linie', 0.0)), 0.0), 2)} lei": i
                for i, poz in enumerate(pozitii_bon)
            }

            pozitie_de_sters = st.selectbox(
                "Selectează poziția de șters",
                list(optiuni_stergere.keys()),
                key="select_pozitie_stergere_bon"
            )

            cd1, cd2 = st.columns(2)

            with cd1:
                if st.button("Șterge poziția", use_container_width=True):
                    index_sters = optiuni_stergere[pozitie_de_sters]
                    st.session_state.pozitii_bon.pop(index_sters)
                    st.success("Poziția a fost eliminată.")
                    st.rerun()

            with cd2:
                if st.button("Golește bonul", use_container_width=True):
                    st.session_state.pozitii_bon = []
                    st.success("Bonul a fost resetat.")
                    st.rerun()

            st.divider()

            total_bon = calculeaza_total_bon(pozitii_bon)

            st.markdown("## Total de plată")
            st.metric("TOTAL", f"{total_bon:.2f} lei")

            nr_produse_bon = sum(p["cantitate"] for p in pozitii_bon)
            st.caption(f"{nr_produse_bon:.0f} produse în bon")

            if st.button(
                "Plătește bonul",
                type="primary",
                use_container_width=True,
                disabled=len(pozitii_bon) == 0
            ):
                try:
                    bon_id = salveaza_bon_vanzare(
                        id_utr=id_utr,
                        metoda_plata=metoda_plata,
                        pozitii_bon=pozitii_bon
                    )

                    st.success(f"Bonul a fost plătit cu succes. ID bon: {bon_id}")
                    st.session_state.pozitii_bon = []
                    st.rerun()

                except Exception as e:
                    st.error(f"Eroare la plata bonului: {str(e)}")