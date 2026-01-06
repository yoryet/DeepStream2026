import os
import sqlite3

def list_people():
    print("=== LISTADO DE PERSONAS EN BASE DE DATOS ===")
    try:
        # Database is located in the root project directory (2 levels up)
        db_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../face_search.db"))
        print(f"Conectando a: {db_path}")
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        cursor.execute("SELECT id, nombre, fecha_alta FROM personas")
        people = cursor.fetchall()
        
        print(f"Total Personas Registradas: {len(people)}")
        print("-" * 40)
        
        for p_id, name, date in people:
            cursor.execute("SELECT COUNT(*) FROM imagenes_persona WHERE persona_id=?", (p_id,))
            count = cursor.fetchone()[0]
            print(f"ID: {p_id} | Nombre: {name} | Fecha: {date} | Imágenes: {count}")
            
        conn.close()
        print("-" * 40)
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    list_people()
