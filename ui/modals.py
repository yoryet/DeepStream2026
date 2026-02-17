import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import sqlite3
import json
import io
import os
import threading
import cv2
import numpy as np
from datetime import datetime
from PIL import Image, ImageTk, ImageDraw

from config import DB_PATH

# Optional Libraries
try:
    import face_recognition
except ImportError:
    face_recognition = None

try:
    from deepface import DeepFace
    DEEPFACE_AVAILABLE = True
except ImportError:
    DEEPFACE_AVAILABLE = False


class AddPersonModal(tk.Toplevel):
    def __init__(self, parent, image_paths=None):
        super().__init__(parent)
        self.parent = parent
        self.title("Añadir Nueva Persona")
        self.geometry("600x700")
        self.config(bg="#ecf0f1")
        
        self.image_paths = image_paths if image_paths else []
        self.processed_data = [] # List of dicts {path, encoding, landmarks, blob, ...}
        
        # State
        self.detected_age_sum = 0
        self.detected_count = 0
        
        self.create_widgets()
        
        # If images provided, start processing
        if self.image_paths:
            self.after(500, self.process_images)
            
    def create_widgets(self):
        main_frame = tk.Frame(self, bg="#ecf0f1", padx=20, pady=20)
        main_frame.pack(fill="both", expand=True)
        
        # --- Info Section ---
        info_frame = tk.LabelFrame(main_frame, text="Datos Personales", bg="#ecf0f1", padx=10, pady=10)
        info_frame.pack(fill="x", pady=10)
        
        tk.Label(info_frame, text="Nombre Completo:", bg="#ecf0f1").grid(row=0, column=0, sticky="e", padx=5, pady=5)
        self.ent_name = tk.Entry(info_frame, width=40)
        self.ent_name.grid(row=0, column=1, sticky="w", padx=5, pady=5)
        
        tk.Label(info_frame, text="Género:", bg="#ecf0f1").grid(row=1, column=0, sticky="e", padx=5, pady=5)
        self.var_gender = tk.StringVar(value="Masculino")
        gender_frame = tk.Frame(info_frame, bg="#ecf0f1")
        gender_frame.grid(row=1, column=1, sticky="w", padx=5)
        tk.Radiobutton(gender_frame, text="Masculino", variable=self.var_gender, value="Masculino", bg="#ecf0f1").pack(side="left")
        tk.Radiobutton(gender_frame, text="Femenino", variable=self.var_gender, value="Femenino", bg="#ecf0f1").pack(side="left")
        
        tk.Label(info_frame, text="Edad Estimada:", bg="#ecf0f1").grid(row=2, column=0, sticky="e", padx=5, pady=5)
        self.var_age = tk.IntVar(value=30)
        tk.Scale(info_frame, from_=1, to=100, orient="horizontal", variable=self.var_age, bg="#ecf0f1", length=200).grid(row=2, column=1, sticky="w", padx=5)
        self.lbl_age_hint = tk.Label(info_frame, text="(Manual o Auto)", bg="#ecf0f1", fg="gray")
        self.lbl_age_hint.grid(row=2, column=2, padx=5)

        # --- Image Processing Status ---
        status_frame = tk.LabelFrame(main_frame, text="Procesamiento de Imágenes", bg="#ecf0f1", padx=10, pady=10)
        status_frame.pack(fill="both", expand=True, pady=10)
        
        self.lbl_status = tk.Label(status_frame, text="Esperando imágenes...", bg="#ecf0f1", fg="#2c3e50")
        self.lbl_status.pack(pady=5)
        
        self.progress = ttk.Progressbar(status_frame, orient="horizontal", length=100, mode="determinate")
        self.progress.pack(fill="x", padx=10, pady=5)

        # Previews
        preview_grid = tk.Frame(status_frame, bg="#ecf0f1")
        preview_grid.pack(fill="both", expand=True, pady=10)
        
        self.lbl_original = tk.Label(preview_grid, bg="lightgray", text="Original")
        self.lbl_original.grid(row=0, column=0, padx=5, pady=5)
        self.lbl_landmarks = tk.Label(preview_grid, bg="lightgray", text="Landmarks")
        self.lbl_landmarks.grid(row=0, column=1, padx=5, pady=5)
        
        # --- Buttons ---
        btn_frame = tk.Frame(main_frame, bg="#ecf0f1")
        btn_frame.pack(fill="x", pady=10)
        
        if not self.image_paths:
             tk.Button(btn_frame, text="Cargar Imágenes", command=self.load_image, bg="#3498db", fg="white").pack(side="left", padx=5)
        
        self.btn_save = tk.Button(btn_frame, text="Guardar Persona", command=self.save_person, bg="#27ae60", fg="white", state="disabled")
        self.btn_save.pack(side="right", padx=5)
        
        tk.Button(btn_frame, text="Cancelar", command=self.destroy, bg="#c0392b", fg="white").pack(side="right", padx=5)

    def load_image(self):
        paths = filedialog.askopenfilenames(title="Seleccionar Imágenes", filetypes=[("Imágenes", "*.jpg *.jpeg *.png *.bmp")])
        if paths:
            self.image_paths = list(paths)
            self.process_images()

    def process_images(self):
        self.lbl_status.config(text="Iniciando procesamiento...")
        self.processed_data = [] # Reset
        self.progress['value'] = 0
        self.btn_save.config(state="disabled")
        
        threading.Thread(target=self._process_worker, args=(self.image_paths,), daemon=True).start()

    def _process_worker(self, paths):
        total = len(paths)
        err_count = 0
        
        for i, filename in enumerate(paths):
            self.after(0, lambda idx=i: self.update_progress(idx, total, f"Procesando {idx+1}/{total}: {os.path.basename(filename)}..."))
            
            try:
                # Load Image
                rgb_img = face_recognition.load_image_file(filename)
                
                locs = face_recognition.face_locations(rgb_img)
                if not locs:
                    print(f"Skipping {filename}: No face found.")
                    err_count += 1
                    continue
                
                # Take largest face
                locs.sort(key=lambda x: (x[2]-x[0])*(x[1]-x[3]), reverse=True)
                top, right, bottom, left = locs[0]
                
                encoding = face_recognition.face_encodings(rgb_img, [locs[0]])[0]
                landmarks = face_recognition.face_landmarks(rgb_img, [locs[0]])[0]
                
                # Image Blob
                with open(filename, "rb") as f:
                    img_blob = f.read()
                    
                # Age Detection
                age = 0
                if DEEPFACE_AVAILABLE:
                    try:
                        objs = DeepFace.analyze(img_path=filename, actions=['age'], enforce_detection=False)
                        res = objs[0] if isinstance(objs, list) else objs
                        age = res['age']
                    except: pass
                
                # Crop Face Blob
                pil_full = Image.fromarray(rgb_img)
                face_pil = pil_full.crop((left, top, right, bottom))
                buf_io = io.BytesIO()
                face_pil.save(buf_io, format="JPEG", quality=95)
                crop_blob = buf_io.getvalue()

                data = {
                    'path': filename,
                    'encoding': encoding,
                    'landmarks': landmarks,
                    'blob': img_blob, # Full original image
                    'crop_blob': crop_blob, # Extracted face
                    'age': age,
                    'box': (top, right, bottom, left),
                    'rgb': rgb_img 
                }
                self.processed_data.append(data)
                
                # Update Running Age Average
                if age > 0:
                    self.detected_age_sum += age
                    self.detected_count += 1
                    avg = int(self.detected_age_sum / self.detected_count)
                    self.after(0, lambda a=avg: self._update_age_ui(a))
                
                # Update Preview
                self.after(0, lambda d=data: self._update_preview_ui(d))
                
            except Exception as e:
                print(f"Error processing {filename}: {e}")
                err_count += 1
        
        self.after(0, lambda: self.finish_processing(total, err_count))

    def update_progress(self, current, total, msg):
        if not self.winfo_exists(): return
        pct = (current / total) * 100
        self.progress['value'] = pct
        self.lbl_status.config(text=msg)

    def finish_processing(self, total, errors):
        if not self.winfo_exists(): return
        self.progress['value'] = 100
        valid = len(self.processed_data)
        self.lbl_status.config(text=f"Procesado completado. Válidos: {valid}, Errores: {errors}")
        if valid > 0:
            self.btn_save.config(state="normal")
        else:
            messagebox.showerror("Error", "No se pudieron procesar imágenes válidas.")

    def _update_preview_ui(self, data):
        if not self.winfo_exists(): return
        
        # Original (Thumbnail)
        rgb_img = data['rgb']
        img_pil = Image.fromarray(rgb_img)
        img_pil.thumbnail((200, 200))
        self.tk_orig = ImageTk.PhotoImage(img_pil)
        self.lbl_original.config(image=self.tk_orig, text="")
        
        # Landmarks
        img_vis = Image.fromarray(rgb_img)
        draw = ImageDraw.Draw(img_vis)
        
        for feature, points in data['landmarks'].items():
            draw.line(points, fill="cyan", width=3)
        
        # Crop to face
        top, right, bottom, left = data['box']
        pad = 30
        w, h = img_vis.size
        top = max(0, top - pad); bottom = min(h, bottom + pad)
        left = max(0, left - pad); right = min(w, right + pad)
        
        face_crop = img_vis.crop((left, top, right, bottom))
        face_crop.thumbnail((200, 200))
        self.tk_land = ImageTk.PhotoImage(face_crop)
        self.lbl_landmarks.config(image=self.tk_land, text="")

    def _update_age_ui(self, age):
        if not self.winfo_exists(): return
        self.var_age.set(age)
        self.lbl_age_hint.config(text=f"(Promedio: {age})")

    def save_person(self):
        name = self.ent_name.get()
        if not name or not self.processed_data:
            messagebox.showwarning("Faltan Datos", "Ingrese nombre y asegúrese de tener imágenes procesadas.")
            return

        conn = None
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Insert Person (ONCE)
            fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cursor.execute("INSERT INTO personas (nombre, fecha_alta, genero, edad) VALUES (?, ?, ?, ?)",
                           (name, fecha, self.var_gender.get(), self.var_age.get()))
            person_id = cursor.lastrowid
            
            # Insert All Images
            count = 0
            for data in self.processed_data:
                encoding_blob = data['encoding'].tobytes()
                landmarks_json = json.dumps(data['landmarks'])
                
                cursor.execute("INSERT INTO imagenes_persona (persona_id, imagen_original, imagen_rostro, codificacion, rasgos_faciales) VALUES (?, ?, ?, ?, ?)",
                               (person_id, data['blob'], data.get('crop_blob', None), encoding_blob, landmarks_json))
                count += 1
            
            conn.commit()
            messagebox.showinfo("Éxito", f"Persona '{name}' guardada con {count} imágenes de referencia.")
            
            if hasattr(self.parent, 'refresh_person_list'):
                self.parent.refresh_person_list()
            
            self.destroy()

        except Exception as e:
            messagebox.showerror("Error BD", f"Error guardando: {e}")
        finally:
            if conn: conn.close()


