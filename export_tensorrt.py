import os
import requests
from ultralytics import YOLO
import torch

MODEL_URL = "https://github.com/lindevs/yolov8-face/releases/latest/download/yolov8n-face-lindevs.pt"
MODEL_NAME = "yolov8n-face.pt"

def download_model():
    if os.path.exists(MODEL_NAME):
        print(f"Modelo {MODEL_NAME} ya existe en disco.")
        return True
    
    print(f"Descargando {MODEL_NAME}...")
    try:
        # Fallback URLs if needed, but let's try this one first
        response = requests.get(MODEL_URL, stream=True)
        if response.status_code != 200:
             # Try alternate
             print("URL primaria falló. Intentando mirror...")
             alt_url = "https://github.com/derronqi/yolov8-face/releases/download/v1.0.0/yolov8n-face.pt"
             response = requests.get(alt_url, stream=True)
             
        response.raise_for_status()
        with open(MODEL_NAME, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        print("Descarga completada.")
        return True
    except Exception as e:
        print(f"Error descargando el modelo: {e}")
        return False

def export_to_tensorrt():
    if not torch.cuda.is_available():
        print("ERROR: CUDA no detectado. TensorRT requiere GPU NVIDIA.")
        return

    if not download_model():
        return

    print(f"Cargando {MODEL_NAME}...")
    try:
        model = YOLO(MODEL_NAME)
        print("Comprobando modelo...")
        
        print("Iniciando exportación a TensorRT (.engine)...")
        print("NOTA: Esto puede tomar entre 5 y 10 minutos. Por favor espere.")
        
        # GT 1030 note: FP16 might be slow, but let's try standard export.
        # Ultralytics export handles complexities.
        path = model.export(format='engine', device=0)
        
        print(f"SUCCESS: Modelo exportado en: {path}")
        
    except Exception as e:
        print(f"FALLO Exportación: {e}")
        print("Asegúrate de tener instalados: tensorrt, onnx, onnxsim, onnxruntime-gpu")

if __name__ == "__main__":
    export_to_tensorrt()
