import os
import time
import sys

ENGINE_FILE = "yolov8n-face.engine"

print(f"Monitorizando la creación de: {ENGINE_FILE}")
print("Esperando...")

start_time = time.time()
while True:
    if os.path.exists(ENGINE_FILE):
        size = os.path.getsize(ENGINE_FILE)
        # Check if size is stable (writing finished)
        time.sleep(2)
        new_size = os.path.getsize(ENGINE_FILE)
        if size == new_size and size > 0:
            print("\n" + "="*40)
            print(" ¡COMPLETADO! Archivo .engine generado exitosamente.")
            print(f" Tamaño final: {size / (1024*1024):.2f} MB")
            print("="*40 + "\n")
            
            # Notificar sonido (beep básico)
            print('\a') 
            break
    
    elapsed = int(time.time() - start_time)
    sys.stdout.write(f"\rTiempo transcurrido: {elapsed} segundos... ")
    sys.stdout.flush()
    time.sleep(2)
