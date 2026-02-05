import os
import ctypes
from ctypes import *
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from datetime import datetime, timedelta
import threading
import time
import io
import json
import sqlite3
import numpy as np

# --- MODULAR IMPORTS ---
from config import resource_path, MATCH_SOUND_PATH, SDK_PATH
from core.database import init_db, DB_PATH

import security_utils
import winsound # Added for sound alert
import gui_tracking # New modular GUI for Tracking
from ui.tabs.analysis import AnalysisTab
from ui.tabs.search import SearchTab
from ui.modals import PersonDetailModal, EditPersonModal, AddPersonModal
import uuid # For thread safety

# --- NEW IMPORTS (REFACTOR) ---
from config import resource_path, MATCH_SOUND_PATH, SDK_PATH
from core.database import init_db, DB_PATH


import sys


# ... (imports)

# --- OPTIONAL IMPORTS FOR LOCAL SEARCH ---
try:
    import cv2
    import face_recognition
    from PIL import Image, ImageTk, ImageDraw
    LOCAL_SEARCH_AVAILABLE = True
except ImportError as e:
    print(f"Local search not available: {e}")
    LOCAL_SEARCH_AVAILABLE = False
    # Define dummy variables to prevent NameError if used in type hinting or dead code
    cv2 = None
    face_recognition = None
    Image = None
    ImageTk = None
    ImageDraw = None

# --- OPTIONAL IMPORTS FOR DEEPFACE ---
try:
    from deepface import DeepFace
    DEEPFACE_AVAILABLE = True
except Exception as e:
    print(f"DeepFace not available: {e}")
    DEEPFACE_AVAILABLE = False




# ... (imports continued)

# SDK_PATH moved to config.py



# --- SDK CONSTANTS & STRUCTURES ---
from sdk.client import NetSDKClient
from sdk.structures import LLONG, BYTE
from services.scanner import VideoScanner

# Initialize SDK Wrapper
netsdk_client = NetSDKClient()
netsdk = netsdk_client.dll # Keep raw dll ref for backward compatibility until fully migrated

# --- DATABASE & UTILS ---
import sqlite3
import json
import numpy as np
import security_utils
import report_generator

# --- Global Constants ---
# --- DATABASE INITIALIZATION ---
init_db()

