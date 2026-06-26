import streamlit as st

from services.auth_service import autentifica_utilizator, utilizator_inactiv

from web.furnizori_page import show_furnizori_page
from web.articole_page import show_articole_page
from web.produse_page import show_produse_page
from web.retetar_page import show_retetar_page
from web.receptii_page import show_receptii_page
from web.facturi_intrare_page import show_facturi_intrare_page
from web.miscari_stoc_page import show_miscari_stoc_page
from web.utilizatori_page import show_utilizatori_page
from web.vanzari_page import show_vanzari_page
from web.bonuri_vanzare_page import show_bonuri_vanzare_page
from web.pierderi_stoc_page import show_pierderi_stoc_page
from web.dashboard_page import show_dashboard_page
from web.forecast_page import show_forecast_page
from web.aprovizionare_page import show_aprovizionare_page
from web.despre_page import show_despre_page
from web.ai_assistant_page import show_ai_assistant_page
from web.categorii_page import show_categorii_page
from web.clienti_page import show_clienti_page
from web.facturi_iesire_page import show_facturi_iesire_page

st.set_page_config(page_title="TIMRIA", page_icon="🍽️",layout="wide")

if "user" not in st.session_state:
    st.session_state.user = None


def show_login_page():
    st.title("TIMRIA")
    st.caption("Sistem de gestiune și suport decizional pentru restaurante")
    st.subheader("Autentificare")

    with st.form("login_form"):
        username = st.text_input("Username")
        parola = st.text_input("Parola", type="password")
        submit_login = st.form_submit_button("Login")

        if submit_login:
            username = username.strip()
            parola = parola.strip()

            user = autentifica_utilizator(username, parola)

            if user:
                st.session_state.user = user
                st.success("Autentificare reușită.")
                st.rerun()
            else:
                if utilizator_inactiv(username):
                    st.error("Contul este inactiv. Contactează administratorul.")
                else:
                    st.error("Username sau parolă incorecte.")


if st.session_state.user is None:
    show_login_page()
else:
    user = st.session_state.user

    st.sidebar.title("TIMRIA")
    st.sidebar.caption("Gestiune restaurant")
    st.sidebar.markdown("---")
    st.sidebar.write(f"**Utilizator:** {user['username']}")
    st.sidebar.write(f"**Rol:** {user['rol']}")

    if st.sidebar.button("Logout"):
        st.session_state.user = None
        st.session_state.pozitii_bon = []
        st.rerun()

    if user["rol"] == "Admin":
        optiuni_meniu = [
            "Dashboard BI",
            "Forecast",
            "Plan aprovizionare",
            "Asistent AI",
            "Furnizori",
            "Clienți",
            "Categorii",
            "Articole Stoc",
            "Produse Finite",
            "Rețetar",
            "Recepții",
            "Facturi intrare",
            "Facturi ieșire",
            "Mișcări stoc",
            "Utilizatori",
            "Vânzări",
            "Bonuri vânzare",
            "Pierderi stoc",
            "Despre aplicație"
        ]
    else:
        optiuni_meniu = [
            "Vânzări",
            "Bonuri vânzare",
            "Pierderi stoc",
            "Mișcări stoc"
        ]

    pagina = st.sidebar.radio("Navigare", optiuni_meniu)

    if pagina == "Dashboard BI":
        show_dashboard_page()


    elif pagina == "Forecast":
        show_forecast_page()


    elif pagina == "Plan aprovizionare":
        show_aprovizionare_page()


    elif pagina == "Asistent AI":
        show_ai_assistant_page()


    elif pagina == "Furnizori":
        show_furnizori_page()


    elif pagina == "Clienți":
        show_clienti_page()


    elif pagina == "Categorii":
        show_categorii_page()


    elif pagina == "Articole Stoc":
        show_articole_page()


    elif pagina == "Produse Finite":
        show_produse_page()


    elif pagina == "Rețetar":
        show_retetar_page()


    elif pagina == "Recepții":
        show_receptii_page()


    elif pagina == "Facturi intrare":
        show_facturi_intrare_page()


    elif pagina == "Facturi ieșire":
        show_facturi_iesire_page()


    elif pagina == "Mișcări stoc":
        show_miscari_stoc_page()


    elif pagina == "Utilizatori":
        show_utilizatori_page()


    elif pagina == "Vânzări":
        show_vanzari_page()


    elif pagina == "Bonuri vânzare":
        show_bonuri_vanzare_page()


    elif pagina == "Pierderi stoc":
        show_pierderi_stoc_page()


    elif pagina == "Despre aplicație":
        show_despre_page()
