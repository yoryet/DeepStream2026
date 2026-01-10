import cv2
import numpy as np
import person_tracker
import os

def test_tracker():
    print("--- Iniciando Test de PersonTracker ---")
    
    # 1. Test Inicialización
    try:
        print("1. Inicializando Tracker (Cargando modelos)...")
        tracker = person_tracker.PersonTracker(device='cuda')
        print("   [OK] Tracker inicializado.")
    except Exception as e:
        print(f"   [ERROR] Falló inicialización: {e}")
        return

    # 2. Test Procesamiento de Frame Vacío (Dummy)
    try:
        print("2. Probando procesamiento de frame dummy (640x480)...")
        dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
        # Dibujar un rectangulo blanco para simular "algo" (aunque YOLO no detectará nada probablemente)
        cv2.rectangle(dummy_frame, (100, 100), (200, 300), (255, 255, 255), -1)
        
        result_frame = tracker.process_frame(dummy_frame)
        print("   [OK] Frame procesado sin errores.")
    except Exception as e:
        print(f"   [ERROR] Falló procesamiento de frame: {e}")

    # 3. Test Carga de Objetivo (Dummy Crop)
    try:
        print("3. Probando establecimiento de objetivo (Crop)...")
        dummy_crop = np.random.randint(0, 255, (128, 64, 3), dtype=np.uint8)
        success = tracker.set_target_from_crop(dummy_crop)
        if success:
            print("   [OK] Objetivo establecido correctamente.")
        else:
            print("   [FALLO] No se pudo establecer objetivo.")
    except Exception as e:
        print(f"   [ERROR] Falló establecimiento de objetivo: {e}")

    print("--- Test Finalizado ---")

if __name__ == "__main__":
    test_tracker()
