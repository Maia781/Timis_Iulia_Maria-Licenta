import streamlit as st
from services.pierderi_stoc_service import (
    get_all_articole_pentru_pierderi,
    get_all_pierderi_stoc,
    inregistreaza_pierdere_stoc
)


def show_pierderi_stoc_page():
    st.header("Pierderi stoc")

    if "user" not in st.session_state or st.session_state.user is None:
        st.error("Trebuie să fii autentificat.")
        return

    user = st.session_state.user
    articole_df = get_all_articole_pentru_pierderi()

    if articole_df.empty:
        st.warning("Nu există articole de stoc.")
        return

    st.subheader("Înregistrare pierdere")

    st.text_input(
        "Utilizator",
        value=f"{user['username']} ({user['rol']})",
        disabled=True
    )

    optiuni_articole = {
        f"{row['ID']} - {row['Denumire']} | stoc: {float(row['Stoc_actual']):.2f} {row['Unitate_de_masura']}": int(row["ID"])
        for _, row in articole_df.iterrows()
    }

    articol_selectat = st.selectbox(
        "Articol",
        list(optiuni_articole.keys()),
        key="pierdere_articol_select"
    )

    id_ast = optiuni_articole[articol_selectat]
    articol_curent = articole_df[articole_df["ID"] == id_ast].iloc[0]

    col1, col2 = st.columns(2)

    with col1:
        st.text_input(
            "UM",
            value=str(articol_curent["Unitate_de_masura"]),
            disabled=True
        )

    with col2:
        st.text_input(
            "Stoc actual",
            value=f"{float(articol_curent['Stoc_actual']):.2f}",
            disabled=True
        )

    cantitate = st.number_input(
        "Cantitate pierdută",
        min_value=0.01,
        value=1.0,
        step=0.1,
        key="pierdere_cantitate"
    )

    motiv = st.selectbox(
        "Motiv pierdere",
        [
            "Expirat",
            "Deteriorat",
            "Consum intern",
            "Eroare operare",
            "Alt motiv"
        ],
        key="pierdere_motiv"
    )

    observatii = st.text_area(
        "Observații",
        placeholder="Detalii suplimentare despre pierdere..."
    )

    if st.button("Înregistrează pierderea", type="primary", use_container_width=True):
        try:
            id_pierdere = inregistreaza_pierdere_stoc(
                id_ast=id_ast,
                cantitate=float(cantitate),
                motiv=motiv,
                id_utr=int(user["id"]),
                observatii=observatii
            )
            st.success(f"Pierderea a fost înregistrată cu succes. ID pierdere: {id_pierdere}")
            st.rerun()
        except Exception as e:
            st.error(f"Eroare: {str(e)}")

    st.divider()
    st.subheader("Istoric pierderi stoc")

    pierderi_df = get_all_pierderi_stoc()

    if pierderi_df.empty:
        st.info("Nu există pierderi înregistrate.")
    else:
        st.dataframe(
            pierderi_df,
            use_container_width=True,
            hide_index=True
        )