import hashlib
from db.db_connection import get_connection


def hash_parola(parola: str) -> str:
    return hashlib.sha256(parola.encode("utf-8")).hexdigest()


def verifica_parola(parola_introdusa: str, parola_stocata: str) -> bool:
    return hash_parola(parola_introdusa) == parola_stocata


def utilizator_inactiv(username: str) -> bool:
    conn = get_connection()
    try:
        result = conn.execute(
            """
            SELECT Status
            FROM UTILIZATORI
            WHERE Username = ?
            """,
            (username,)
        ).fetchdf() #transforma rezultatul intr-un DataFrame

        if result.empty:
            return False

        status = result.iloc[0]["Status"]
        return status == "Inactiv"
    finally:
        conn.close()


def autentifica_utilizator(username: str, parola: str):
    conn = get_connection()
    try:
        result = conn.execute(
            """
            SELECT ID, Username, Parola, Nume_complet, Rol, Status
            FROM UTILIZATORI
            WHERE Username = ?
            """,
            (username,)
        ).fetchdf()

        if result.empty:
            return None

        user = result.iloc[0]

        if user["Status"] != "Activ":
            return None

        if verifica_parola(parola, user["Parola"]):
            return {
                "id": int(user["ID"]),
                "username": user["Username"],
                "nume_complet": user["Nume_complet"],
                "rol": user["Rol"]
            }

        return None
    finally:
        conn.close()