# --- GUI APPLICATION ---
# --- GUI APPLICATION ---
class FaceSearchApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Antigravity - Búsqueda Facial Pro (Tkinter)")
        self.geometry("1000x750")
        self.configure(bg="#2c3e50")
        
        self.login_id = 0
        self.search_mode = tk.StringVar(value="remote")
        self.stop_event = threading.Event()
        self.roi = None # Region of Interest
        self.roi = None # Region of Interest
        
        # Playback Control Flags
        self.paused = False
        self.step_once = False
        self.playback_speed = 1.0 # 1.0, 2.0, 4.0, 8.0
        self.is_muted = False
        self.is_muted = False
        self.seek_request = None # None or frame_number
        self.search_id = None # Unique ID for current search thread
        self.ref_encoding = None # Initialize ref_encoding
        self.selected_video_paths = [] # Store list of selected video files
        self.is_scanning = False # Flag to control scanning process
        self.show_preview_var = tk.BooleanVar(value=True) # Checkbox variable
        self.selected_cluster_ids = set() # Store selected cluster IDs for merging
        self.clusters_data = [] # Store current clusters data
        self.scanner = VideoScanner()
        
        self.create_menu()
        self.create_widgets()
        self.init_sdk()

    def log(self, message):
        print(f"[APP-LOG] {message}")
        # Optionally route to visible tabs if they exist
        if hasattr(self, 'search_tab') and hasattr(self.search_tab, 'log'):
            try: self.search_tab.log(message)
            except: pass

    def set_status(self, text, color):
        print(f"[APP-STATUS] {text} ({color})")
        if hasattr(self, 'search_tab') and hasattr(self.search_tab, 'status_lbl'):
             try: self.search_tab.status_lbl.config(text=text, fg=color)
             except: pass

    def _update_preview_ui(self, pil_img):
        """Thread-safe preview update."""
        tk_img = ImageTk.PhotoImage(pil_img)
        self.anl_video_label.config(image=tk_img)
        self.anl_video_label.image = tk_img 

    def _reset_scan_ui(self):
        """Reset UI state after scan finishes."""
        self.btn_start_scan.config(state="normal", text="▶ INICIAR ESCANEO")
        self.btn_stop_scan.config(state="disabled")
        self.is_scanning = False

    def create_menu(self):
        menubar = tk.Menu(self)
        
        # Archivo
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Salir", command=self.quit)
        menubar.add_cascade(label="Archivo", menu=file_menu)
        
        # Ayuda
        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="Acerca de", command=lambda: messagebox.showinfo("Acerca de", "Face Search Pro v2.0\nRefactored Edition"))
        menubar.add_cascade(label="Ayuda", menu=help_menu)
        
        self.config(menu=menubar)

    def init_sdk(self):
        self._cb_disconnect = ctypes.WINFUNCTYPE(None, LLONG, c_char_p, c_int, c_void_p)(self.disconnect_cb)
        if not netsdk_client.init(self._cb_disconnect):
            print("Error initializing NetSDK")

    def disconnect_cb(self, lLoginID, pchDVRIP, nDVRPort, dwUser):
        self.log(f"Disconnected from {pchDVRIP}")
        self.set_status("Disconnected", "red")

        # Check Sound File
        if not os.path.exists(MATCH_SOUND_PATH):
            self.log("ADVERTENCIA: Archivo de sonido 'sweetener.wav' no encontrado.")
        else:
            self.log("Sistema de sonido listo.")

    def create_widgets(self):
        style = ttk.Style()
        style.theme_use('clam')
        style.configure("TLabel", background="#2c3e50", foreground="white", font=("Arial", 10))
        style.configure("TButton", font=("Arial", 10, "bold"))
        style.configure("TFrame", background="#2c3e50")
        style.configure("TLabelframe", background="#2c3e50", foreground="white")
        style.configure("TLabelframe.Label", background="#2c3e50", foreground="white")
        style.configure("TNotebook", background="#2c3e50", borderwidth=0)
        style.configure("TNotebook.Tab", background="#34495e", foreground="white", padding=[10, 5], font=("Arial", 10, "bold"))
        style.map("TNotebook.Tab", background=[("selected", "#2980b9")], foreground=[("selected", "white")])

        # --- Header ---
        header_frame = tk.Frame(self, bg="#34495e", height=60)
        header_frame.pack(fill="x")
        tk.Label(header_frame, text="BÚSQUEDA FACIAL PRO", bg="#34495e", fg="white", font=("Arial", 18, "bold")).pack(pady=10)

        # --- Notebook (Tabs) ---
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=10)


        

        self.tab_db = tk.Frame(self.notebook, bg="#2c3e50")
        self.notebook.add(self.tab_db, text="Base de Datos")

        # --- New Tracking Tab (Modular) ---
        self.tracking_tab = gui_tracking.TrackingTab(self.notebook)

        # self.setup_search_tab()
        self.search_tab = SearchTab(self.notebook, self)
        # self.setup_analysis_tab() # Removed, now using module
        self.analysis_tab = AnalysisTab(self.notebook, self)
        self.setup_db_tab()
        
        # --- Status Bar (Bottom) ---
        self.status_bar = tk.Label(self, text="Iniciando...", bd=1, relief=tk.SUNKEN, anchor=tk.W, bg="#34495e", fg="white", font=("Arial", 9))
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        
        self.after(1000, self.check_acceleration_status)

    def check_acceleration_status(self):
        import torch
        import os
        
        gpu_ok = torch.cuda.is_available()
        device_name = torch.cuda.get_device_name(0) if gpu_ok else "CPU"
        
        # Check model priority logic (same as detectors.py)
        model_status = "Estándar (HOG/CNN)"
        accel_type = "Ninguna"
        bg_color = "#c0392b" # Red
        
        if os.path.exists("yolov8n-face.engine") and gpu_ok:
             model_status = "YOLOv8-Face (TensorRT)"
             accel_type = "GPU Extrema"
             bg_color = "#27ae60" # Green
        elif os.path.exists("yolov8n-face.onnx"):
             model_status = "YOLOv8-Face (ONNX)"
             accel_type = "GPU/CPU Optimizado"
             bg_color = "#2980b9" # Blue
        elif os.path.exists("yolov8n-face.pt") and gpu_ok:
             model_status = "YOLOv8-Face (PyTorch via GPU)"
             accel_type = "GPU Estándar"
             bg_color = "#f39c12" # Orange
        elif gpu_ok:
             model_status = "Dlib (CUDA)"
             accel_type = "GPU Básica"
             bg_color = "#8e44ad" # Purple
             
        text = f" INFORMACIÓN DEL SISTEMA:  Motor: {model_status}  |  Aceleración: {accel_type}  |  Hardware: {device_name} "
        self.status_bar.config(text=text, bg=bg_color)




    def setup_db_tab(self):
        # --- Database Tab Layout ---
        # Sub-Notebook for People vs History
        self.db_notebook = ttk.Notebook(self.tab_db)
        self.db_notebook.pack(fill="both", expand=True, padx=5, pady=5)
        
        self.tab_people = tk.Frame(self.db_notebook, bg="#2c3e50")
        self.tab_history = tk.Frame(self.db_notebook, bg="#2c3e50")
        self.tab_unknown = tk.Frame(self.db_notebook, bg="#2c3e50")
        
        self.db_notebook.add(self.tab_people, text="Personas")
        self.db_notebook.add(self.tab_history, text="Historial de Búsquedas")
        self.db_notebook.add(self.tab_unknown, text="Rostros Desconocidos")
        
        # --- People Tab ---
        control_frame = tk.Frame(self.tab_people, bg="#2c3e50")
        control_frame.pack(fill="x", padx=10, pady=10)

        tk.Button(control_frame, text="Añadir Persona", command=self.open_add_person_modal, bg="#27ae60", fg="white").pack(side="left", padx=5)
        tk.Button(control_frame, text="Configuración", command=self.open_config_modal, bg="#8e44ad", fg="white").pack(side="left", padx=5)
        tk.Button(control_frame, text="Refrescar Lista", command=self.refresh_person_list, bg="#2980b9", fg="white").pack(side="left", padx=5)

        # Treeview for People
        # Configure Treeview Style for larger rows (to fit images)
        style = ttk.Style()
        style.configure("Treeview", rowheight=60)
        
        # Treeview for People
        columns = ("ID", "Nombre", "Género", "Edad", "Fecha Alta")
        self.tree = ttk.Treeview(self.tab_people, columns=columns, show="tree headings")
        
        # Configure #0 column for Image
        self.tree.heading("#0", text="Foto")
        self.tree.column("#0", width=80, anchor="center")
        
        for col in columns:
            self.tree.heading(col, text=col)
            if col == "Nombre":
                self.tree.column(col, width=200)
            elif col == "Fecha Alta":
                self.tree.column(col, width=150)
            else:
                self.tree.column(col, width=80)
        
        # Bindings for CRUD
        self.tree.bind("<Button-3>", self.show_person_context_menu)
        self.tree.bind("<Double-1>", self.on_person_double_click)
        
        # Context Menu
        self.person_context_menu = tk.Menu(self, tearoff=0)
        self.person_context_menu.add_command(label="Buscar a esta Persona", command=self.search_person_action)
        self.person_context_menu.add_command(label="Editar Persona", command=self.edit_person_action)
        self.person_context_menu.add_separator()
        self.person_context_menu.add_command(label="Eliminar Persona", command=self.delete_person_action)
        
        self.tree.pack(fill="both", expand=True, padx=10, pady=10)
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(self.tab_people, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")

        self.refresh_person_list()
        
        # --- History Tab ---
        hist_control = tk.Frame(self.tab_history, bg="#2c3e50")
        hist_control.pack(fill="x", padx=10, pady=10)
        
        tk.Button(hist_control, text="Refrescar Historial", command=self.refresh_history, bg="#2980b9", fg="white").pack(side="left", padx=5)
        tk.Button(hist_control, text="Generar Reporte PDF", command=self.generate_pdf_report, bg="#e74c3c", fg="white").pack(side="left", padx=5)
        
        # Split View: Sessions (Left) | Matches (Right)
        hist_split = tk.PanedWindow(self.tab_history, orient="horizontal", bg="#2c3e50", sashwidth=5)
        hist_split.pack(fill="both", expand=True, padx=5, pady=5)
        
        # Sessions List
        self.tree_sessions = ttk.Treeview(hist_split, columns=("ID", "Fecha", "Objetivo"), show="headings")
        self.tree_sessions.heading("ID", text="ID")
        self.tree_sessions.column("ID", width=50)
        self.tree_sessions.heading("Fecha", text="Fecha")
        self.tree_sessions.column("Fecha", width=150)
        self.tree_sessions.heading("Objetivo", text="Objetivo")
        self.tree_sessions.bind("<<TreeviewSelect>>", self.on_session_select)
        
        hist_split.add(self.tree_sessions)
        
        # Matches List
        self.tree_matches = ttk.Treeview(hist_split, columns=("Time", "Nombre", "Similitud", "Archivo", "Ubicación", "Integridad"), show="headings")
        self.tree_matches.heading("Time", text="Tiempo")
        self.tree_matches.heading("Nombre", text="Nombre / Ref")
        self.tree_matches.heading("Similitud", text="Similitud")
        self.tree_matches.heading("Archivo", text="Archivo")
        self.tree_matches.heading("Ubicación", text="Ubicación")
        self.tree_matches.heading("Integridad", text="Integridad")
        
        self.tree_matches.column("Time", width=80)
        self.tree_matches.column("Nombre", width=150)
        self.tree_matches.column("Similitud", width=80)
        self.tree_matches.column("Archivo", width=200)
        self.tree_matches.column("Ubicación", width=150)
        self.tree_matches.column("Integridad", width=100)
        

        
        self.tree_matches.bind("<Double-1>", self.on_match_double_click)
        
        hist_split.add(self.tree_matches)
        
        self.refresh_history()
        
        # --- Unknown Faces Tab ---
        unk_control = tk.Frame(self.tab_unknown, bg="#2c3e50")
        unk_control.pack(fill="x", padx=10, pady=10)
        
        tk.Button(unk_control, text="Refrescar Lista", command=self.refresh_unknown_history, bg="#2980b9", fg="white").pack(side="left", padx=5)
        
        # Split View: Sessions (Left) | Faces (Right)
        unk_split = tk.PanedWindow(self.tab_unknown, orient="horizontal", bg="#2c3e50", sashwidth=5)
        unk_split.pack(fill="both", expand=True, padx=5, pady=5)
        
        # Sessions List (Unknown)
        self.tree_unk_sessions = ttk.Treeview(unk_split, columns=("ID", "Fecha", "Objetivo"), show="headings")
        self.tree_unk_sessions.heading("ID", text="ID")
        self.tree_unk_sessions.column("ID", width=50)
        self.tree_unk_sessions.heading("Fecha", text="Fecha")
        self.tree_unk_sessions.column("Fecha", width=150)
        self.tree_unk_sessions.heading("Objetivo", text="Objetivo")
        self.tree_unk_sessions.bind("<<TreeviewSelect>>", self.on_unknown_session_select)
        
        unk_split.add(self.tree_unk_sessions)
        
        # Faces List
        self.tree_unk_faces = ttk.Treeview(unk_split, columns=("Time", "Integridad"), show="headings")
        self.tree_unk_faces.heading("Time", text="Tiempo")
        self.tree_unk_faces.heading("Integridad", text="Integridad")
        self.tree_unk_faces.bind("<<TreeviewSelect>>", self.on_unknown_face_select)
        
        unk_split.add(self.tree_unk_faces)
        
        self.refresh_unknown_history()
        
        # --- Context Menu for Adding Person ---
        self.context_menu = tk.Menu(self, tearoff=0)
        self.context_menu.add_command(label="Añadir a Base de Datos", command=self.add_from_history_action)
        
        # Bind Right Click
        self.tree_matches.bind("<Button-3>", self.show_context_menu)
        self.tree_unk_faces.bind("<Button-3>", self.show_context_menu)

    def show_context_menu(self, event):
        # Identify which tree triggered
        widget = event.widget
        item = widget.identify_row(event.y)
        if item:
            widget.selection_set(item)
            self.context_menu.post(event.x_root, event.y_root)
            self.last_clicked_tree = widget

    def add_from_history_action(self):
        try:
            tree = self.last_clicked_tree
            selected = tree.selection()
            if not selected: return
            
            item_id = selected[0]
            
            # Determine if it's a match or unknown face to get the path
            image_path = None
            
            if tree == self.tree_matches:
                # For matches, we need to query the DB using timestamp or just store path in tree values?
                # In on_session_select we insert values=(ts, sim, integrity)
                # We don't have the path directly in values. We need to query or store it hidden.
                # Let's query DB again using the selected item index? No, item_id is row id?
                # Treeview items are just ids.
                # Let's re-query based on the selected session and timestamp?
                # Better: In on_session_select, we can use the DB ID as the item_id (iid)
                pass # Logic handled below
                
            elif tree == self.tree_unk_faces:
                # For unknown faces, we used iid=rid (DB ID)
                conn = sqlite3.connect(DB_PATH)
                cursor = conn.cursor()
                cursor.execute("SELECT ruta_face_crop FROM rostros_desconocidos WHERE id=?", (item_id,))
                result = cursor.fetchone()
                conn.close()
                if result:
                    image_path = result[0]

            # For matches, we need to fix on_session_select to use DB ID as iid
            if tree == self.tree_matches:
                # item_id is DB ID (iid)
                conn = sqlite3.connect(DB_PATH)
                cursor = conn.cursor()
                cursor.execute("SELECT ruta_imagen_evidencia FROM coincidencias WHERE id=?", (item_id,))
                result = cursor.fetchone()
                conn.close()
                if result:
                    image_path = result[0]

            if image_path and os.path.exists(image_path):
                AddPersonModal(self, image_path=image_path)
            else:
                # Fallback or error
                if tree == self.tree_matches:
                     messagebox.showinfo("Info", "Para coincidencias, por favor selecciona desde 'Rostros Desconocidos' si quieres añadir una nueva persona, o asegúrate de que la lógica de ID esté implementada.")
                else:
                    messagebox.showerror("Error", "No se encontró la imagen original.")

        except Exception as e:
            print(f"Error in context menu: {e}")

    def refresh_person_list(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        
        # Dictionary to keep references to images (prevent garbage collection)
        self.person_images = {}
        
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        # Fetch image blob as well
        cursor.execute("""
            SELECT p.id, p.nombre, p.genero, p.edad, p.fecha_alta, i.imagen_original 
            FROM personas p 
            LEFT JOIN imagenes_persona i ON p.id = i.persona_id 
            GROUP BY p.id
        """)
        
        for row in cursor.fetchall():
            pid, nombre, genero, edad, fecha, img_blob = row
            
            tk_img = None
            if img_blob:
                try:
                    image = Image.open(io.BytesIO(img_blob))
                    image.thumbnail((50, 50))
                    tk_img = ImageTk.PhotoImage(image)
                    self.person_images[pid] = tk_img # Keep reference
                except Exception as e:
                    print(f"Error loading thumbnail for {nombre}: {e}")
            
            # Insert with image in #0 column
            self.tree.insert("", "end", iid=pid, text="", image=tk_img if tk_img else "", values=(pid, nombre, genero, edad, fecha))
            
        conn.close()

    def show_person_context_menu(self, event):
        item = self.tree.identify_row(event.y)
        if item:
            self.tree.selection_set(item)
            self.person_context_menu.post(event.x_root, event.y_root)

    def delete_person_action(self):
        selected = self.tree.selection()
        if not selected: return
        
        person_id = selected[0]
        # Get name for confirmation
        item = self.tree.item(person_id)
        name = item['values'][1]
        
        if messagebox.askyesno("Confirmar", f"¿Estás seguro de eliminar a '{name}'?\nEsta acción no se puede deshacer."):
            try:
                conn = sqlite3.connect(DB_PATH)
                cursor = conn.cursor()
                cursor.execute("DELETE FROM imagenes_persona WHERE persona_id=?", (person_id,))
                cursor.execute("DELETE FROM personas WHERE id=?", (person_id,))
                conn.commit()
                conn.close()
                self.refresh_person_list()
                messagebox.showinfo("Éxito", "Persona eliminada correctamente.")
            except Exception as e:
                messagebox.showerror("Error", f"No se pudo eliminar: {e}")

    def on_person_double_click(self, event):
        item = self.tree.identify_row(event.y)
        if item:
            PersonDetailModal(self, person_id=item)

    def edit_person_action(self):
        selected = self.tree.selection()
        if not selected: return
        
        person_id = selected[0]
        EditPersonModal(self, person_id)

    def search_person_action(self):
        selected = self.tree.selection()
        if not selected: return
        
        person_id = selected[0]
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("SELECT imagen_original, codificacion, rasgos_faciales FROM imagenes_persona WHERE persona_id=? LIMIT 1", (person_id,))
            result = cursor.fetchone()
            conn.close()
            
            if result:
                img_blob, encoding_blob, landmarks_json = result
                
                if img_blob and encoding_blob:
                    # 1. Switch to Search Tab
                    self.notebook.select(self.tab_search)
                    
                    # 2. Set Mode to Local Video (User Request)
                    self.search_mode.set("local")
                    self.toggle_mode()
                    
                    # 3. Set Mode to Reference
                    self.search_type_var.set("reference")
                    self.update_ui_for_search_type()
                    
                    # 4. Load Image for Display
                    image = Image.open(io.BytesIO(img_blob))
                    
                    # Display Original
                    img_preview = image.copy()
                    img_preview.thumbnail((200, 200))
                    self.tk_ref_image = ImageTk.PhotoImage(img_preview)
                    self.lbl_ref_original.config(image=self.tk_ref_image, text="")
                    
                    # Store numpy image for DeepFace
                    self.ref_image_np = np.array(image)
                    
                    # Display Landmarks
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
                            
                            img_vis.thumbnail((200, 200))
                            self.tk_ref_detected = ImageTk.PhotoImage(img_vis)
                            self.lbl_ref_detected.config(image=self.tk_ref_detected, text="")
                        except Exception as e:
                            print(f"Error drawing landmarks for search: {e}")
                            self.lbl_ref_detected.config(text="Error visualización")
                    else:
                        self.lbl_ref_detected.config(text="Sin landmarks")

                    # 4. Set Encoding for Search Logic
                    # Convert bytes back to numpy array
                    self.ref_encoding = np.frombuffer(encoding_blob, dtype=np.float64).copy()
                    print(f"DEBUG: Encoding loaded from DB: {self.ref_encoding[:5]}...")
                    
                    # 5. Disable Image Inputs (User Request)
                    self.img_path_var.set(f"Persona: {self.tree.item(person_id)['values'][1]}") # Show name
                    self.ent_img_path.config(state="disabled")
                    self.btn_browse_img.config(state="disabled")
                    
                    messagebox.showinfo("Listo", "Persona cargada para búsqueda. Inicia el video o cámara.")
                else:
                    messagebox.showwarning("Datos Incompletos", "Esta persona no tiene datos biométricos válidos.")
            else:
                messagebox.showerror("Error", "No se encontraron datos de la persona.")
                
        except Exception as e:
            messagebox.showerror("Error", f"Error cargando persona para búsqueda: {e}")



    def refresh_history(self):
        for item in self.tree_sessions.get_children():
            self.tree_sessions.delete(item)
        
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT id, fecha_inicio, objetivo FROM sesiones_busqueda ORDER BY id DESC")
        for row in cursor.fetchall():
            self.tree_sessions.insert("", "end", values=row)
        conn.close()
        
        # Clear matches
        for item in self.tree_matches.get_children():
            self.tree_matches.delete(item)

    def refresh_unknown_history(self):
        for item in self.tree_unk_sessions.get_children():
            self.tree_unk_sessions.delete(item)
        
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        # Get sessions that have unknown faces
        cursor.execute("SELECT DISTINCT s.id, s.fecha_inicio, s.objetivo FROM sesiones_busqueda s JOIN rostros_desconocidos r ON s.id = r.sesion_id ORDER BY s.id DESC")
        for row in cursor.fetchall():
            self.tree_unk_sessions.insert("", "end", values=row)
        conn.close()
        
        for item in self.tree_unk_faces.get_children():
            self.tree_unk_faces.delete(item)

    def on_session_select(self, event):
        selected = self.tree_sessions.selection()
        if not selected: return
        
        session_id = self.tree_sessions.item(selected[0])['values'][0]
        
        for item in self.tree_matches.get_children():
            self.tree_matches.delete(item)
            
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT timestamp_video, similitud, ruta_imagen_evidencia, hash_sha256, id, face_box, nombre_persona_detectada FROM coincidencias WHERE sesion_id=?", (session_id,))
        
        for row in cursor.fetchall():
            ts, sim, path, expected_hash, mid, face_box, name_detected = row
            
            # Verify Integrity
            integrity_msg = "N/A"
            if path and expected_hash:
                is_valid, msg = security_utils.verify_file_integrity(path, expected_hash)
                integrity_msg = msg
            
            filename = os.path.basename(path) if path else "N/A"
            box_str = face_box if face_box else "N/A"
            name_str = name_detected if name_detected else "Desconocido"
            
            sim_val = sim if sim is not None else 0.0
            self.tree_matches.insert("", "end", values=(ts, name_str, f"{sim_val*100:.1f}%", filename, box_str, integrity_msg), iid=mid)
            
        conn.close()

    def on_unknown_session_select(self, event):
        selected = self.tree_unk_sessions.selection()
        if not selected: return
        
        session_id = self.tree_unk_sessions.item(selected[0])['values'][0]
        
        for item in self.tree_unk_faces.get_children():
            self.tree_unk_faces.delete(item)
            
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT id, timestamp_video, ruta_full_frame, hash_full FROM rostros_desconocidos WHERE sesion_id=?", (session_id,))
        
        for row in cursor.fetchall():
            rid, ts, path, expected_hash = row
            
            # Verify Integrity
            integrity_msg = "N/A"
            if path and expected_hash:
                is_valid, msg = security_utils.verify_file_integrity(path, expected_hash)
                integrity_msg = msg
            
            self.tree_unk_faces.insert("", "end", values=(ts, integrity_msg), iid=rid)
            
        conn.close()

    def on_unknown_face_select(self, event):
        selected = self.tree_unk_faces.selection()
        if not selected: return
        
        face_id = selected[0]
        
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT ruta_full_frame, ruta_face_crop FROM rostros_desconocidos WHERE id=?", (face_id,))
        result = cursor.fetchone()
        conn.close()
        
        if result:
            full_path, crop_path = result
            
            # Show popup with images
            top = tk.Toplevel(self)
            top.title("Detalle Rostro Desconocido")
            top.geometry("800x600")
            top.configure(bg="#2c3e50")
            
            # Load Images
            try:
                # Full Frame
                img_full = Image.open(full_path)
                img_full.thumbnail((500, 400))
                tk_full = ImageTk.PhotoImage(img_full)
                
                lbl_full = tk.Label(top, image=tk_full, bg="#2c3e50")
                lbl_full.image = tk_full
                lbl_full.pack(side="left", padx=10, pady=10)
                
                # Crop
                img_crop = Image.open(crop_path)
                img_crop.thumbnail((200, 200))
                tk_crop = ImageTk.PhotoImage(img_crop)
                
                lbl_crop = tk.Label(top, image=tk_crop, bg="#2c3e50")
                lbl_crop.image = tk_crop
                lbl_crop.pack(side="right", padx=10, pady=10)
                
                tk.Label(top, text="Full Frame (Contexto)", bg="#2c3e50", fg="white").place(x=10, y=10)
                tk.Label(top, text="Rostro (Detalle)", bg="#2c3e50", fg="white").place(x=550, y=10)
                
            except Exception as e:
                messagebox.showerror("Error", f"No se pudieron cargar las imágenes: {e}")

    def generate_pdf_report(self):
        selected = self.tree_sessions.selection()
        if not selected:
            messagebox.showwarning("Aviso", "Seleccione una sesión primero.")
            return
            
        session_id = self.tree_sessions.item(selected[0])['values'][0]
        
        try:
            conn = sqlite3.connect(DB_PATH)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            # Get Session Data
            cursor.execute("SELECT * FROM sesiones_busqueda WHERE id=?", (session_id,))
            session_data = dict(cursor.fetchone())
            
            # Get Matches
            cursor.execute("SELECT * FROM coincidencias WHERE sesion_id=?", (session_id,))
            matches = []
            for row in cursor.fetchall():
                m = dict(row)
                # Verify Integrity
                if m['ruta_imagen_evidencia'] and m['hash_sha256']:
                    is_valid, msg = security_utils.verify_file_integrity(m['ruta_imagen_evidencia'], m['hash_sha256'])
                    m['hash_status'] = msg
                else:
                    m['hash_status'] = "Sin Hash"
                
                m['image_path'] = m['ruta_imagen_evidencia']
                m['similarity'] = f"{m['similitud']*100:.1f}"
                m['timestamp'] = m['timestamp_video']
                matches.append(m)
            
            conn.close()
            
            # Generate PDF
            # Save in the same session folder if possible, or Desktop
            if matches and matches[0].get('ruta_imagen_evidencia'):
                # Try to get session dir from first image
                session_dir = os.path.dirname(matches[0]['ruta_imagen_evidencia'])
                output_path = os.path.join(session_dir, f"Reporte_Sesion_{session_id}.pdf")
            else:
                output_path = f"Reporte_Sesion_{session_id}.pdf"
            
            report_generator.generate_session_report(session_data, matches, output_path)
            
            messagebox.showinfo("Éxito", f"Reporte generado en:\n{output_path}")
            os.startfile(output_path) # Open file
            
        except Exception as e:
            messagebox.showerror("Error", f"Error generando reporte: {e}")

    def on_match_double_click(self, event):
        selected = self.tree_matches.selection()
        if not selected: return
        
        match_id = selected[0]
        
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("SELECT ruta_imagen_evidencia, face_box FROM coincidencias WHERE id=?", (match_id,))
            result = cursor.fetchone()
            conn.close()
            
            if result:
                full_path, face_box_str = result
                
                if not full_path or not os.path.exists(full_path):
                    messagebox.showerror("Error", "No se encuentra la imagen de evidencia.")
                    return

                # Show popup with images
                top = tk.Toplevel(self)
                top.title("Detalle de Coincidencia")
                top.geometry("800x600")
                top.configure(bg="#2c3e50")
                
                # Load Images
                try:
                    # Full Frame
                    img_full = Image.open(full_path)
                    img_full.thumbnail((500, 400))
                    tk_full = ImageTk.PhotoImage(img_full)
                    
                    lbl_full = tk.Label(top, image=tk_full, bg="#2c3e50")
                    lbl_full.image = tk_full
                    lbl_full.pack(side="left", padx=10, pady=10)
                    
                    # Crop Face
                    tk_crop = None
                    if face_box_str:
                        try:
                            # Parse "top,right,bottom,left"
                            top_y, right, bottom, left = map(int, face_box_str.split(','))
                            
                            # Reload full image for cropping (thumbnail modifies in place or returns copy? thumbnail modifies in place usually, so reload)
                            img_for_crop = Image.open(full_path)
                            
                            # Ensure bounds
                            w, h = img_for_crop.size
                            top_y = max(0, top_y); left = max(0, left)
                            bottom = min(h, bottom); right = min(w, right)
                            
                            face_crop = img_for_crop.crop((left, top_y, right, bottom))
                            face_crop.thumbnail((200, 200))
                            tk_crop = ImageTk.PhotoImage(face_crop)
                            
                        except Exception as e:
                            print(f"Error cropping face from box {face_box_str}: {e}")
                    
                    # If no crop (old record) or error, maybe show placeholder or nothing
                    if tk_crop:
                        lbl_crop = tk.Label(top, image=tk_crop, bg="#2c3e50")
                        lbl_crop.image = tk_crop
                        lbl_crop.pack(side="right", padx=10, pady=10)
                        tk.Label(top, text="Rostro (Detalle)", bg="#2c3e50", fg="white").place(x=550, y=10)
                    else:
                        tk.Label(top, text="Sin recorte disponible", bg="#2c3e50", fg="gray").pack(side="right", padx=10)

                    tk.Label(top, text="Full Frame (Contexto)", bg="#2c3e50", fg="white").place(x=10, y=10)
                    
                except Exception as e:
                    messagebox.showerror("Error", f"No se pudieron cargar las imágenes: {e}")
        except Exception as e:
            print(f"Error in on_match_double_click: {e}")

    def open_add_person_modal(self):
        AddPersonModal(self)

    def open_config_modal(self):
        ConfigurationModal(self)

    def create_menu(self):
        menubar = tk.Menu(self)
        self.config(menu=menubar)

        # Archivo Menu
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Archivo", menu=file_menu)
        file_menu.add_command(label="Configuración", command=self.open_config_modal)
        file_menu.add_separator()
        file_menu.add_command(label="Salir", command=self.on_closing)

        # Ayuda Menu
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Ayuda", menu=help_menu)
        help_menu.add_command(label="Ver Manual de Usuario", command=self.open_walkthrough)
        help_menu.add_separator()
        help_menu.add_command(label="Acerca de...", command=self.show_about)

    def open_walkthrough(self):
        try:
            # Open USER MANUAL in the current directory
            path = os.path.abspath("USER_MANUAL.md")
            if os.path.exists(path):
                os.startfile(path)
            else:
                messagebox.showinfo("Ayuda", f"El manual de usuario no se encuentra en:\n{path}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo abrir la ayuda: {e}")

    def show_about(self):
        about_text = """
        Antigravity - Búsqueda Facial Pro
        Versión 2.0 (Híbrida)
        
        Desarrollado con Python, Tkinter, OpenCV y NetSDK.
        
        Características:
        - Búsqueda en Video Local y Remoto
        - Resguardo Forense con Hashing SHA-256
        - Generación de Reportes PDF
        - Detección de Integridad de Evidencia
        
        © 2026 Antigravity AI
        """
        messagebox.showinfo("Acerca de", about_text)

    def on_closing(self):
        if self.login_id != 0:
            netsdk.CLIENT_Logout(self.login_id)
        netsdk.CLIENT_Cleanup()
        self.destroy()

class ConfigurationModal(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Configuración")
        self.geometry("300x350")
        self.configure(bg="#2c3e50")
        self.parent = parent
        self.create_widgets()

    def create_widgets(self):
        tk.Label(self, text="Configuración de Búsqueda", bg="#2c3e50", fg="white", font=("Arial", 12, "bold")).pack(pady=10)

        # Similitud
        tk.Label(self, text="Similitud Mínima (%):", bg="#2c3e50", fg="white").pack(pady=5)
        self.scale_sim = tk.Scale(self, from_=1, to=100, orient="horizontal", bg="#2c3e50", fg="white")
        self.scale_sim.set(80) # Default
        self.scale_sim.pack(fill="x", padx=20)

        # Filtros
        tk.Label(self, text="Filtros Globales:", bg="#2c3e50", fg="white", font=("Arial", 10, "bold")).pack(pady=10)
        
        # Genero
        frame_gen = tk.Frame(self, bg="#2c3e50")
        frame_gen.pack(pady=5)
        tk.Label(frame_gen, text="Género:", bg="#2c3e50", fg="white").pack(side="left")
        self.var_gender = tk.StringVar(value="Todos")
        ttk.Combobox(frame_gen, textvariable=self.var_gender, values=["Todos", "Masculino", "Femenino"], state="readonly", width=10).pack(side="left", padx=5)

        # Edad
        frame_age = tk.Frame(self, bg="#2c3e50")
        frame_age.pack(pady=5)
        tk.Label(frame_age, text="Rango Edad:", bg="#2c3e50", fg="white").pack(side="left")
        self.ent_min_age = tk.Entry(frame_age, width=5)
        self.ent_min_age.insert(0, "0")
        self.ent_min_age.pack(side="left", padx=2)
        tk.Label(frame_age, text="-", bg="#2c3e50", fg="white").pack(side="left")
        self.ent_max_age = tk.Entry(frame_age, width=5)
        self.ent_max_age.insert(0, "100")
        self.ent_max_age.pack(side="left", padx=2)

        tk.Button(self, text="Guardar Configuración", command=self.save_config, bg="#2980b9", fg="white").pack(pady=20)

    def save_config(self):
        # Here we would save to a config file or apply to the main app
        # For now, just close
        messagebox.showinfo("Configuración", "Configuración guardada (Simulada).")
        self.destroy()


 