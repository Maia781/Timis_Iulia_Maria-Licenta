import duckdb

DB_FILE = "restaurant.db"

def get_connection():
    return duckdb.connect(DB_FILE)