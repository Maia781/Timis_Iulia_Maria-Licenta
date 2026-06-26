from db.db_connection import get_connection
from db.sql_definitions import create_tables_sql

def init_database():
    conn = get_connection()
    conn.execute(create_tables_sql)
    conn.close()
    print("Baza de date a fost creata!")

if __name__ == "__main__":
    init_database()