import cv2
import face_recognition
import numpy as np
import uuid
from PIL import Image
from services.detectors import YoloDetector, FaceRecognitionDetector
import os

class VideoScanner:
    def __init__(self):
        self._stop_flag = False

    def stop(self):
        self._stop_flag = True

    def scan(self, video_path, config, callbacks):
        """
        Scans a video file for faces.
        
        Args:
            video_path (str): Path to video file.
            config (dict): {
                'grouping_threshold': float,
                'min_quality': int,
                'show_preview': bool
            }
            callbacks (dict): {
                'on_status': func(str),
                'on_progress': func(float),
                'on_preview': func(PIL.Image),
                'on_finish': func(list),
                'on_error': func(str)
            }
        """
        self._stop_flag = False
        on_status = callbacks.get('on_status', lambda x: None)
        on_progress = callbacks.get('on_progress', lambda x: None)
        on_preview = callbacks.get('on_preview', lambda x: None)
        
        try:
            on_status("Iniciando motor de detección... (Esto puede tardar)")
            
            # --- DETECTOR INITIALIZATION ---
            detector = None
            model_path = "yolov8n-face.pt"
            if os.path.exists(model_path):
                try:
                    detector = YoloDetector(model_path=model_path)
                    on_status("Modo TURBO: YOLOv8-Face (GPU) Activado")
                except Exception as e:
                    print(f"Error loading YOLO: {e}")
            
            if detector is None:
                detector = FaceRecognitionDetector()
                on_status("Modo Estándar: CPU (YOLO no encontrado o error)")
            
            cap = cv2.VideoCapture(video_path)
            if not cap.isOpened():
                raise Exception("No se pudo abrir el video.")

            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            fps = cap.get(cv2.CAP_PROP_FPS)

            # --- SAFETY CHECK ---
            if total_frames <= 0: total_frames = 1
            if fps <= 0: fps = 30.0
            
            threshold = config.get('grouping_threshold', 0.6)
            min_quality = config.get('min_quality', 100)
            show_preview = config.get('show_preview', True)
            
            # --- FACE SIZE FILTER (NEW) ---
            min_size_str = config.get('min_face_size_str', "Todos")
            min_size_ratio = 0.0
            if "Pequeño" in min_size_str: min_size_ratio = 0.10
            elif "Mediano" in min_size_str: min_size_ratio = 0.25
            elif "Grande" in min_size_str: min_size_ratio = 0.50
            # ------------------------------
            
            clusters = []
            frame_count = 0
            processed_count = 0
            # mod_frame is now derived from config['frame_skip']

            
            last_single_face_enc = None
            last_single_face_cluster_idx = None
            last_detections = [] 

            on_status("Escaneando y analizando rostros...")

            while not self._stop_flag:
                ret, frame = cap.read()
                if not ret: break
                
                frame_count += 1
                
                # Preview Update
                if show_preview and frame_count % 2 == 0:
                    try:
                        self._update_preview(frame, last_detections, min_quality, on_preview)
                    except Exception as e:
                        print(f"Preview Error: {e}")


                # Rate Limiting
                frame_skip = config.get('frame_skip', 5)
                current_mod_frame = 2 if last_single_face_enc is not None else frame_skip
                if frame_count % current_mod_frame != 0: continue

                # Processing
                small_frame = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
                rgb_small = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)
                
                # --- NEW DETECTION ---
                # Returns [(top, right, bottom, left), confidence]
                raw_detections = detector.detect_faces(rgb_small)
                # Filter by confidence if needed, for now just unpack locations
                face_locations = [d[0] for d in raw_detections]
                
                # --- OPTIMIZATION: PRE-FILTER BY SIZE ---
                # Move size filtering HERE to avoid expensive encoding of small faces
                if min_size_ratio > 0.0:
                    filtered_locs = []
                    h_small, w_small = rgb_small.shape[:2]
                    for loc in face_locations:
                        top, right, bottom, left = loc
                        face_h = bottom - top
                        # Logic is same: ratio check
                        if h_small > 0 and (face_h / h_small) >= min_size_ratio:
                            filtered_locs.append(loc)
                    face_locations = filtered_locs
                # ----------------------------------------

                current_detections_debug = []
                
                is_single_face_mode = (len(face_locations) == 1)
                if not is_single_face_mode:
                    last_single_face_enc = None
                    last_single_face_cluster_idx = None

                if not face_locations:
                    last_detections = []
                    processed_count += 1
                    if processed_count % 10 == 0:
                        on_progress((frame_count / total_frames) * 100)
                    continue

                face_encodings = face_recognition.face_encodings(rgb_small, face_locations)

                for i, ((top, right, bottom, left), encoding) in enumerate(zip(face_locations, face_encodings)):
                    # Quality Check Logic
                    orig_top, orig_right, orig_bottom, orig_left = top*2, right*2, bottom*2, left*2
                    h, w = frame.shape[:2]
                    orig_top = max(0, orig_top); orig_left = max(0, orig_left)
                    orig_bottom = min(h, orig_bottom); orig_right = min(w, orig_right)
                    
                    face_crop = frame[orig_top:orig_bottom, orig_left:orig_right]
                    if face_crop.size == 0: continue
                    
                    res_score = (orig_right - orig_left) * (orig_bottom - orig_top)
                    gray_crop = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
                    blur_score = cv2.Laplacian(gray_crop, cv2.CV_64F).var()
                    
                    current_detections_debug.append(((orig_top, orig_right, orig_bottom, orig_left), blur_score))
                    
                    if blur_score < min_quality: continue
                    

                    
                    # Size filter removed from here as it is now upstream
                    # -------------------------

                    quality_score = blur_score * np.log(res_score + 1)
                    
                    # Clustering Logic
                    self._process_match(
                        clusters, encoding, quality_score, face_crop, frame,
                        frame_count, fps, threshold, is_single_face_mode,
                        last_single_face_enc, last_single_face_cluster_idx
                    )

                last_detections = current_detections_debug
                processed_count += 1
                if processed_count % 10 == 0:
                    on_progress((frame_count / total_frames) * 100)

            cap.release()
            
            if self._stop_flag:
                on_status("Análisis detenido por el usuario.")
            else:
                on_status(f"Análisis completado. Encontrados {len(clusters)} perfiles únicos.")
                
            on_progress(100)
            callbacks.get('on_finish', lambda x: None)(clusters)
            
        except Exception as e:
            callbacks.get('on_error', lambda x: None)(str(e))

    def _update_preview(self, frame, detections, min_quality, callback):
        h, w = frame.shape[:2]
        if h <= 0: return
        
        params_height = 250
        aspect = w / h
        new_h = params_height
        new_w = int(aspect * new_h)
        preview_frame = cv2.resize(frame, (new_w, new_h))
        
        scale = new_h / h
        for (top, right, bottom, left), score in detections:
            pt1 = (int(left * scale), int(top * scale))
            pt2 = (int(right * scale), int(bottom * scale))
            color = (0, 255, 0) if score >= min_quality else (0, 0, 255)
            cv2.rectangle(preview_frame, pt1, pt2, color, 2)
        
        preview_rgb = cv2.cvtColor(preview_frame, cv2.COLOR_BGR2RGB)
        callback(Image.fromarray(preview_rgb))

    def _process_match(self, clusters, encoding, score, face_crop, full_frame, 
                      frame_count, fps, threshold, single_mode, last_enc, last_idx):
        
        # Simplified matching logic helper
        # Logic is complex, kept inline for now or extracted if preferred.
        # For brevity in this artifact, I'll replicate the core logic structure.
        
        # 1. Single Face Optimization
        if single_mode and last_enc is not None and last_idx is not None:
             dist = face_recognition.face_distance([last_enc], encoding)[0]
             if dist < threshold:
                 self._update_cluster(clusters[last_idx], score, face_crop, full_frame, encoding, frame_count/fps)
                 return

        # 2. Normal Search
        match_found = False
        if clusters:
            known_encodings = [c["best_image"]["encoding"] for c in clusters]
            matches = face_recognition.compare_faces(known_encodings, encoding, tolerance=threshold)
            distances = face_recognition.face_distance(known_encodings, encoding)
            
            if True in matches:
                best_idx = np.argmin(distances)
                if distances[best_idx] <= threshold:
                    match_found = True
                    self._update_cluster(clusters[best_idx], score, face_crop, full_frame, encoding, frame_count/fps)
        
        if not match_found:
            self._create_cluster(clusters, score, face_crop, full_frame, encoding, frame_count/fps)

    def _update_cluster(self, cluster, score, face_crop, full_frame, encoding, timestamp):
        cluster["count"] += 1
        cluster["timestamps"].append(timestamp)
        
        if score > cluster["best_image"]["score"]:
            cluster["best_image"] = {
                "score": score,
                "frame": face_crop.copy(),
                "encoding": encoding
            }
        
        self._add_candidate(cluster, score, face_crop, full_frame)

    def _create_cluster(self, clusters, score, face_crop, full_frame, encoding, timestamp):
        new_id = str(uuid.uuid4())
        new_c = {
            "id": new_id,
            "best_image": { "score": score, "frame": face_crop.copy(), "encoding": encoding },
            "candidates": [],
            "count": 1,
            "timestamps": [timestamp]
        }
        self._add_candidate(new_c, score, face_crop, full_frame)
        clusters.append(new_c)

    def _add_candidate(self, cluster, score, face_crop, full_frame):
        # Compress full frame
        ret, buf = cv2.imencode(".jpg", full_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
        full_bytes = buf.tobytes() if ret else None
        
        cluster["candidates"].append({
            "score": score,
            "frame": face_crop.copy(),
            "full_frame_buf": full_bytes
        })
        cluster["candidates"].sort(key=lambda x: x["score"], reverse=True)
        if len(cluster["candidates"]) > 20:
             cluster["candidates"] = cluster["candidates"][:20]
