import sqlite3
import os
from config import DB_PATH

def get_connection():
    """Retorna una conexión a la base de datos."""
    return sqlite3.connect(DB_PATH)

def init_db():
    """Inicializa la estructura de la base de datos con todas las tablas necesarias."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # 1. Tabla Personas
    cursor.execute('''CREATE TABLE IF NOT EXISTS personas
                      (id INTEGER PRIMARY KEY AUTOINCREMENT,
                       nombre TEXT,
                       fecha_alta TEXT,
                       genero TEXT,
                       edad INTEGER)''')
    
    # 2. Imágenes de Persona (Perfiles)
    cursor.execute('''CREATE TABLE IF NOT EXISTS imagenes_persona
                      (id INTEGER PRIMARY KEY AUTOINCREMENT,
                       persona_id INTEGER,
                       imagen_original BLOB,
                       imagen_rostro BLOB,
                       rasgos_faciales TEXT,
                       codificacion BLOB,
                       FOREIGN KEY(persona_id) REFERENCES personas(id))''')

    # 3. Sesiones de Búsqueda
    cursor.execute('''CREATE TABLE IF NOT EXISTS sesiones_busqueda
                      (id INTEGER PRIMARY KEY AUTOINCREMENT,
                       fecha_inicio TEXT,
                       tipo TEXT,
                       objetivo TEXT,
                       configuracion TEXT)''')

    # 4. Coincidencias (Resultados)
    cursor.execute('''CREATE TABLE IF NOT EXISTS coincidencias
                      (id INTEGER PRIMARY KEY AUTOINCREMENT,
                       sesion_id INTEGER,
                       persona_id INTEGER,
                       timestamp_video TEXT,
                       similitud REAL,
                       frame_captura BLOB,
                       ruta_imagen_evidencia TEXT,
                       hash_sha256 TEXT,
                       face_box TEXT,
                       nombre_persona_detectada TEXT,
                       FOREIGN KEY(sesion_id) REFERENCES sesiones_busqueda(id),
                       FOREIGN KEY(persona_id) REFERENCES personas(id))''')

    # 5. Logs de Auditoría
    cursor.execute('''CREATE TABLE IF NOT EXISTS auditoria_logs
                      (id INTEGER PRIMARY KEY AUTOINCREMENT,
                       fecha TEXT,
                       accion TEXT,
                       detalles TEXT)''')

    # 6. Rostros Desconocidos (Escáner)
    cursor.execute('''CREATE TABLE IF NOT EXISTS rostros_desconocidos
                      (id INTEGER PRIMARY KEY AUTOINCREMENT,
                       sesion_id INTEGER,
                       timestamp_video TEXT,
                       ruta_full_frame TEXT,
                       ruta_face_crop TEXT,
                       hash_full TEXT,
                       hash_face TEXT,
                       FOREIGN KEY(sesion_id) REFERENCES sesiones_busqueda(id))''')
    
    # --- MIGRACIONES AUTOMÁTICAS ---
    migrar_tablas(cursor)

    conn.commit()
    conn.close()
    print("[DB] Base de datos inicializada correctamente.")

def migrar_tablas(cursor):
    """Verifica y aplica migraciones de esquema faltantes."""
    cursor.execute("PRAGMA table_info(coincidencias)")
    columns = [info[1] for info in cursor.fetchall()]
    
    nuevas_columnas = {
        'ruta_imagen_evidencia': 'TEXT',
        'hash_sha256': 'TEXT',
        'face_box': 'TEXT',
        'nombre_persona_detectada': 'TEXT'
    }

    for col, tipo in nuevas_columnas.items():
        if col not in columns:
            print(f"[DB] Migrando: Añadiendo columna '{col}'...")
            cursor.execute(f"ALTER TABLE coincidencias ADD COLUMN {col} {tipo}")