class PersonDetailModal(tk.Toplevel):
    def __init__(self, parent, person_id):
        super().__init__(parent)
        self.title("Detalles de Persona")
        self.geometry("800x500") 
        self.person_id = person_id
        self.config(bg="#ecf0f1")
        
        self.create_widgets()
        self.load_data()
        
    def create_widgets(self):
        main_frame = tk.Frame(self, bg="#ecf0f1")
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        self.lbl_name = tk.Label(main_frame, text="Cargando...", font=("Segoe UI", 14, "bold"), bg="#ecf0f1", fg="#2c3e50")
        self.lbl_name.pack(pady=5)
        
        self.preview_container = tk.Frame(main_frame, bg="#ecf0f1")
        self.preview_container.pack(fill="both", expand=True, padx=10)
        
        # Left: Original
        self.frame_orig = tk.Frame(self.preview_container, bg="#ecf0f1")
        self.frame_orig.pack(side="left", expand=True, fill="both", padx=5)
        tk.Label(self.frame_orig, text="Original", bg="#ecf0f1", fg="#7f8c8d").pack()
        
        self.img_frame_orig = tk.Frame(self.frame_orig, bg="white", relief="sunken", bd=1)
        self.img_frame_orig.pack(fill="both", expand=True, pady=5)
        self.lbl_image = tk.Label(self.img_frame_orig, bg="white", text="No hay imagen")
        self.lbl_image.pack(expand=True)

        # Right: Landmarks
        self.frame_land = tk.Frame(self.preview_container, bg="#ecf0f1")
        self.frame_land.pack(side="right", expand=True, fill="both", padx=5)
        tk.Label(self.frame_land, text="Análisis Facial", bg="#ecf0f1", fg="#7f8c8d").pack()
        
        self.img_frame_land = tk.Frame(self.frame_land, bg="white", relief="sunken", bd=1)
        self.img_frame_land.pack(fill="both", expand=True, pady=5)
        self.lbl_landmarks = tk.Label(self.img_frame_land, bg="white", text="Sin datos biométricos")
        self.lbl_landmarks.pack(expand=True)
        
        btn_frame = tk.Frame(main_frame, bg="#ecf0f1")
        btn_frame.pack(fill="x", pady=5)
        
        tk.Button(btn_frame, text="Cerrar", command=self.destroy, bg="#95a5a6", fg="white").pack(side="right", padx=5)

    def load_data(self):
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("SELECT nombre FROM personas WHERE id=?", (self.person_id,))
            res = cursor.fetchone()
            if res:
                self.lbl_name.config(text=res[0])
            
            cursor.execute("SELECT imagen_original, rasgos_faciales FROM imagenes_persona WHERE persona_id=? LIMIT 1", (self.person_id,))
            img_res = cursor.fetchone()
            
            if img_res and img_res[0]:
                blob = img_res[0]
                landmarks_json = img_res[1]
                
                image = Image.open(io.BytesIO(blob))
                
                img_preview = image.copy()
                img_preview.thumbnail((350, 350))
                self.tk_img = ImageTk.PhotoImage(img_preview)
                self.lbl_image.config(image=self.tk_img, text="")
                
                if landmarks_json:
                    try:
                        landmarks = json.loads(landmarks_json)
                        img_vis = image.copy()
                        draw = ImageDraw.Draw(img_vis)
                        
                        for feature, points_list in landmarks.items():
                            points = [tuple(map(int, p)) for p in points_list]
                            draw.line(points, fill="cyan", width=3)
                            for point in points:
                                draw.ellipse((point[0]-2, point[1]-2, point[0]+2, point[1]+2), fill="yellow")
                        
                        img_vis.thumbnail((350, 350))
                        self.tk_landmarks = ImageTk.PhotoImage(img_vis)
                        self.lbl_landmarks.config(image=self.tk_landmarks, text="")
                    except Exception as e:
                        self.lbl_landmarks.config(text=f"Error: {e}")
                else:
                    self.lbl_landmarks.config(text="Sin datos biométricos")
            else:
                self.lbl_image.config(text="Sin imagen guardada")
                
            conn.close()
        except Exception as e:
            messagebox.showerror("Error", f"Error cargando detalles: {e}")


