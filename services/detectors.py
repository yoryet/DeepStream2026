
import cv2
import numpy as np
import torch
from abc import ABC, abstractmethod

class BaseDetector(ABC):
    @abstractmethod
    def detect_faces(self, image_rgb):
        """
        Detect faces in an image.
        Args:
            image_rgb: Numpy array (RGB) HxWxC
        Returns:
            list of tuples: [(top, right, bottom, left), score, ...]
            Note: Score is optional (default 1.0)
        """
        pass

class FaceRecognitionDetector(BaseDetector):
    def __init__(self):
        import face_recognition
        self.fr = face_recognition

    def detect_faces(self, image_rgb):
        # returns list of (top, right, bottom, left)
        locs = self.fr.face_locations(image_rgb)
        # Add dummy score 1.0
        return [(loc, 1.0) for loc in locs]

class YoloDetector(BaseDetector):
    def __init__(self, model_path="yolov8n-face.pt", conf_thres=0.5):
        try:
            from ultralytics import YOLO
            import os
            import sys

            # Resolve path for PyInstaller (Frozen app)
            if hasattr(sys, '_MEIPASS'):
                frozen_path = os.path.join(sys._MEIPASS, model_path)
                if os.path.exists(frozen_path):
                    model_path = frozen_path
                    print(f"[YoloDetector] Ejecutando en modo congelado. Ruta resuelta: {model_path}")

            # Check for TensorRT engine
            base, ext = os.path.splitext(model_path)
            engine_path = base + ".engine"
            
            final_path = model_path
            self.device = 'cuda' if torch.cuda.is_available() else 'cpu'

            # Prioritize Engine > ONNX > PT
            if self.device == 'cuda' and os.path.exists(engine_path):
                print(f"[YoloDetector] ¡Motor TensorRT detectado! ({engine_path})")
                print("[YoloDetector] Usando aceleración máxima (TensorRT).")
                final_path = engine_path
            elif os.path.exists(base + ".onnx"):
                 # Robust check for ONNX Runtime
                 try:
                     import onnxruntime
                     print(f"[YoloDetector] Modelo ONNX detectado! ({base + '.onnx'})")
                     print("[YoloDetector] Usando aceleración ONNX Runtime.")
                     final_path = base + ".onnx"
                 except ImportError:
                     print("[YoloDetector] ONNX encontrado pero 'onnxruntime' falta. Usando PyTorch (.pt) como fallback.")
                     final_path = model_path # Fallback to .pt

            print(f"[YoloDetector] Cargando modelo: {final_path}...")
            self.model = YOLO(final_path)
            
            if final_path.endswith('.pt'):
                 # Solo forzar device si es PyTorch model, engine ya es implicito
                 pass 

        except Exception as e:
            print(f"[YoloDetector] Error initialization: {e}")
            raise e

    def detect_faces(self, image_rgb):
        """
        Runs inference.
        YOLOv8 returns boxes in [x1, y1, x2, y2] format usually.
        face_recognition expects [top, right, bottom, left] -> [y1, x2, y2, x1]
        """
        results = self.model(image_rgb, verbose=False, device=self.device)
        
        detections = []
        
        for result in results:
            boxes = result.boxes
            for box in boxes:
                # box.xyxy is [x1, y1, x2, y2]
                x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                conf = float(box.conf[0].cpu().numpy())
                
                # Validation of box
                h, w = image_rgb.shape[:2]
                x1 = max(0, x1); y1 = max(0, y1)
                x2 = min(w, x2); y2 = min(h, y2)
                
                # Convert to (top, right, bottom, left) -> (y1, x2, y2, x1)
                face_loc = (int(y1), int(x2), int(y2), int(x1))
                detections.append((face_loc, conf))
                
        return detections
