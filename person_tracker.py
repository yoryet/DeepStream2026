import sys
import os
import cv2
import torch
import numpy as np
from ultralytics import YOLO
from torchvision import models, transforms
from PIL import Image
from scipy.spatial.distance import cosine
import face_recognition # For Face Mode

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)

class FeatureExtractor:
    def __init__(self, device='cuda'):
        self.device = device
        print(f"Inicializando Extractor de Características en {self.device}...")
        # Usamos ResNet50 pre-entrenado como extractor de características genérico
        # Eliminamos la última capa (clasificación) para obtener el vector de características (embedding)
        weights = models.ResNet50_Weights.DEFAULT
        self.model = models.resnet50(weights=weights)
        self.model = torch.nn.Sequential(*(list(self.model.children())[:-1]))
        
        try:
            self.model.to(self.device)
        except Exception as e:
            print(f"Error moviendo modelo a {self.device}: {e}. Intentando CPU.")
            self.device = 'cpu'
            self.model.to(self.device)
            
        self.model.eval()
        
        self.preprocess = transforms.Compose([
            transforms.Resize((256, 128)), # Tamaño estándar para ReID
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ])

    def extract(self, img_bgr):
        """Extrae el vector de características de una imagen BGR (numpy array)"""
        try:
            img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
            img_pil = Image.fromarray(img_rgb)
            img_tensor = self.preprocess(img_pil).unsqueeze(0).to(self.device)
            
            with torch.no_grad():
                features = self.model(img_tensor)
            
            # Aplanar y convertir a numpy
            return features.cpu().numpy().flatten()
        except Exception as e:
            print(f"Error extrayendo características: {e}")
            return None

