import hashlib
import os
from datetime import datetime

def calculate_file_hash(file_path):
    """Calcula el hash SHA-256 de un archivo."""
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        # Leer en bloques de 4K
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()

def calculate_bytes_hash(data_bytes):
    """Calcula el hash SHA-256 de bytes en memoria."""
    return hashlib.sha256(data_bytes).hexdigest()

def create_session_directory(base_path="Resguardo", session_id=None):
    """
    Crea la estructura de directorios para una sesión.
    Formato: base_path/YYYY/MM/DD/Sesion_{ID}_{Hora}
    Retorna la ruta absoluta del directorio creado.
    """
    now = datetime.now()
    year = now.strftime("%Y")
    month = now.strftime("%m")
    day = now.strftime("%d")
    
    if session_id is None:
        session_str = f"Sesion_{now.strftime('%H%M%S')}"
    else:
        session_str = f"Sesion_{session_id}_{now.strftime('%H%M%S')}"
        
    full_path = os.path.join(base_path, year, month, day, session_str)
    
    if not os.path.exists(full_path):
        os.makedirs(full_path)
        
    # Create subfolders for unrecognized faces
    unknown_full_path = os.path.join(full_path, "Desconocidos", "Full")
    unknown_crop_path = os.path.join(full_path, "Desconocidos", "Crops")
    
    if not os.path.exists(unknown_full_path):
        os.makedirs(unknown_full_path)
    if not os.path.exists(unknown_crop_path):
        os.makedirs(unknown_crop_path)
        
    return os.path.abspath(full_path)

def verify_file_integrity(file_path, expected_hash):
    """Verifica si el hash del archivo coincide con el esperado."""
    if not os.path.exists(file_path):
        return False, "Archivo no encontrado"
    
    current_hash = calculate_file_hash(file_path)
    if current_hash == expected_hash:
        return True, "Integro"
    else:
        return False, "ALTERADO"
