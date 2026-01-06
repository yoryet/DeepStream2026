import sqlite3
import face_recognition
import numpy as np
import io
from PIL import Image
import cv2

def check_db_integrity():
    print("=== VERIFICACIÓN DE INTEGRIDAD DE BASE DE DATOS ===")
    try:
        conn = sqlite3.connect('face_search.db')
        cursor = conn.cursor()
        
        cursor.execute("SELECT p.nombre, i.imagen_original, i.codificacion FROM personas p JOIN imagenes_persona i ON p.id = i.persona_id")
        rows = cursor.fetchall()
        
        print(f"Total personas encontradas: {len(rows)}")
        
        for name, img_blob, enc_blob in rows:
            print(f"\nRevisando: {name}")
            
            # 1. Check Stored Encoding
            if not enc_blob:
                print("  [ERROR] No hay codificación guardada.")
                continue
                
            stored_enc = np.frombuffer(enc_blob, dtype=np.float64)
            print(f"  - Encoding guardado: Shape {stored_enc.shape}, Type {stored_enc.dtype}")
            
            # 2. Re-process Image Blob
            if not img_blob:
                print("  [ERROR] No hay imagen guardada.")
                continue
                
            print("  - Re-procesando imagen desde BLOB...")
            image = Image.open(io.BytesIO(img_blob))
            image_np = np.array(image)
            
            # Convert to RGB if needed
            if image_np.shape[2] == 4:
                image_np = cv2.cvtColor(image_np, cv2.COLOR_RGBA2RGB)
            elif len(image_np.shape) == 2:
                image_np = cv2.cvtColor(image_np, cv2.COLOR_GRAY2RGB)
            
            # Re-encode
            fresh_encs = face_recognition.face_encodings(image_np)
            if not fresh_encs:
                print("  [ERROR] No se pudo detectar rostro en la imagen guardada al re-procesar.")
                continue
                
            fresh_enc = fresh_encs[0]
            
            # 3. Compare
            dist = face_recognition.face_distance([stored_enc], fresh_enc)[0]
            print(f"  - Distancia (Guardado vs Nuevo): {dist:.6f}")
            
            if dist < 0.01:
                print("  [OK] Los datos son consistentes.")
            else:
                print("  [PELIGRO] La codificación guardada NO coincide con la imagen.")

        conn.close()
        
    except Exception as e:
        print(f"Error fatal: {e}")

if __name__ == "__main__":
    check_db_integrity()