class EditPersonModal(tk.Toplevel):
    def __init__(self, parent, person_id):
        super().__init__(parent)
        self.parent = parent
        self.person_id = person_id
        self.title("Editar Persona")
        self.geometry("900x700")
        self.configure(bg="#ecf0f1")
        
        self.img_path = None
        self.face_encoding = None
        self.face_landmarks = None
        self.detected_age = 0
        self.new_images = [] # List of (path, encoding, landmarks)
        self.images_to_delete = [] # List of DB IDs
        
        self.create_widgets()
        self.load_person_data()
        
    def create_widgets(self):
        main_frame = tk.Frame(self, bg="#ecf0f1", padx=20, pady=20)
        main_frame.pack(fill="both", expand=True)
        
        # --- Left Panel: Basic Info ---
        left_panel = tk.LabelFrame(main_frame, text="Información Básica", bg="#ecf0f1", padx=10, pady=10)
        left_panel.pack(side="left", fill="y", padx=5)
        
        tk.Label(left_panel, text="Nombre:", bg="#ecf0f1").pack(anchor="w")
        self.ent_name = tk.Entry(left_panel, width=30)
        self.ent_name.pack(fill="x", pady=5)
        
        tk.Label(left_panel, text="Género:", bg="#ecf0f1").pack(anchor="w")
        self.var_gender = tk.StringVar(value="Masculino")
        tk.Radiobutton(left_panel, text="Masculino", variable=self.var_gender, value="Masculino", bg="#ecf0f1").pack(anchor="w")
        tk.Radiobutton(left_panel, text="Femenino", variable=self.var_gender, value="Femenino", bg="#ecf0f1").pack(anchor="w")
        
        tk.Label(left_panel, text="Edad:", bg="#ecf0f1").pack(anchor="w")
        self.var_age = tk.IntVar(value=30)
        tk.Scale(left_panel, from_=1, to=100, orient="horizontal", variable=self.var_age, bg="#ecf0f1").pack(fill="x")
        
        tk.Button(left_panel, text="Guardar Cambios", command=self.save_changes, bg="#27ae60", fg="white", font=("Arial", 12, "bold")).pack(fill="x", pady=20)
        
        # --- Right Panel: Image Gallery ---
        right_panel = tk.LabelFrame(main_frame, text="Galería de Imágenes", bg="#ecf0f1", padx=10, pady=10)
        right_panel.pack(side="right", fill="both", expand=True, padx=5)
        
        toolbar = tk.Frame(right_panel, bg="#ecf0f1")
        toolbar.pack(fill="x", pady=5)
        tk.Button(toolbar, text="Añadir Nueva Foto", command=self.add_new_photo, bg="#3498db", fg="white").pack(side="left", padx=5)
        tk.Button(toolbar, text="Eliminar Foto Seleccionada", command=self.delete_selected_photo, bg="#e74c3c", fg="white").pack(side="left", padx=5)
        
        self.preview_frame = tk.LabelFrame(right_panel, text="Detalle y Análisis Facial", bg="#ecf0f1", height=250)
        self.preview_frame.pack(side="bottom", fill="x", padx=5, pady=5)
        self.preview_frame.pack_propagate(False) 
        
        self.lbl_preview = tk.Label(self.preview_frame, text="Selecciona una imagen para ver el análisis", bg="#bdc3c7")
        self.lbl_preview.pack(expand=True, fill="both", padx=5, pady=5)

        self.tree_gallery = ttk.Treeview(right_panel, columns=("ID", "Tipo"), show="tree headings", height=10)
        self.tree_gallery.heading("#0", text="Miniatura")
        self.tree_gallery.column("#0", width=100, anchor="center")
        self.tree_gallery.heading("ID", text="ID")
        self.tree_gallery.column("ID", width=50)
        self.tree_gallery.heading("Tipo", text="Estado")
        self.tree_gallery.column("Tipo", width=100)
        
        style = ttk.Style()
        style.configure("Treeview", rowheight=80)
        
        self.tree_gallery.pack(fill="both", expand=True, padx=5, pady=5)
        self.tree_gallery.bind("<<TreeviewSelect>>", self.on_gallery_select)

    def load_person_data(self):
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            cursor.execute("SELECT nombre, genero, edad FROM personas WHERE id=?", (self.person_id,))
            p = cursor.fetchone()
            if p:
                self.ent_name.insert(0, p[0])
                if p[1]: self.var_gender.set(p[1])
                if p[2]: self.var_age.set(p[2])
            
            # Load images
            cursor.execute("SELECT id, imagen_original, imagen_rostro FROM imagenes_persona WHERE persona_id=?", (self.person_id,))
            rows = cursor.fetchall()
            
            self.db_images_cache = {} # id -> blob (Full Original)
            self.tk_thumbs = [] # Keep refs
            
            for rid, blob, face_blob in rows:
                self.db_images_cache[rid] = blob
                
                # Use Face Crop for Thumbnail if available, else Full Frame
                thumb_source = face_blob if face_blob else blob
                
                img = Image.open(io.BytesIO(thumb_source))
                img.thumbnail((80, 80))
                tk_thumb = ImageTk.PhotoImage(img)
                self.tk_thumbs.append(tk_thumb)
                
                self.tree_gallery.insert("", "end", image=tk_thumb, values=(rid, "Guardada"))
                
            conn.close()
        except Exception as e:
            messagebox.showerror("Error", f"Error cargando datos: {e}")

    def add_new_photo(self):
        path = filedialog.askopenfilename(title="Seleccionar Imagen", filetypes=[("Imágenes", "*.jpg *.png *.jpeg")])
        if not path: return
        
        try:
            rgb = face_recognition.load_image_file(path)
            encs = face_recognition.face_encodings(rgb)
            if not encs:
                messagebox.showwarning("Error", "No se detectó rostro en la imagen.")
                return
            
            encoding = encs[0]
            landmarks = face_recognition.face_landmarks(rgb)[0]
            
            # Crop Face
            top, right, bottom, left = face_recognition.face_locations(rgb)[0]
            pil_full = Image.fromarray(rgb)
            face_pil = pil_full.crop((left, top, right, bottom))
            buf_io = io.BytesIO()
            face_pil.save(buf_io, format="JPEG", quality=95)
            crop_blob = buf_io.getvalue()

            self.new_images.append({
                "path": path,
                "encoding": encoding,
                "landmarks": landmarks,
                "crop_blob": crop_blob
            })
            
            # Add to tree
            img = Image.open(path)
            img.thumbnail((80, 80))
            tk_thumb = ImageTk.PhotoImage(img)
            self.tk_thumbs.append(tk_thumb)
            self.tree_gallery.insert("", "end", image=tk_thumb, values=("NEW", "Pendiente"))
            
        except Exception as e:
            messagebox.showerror("Error", f"Fallo al procesar imagen: {e}")

    def on_gallery_select(self, event):
        sel = self.tree_gallery.selection()
        if not sel: return
        
        item = self.tree_gallery.item(sel[0])
        rid = item['values'][0]
        status = item['values'][1]
        
        img = None
        landmarks = None
        
        if str(rid) == "NEW":
            # Find in new_images list (reverse search via thumbnail logic is hard, simplified: take last match or assume order?
            # Creating map would be better. For now: limitation)
            # Actually, `item` has index.
            pass 
        else:
            # Load from DB cache
            if rid in self.db_images_cache:
                blob = self.db_images_cache[rid]
                img = Image.open(io.BytesIO(blob))
                # Need landmarks? Query DB again or cache them?
                # Just show image for now
        
        if img:
            preview = img.copy()
            preview.thumbnail((250, 230))
            self.tk_prev = ImageTk.PhotoImage(preview)
            self.lbl_preview.config(image=self.tk_prev, text="")

    def delete_selected_photo(self):
        sel = self.tree_gallery.selection()
        if not sel: return
        
        item = self.tree_gallery.item(sel[0])
        rid = item['values'][0]
        
        if str(rid) == "NEW":
            # Remove from new_images (Need logic to track index)
            self.tree_gallery.delete(sel[0])
        else:
            self.images_to_delete.append(rid)
            self.tree_gallery.delete(sel[0])

    def save_changes(self):
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Update Info
            cursor.execute("UPDATE personas SET nombre=?, genero=?, edad=? WHERE id=?",
                           (self.ent_name.get(), self.var_gender.get(), self.var_age.get(), self.person_id))
            
            # Delete Images
            for rid in self.images_to_delete:
                cursor.execute("DELETE FROM imagenes_persona WHERE id=?", (rid,))
            
            # Add New Images
            if self.new_images:
                # Need blob
                for item in self.new_images:
                    with open(item["path"], "rb") as f:
                        blob = f.read()
                    enc_blob = item["encoding"].tobytes()
                    land_json = json.dumps(item["landmarks"])
                    
                    cursor.execute("INSERT INTO imagenes_persona (persona_id, imagen_original, imagen_rostro, codificacion, rasgos_faciales) VALUES (?, ?, ?, ?, ?)",
                                   (self.person_id, blob, item["crop_blob"], enc_blob, land_json))
            
            conn.commit()
            conn.close()
            messagebox.showinfo("Éxito", "Cambios guardados.")
            if hasattr(self.parent, 'refresh_person_list'):
                self.parent.refresh_person_list()
            self.destroy()
        except Exception as e:
            messagebox.showerror("Error Saving", str(e))