class PersonTracker:
    def __init__(self, model_path='yolov8n.pt', device='cuda'):
        if device == 'cuda':
            if not torch.cuda.is_available():
                print("ADVERTENCIA: CUDA no disponible. Usando CPU.")
                device = 'cpu'
            else:
                try:
                    # Test CUDA initialization
                    torch.cuda.init()
                    # Optional: Check capability
                    cap = torch.cuda.get_device_capability()
                    print(f"CUDA Detectado: {torch.cuda.get_device_name(0)} (Capacidad: {cap})")
                except Exception as e:
                    print(f"ERROR inicializando CUDA: {e}. Cambiando a CPU.")
                    device = 'cpu'
            
        self.device = device
        print(f"Inicializando Detección YOLO en {self.device}...")
        
        # Resolve absolute path for model
        abs_model_path = resource_path(model_path)
        self.detector = YOLO(abs_model_path)
        
        self.extractor = FeatureExtractor(device=device)
        self.target_features = None
        self.target_face_encoding = None # For Face Mode
        self.similarity_threshold = 0.6 # Ajustable

    def set_target_from_image(self, image_path):
        """Establece el objetivo a rastrear desde un archivo de imagen"""
        img = cv2.imread(image_path)
        if img is not None:
            # 1. Appearance Features
            self.target_features = self.extractor.extract(img)
            
            # 2. Face Features
            rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            encodings = face_recognition.face_encodings(rgb)
            if encodings:
                self.target_face_encoding = encodings[0]
                print("Objetivo: Rostro detectado y codificado.")
            else:
                self.target_face_encoding = None
                print("Objetivo: NO se detectó rostro en la imagen (Modo Rostro no funcionará).")
                
            print("Objetivo establecido desde imagen.")
            return True
        return False

    def set_target_from_crop(self, crop_img):
        """Establece el objetivo desde un recorte (numpy array)"""
        if crop_img is not None and crop_img.size > 0:
            # 1. Appearance Features
            self.target_features = self.extractor.extract(crop_img)
            
            # 2. Face Features
            rgb = cv2.cvtColor(crop_img, cv2.COLOR_BGR2RGB)
            encodings = face_recognition.face_encodings(rgb)
            if encodings:
                self.target_face_encoding = encodings[0]
                print("Objetivo (Crop): Rostro detectado.")
            else:
                self.target_face_encoding = None
                print("Objetivo (Crop): NO se detectó rostro.")

            print("Objetivo establecido desde recorte.")
            return True
        return False

    def process_frame(self, frame, show_only_target=True, mode='appearance'):
        """
        Procesa un frame: detecta personas, rastrea y busca al objetivo.
        mode: 'appearance' (Ropa/Cuerpo) o 'face' (Rostro)
        """
        # 1. Detección y Rastreo con YOLO (ByteTrack integrado)
        results = self.detector.track(frame, persist=True, classes=0, verbose=False, device=self.device)
        
        annotated_frame = frame.copy()
        
        if not results:
            return annotated_frame

        candidates = [] # (similitud, box, track_id)
        others = []     # (box, track_id)

        # 2. Procesar cada detección
        for r in results:
            boxes = r.boxes
            for box in boxes:
                x1, y1, x2, y2 = box.xyxy[0].cpu().numpy().astype(int)
                track_id = int(box.id[0].cpu().numpy()) if box.id is not None else -1
                
                person_crop = frame[y1:y2, x1:x2]
                
                is_match = False
                sim = 0.0

                if person_crop.size > 0:
                    if mode == 'face':
                        # --- MODO ROSTRO ---
                        if self.target_face_encoding is not None:
                            # Detectar rostros en el recorte de la persona (más rápido que en todo el frame)
                            # Convertir a RGB
                            rgb_crop = cv2.cvtColor(person_crop, cv2.COLOR_BGR2RGB)
                            # Usar face_recognition
                            crop_encodings = face_recognition.face_encodings(rgb_crop)
                            
                            if crop_encodings:
                                # Comparar con el objetivo
                                # compare_faces devuelve True/False con tolerancia 0.6 por defecto
                                # face_distance devuelve valor (menor es mejor)
                                dist = face_recognition.face_distance([self.target_face_encoding], crop_encodings[0])[0]
                                # Convertir distancia a similitud (aprox)
                                sim = 1.0 - dist
                                
                                # Umbral para rostro suele ser 0.6 distancia (0.4 similitud), pero usemos el slider
                                # Nota: face_recognition es muy estricto. 0.6 distance es el default.
                                # Si sim > threshold (ej 0.6), es match.
                                if sim > self.similarity_threshold: 
                                    is_match = True
                                    candidates.append((sim, (x1, y1, x2, y2), track_id))
                    else:
                        # --- MODO APARIENCIA (Default) ---
                        if self.target_features is not None:
                            current_features = self.extractor.extract(person_crop)
                            if current_features is not None:
                                dist = cosine(self.target_features, current_features)
                                sim = 1.0 - dist
                                
                                if sim > self.similarity_threshold:
                                    is_match = True
                                    candidates.append((sim, (x1, y1, x2, y2), track_id))
                
                if not is_match:
                    others.append(((x1, y1, x2, y2), track_id))

        # 4. Dibujar Resultados
        if show_only_target and (self.target_features is not None or self.target_face_encoding is not None):
            if candidates:
                candidates.sort(key=lambda x: x[0], reverse=True)
                best_sim, best_box, best_id = candidates[0]
                
                x1, y1, x2, y2 = best_box
                color = (0, 255, 0)
                label = f"TARGET ({best_sim:.2f})"
                cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)
                cv2.putText(annotated_frame, label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
        else:
            for sim, (x1, y1, x2, y2), track_id in candidates:
                color = (0, 255, 0)
                label = f"TARGET ({sim:.2f})"
                cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)
                cv2.putText(annotated_frame, label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
            
            for (x1, y1, x2, y2), track_id in others:
                color = (0, 0, 255)
                label = f"ID: {track_id}"
                cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)
                cv2.putText(annotated_frame, label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

        return annotated_frame
