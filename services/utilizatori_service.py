from db.db_connection import get_connection
from services.auth_service import hash_parola


ROLURI_PERMISE = {"Admin", "Utilizator"}
STATUSURI_PERMISE = {"Activ", "Inactiv"}


def get_all_utilizatori():
    conn = get_connection()
    try:
        result = conn.execute(
            """
            SELECT ID, Username, Nume_complet, Rol, Status
            FROM UTILIZATORI
            ORDER BY ID
            """
        ).fetchdf()
        return result
    finally:
        conn.close()


def get_utilizator_by_id(id_utilizator):
    conn = get_connection()
    try:
        result = conn.execute(
            """
            SELECT ID, Username, Nume_complet, Rol, Status
            FROM UTILIZATORI
            WHERE ID = ?
            """,
            (id_utilizator,)
        ).fetchdf()

        if result.empty:
            return None

        return result.iloc[0]
    finally:
        conn.close()


def _valideaza_date_utilizator(username, nume_complet, rol, status, parola=None, require_password=False):
    username = (username or "").strip()
    nume_complet = (nume_complet or "").strip()
    rol = (rol or "").strip()
    status = (status or "").strip()

    if not username:
        raise ValueError("Username-ul este obligatoriu.")

    if len(username) < 3:
        raise ValueError("Username-ul trebuie să aibă cel puțin 3 caractere.")

    if require_password:
        if not parola or not parola.strip():
            raise ValueError("Parola este obligatorie.")
        if len(parola.strip()) < 4:
            raise ValueError("Parola trebuie să aibă cel puțin 4 caractere.")

    if not nume_complet:
        raise ValueError("Numele complet este obligatoriu.")

    if rol not in ROLURI_PERMISE:
        raise ValueError("Rol invalid.")

    if status not in STATUSURI_PERMISE:
        raise ValueError("Status invalid.")

    return username, nume_complet, rol, status


def _username_exista(conn, username, exclude_id=None):
    if exclude_id is None:
        result = conn.execute(
            """
            SELECT COUNT(*)
            FROM UTILIZATORI
            WHERE LOWER(TRIM(Username)) = LOWER(TRIM(?))
            """,
            (username,)
        ).fetchone()[0]
    else:
        result = conn.execute(
            """
            SELECT COUNT(*)
            FROM UTILIZATORI
            WHERE LOWER(TRIM(Username)) = LOWER(TRIM(?))
              AND ID <> ?
            """,
            (username, exclude_id)
        ).fetchone()[0]

    return result > 0


def add_utilizator(username, parola, nume_complet, rol, status):
    conn = get_connection()
    try:
        username, nume_complet, rol, status = _valideaza_date_utilizator(
            username=username,
            nume_complet=nume_complet,
            rol=rol,
            status=status,
            parola=parola,
            require_password=True
        )

        if _username_exista(conn, username):
            raise ValueError("Există deja un utilizator cu acest username.")

        next_id = conn.execute(
            "SELECT COALESCE(MAX(ID), 0) + 1 FROM UTILIZATORI"
        ).fetchone()[0]

        parola_hash = hash_parola(parola.strip())

        conn.execute(
            """
            INSERT INTO UTILIZATORI (ID, Username, Parola, Nume_complet, Rol, Status)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (next_id, username, parola_hash, nume_complet, rol, status)
        )
    finally:
        conn.close()


def utilizator_este_referit(id_utilizator):
    conn = get_connection()
    try:
        exista_bonuri = conn.execute(
            """
            SELECT COUNT(*)
            FROM BONURI_VANZARE
            WHERE ID_UTR = ?
            """,
            (id_utilizator,)
        ).fetchone()[0]

        exista_pierderi = conn.execute(
            """
            SELECT COUNT(*)
            FROM PIERDERI_STOC
            WHERE ID_UTR = ?
            """,
            (id_utilizator,)
        ).fetchone()[0]

        return (exista_bonuri + exista_pierderi) > 0
    finally:
        conn.close()

def delete_utilizator(id_utilizator):
    conn = get_connection()
    try:
        exista_referinte_bonuri = conn.execute(
            """
            SELECT COUNT(*)
            FROM BONURI_VANZARE
            WHERE ID_UTR = ?
            """,
            (id_utilizator,)
        ).fetchone()[0]

        exista_referinte_pierderi = conn.execute(
            """
            SELECT COUNT(*)
            FROM PIERDERI_STOC
            WHERE ID_UTR = ?
            """,
            (id_utilizator,)
        ).fetchone()[0]

        if exista_referinte_bonuri > 0 or exista_referinte_pierderi > 0:
            raise ValueError(
                "Utilizatorul nu poate fi șters deoarece este folosit în bonuri de vânzare sau pierderi de stoc."
            )

        conn.execute(
            "DELETE FROM UTILIZATORI WHERE ID = ?",
            (id_utilizator,)
        )
    finally:
        conn.close()


def update_utilizator(id_utilizator, username, nume_complet, rol, status, parola_noua=None):
    conn = get_connection()
    try:
        username, nume_complet, rol, status = _valideaza_date_utilizator(
            username=username,
            nume_complet=nume_complet,
            rol=rol,
            status=status
        )

        if _username_exista(conn, username, exclude_id=id_utilizator):
            raise ValueError("Există deja un utilizator cu acest username.")

        if parola_noua and parola_noua.strip():
            if len(parola_noua.strip()) < 4:
                raise ValueError("Parola nouă trebuie să aibă cel puțin 4 caractere.")

            parola_hash = hash_parola(parola_noua.strip())

            conn.execute(
                """
                UPDATE UTILIZATORI
                SET Username = ?, Parola = ?, Nume_complet = ?, Rol = ?, Status = ?
                WHERE ID = ?
                """,
                (username, parola_hash, nume_complet, rol, status, id_utilizator)
            )
        else:
            conn.execute(
                """
                UPDATE UTILIZATORI
                SET Username = ?, Nume_complet = ?, Rol = ?, Status = ?
                WHERE ID = ?
                """,
                (username, nume_complet, rol, status, id_utilizator)
            )
    finally:
        conn.close()