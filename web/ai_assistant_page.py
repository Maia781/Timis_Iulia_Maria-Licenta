import streamlit as st
from services.ai_assistant_service import raspunde_ai


def show_ai_assistant_page():
    st.title("Asistent AI")
    st.caption(
        "Întrebări libere despre vânzări, profit, stoc, forecast, aprovizionare, "
        "produse, preț teoretic, preț de listă și logica aplicației."
    )

    col1, col2 = st.columns([6, 1])
    with col2:
        if st.button("Resetează conversația"):
            st.session_state.ai_messages = [
                {
                    "role": "assistant",
                    "content": (
                        "Salut! Sunt asistentul AI al aplicației. "
                        "Mă poți întreba despre vânzări, profit, top produse, "
                        "stoc critic, forecast, aprovizionare, produse, "
                        "preț teoretic, preț de listă sau despre logica aplicației."
                    )
                }
            ]
            st.rerun()

    if "ai_messages" not in st.session_state:
        st.session_state.ai_messages = [
            {
                "role": "assistant",
                "content": (
                    "Salut! Sunt asistentul AI al aplicației. "
                    "Mă poți întreba despre vânzări, profit, top produse, "
                    "stoc critic, forecast, aprovizionare, produse, "
                    "preț teoretic, preț de listă sau despre logica aplicației."
                )
            }
        ]

    for msg in st.session_state.ai_messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    user_prompt = st.chat_input("Scrie întrebarea ta aici...")

    if user_prompt:
        st.session_state.ai_messages.append({
            "role": "user",
            "content": user_prompt
        })

        with st.chat_message("user"):
            st.markdown(user_prompt)

        with st.chat_message("assistant"):
            with st.spinner("Asistentul analizează datele..."):
                try:
                    raspuns = raspunde_ai(user_prompt)
                except Exception as e:
                    raspuns = f"A apărut o eroare la generarea răspunsului: {e}"

                st.markdown(raspuns)

        st.session_state.ai_messages.append({
            "role": "assistant",
            "content": raspuns
        })