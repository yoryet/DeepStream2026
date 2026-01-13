import sqlite3
import os
DB_PATH = "j:\\face_search.db"
print(f"Initializing DB at {DB_PATH}...")
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()
cursor.execute("SELECT 1")
print("DB connection successful!")
conn.close()
