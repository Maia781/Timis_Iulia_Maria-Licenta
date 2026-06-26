import streamlit as st


def show_despre_page():
    st.header("Despre aplicație")

    st.markdown("""
    ### Sistem de gestiune pentru restaurant

    Această aplicație a fost dezvoltată ca proiect de licență și are rolul de a gestiona
    principalele fluxuri operaționale dintr-un restaurant.

    Aplicația permite administrarea completă a:
    - furnizorilor
    - articolelor de stoc
    - produselor finite
    - rețetarului
    - recepțiilor și facturilor de intrare
    - vânzărilor și bonurilor
    - pierderilor de stoc
    - mișcărilor de stoc
    - utilizatorilor și autentificării
    """)

    st.markdown("---")

    st.subheader("Tehnologii utilizate")

    st.markdown("""
    Aplicația a fost dezvoltată folosind următoarele tehnologii:

    - **Python** – logica aplicației
    - **Streamlit** – interfața web
    - **DuckDB** – baza de date
    - **Pandas** – prelucrarea datelor
    """)

    st.markdown("---")

    st.subheader("Funcționalități principale")

    st.markdown("""
    - gestiune stocuri și articole
    - definire rețetar pentru preparate
    - recepții pe bază de factură
    - vânzări prin POS
    - scădere automată a stocurilor
    - evidență mișcări de stoc
    - generare rapoarte PDF
    - export CSV
    - dashboard BI
    - forecast consum ingrediente
    """)

    st.markdown("---")

    st.subheader("Autor")

    st.markdown("""
    Proiect realizat de **[Timis Iulia-Maria]**  
    Facultatea **[Facultatea de ștințe economice și gestiunea afacerilor]**  
    Specializarea **[Informatică economică]**
    """)