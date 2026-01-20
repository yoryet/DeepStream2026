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
import security_utils
import winsound # Added for sound alert
import gui_tracking # New modular GUI for Tracking
import uuid # For thread safety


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


def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
        # Check if _internal exists (PyInstaller 6+ onedir)
        if getattr(sys, 'frozen', False) and not hasattr(sys, '_MEIPASS'):
             internal_path = os.path.join(os.path.dirname(sys.executable), "_internal")
             if os.path.exists(internal_path):
                 base_path = internal_path

    return os.path.join(base_path, relative_path)

# Sound File Path
MATCH_SOUND_PATH = resource_path("sweetener.wav")

# ... (imports continued)

# --- SDK CONFIGURATION ---
# SDK is external, usually in the same folder as the exe or in a specific lib folder
# For portable build, we expect 'libs' folder next to executable or inside if bundled
# Let's assume we bundle the DLLs into the root of the dist or use a relative 'libs' folder
# If bundled with PyInstaller --add-binary, they will be in sys._MEIPASS
# But NetSDK might need other files in its folder.
# Strategy: Look in _MEIPASS first, then local 'Bin' or 'libs'

SDK_PATH = resource_path("Bin") # Expecting Bin folder to be bundled
if not os.path.exists(SDK_PATH):
     # Fallback to local dev path if not found (e.g. not bundled correctly)
     SDK_PATH = r"r:\C plus plus\General_NetSDK_Eng_Win64_IS_V3.060.0000001.0.R.250812\Bin"

if hasattr(os, 'add_dll_directory'):
    try:
        os.add_dll_directory(SDK_PATH)
    except Exception:
        pass
else:
    os.environ['PATH'] = SDK_PATH + os.pathsep + os.environ['PATH']

try:
    netsdk = ctypes.WinDLL(os.path.join(SDK_PATH, "dhnetsdk.dll"))
except Exception as e:
    print(f"Error loading SDK: {e}")

# --- SDK CONSTANTS & STRUCTURES ---
LLONG = c_longlong
BYTE = c_ubyte

class NET_TIME(Structure):
    _fields_ = [
        ("dwYear", c_uint), ("dwMonth", c_uint), ("dwDay", c_uint),
        ("dwHour", c_uint), ("dwMinute", c_uint), ("dwSecond", c_uint)
    ]

class NET_IN_LOGIN_WITH_HIGH_LEVEL_SECURITY(Structure):
    _fields_ = [
        ("dwSize", c_uint),
        ("szIP", c_char * 64),
        ("nPort", c_int),
        ("szUserName", c_char * 64),
        ("szPassword", c_char * 64),
        ("emSpecCap", c_int),
        ("pCapParam", c_void_p),
    ]

class NET_OUT_LOGIN_WITH_HIGH_LEVEL_SECURITY(Structure):
    _fields_ = [
        ("dwSize", c_uint),
        ("stuDeviceInfo", BYTE * 1024),
        ("nError", c_int),
        ("byReserved", BYTE * 512)
    ]

class NET_FACERECOGNITION_FILTER_INFO(Structure):
    _fields_ = [
        ("dwSize", c_uint),
        ("stStartTime", NET_TIME),
        ("stEndTime", NET_TIME),
        ("nChannelID", c_int),
        ("byReserved", BYTE * 512)
    ]

class NET_FACERECOGNITION_MATCH_OPTIONS(Structure):
    _fields_ = [
        ("dwSize", c_uint),
        ("nSimilarity", c_int),
        ("byReserved", BYTE * 128)
    ]

class NET_IN_STARTFIND_FACERECONGNITION(Structure):
    _fields_ = [
        ("dwSize", c_uint),
        ("nChannelID", c_int),
        ("stFilterInfo", NET_FACERECOGNITION_FILTER_INFO),
        ("stMatchOptions", NET_FACERECOGNITION_MATCH_OPTIONS),
        ("pBuffer", c_void_p),
        ("nBufferLen", c_uint),
        ("byReserved", BYTE * 256)
    ]

class NET_OUT_STARTFIND_FACERECONGNITION(Structure):
    _fields_ = [
        ("dwSize", c_uint),
        ("lFindHandle", LLONG),
        ("nTotalCount", c_int),
        ("nToken", c_int),
        ("byReserved", BYTE * 256)
    ]

# --- DATABASE & UTILS ---
import sqlite3
import json
import numpy as np
import security_utils
import report_generator

# --- Global Constants ---
# Database is located in the root project directory (2 levels up)
# For frozen app, we might want it in the same folder as the exe
if getattr(sys, 'frozen', False):
    # If frozen, look in the same folder as the executable first
    root_db = os.path.join(os.path.dirname(sys.executable), "face_search.db")
    if os.path.exists(root_db):
        DB_PATH = root_db
    else:
        # Look in _internal (PyInstaller 6+)
        internal_db = os.path.join(os.path.dirname(sys.executable), "_internal", "face_search.db")
        if os.path.exists(internal_db):
            DB_PATH = internal_db
        else:
            # Default to root (will create new if not found anywhere)
            DB_PATH = root_db
else:
    # Dev mode
    # Check if DB exists in current directory (New Location)
    if os.path.exists("face_search.db"):
        DB_PATH = os.path.abspath("face_search.db")
    else:
        # Fallback to old structure (Original Location)
        DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../face_search.db"))

print(f"Usando Base de Datos en: {DB_PATH}")

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''CREATE TABLE IF NOT EXISTS personas
                      (id INTEGER PRIMARY KEY AUTOINCREMENT,
                       nombre TEXT,
                       fecha_alta TEXT,
                       genero TEXT,
                       edad INTEGER)''')
    
    cursor.execute('''CREATE TABLE IF NOT EXISTS imagenes_persona
                      (id INTEGER PRIMARY KEY AUTOINCREMENT,
                       persona_id INTEGER,
                       imagen_original BLOB,
                       imagen_rostro BLOB,
                       rasgos_faciales TEXT,
                       codificacion BLOB,
                       FOREIGN KEY(persona_id) REFERENCES personas(id))''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS sesiones_busqueda
                      (id INTEGER PRIMARY KEY AUTOINCREMENT,
                       fecha_inicio TEXT,
                       tipo TEXT,
                       objetivo TEXT,
                       configuracion TEXT)''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS coincidencias
                      (id INTEGER PRIMARY KEY AUTOINCREMENT,
                       sesion_id INTEGER,
                       persona_id INTEGER,
                       timestamp_video TEXT,
                       similitud REAL,
                       frame_captura BLOB,
                       ruta_imagen_evidencia TEXT,
                       hash_sha256 TEXT,
                       FOREIGN KEY(sesion_id) REFERENCES sesiones_busqueda(id),
                       FOREIGN KEY(persona_id) REFERENCES personas(id))''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS auditoria_logs
                      (id INTEGER PRIMARY KEY AUTOINCREMENT,
                       fecha TEXT,
                       accion TEXT,
                       detalles TEXT)''')

    cursor.execute('''CREATE TABLE IF NOT EXISTS rostros_desconocidos
                      (id INTEGER PRIMARY KEY AUTOINCREMENT,
                       sesion_id INTEGER,
                       timestamp_video TEXT,
                       ruta_full_frame TEXT,
                       ruta_face_crop TEXT,
                       hash_full TEXT,
                       hash_face TEXT,
                       FOREIGN KEY(sesion_id) REFERENCES sesiones_busqueda(id))''')
    
    # --- MIGRATION LOGIC ---
    # Check if new columns exist in 'coincidencias' and add them if not
    cursor.execute("PRAGMA table_info(coincidencias)")
    columns = [info[1] for info in cursor.fetchall()]
    
    if 'ruta_imagen_evidencia' not in columns:
        print("Migrating DB: Adding 'ruta_imagen_evidencia' column...")
        cursor.execute("ALTER TABLE coincidencias ADD COLUMN ruta_imagen_evidencia TEXT")
        
    if 'hash_sha256' not in columns:
        print("Migrating DB: Adding 'hash_sha256' column...")
        cursor.execute("ALTER TABLE coincidencias ADD COLUMN hash_sha256 TEXT")

    if 'face_box' not in columns:
        print("Migrating DB: Adding 'face_box' column...")
        cursor.execute("ALTER TABLE coincidencias ADD COLUMN face_box TEXT")

    if 'nombre_persona_detectada' not in columns:
        print("Migrating DB: Adding 'nombre_persona_detectada' column...")
        cursor.execute("ALTER TABLE coincidencias ADD COLUMN nombre_persona_detectada TEXT")
        
    # Check if table rostros_desconocidos exists (it might not if DB is old but init_db ran partially)
    # The CREATE TABLE IF NOT EXISTS above handles creation, but we don't need migration logic for it 
    # as it's a brand new table, unless we change its schema later.
    # -----------------------

    conn.commit()
    conn.close()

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

        self.create_menu()
        self.create_widgets()
        
        self.init_sdk()

    def init_sdk(self):
        self._cb_disconnect = ctypes.WINFUNCTYPE(None, LLONG, c_char_p, c_int, c_void_p)(self.disconnect_cb)
        netsdk.CLIENT_Init(self._cb_disconnect, None)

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

        self.tab_search = tk.Frame(self.notebook, bg="#2c3e50")
        self.tab_db = tk.Frame(self.notebook, bg="#2c3e50")


        self.notebook.add(self.tab_search, text="Búsqueda")
        
        self.tab_analysis = tk.Frame(self.notebook, bg="#2c3e50")
        self.notebook.add(self.tab_analysis, text="Análisis de Video") # New Tab

        self.notebook.add(self.tab_db, text="Base de Datos")

        # --- New Tracking Tab (Modular) ---
        self.tracking_tab = gui_tracking.TrackingTab(self.notebook)

        self.setup_search_tab()
        self.setup_analysis_tab() # Init New Tab
        self.setup_db_tab()

    def setup_analysis_tab(self):
        """Builds the UI for the Video Ingestion / Smart Scan Tab."""
        # Main Container
        main_tab = self.tab_analysis
        
        # --- Top: Controls & Parameters & Video Preview ---
        top_container = tk.Frame(main_tab, bg="#2c3e50")
        top_container.pack(fill="x", padx=10, pady=10)

        # Left: Controls
        controls_frame = tk.LabelFrame(top_container, text="Configuración del Escaneo", bg="#2c3e50", fg="white")
        controls_frame.pack(side="left", fill="both", expand=True, padx=(0, 5))
        
        # Right: Video Preview
        video_preview_frame = tk.LabelFrame(top_container, text="Vista Previa", bg="#2c3e50", fg="white")
        video_preview_frame.pack(side="right", fill="both", expand=True, padx=(5, 0))
        
        self.anl_video_label = tk.Label(video_preview_frame, bg="black")
        self.anl_video_label.pack(fill="both", expand=True, padx=5, pady=5)
        
        # File Selection
        tk.Label(controls_frame, text="Archivo de Video:", bg="#2c3e50", fg="white").grid(row=0, column=0, padx=5, pady=5, sticky="e")
        self.anl_video_path_var = tk.StringVar()
        self.ent_anl_video = tk.Entry(controls_frame, textvariable=self.anl_video_path_var, width=50)
        self.ent_anl_video.grid(row=0, column=1, padx=5, pady=5, columnspan=2)
        tk.Button(controls_frame, text="Examinar...", command=self.browse_analysis_video, bg="#3498db", fg="white").grid(row=0, column=3, padx=5, pady=5)
        
        # Parameters
        tk.Label(controls_frame, text="Sensibilidad Agrupamiento:", bg="#2c3e50", fg="white").grid(row=1, column=0, padx=5, pady=5, sticky="e")
        self.anl_grouping_threshold = tk.DoubleVar(value=0.6)
        tk.Scale(controls_frame, from_=0.3, to=0.8, resolution=0.05, orient="horizontal", variable=self.anl_grouping_threshold, 
                 bg="#2c3e50", fg="white", highlightthickness=0).grid(row=1, column=1, sticky="ew", padx=5)
        
        tk.Label(controls_frame, text="Calidad Mínima:", bg="#2c3e50", fg="white").grid(row=1, column=2, padx=5, pady=5, sticky="e")
        self.anl_min_quality = tk.IntVar(value=100) # Variance threshold
        tk.Scale(controls_frame, from_=0, to=500, orient="horizontal", variable=self.anl_min_quality, 
                 bg="#2c3e50", fg="white", highlightthickness=0, label="Desenfoque").grid(row=1, column=3, sticky="ew", padx=5)

        # Actions Frame
        actions_subframe = tk.Frame(controls_frame, bg="#2c3e50")
        actions_subframe.grid(row=2, column=0, columnspan=4, pady=10)

        self.cb_preview = tk.Checkbutton(actions_subframe, text="Mostrar Vista Previa", variable=self.show_preview_var, 
                                         bg="#2c3e50", fg="white", selectcolor="#2c3e50", activebackground="#2c3e50", activeforeground="white")
        self.cb_preview.pack(side="top", pady=(0, 5))

        self.btn_start_scan = tk.Button(actions_subframe, text="▶ INICIAR ESCANEO", command=self.start_video_scan, 
                                        bg="#27ae60", fg="white", font=("Arial", 11, "bold"), width=20)
        self.btn_start_scan.pack(side="left", padx=5)

        self.btn_stop_scan = tk.Button(actions_subframe, text="⏹ DETENER", command=self.stop_video_scan, 
                                       bg="#c0392b", fg="white", font=("Arial", 11, "bold"), width=15, state="disabled")
        self.btn_stop_scan.pack(side="left", padx=5)
        
        # Progress Bar
        self.anl_progress = ttk.Progressbar(controls_frame, orient="horizontal", length=100, mode="determinate")
        self.anl_progress.grid(row=3, column=0, columnspan=4, sticky="ew", padx=10, pady=5)
        
        self.lbl_anl_status = tk.Label(controls_frame, text="Listo para escanear.", bg="#2c3e50", fg="#bdc3c7")
        self.lbl_anl_status.grid(row=4, column=0, columnspan=4)
        
        # --- Bottom: Results Gallery ---
        results_frame = tk.LabelFrame(main_tab, text="Personas Detectadas (Galería)", bg="#2c3e50", fg="white")
        results_frame.pack(fill="both", expand=True, padx=10, pady=5)

        # Gallery Actions Toolbar
        gallery_toolbar = tk.Frame(results_frame, bg="#2c3e50")
        gallery_toolbar.pack(fill="x", padx=5, pady=5)
        
        self.btn_merge_clusters = tk.Button(gallery_toolbar, text="🔗 Fusionar Grupos Seleccionados", 
                                            command=self.merge_selected_clusters,
                                            bg="#e67e22", fg="white", font=("Arial", 9, "bold"), state="disabled")
        self.btn_merge_clusters.pack(side="right", padx=5)

        tk.Label(gallery_toolbar, text="Selecciona múltiples personas para unificarlas si son la misma.", 
                 bg="#2c3e50", fg="#95a5a6", font=("Arial", 8, "italic")).pack(side="left", padx=5)
        
        # Canvas + Scrollbar for Gallery
        self.anl_canvas = tk.Canvas(results_frame, bg="#34495e", highlightthickness=0)
        self.anl_scrollbar = ttk.Scrollbar(results_frame, orient="vertical", command=self.anl_canvas.yview)
        
        self.anl_gallery_content = tk.Frame(self.anl_canvas, bg="#34495e")
        self.anl_gallery_window = self.anl_canvas.create_window((0, 0), window=self.anl_gallery_content, anchor="nw")
        
        self.anl_canvas.configure(yscrollcommand=self.anl_scrollbar.set)
        
        self.anl_canvas.pack(side="left", fill="both", expand=True)
        self.anl_scrollbar.pack(side="right", fill="y")
        
        self.anl_gallery_content.bind("<Configure>", lambda e: self.anl_canvas.configure(scrollregion=self.anl_canvas.bbox("all")))

    def browse_analysis_video(self):
        filename = filedialog.askopenfilename(title="Seleccionar Video para Análisis", filetypes=[("Archivos de Video", "*.mp4 *.avi *.mkv *.mov *.dav"), ("Todos los archivos", "*.*")])
        if filename:
            self.anl_video_path_var.set(filename)

    def start_video_scan(self):
        video_path = self.anl_video_path_var.get()
        if not video_path or not os.path.exists(video_path):
            messagebox.showerror("Error", "Seleccione un archivo de video válido.")
            return
            
        # UI Updates
        self.is_scanning = True
        self.btn_start_scan.config(state="disabled", text="Escaneando...")
        self.btn_stop_scan.config(state="normal")
        self.anl_progress['value'] = 0
        
        # Reset Data
        self.clusters_data = []
        self.selected_cluster_ids = set()
        self.btn_merge_clusters.config(state="disabled")

        # Clear Gallery
        for widget in self.anl_gallery_content.winfo_children():
            widget.destroy()
        
        # Start Thread
        threading.Thread(target=self._scan_process, args=(video_path,), daemon=True).start()

    def stop_video_scan(self):
        if self.is_scanning:
            self.is_scanning = False
            self.lbl_anl_status.config(text="Deteniendo escaneo...")
            self.btn_stop_scan.config(state="disabled")

    def _scan_process(self, video_path):
        """
        Background process to scan the video, clustering faces and finding the 'best' shots.
        """
        self.after(0, lambda: self.lbl_anl_status.config(text="Iniciando motor de detección... (Esto puede tardar)"))
        
        try:
            # 1. Initialize Capture
            cap = cv2.VideoCapture(video_path)
            if not cap.isOpened():
                raise Exception("No se pudo abrir el video.")
                
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            fps = cap.get(cv2.CAP_PROP_FPS)
            
            # Parameters from UI
            threshold = self.anl_grouping_threshold.get() # e.g., 0.6 (Lower is stricter for dlib?? No, dlib distance: lower is closer. 0.6 is typical threshold)
            # Actually for face_recognition: 0.6 is default. Lower means stricter.
            # Using 1-sim where sim is 0..1? 
            # Dlib returns distance. dist < 0.6 is match.
            
            min_quality_score = self.anl_min_quality.get() # Laplacian Variance
            
            # --- CLUSTERING DATA STRUCTURE ---
            # List of clusters. Each cluster:
            #   "id": uuid,
            #   "encodings": [list of encodings to average? OR just use the centroid? For simple logic: keep list],
            #   "best_image": { "score": float, "frame": np.array, "encoding": np.array },
            #   "candidates": [ { "score": float, "frame": np.array }, ... ], # Top N candidates
            #   "count": int,
            #   "timestamps": []
            # }
            clusters = []
            
            frame_count = 0
            processed_count = 0
            
            # Process every Nth frame for speed
            mod_frame = 5 
            
            self.after(0, lambda: self.lbl_anl_status.config(text="Escaneando y analizando rostros..."))

            # Optimización Rostro Único
            last_single_face_enc = None
            last_single_face_cluster_idx = None
            
            # Debug Visualization
            last_detections = [] # [(rect, quality_score), ...]

            while True:
                if not self.is_scanning:
                    break

                ret, frame = cap.read()
                if not ret: break
                
                frame_count += 1
                
                # --- UPDATE UI PREVIEW ---
                if self.show_preview_var.get() and frame_count % 2 == 0: 
                    try:
                        params_height = 250
                        h, w = frame.shape[:2]
                        if h > 0:
                            aspect = w / h
                            new_h = params_height
                            new_w = int(aspect * new_h)
                            preview_frame = cv2.resize(frame, (new_w, new_h))
                            
                            # Draw Debug Boxes (from last processing frame)
                            scale_preview = new_h / h
                            
                            for (top, right, bottom, left), score in last_detections:
                                pt1 = (int(left * scale_preview), int(top * scale_preview))
                                pt2 = (int(right * scale_preview), int(bottom * scale_preview))
                                
                                color = (0, 255, 0) # Green if valid
                                if score < min_quality_score:
                                    color = (0, 0, 255) # Red if filtered
                                    
                                cv2.rectangle(preview_frame, pt1, pt2, color, 2)
                                cv2.putText(preview_frame, f"Blur: {int(score)}", (pt1[0], pt1[1]-5), 
                                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

                            preview_rgb = cv2.cvtColor(preview_frame, cv2.COLOR_BGR2RGB)
                            preview_img = Image.fromarray(preview_rgb)
                            preview_tk = ImageTk.PhotoImage(preview_img)
                            self.after(0, lambda img=preview_tk: self.anl_video_label.config(image=img))
                            self.anl_video_label.image = preview_tk
                    except Exception as e:
                        print(f"Error preview: {e}")

                # --- CONTROL DE FRECUENCIA DINAMICO ---
                current_mod_frame = mod_frame
                if last_single_face_enc is not None:
                    current_mod_frame = 2 

                if frame_count % current_mod_frame != 0: continue
                
                # --- PROCESSING ---
                small_frame = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
                rgb_small = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)
                
                # Detect
                face_locations = face_recognition.face_locations(rgb_small)
                
                # Capture Detections for Debugging (Update last_detections)
                current_detections_debug = []
                
                # Lógica Continuidad Rostro Único
                is_single_face_mode = False
                if len(face_locations) == 1:
                    is_single_face_mode = True
                else:
                    last_single_face_enc = None
                    last_single_face_cluster_idx = None

                if not face_locations:
                    last_detections = [] # Clear if no faces
                    processed_count += 1
                    prog = (frame_count / total_frames) * 100
                    if processed_count % 10 == 0:
                        self.after(0, lambda v=prog: self.anl_progress.configure(value=v))
                    continue
                
                # Encode
                face_encodings = face_recognition.face_encodings(rgb_small, face_locations)
                
                for i, ((top, right, bottom, left), encoding) in enumerate(zip(face_locations, face_encodings)):
                    # 1. Quality Check
                    multiplier = 2 
                    orig_top, orig_right, orig_bottom, orig_left = top*2, right*2, bottom*2, left*2
                    
                    h, w = frame.shape[:2]
                    orig_top = max(0, orig_top); orig_left = max(0, orig_left)
                    orig_bottom = min(h, orig_bottom); orig_right = min(w, orig_right)
                    
                    face_crop = frame[orig_top:orig_bottom, orig_left:orig_right]
                    if face_crop.size == 0: continue
                    
                    res_score = (orig_right - orig_left) * (orig_bottom - orig_top)
                    gray_crop = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
                    blur_score = cv2.Laplacian(gray_crop, cv2.CV_64F).var()
                    
                    # Store debugging info regardless of filter
                    current_detections_debug.append(((orig_top, orig_right, orig_bottom, orig_left), blur_score))
                    
                    if blur_score < min_quality_score: 
                        continue  
                    
                    quality_score = blur_score * np.log(res_score + 1)
                    
                    # 2. Clustering / Matching
                    match_found = False
                    
                    # --- OPTIMIZATION SHORTCUT ---
                    # Si estamos en modo single face y tenemos tracking previo
                    if is_single_face_mode and last_single_face_enc is not None and last_single_face_cluster_idx is not None:
                        # Comparar SOLO con el ultimo detectado
                        dist = face_recognition.face_distance([last_single_face_enc], encoding)[0]
                        if dist < threshold:
                            # Match rapido!
                            match_found = True
                            idx_to_update = last_single_face_cluster_idx
                            if idx_to_update < len(clusters): # Safety check
                                cluster = clusters[idx_to_update]
                                cluster["count"] += 1
                                cluster["timestamps"].append(frame_count / fps)
                                if quality_score > cluster["best_image"]["score"]:
                                    cluster["best_image"] = {
                                        "score": quality_score,
                                        "frame": face_crop.copy(),
                                        "encoding": encoding
                                    }
                                
                                # Compress Full Frame
                                ret_enc, full_buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
                                full_frame_bytes = full_buf.tobytes() if ret_enc else None

                                cluster["candidates"].append({
                                    "score": quality_score, 
                                    "frame": face_crop.copy(),
                                    "full_frame_buf": full_frame_bytes
                                })
                                cluster["candidates"].sort(key=lambda x: x["score"], reverse=True)
                                if len(cluster["candidates"]) > 20:
                                    cluster["candidates"] = cluster["candidates"][:20]
                                
                                # Actualizar tracking enc (promedio movil? o el nuevo?)
                                # Usar el nuevo encoding para mantener tracking actualizado a la pose actual
                                last_single_face_enc = encoding
                                continue # Saltar al siguiente frame (break loop de rostros, que es 1 solo)
                            else:
                                # Fallback si indice invalido
                                last_single_face_enc = None

                    # --- NORMAL SEARCH ---
                    if not match_found and clusters:
                        known_encodings = [c["best_image"]["encoding"] for c in clusters]
                        matches = face_recognition.compare_faces(known_encodings, encoding, tolerance=threshold)
                        distances = face_recognition.face_distance(known_encodings, encoding)
                        
                        if True in matches:
                            best_match_idx = np.argmin(distances)
                            if distances[best_match_idx] <= threshold:
                                match_found = True
                                cluster = clusters[best_match_idx]
                                cluster["count"] += 1
                                cluster["timestamps"].append(frame_count / fps)
                                
                                if quality_score > cluster["best_image"]["score"]:
                                    cluster["best_image"] = {
                                        "score": quality_score,
                                        "frame": face_crop.copy(),
                                        "encoding": encoding
                                    }
                                
                                # Compress Full Frame for Context (JPG)
                                # We only store this for potential candidates.
                                ret_enc, full_buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
                                full_frame_bytes = full_buf.tobytes() if ret_enc else None
                                
                                cluster["candidates"].append({
                                    "score": quality_score, 
                                    "frame": face_crop.copy(),
                                    "full_frame_buf": full_frame_bytes # Store compressed context
                                })
                                cluster["candidates"].sort(key=lambda x: x["score"], reverse=True)
                                if len(cluster["candidates"]) > 20:
                                    cluster["candidates"] = cluster["candidates"][:20]
                                    
                                # Actualizar tracking si es single face
                                if is_single_face_mode:
                                    last_single_face_enc = encoding
                                    last_single_face_cluster_idx = best_match_idx
                    
                    if not match_found:
                        # Create new cluster
                        new_id = str(uuid.uuid4())
                        
                        # Compress Full Frame
                        ret_enc, full_buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
                        full_frame_bytes = full_buf.tobytes() if ret_enc else None
                        
                        new_cluster = {
                            "id": new_id,
                            "best_image": {
                                "score": quality_score,
                                "frame": face_crop.copy(),
                                "encoding": encoding
                            },
                            "candidates": [{
                                "score": quality_score, 
                                "frame": face_crop.copy(),
                                "full_frame_buf": full_frame_bytes
                            }],
                            "count": 1,
                            "timestamps": [frame_count / fps]
                        }
                        clusters.append(new_cluster)
                        
                        if is_single_face_mode:
                            last_single_face_enc = encoding
                            last_single_face_cluster_idx = len(clusters) - 1
                            
                # Commit debug info
                last_detections = current_detections_debug
                
                # UI Update (Progress)
                processed_count += 1
                prog = (frame_count / total_frames) * 100
                if processed_count % 10 == 0:
                    self.after(0, lambda v=prog: self.anl_progress.configure(value=v))

            cap.release()
            
            # --- FINISHED PROCESSING ---
            msg = f"Análisis completado. Encontrados {len(clusters)} perfiles únicos."
            if not self.is_scanning:
                msg = "Análisis detenido por el usuario."

            self.after(0, lambda: self.lbl_anl_status.config(text=msg))
            self.after(0, lambda: self.anl_progress.configure(value=100))
            
            def reset_ui():
                self.btn_start_scan.config(state="normal", text="▶ INICIAR ESCANEO")
                self.btn_stop_scan.config(state="disabled")
                self.is_scanning = False

            self.after(0, reset_ui)

            # --- DISPLAY RESULTS ---
            # Filter Noise (e.g., clusters with < 1 detections - essentially show all)
            valid_clusters = [c for c in clusters if c["count"] >= 1]
            # Sort by count (most frequent people first)
            valid_clusters.sort(key=lambda x: x["count"], reverse=True)
            
            self.clusters_data = valid_clusters
            self.after(0, lambda: self._display_analysis_results())

        except Exception as e:
            self.after(0, lambda: messagebox.showerror("Error", f"Fallo en escaneo: {e}"))
            self.after(0, lambda: self.btn_start_scan.config(state="normal", text="▶ INICIAR ESCANEO"))

    def _display_analysis_results(self, clusters_override=None):
        clusters = clusters_override if clusters_override is not None else self.clusters_data

        # Clear
        for widget in self.anl_gallery_content.winfo_children():
            widget.destroy()
            
        if not clusters:
            tk.Label(self.anl_gallery_content, text="No se encontraron rostros consistentes.", bg="#34495e", fg="white").pack(pady=20)
            return
            
        # Grid Layout Params
        cols = 4
        
        self.anl_images_ref = [] # Keep refs
        self.cluster_ui_refs = {} # Map cluster_id -> (frame, label, info_label)
        
        for i, cluster in enumerate(clusters):
            row = i // cols
            col = i % cols
            
            # Selection State
            is_selected = cluster["id"] in self.selected_cluster_ids
            bg_color = "#27ae60" if is_selected else "#2c3e50"
            bd_width = 4 if is_selected else 2
            
            # Frame for this Person
            p_frame = tk.Frame(self.anl_gallery_content, bg=bg_color, bd=bd_width, relief="groove")
            p_frame.grid(row=row, column=col, padx=10, pady=10)
            
            # Display Image
            cv_img = cluster["best_image"]["frame"]
            # Resize for thumbnail
            cv_thumb = cv2.resize(cv_img, (120, 120))
            orig_thumb = Image.fromarray(cv2.cvtColor(cv_thumb, cv2.COLOR_BGR2RGB))
            tk_thumb = ImageTk.PhotoImage(orig_thumb)
            self.anl_images_ref.append(tk_thumb)
            
            lbl_img = tk.Label(p_frame, image=tk_thumb, bg="black", cursor="hand2")
            lbl_img.pack(padx=5, pady=5)
            
            # Calculate total duration or timespan
            timestamps = cluster['timestamps']
            duration_str = ""
            if timestamps:
                start = timestamps[0]
                end = timestamps[-1]
                duration_str = f"Duración: {int(end - start)}s"

            # Info
            info_text = f"Detecciones: {cluster['count']}\n{duration_str}"
            lbl_info = tk.Label(p_frame, text=info_text, bg=bg_color, fg="#bdc3c7", font=("Arial", 8))
            lbl_info.pack()
            
            first_seen = str(timedelta(seconds=int(timestamps[0]))) if timestamps else "0:00"
            tk.Label(p_frame, text=f"Inicio: {first_seen}", bg=bg_color, fg="#95a5a6", font=("Arial", 8)).pack()
            
            # Actions
            btn_view = tk.Button(p_frame, text="Ver Imagenes / Guardar",
                      command=lambda c=cluster: self.open_candidate_selection(c),
                      bg="#2980b9", fg="white", font=("Arial", 8, "bold"))
            btn_view.pack(pady=5, fill="x", padx=5)

            # Bind Select Events
            p_frame.bind("<Button-1>", lambda e, cid=cluster["id"]: self.toggle_cluster_selection(cid))
            lbl_img.bind("<Button-1>", lambda e, cid=cluster["id"]: self.toggle_cluster_selection(cid))
            lbl_info.bind("<Button-1>", lambda e, cid=cluster["id"]: self.toggle_cluster_selection(cid))
            
            # Store refs for partial updates
            self.cluster_ui_refs[cluster["id"]] = (p_frame, lbl_info)

    def open_candidate_selection(self, cluster):
        """Opens a window to view all candidate images for a cluster and select multiple."""
        sel_win = tk.Toplevel(self)
        sel_win.title(f"Seleccionar Multiples - Total: {len(cluster['candidates'])}")
        sel_win.geometry("900x650")
        sel_win.config(bg="#2c3e50")
        
        # State
        sel_win.selected_candidates = [] # List of candidate dictionaries
        sel_win.ui_refs = {} # map index to (frame, label)
        
        # Heading
        tk.Label(sel_win, text=f"Cluster ID: {cluster['id'][:8]}...", bg="#2c3e50", fg="#bdc3c7", font=("Arial", 9)).pack(pady=(5,0))
        tk.Label(sel_win, text="Seleccione las mejores capturas (3-10 recomendadas):", bg="#2c3e50", fg="white", font=("Arial", 12)).pack(pady=5)
        
        # Scrollable Canvas
        canvas = tk.Canvas(sel_win, bg="#34495e", highlightthickness=0)
        scrollbar = ttk.Scrollbar(sel_win, orient="vertical", command=canvas.yview)
        
        content = tk.Frame(canvas, bg="#34495e")
        canvas.create_window((0, 0), window=content, anchor="nw")
        
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="top", fill="both", expand=True, padx=10, pady=10)
        scrollbar.pack(side="right", fill="y")
        
        content.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        
        sel_win.image_refs = []
        
        cols = 5
        can_list = cluster["candidates"]
        
        def toggle_selection(idx, cand):
            c_frame, c_lbl = sel_win.ui_refs[idx]
            if cand in sel_win.selected_candidates:
                # Deselect
                sel_win.selected_candidates.remove(cand)
                c_frame.config(bg="#2c3e50", bd=2)
            else:
                # Select
                sel_win.selected_candidates.append(cand)
                c_frame.config(bg="#2ecc71", bd=4)
                
            btn_confirm.config(text=f"Confirmar Selección ({len(sel_win.selected_candidates)})")

        for i, cand in enumerate(can_list):
            row = i // cols
            col = i % cols
            
            # Frame
            c_frame = tk.Frame(content, bg="#2c3e50", bd=2, relief="groove")
            c_frame.grid(row=row, column=col, padx=4, pady=4)
            
            # Image
            cv_img = cand["frame"]
            cv_thumb = cv2.resize(cv_img, (110, 110)) # Slightly bigger
            pil_img = Image.fromarray(cv2.cvtColor(cv_thumb, cv2.COLOR_BGR2RGB))
            tk_img = ImageTk.PhotoImage(pil_img)
            sel_win.image_refs.append(tk_img)
            
            lbl = tk.Label(c_frame, image=tk_img, bg="black", cursor="hand2")
            lbl.pack(padx=2, pady=2)
            
            # Score
            score_txt = f"Calidad: {int(cand['score'])}"
            tk.Label(c_frame, text=score_txt, bg="#2c3e50", fg="#bdc3c7", font=("Arial", 7)).pack()
            
            # Bind Click
            lbl.bind("<Button-1>", lambda e, cur_idx=i, cur_cand=cand: toggle_selection(cur_idx, cur_cand))
            
            sel_win.ui_refs[i] = (c_frame, lbl)

        # Footer Buttons
        btn_frame = tk.Frame(sel_win, bg="#2c3e50")
        btn_frame.pack(fill="x", pady=10, padx=20)
        
        btn_confirm = tk.Button(btn_frame, text="Confirmar Selección (0)", 
                                command=lambda: self._confirm_multiple_selection(sel_win.selected_candidates, cluster['id'], sel_win),
                                bg="#27ae60", fg="white", font=("Arial", 11, "bold"), width=30)
        btn_confirm.pack(side="right")
        
        tk.Button(btn_frame, text="Cancelar", command=sel_win.destroy, bg="#c0392b", fg="white").pack(side="left")


    def _confirm_multiple_selection(self, candidates, cluster_id, window):
        """Saves selected candidates temp files and opens AddPersonModal with list."""
        if not candidates:
            messagebox.showwarning("Aviso", "Por favor seleccione al menos una imagen.")
            return
            
        window.destroy()
        
        try:
            scan_dir = os.path.join(os.getcwd(), "scans")
            if not os.path.exists(scan_dir):
                os.makedirs(scan_dir)
                
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            saved_paths = []
            
            # Counter for context images (limit 3)
            context_saved_count = 0
            
            for i, cand in enumerate(candidates):
                # 1. Save Face Crop (Always)
                filename_crop = f"scan_{cluster_id}_{timestamp}_{i}_crop.jpg"
                filepath_crop = os.path.join(scan_dir, filename_crop)
                cv2.imwrite(filepath_crop, cand["frame"])
                saved_paths.append(filepath_crop)
                
                # 2. Save Full Context (Limit first 3)
                if context_saved_count < 3 and "full_frame_buf" in cand and cand["full_frame_buf"] is not None:
                    try:
                        # Decode from buffer
                        full_img = cv2.imdecode(np.frombuffer(cand["full_frame_buf"], np.uint8), cv2.IMREAD_COLOR)
                        if full_img is not None:
                            filename_full = f"scan_{cluster_id}_{timestamp}_{i}_FULL.jpg"
                            filepath_full = os.path.join(scan_dir, filename_full)
                            cv2.imwrite(filepath_full, full_img)
                            saved_paths.append(filepath_full)
                            context_saved_count += 1
                    except Exception as e:
                        print(f"Error saving full context: {e}")
            
            # Open Modal with LIST
            AddPersonModal(self, image_paths=saved_paths)
            
        except Exception as e:
            messagebox.showerror("Error", f"Fallo al procesar selección: {e}")

    def toggle_cluster_selection(self, cluster_id):
        if cluster_id in self.selected_cluster_ids:
            self.selected_cluster_ids.remove(cluster_id)
            # Update UI to Deselected
            bg_color = "#2c3e50"
            bd_width = 2
        else:
            self.selected_cluster_ids.add(cluster_id)
            # Update UI to Selected
            bg_color = "#27ae60"
            bd_width = 4
            
        # Update specific widget if visible
        if cluster_id in self.cluster_ui_refs:
            frame, lbl_info = self.cluster_ui_refs[cluster_id]
            try:
                frame.config(bg=bg_color, bd=bd_width)
                lbl_info.config(bg=bg_color)
            except Exception:
                pass 

        # Enable/Disable Merge Button
        if len(self.selected_cluster_ids) >= 2:
            self.btn_merge_clusters.config(state="normal")
        else:
            self.btn_merge_clusters.config(state="disabled")

    def merge_selected_clusters(self):
        if len(self.selected_cluster_ids) < 2:
            return

        # 1. Identify selected objects
        to_merge = [c for c in self.clusters_data if c["id"] in self.selected_cluster_ids]
        if len(to_merge) < 2: return
        
        # 2. Create Unified Cluster
        new_id = str(uuid.uuid4())
        
        all_candidates = []
        all_timestamps = []
        total_count = 0
        
        for c in to_merge:
            all_candidates.extend(c["candidates"])
            all_timestamps.extend(c["timestamps"])
            total_count += c["count"]
            
        # Re-sort candidates by score
        all_candidates.sort(key=lambda x: x["score"], reverse=True)
        # Limit total candidates to keep memory sane
        if len(all_candidates) > 50:
            all_candidates = all_candidates[:50]
            
        # Use the best_image from the cluster that had the overall highest score image
        best_cluster = max(to_merge, key=lambda c: c["best_image"]["score"])
        final_best_image = best_cluster["best_image"]
        
        # Concatenate timestamps
        all_timestamps.sort()
        
        new_cluster = {
            "id": new_id,
            "best_image": final_best_image,
            "candidates": all_candidates,
            "count": total_count,
            "timestamps": all_timestamps
        }
        
        # 3. Update Data List
        # Remove old ones
        self.clusters_data = [c for c in self.clusters_data if c["id"] not in self.selected_cluster_ids]
        # Add new one
        self.clusters_data.append(new_cluster)
        
        # Sort again
        self.clusters_data.sort(key=lambda x: x["count"], reverse=True)
        
        # 4. Reset Selection
        self.selected_cluster_ids.clear()
        self.btn_merge_clusters.config(state="disabled")
        
        # 5. Refresh Display
        self._display_analysis_results()
        
        messagebox.showinfo("Éxito", f"Se han unificado {len(to_merge)} grupos en un nuevo perfil.")

    def save_scanned_person(self, cluster):
        # This is strictly the 'auto' save or fallback. 
        # Since we changed the button to open selection, this might be untriggered now
        # unless we want an 'Auto Save Best' button too.
        # Leaving it for compatibility or direct calling.
        self.open_candidate_selection(cluster)
        # self.setup_tracking_tab() # Removed inline method


    def setup_search_tab(self):
        main_frame = self.tab_search

        # --- Mode Selection ---
        self.mode_frame = tk.Frame(main_frame, bg="#2c3e50")
        self.mode_frame.pack(fill="x", pady=5)
        
        ttk.Label(self.mode_frame, text="Modo de Búsqueda:", font=("Arial", 10, "bold")).pack(side="left", padx=5)
        
        self.rb_remote = tk.Radiobutton(self.mode_frame, text="Dispositivo Remoto (NetSDK)", variable=self.search_mode, 
                                      value="remote", command=self.toggle_mode,
                                      bg="#2c3e50", fg="white", selectcolor="#34495e", activebackground="#2c3e50", activeforeground="white")
        self.rb_remote.pack(side="left", padx=10)
        
        self.rb_local = tk.Radiobutton(self.mode_frame, text="Archivo de Video Local", variable=self.search_mode, 
                                     value="local", command=self.toggle_mode,
                                     bg="#2c3e50", fg="white", selectcolor="#34495e", activebackground="#2c3e50", activeforeground="white")
        self.rb_local.pack(side="left", padx=10)

        if not LOCAL_SEARCH_AVAILABLE:
            self.rb_local.config(state="disabled")
            ttk.Label(self.mode_frame, text="(Requiere opencv-python & face_recognition)", foreground="orange").pack(side="left")

        # --- Login Section ---
        self.login_frame = ttk.LabelFrame(main_frame, text="Conexión al Dispositivo")
        self.login_frame.pack(fill="x", pady=5)

        grid_frame = tk.Frame(self.login_frame, bg="#2c3e50")
        grid_frame.pack(fill="x", padx=10, pady=10)

        ttk.Label(grid_frame, text="IP:").grid(row=0, column=0, padx=5, pady=5)
        self.ip_entry = ttk.Entry(grid_frame)
        self.ip_entry.insert(0, "192.168.1.108")
        self.ip_entry.grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(grid_frame, text="Port:").grid(row=0, column=2, padx=5, pady=5)
        self.port_entry = ttk.Entry(grid_frame, width=10)
        self.port_entry.insert(0, "37777")
        self.port_entry.grid(row=0, column=3, padx=5, pady=5)

        ttk.Label(grid_frame, text="Usuario:").grid(row=0, column=4, padx=5, pady=5)
        self.user_entry = ttk.Entry(grid_frame)
        self.user_entry.insert(0, "admin")
        self.user_entry.grid(row=0, column=5, padx=5, pady=5)

        ttk.Label(grid_frame, text="Clave:").grid(row=0, column=6, padx=5, pady=5)
        self.pass_entry = ttk.Entry(grid_frame, show="*")
        self.pass_entry.grid(row=0, column=7, padx=5, pady=5)

        self.login_btn = tk.Button(grid_frame, text="Conectar", command=self.toggle_login, bg="#27ae60", fg="white", font=("Arial", 10, "bold"))
        self.login_btn.grid(row=0, column=8, padx=10, pady=5)

        self.status_lbl = tk.Label(grid_frame, text="Desconectado", fg="red", bg="#2c3e50", font=("Arial", 10, "bold"))
        self.status_lbl.grid(row=0, column=9, padx=10)

        # --- Top Container for Search & Analysis ---
        top_container = tk.Frame(main_frame, bg="#2c3e50")
        top_container.pack(fill="x", pady=10)

        # --- Search Section (Left) ---
        search_frame = ttk.LabelFrame(top_container, text="Parámetros de Búsqueda")
        search_frame.pack(side="left", fill="both", expand=True, padx=(0, 5))

        # Container for split view (Params Left | Image Preview Right)
        search_container = tk.Frame(search_frame, bg="#2c3e50")
        search_container.pack(fill="x", padx=10, pady=10)

        # Left Column: Parameters
        s_grid = tk.Frame(search_container, bg="#2c3e50")
        s_grid.pack(side="left", fill="both", expand=True)



        # Image Selection
        ttk.Label(s_grid, text="Imagen Rostro:").grid(row=0, column=0, sticky="w")
        self.img_path_var = tk.StringVar()
        self.ent_img_path = tk.Entry(s_grid, textvariable=self.img_path_var, width=40)
        self.ent_img_path.grid(row=0, column=1, padx=5)
        self.btn_browse_img = tk.Button(s_grid, text="Examinar...", command=self.browse_image)
        self.btn_browse_img.grid(row=0, column=2, padx=5)

        # Search Mode Selection
        ttk.Label(s_grid, text="Modo Búsqueda:").grid(row=1, column=0, sticky="w")
        self.search_type_var = tk.StringVar(value="reference")
        mode_frame = tk.Frame(s_grid, bg="#2c3e50")
        mode_frame.grid(row=1, column=1, sticky="w", columnspan=2)
        tk.Radiobutton(mode_frame, text="Imagen Ref.", variable=self.search_type_var, value="reference", bg="#2c3e50", fg="white", selectcolor="#2c3e50", command=self.update_ui_for_search_type).pack(side="left")
        tk.Radiobutton(mode_frame, text="Base de Datos (Watchlist)", variable=self.search_type_var, value="database", bg="#2c3e50", fg="white", selectcolor="#2c3e50", command=self.update_ui_for_search_type).pack(side="left")

        # Video Selection (Local Mode)
        self.lbl_video = ttk.Label(s_grid, text="Archivo Video:")
        self.lbl_video.grid(row=2, column=0, sticky="w")
        self.video_path_var = tk.StringVar()
        self.ent_video = tk.Entry(s_grid, textvariable=self.video_path_var, width=40)
        self.ent_video.grid(row=2, column=1, padx=5)
        
        # Video Buttons Frame
        self.vid_btn_frame = tk.Frame(s_grid, bg="#2c3e50")
        self.vid_btn_frame.grid(row=2, column=2, padx=5, sticky="w")
        
        self.btn_video = tk.Button(self.vid_btn_frame, text="Examinar...", command=self.browse_video)
        self.btn_video.pack(side="left", padx=2)
        
        
        self.btn_roi = tk.Button(self.vid_btn_frame, text="Seleccionar Zona", command=self.select_roi, bg="#e67e22", fg="white")
        self.btn_roi.pack(side="left", padx=2)

        # Start/Stop Buttons MOVED to bottom of grid

        
        self.lbl_roi_status = tk.Label(s_grid, text="Zona: Toda la pantalla", bg="#2c3e50", fg="#95a5a6", font=("Arial", 8))
        self.lbl_roi_status.grid(row=3, column=1, sticky="w", padx=5) # Below video entry

        # Zoom Monitor Controls
        self.btn_zoom_roi = tk.Button(self.vid_btn_frame, text="Monitor Zoom", command=self.select_zoom_roi, bg="#8e44ad", fg="white")
        self.btn_zoom_roi.pack(side="left", padx=2)
        
        self.zoom_roi = None
        self.zoom_window = None
        self.lbl_zoom_view = None

        # Video Time Range (Local Mode)
        self.lbl_vid_range = ttk.Label(s_grid, text="Rango Video (MM:SS):")
        self.lbl_vid_range.grid(row=4, column=0, sticky="w")
        
        range_frame = tk.Frame(s_grid, bg="#2c3e50")
        range_frame.grid(row=4, column=1, sticky="w")
        
        self.ent_vid_start = ttk.Entry(range_frame, width=8)
        self.ent_vid_start.insert(0, "00:00")
        self.ent_vid_start.pack(side="left", padx=2)
        
        tk.Label(range_frame, text="-", bg="#2c3e50", fg="white").pack(side="left")
        
        self.ent_vid_end = ttk.Entry(range_frame, width=8)
        self.ent_vid_end.pack(side="left", padx=2)

        self.ent_vid_end = ttk.Entry(range_frame, width=8)
        self.ent_vid_end.pack(side="left", padx=2)

        # High Precision Checkbox (MOVED to Row 5 with Model)
        
        # --- Visual Enhancements Controls ---
        vis_frame = tk.LabelFrame(self.tab_search, text="Mejoras Visuales (Solo Vista)", bg="#2c3e50", fg="white")
        vis_frame.pack(fill="x", padx=10, pady=5)
        
        tk.Label(vis_frame, text="Brillo:", bg="#2c3e50", fg="white").pack(side="left", padx=5)
        self.brightness_var = tk.DoubleVar(value=0)
        tk.Scale(vis_frame, from_=-100, to=100, orient="horizontal", variable=self.brightness_var, bg="#2c3e50", fg="white", length=100, showvalue=0).pack(side="left", padx=5)
        
        tk.Label(vis_frame, text="Contraste:", bg="#2c3e50", fg="white").pack(side="left", padx=5)
        self.contrast_var = tk.DoubleVar(value=1.0)
        tk.Scale(vis_frame, from_=0.5, to=3.0, resolution=0.1, orient="horizontal", variable=self.contrast_var, bg="#2c3e50", fg="white", length=100, showvalue=0).pack(side="left", padx=5)
        
        tk.Button(vis_frame, text="Reset", command=self.reset_visuals, bg="#7f8c8d", fg="white", font=("Arial", 8)).pack(side="left", padx=10)
        # ------------------------------------

        # AI Model Selection (Merged into Row 5)

        # --- Reference Analysis Frame (Right) ---
        self.ref_analysis_frame = ttk.LabelFrame(top_container, text="Análisis de Referencia")
        self.ref_analysis_frame.pack(side="right", fill="both", expand=True, padx=(5, 0))
        
        # Container for images
        self.ref_imgs_container = tk.Frame(self.ref_analysis_frame, bg="#2c3e50")
        self.ref_imgs_container.pack(fill="both", expand=True, padx=5, pady=5)
        
        # Labels for images (Original & Detected)
        self.lbl_ref_original = ttk.Label(self.ref_imgs_container, text="Sin Imagen", background="#2c3e50", foreground="white")
        self.lbl_ref_original.pack(side="left", padx=10, expand=True)
        
        self.lbl_ref_detected = ttk.Label(self.ref_imgs_container, text="Rostro No Detectado", background="#2c3e50", foreground="white")
        self.lbl_ref_detected.pack(side="left", padx=10, expand=True)

        # Time Range (Remote Mode)
        self.lbl_start = ttk.Label(s_grid, text="Inicio (A-M-D H:M:S):")
        self.lbl_start.grid(row=2, column=0, sticky="w", pady=5)
        self.start_time_entry = ttk.Entry(s_grid)
        self.start_time_entry.insert(0, "2024-01-01 00:00:00")
        self.start_time_entry.grid(row=2, column=1, sticky="w", padx=5)

        self.lbl_end = ttk.Label(s_grid, text="Fin (A-M-D H:M:S):")
        self.lbl_end.grid(row=3, column=0, sticky="w", pady=5)
        self.end_time_entry = ttk.Entry(s_grid)
        self.end_time_entry.insert(0, "2024-01-02 23:59:59")
        self.end_time_entry.grid(row=3, column=1, sticky="w", padx=5)

        # Similarity
        ttk.Label(s_grid, text="Similitud (%):").grid(row=5, column=0, sticky="w", pady=5)
        self.sim_scale = tk.Scale(s_grid, from_=1, to=100, orient="horizontal", bg="#2c3e50", fg="white", highlightthickness=0)
        self.sim_scale.set(80)
        self.sim_scale.grid(row=5, column=1, sticky="ew", padx=5)

        # --- Row 5 Col 2: Extras (AI Model + High Precision) ---
        self.extras_frame = tk.Frame(s_grid, bg="#2c3e50")
        self.extras_frame.grid(row=5, column=2, sticky="w", padx=5)

        ttk.Label(self.extras_frame, text="Modelo IA:", background="#2c3e50", foreground="white").pack(side="left", padx=(5,2))
        
        self.model_var = tk.StringVar(value="Default (dlib)")
        models = ["Default (dlib)"]
        if DEEPFACE_AVAILABLE:
            models.extend(["VGG-Face", "Facenet", "Facenet512", "OpenFace", "DeepFace", "DeepID", "ArcFace", "Dlib", "SFace"])
        
        self.cb_model = ttk.Combobox(self.extras_frame, textvariable=self.model_var, values=models, state="readonly", width=15)
        self.cb_model.pack(side="left", padx=2)

        self.high_precision_var = tk.BooleanVar(value=False)
        self.chk_precision = tk.Checkbutton(self.extras_frame, text="Alta Precisión", variable=self.high_precision_var, 
                                            bg="#2c3e50", fg="white", selectcolor="#2c3e50", activebackground="#2c3e50", activeforeground="white")
        self.chk_precision.pack(side="left", padx=10)


        # --- Row 6: Action Buttons (Start/Stop) ---
        self.action_btn_frame = tk.Frame(s_grid, bg="#2c3e50")
        self.action_btn_frame.grid(row=6, column=0, columnspan=3, pady=10)

        self.search_btn = tk.Button(self.action_btn_frame, text="▶ INICIAR BÚSQUEDA", command=self.start_search, 
                                    bg="#2980b9", fg="white", font=("Arial", 10, "bold"), width=20)
        self.search_btn.pack(side="left", padx=10)

        self.stop_btn = tk.Button(self.action_btn_frame, text="⏹ DETENER", command=self.stop_search, 
                                  bg="#c0392b", fg="white", font=("Arial", 10, "bold"), state="disabled", width=15)
        self.stop_btn.pack(side="left", padx=10)

        # Search Buttons Frame
        # Old Search Buttons Frame REMOVED (Buttons moved to Vid Frame)
        


        # --- Video Preview & Match Split ---
        # --- Main Layout Container (Split View) ---
        self.layout_container = tk.PanedWindow(main_frame, orient="horizontal", bg="#2c3e50", sashwidth=5)
        self.layout_container.pack(fill="both", expand=True, pady=5)
        self.layout_container.pack_forget()

        # --- Left Column: Video & Controls ---
        self.left_col_frame = tk.Frame(self.layout_container, bg="#2c3e50")
        self.layout_container.add(self.left_col_frame, minsize=600)

        # Video Preview (Top of Left Col)
        self.preview_frame = tk.Frame(self.left_col_frame, bg="#2c3e50")
        self.preview_frame.pack(side="top", fill="both", expand=True) 
        
        # Label to hold video/image
        self.video_label = tk.Label(self.preview_frame, bg="black")
        self.video_label.pack(expand=True, fill="both")

        # Time Control & Progress (Bottom of Left Col)
        self.control_frame = tk.Frame(self.left_col_frame, bg="#2c3e50")
        self.control_frame.pack(side="bottom", fill="x", pady=5)

        self.lbl_current_time = tk.Label(self.control_frame, text="00:00:00", bg="#2c3e50", fg="white", font=("Consolas", 10))
        self.lbl_current_time.pack(side="left", padx=5)

        self.time_slider = tk.Scale(self.control_frame, from_=0, to=100, orient="horizontal", bg="#2c3e50", fg="white", highlightthickness=0)
        self.time_slider.pack(side="left", fill="x", expand=True, padx=5)
        self.time_slider.bind("<ButtonRelease-1>", self.on_seek) 

        self.lbl_total_time = tk.Label(self.control_frame, text="00:00:00", bg="#2c3e50", fg="white", font=("Consolas", 10))
        self.lbl_total_time.pack(side="right", padx=5)

        # Playback Buttons Frame
        self.playback_btns_frame = tk.Frame(self.control_frame, bg="#2c3e50")
        self.playback_btns_frame.pack(side="bottom", fill="x", pady=2)

        self.btn_mute = tk.Button(self.playback_btns_frame, text="🔊", command=self.toggle_mute, width=3, bg="#95a5a6", fg="white")
        self.btn_mute.pack(side="left", padx=5)

        center_ctrls = tk.Frame(self.playback_btns_frame, bg="#2c3e50")
        center_ctrls.pack(side="left", expand=True)

        self.btn_pause = tk.Button(center_ctrls, text="⏸", command=self.toggle_pause, width=4, bg="#f39c12", fg="white", font=("Arial", 12, "bold"))
        self.btn_pause.pack(side="left", padx=5)

        self.btn_step = tk.Button(center_ctrls, text="⏯", command=self.step_frame, width=4, bg="#3498db", fg="white", state="disabled")
        self.btn_step.pack(side="left", padx=5)

        self.btn_ff = tk.Button(center_ctrls, text="⏩ 1x", command=self.toggle_fast_forward, width=6, bg="#9b59b6", fg="white")
        self.btn_ff.pack(side="left", padx=5)


        # --- Right Column: Match & Logs ---
        self.right_col_frame = tk.Frame(self.layout_container, bg="#2c3e50")
        self.layout_container.add(self.right_col_frame, minsize=300)

        # Match Preview (Top of Right Col)
        self.match_frame = ttk.LabelFrame(self.right_col_frame, text="Última Coincidencia")
        self.match_frame.pack(side="top", fill="x", padx=5, pady=5)
        
        self.lbl_match_img = tk.Label(self.match_frame, text="Esperando coincidencias...", bg="#2c3e50", fg="#bdc3c7")
        self.lbl_match_img.pack(fill="both", expand=True, padx=5, pady=5)
        
        self.lbl_match_info = tk.Label(self.match_frame, text="", bg="#2c3e50", fg="#f1c40f", font=("Arial", 10, "bold"))
        self.lbl_match_info.pack(fill="x", pady=2)

        # Logs (Bottom of Right Col)
        self.log_frame = ttk.LabelFrame(self.right_col_frame, text="Registros del Sistema")
        self.log_frame.pack(side="bottom", fill="both", expand=True, padx=5, pady=5)

        self.log_text = tk.Text(self.log_frame, height=10, bg="#ecf0f1", fg="#2c3e50", font=("Consolas", 9))
        self.log_text.pack(side="left", fill="both", expand=True)
        scrollbar = ttk.Scrollbar(self.log_frame, orient="vertical", command=self.log_text.yview)
        scrollbar.pack(side="right", fill="y")
        self.log_text.config(yscrollcommand=scrollbar.set)







        # Initialize UI state
        self.toggle_mode()



    def log(self, message):
        self.log_text.insert(tk.END, f"[{datetime.now().strftime('%H:%M:%S')}] {message}\n")
        self.log_text.see(tk.END)

    def update_ui_for_search_type(self):
        mode = self.search_type_var.get()
        if mode == "database":
            # Disable Image Selection
            self.img_path_var.set("")
            self.ent_img_path.config(state="disabled")
            self.btn_browse_img.config(state="disabled")
            
            # Only clear if we are NOT coming from "Search Person Action" (which sets ref_encoding)
            # But here we are just toggling UI. If user clicks "Database", we should clear.
            # If user clicked "Search Person", we set ref_encoding externally.
            # Let's assume if user manually clicks radio, they want to clear.
            # But wait, "Search Person" sets mode to "reference" but loads from DB.
            # Actually, "Search Person" sets search_type to "reference" (1:1) but with data from DB.
            # The user request says: "when choosing search person from DB... image options should be blocked".
            # So "Search Person" sets search_type="reference".
            # We need a way to know if we are in "Manual Reference" or "DB Reference".
            pass
        else:
            # Enable Image Selection
            self.ent_img_path.config(state="normal")
            self.btn_browse_img.config(state="normal")
            self.lbl_ref_original.configure(text="Sin Imagen")
            self.lbl_ref_detected.configure(text="Rostro No Detectado")

    def toggle_mode(self):
        mode = self.search_mode.get()
        if mode == "remote":
            # Show Login, Hide Video, Show Dates
            self.login_frame.pack(fill="x", pady=5, after=self.mode_frame) # Try to keep order
            self.lbl_video.grid_remove()
            self.ent_video.grid_remove()
            self.vid_btn_frame.grid_remove()
            self.lbl_vid_range.grid_remove()
            self.ent_vid_start.master.grid_remove() # Hide the range frame
            
            self.lbl_start.grid()
            self.start_time_entry.grid()
            self.lbl_end.grid()
            self.end_time_entry.grid()
            
            self.layout_container.pack_forget()
            # If we want to show logs in Remote mode, we might need a separate log frame or repurpose the right column?
            # User request is focused on "Search Video Playback" adjustments.
            # Assuming Remote Mode just needs dates and maybe logs.
            # Currently we are hiding the whole container which includes logs.
            # Let's re-pack JUST the log frame if needed, or keep it simple.
            # Since Logs are now inside layout_container->right_col, keeping layout_container visible but hiding left_col might work?
            # PanedWindow doesn't easily hide panes.
            # Ideally, we should have Logs outside if they are shared.
            # But user explicitly asked for Logs "below Match frame in same column".
            # For Remote Mode, let's just show a simple Log frame if needed, or keep layout hidden.
            # We'll stick to hiding layout for now as per previous behavior (preview hidden).
            
            # Re-create a simple log frame for Remote Mode if missing?
            # Actually, let's just keep it hidden as typically remote search is a different workflow.
            # Or repack the log_frame temporarily? A bit complex for Tkinter.
            # Let's assume hiding is fine for now unless user complains about missing logs in remote.
        else:
            # Hide Login, Show Video, Hide Dates
            self.login_frame.pack_forget()
            self.lbl_video.grid()
            self.ent_video.grid()
            self.vid_btn_frame.grid()
            self.lbl_vid_range.grid()
            self.ent_vid_start.master.grid()
            
            self.lbl_start.grid_remove()
            self.start_time_entry.grid_remove()
            self.lbl_end.grid_remove()
            self.end_time_entry.grid_remove()
            
            self.layout_container.pack(fill="both", expand=True, pady=5)
            # In Local Mode, layout_container holds everything (Video/Ctrls Left, Match/Logs Right)
            # We don't need to manually pack children as they are added to PanedWindow



    def browse_video(self):
        filenames = filedialog.askopenfilenames(filetypes=[("Archivos de Video", "*.mp4 *.avi *.mkv *.dav *.mov")])
        if filenames:
            self.selected_video_paths = list(filenames)
            if len(filenames) == 1:
                self.video_path_var.set(filenames[0])
            else:
                self.video_path_var.set(f"{len(filenames)} archivos seleccionados")

    def set_status(self, text, color):
        self.status_lbl.config(text=text, fg=color)

    def browse_image(self):
        filename = filedialog.askopenfilename(filetypes=[("Archivos de Imagen", "*.jpg *.jpeg *.png *.bmp")])
        if filename:
            self.img_path_var.set(filename)
            self.ref_encoding = None # Clear any pre-loaded encoding
            self.ref_image_np = None # Clear any pre-loaded image
            # Process and show preview with landmarks
            self.process_reference_image(filename)

    def process_reference_image(self, image_path):
        try:
            # Load image using OpenCV
            img = cv2.imread(image_path)
            if img is None: return
            
            rgb_img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(rgb_img)
            
            # 1. Show Original Thumbnail
            thumb_size = (150, 150)
            orig_thumb = pil_img.copy()
            orig_thumb.thumbnail(thumb_size, Image.LANCZOS)
            tk_orig = ImageTk.PhotoImage(orig_thumb)
            self.lbl_ref_original.configure(image=tk_orig, text="")
            self.lbl_ref_original.image = tk_orig # Keep reference
            
            # 2. Detect Face & Landmarks
            face_locations = face_recognition.face_locations(rgb_img)
            face_landmarks = face_recognition.face_landmarks(rgb_img)
            
            if face_locations:
                # Use the first face
                top, right, bottom, left = face_locations[0]
                landmarks = face_landmarks[0]
                
                # Crop face
                face_crop = pil_img.crop((left, top, right, bottom))
                
                # Create white background standard size
                std_size = (150, 150)
                bg_img = Image.new('RGB', std_size, (255, 255, 255))
                
                # Resize crop keeping aspect ratio
                ratio = min(std_size[0] / face_crop.width, std_size[1] / face_crop.height)
                new_size = (int(face_crop.width * ratio), int(face_crop.height * ratio))
                face_resized = face_crop.resize(new_size, Image.LANCZOS)
                
                # Center paste
                pos = ((std_size[0] - new_size[0]) // 2, (std_size[1] - new_size[1]) // 2)
                bg_img.paste(face_resized, pos)
                
                # Draw Landmarks
                draw = ImageDraw.Draw(bg_img)
                for feature, points in landmarks.items():
                    for (x, y) in points:
                        # Adjust coordinates: relative to crop -> scaled -> centered
                        x_adj = int((x - left) * ratio + pos[0])
                        y_adj = int((y - top) * ratio + pos[1])
                        # Draw red dot
                        r = 2
                        draw.ellipse((x_adj-r, y_adj-r, x_adj+r, y_adj+r), fill="red", outline="red")
                
                tk_face = ImageTk.PhotoImage(bg_img)
                self.lbl_ref_detected.configure(image=tk_face, text="")
                self.lbl_ref_detected.image = tk_face
            else:
                self.lbl_ref_detected.configure(image="", text="Rostro No Detectado")
                
        except Exception as e:
            self.log(f"Error procesando imagen referencia: {e}")

    def select_roi(self):
        video_path = self.video_path_var.get()
        # Handle multiple files: use the first one
        if hasattr(self, "selected_video_paths") and self.selected_video_paths and "archivos seleccionados" in video_path:
             video_path = self.selected_video_paths[0]
        if not os.path.exists(video_path):
            messagebox.showerror("Error", "Seleccione un video válido primero.")
            return

        cap = cv2.VideoCapture(video_path)
        ret, frame = cap.read()
        cap.release()

        if not ret:
            messagebox.showerror("Error", "No se pudo leer el video.")
            return

        # Create ROI Window
        self.roi_win = tk.Toplevel(self)
        self.roi_win.title("Seleccionar Zona de Búsqueda")
        self.roi_win.geometry("800x600")
        
        # Resize frame to fit window if needed (simple scaling)
        h, w = frame.shape[:2]
        scale = min(800/w, 600/h)
        new_w, new_h = int(w * scale), int(h * scale)
        self.roi_scale = scale
        
        resized_frame = cv2.resize(frame, (new_w, new_h))
        self.roi_img_cv = cv2.cvtColor(resized_frame, cv2.COLOR_BGR2RGB)
        self.roi_img_pil = Image.fromarray(self.roi_img_cv)
        self.roi_img_tk = ImageTk.PhotoImage(self.roi_img_pil)
        
        self.roi_canvas = tk.Canvas(self.roi_win, width=new_w, height=new_h, cursor="cross")
        self.roi_canvas.pack()
        self.roi_canvas.create_image(0, 0, anchor="nw", image=self.roi_img_tk)
        
        # Instructions
        tk.Label(self.roi_win, text="Arrastre el mouse para dibujar el recuadro. 'Confirmar' para guardar.", bg="#f1c40f").pack(fill="x")
        
        btn_frame = tk.Frame(self.roi_win)
        btn_frame.pack(pady=5)
        
        # Checkbox for Unified Zoom
        self.var_enable_zoom = tk.BooleanVar(value=False)
        tk.Checkbutton(self.roi_win, text="Activar Monitor de Zoom para esta zona", variable=self.var_enable_zoom, bg="#f1c40f").pack(pady=2)
        
        tk.Button(btn_frame, text="Confirmar", command=self.confirm_roi, bg="#27ae60", fg="white").pack(side="left", padx=5)
        tk.Button(btn_frame, text="Limpiar / Toda la Pantalla", command=self.clear_roi, bg="#e74c3c", fg="white").pack(side="left", padx=5)

        # Mouse Events
        # Store Aspect Ratio
        self.video_aspect_ratio = w / h
        
        # Bind Handlers (Standard Rect)
        self.roi_canvas.bind("<Button-1>", self.start_rect)
        self.roi_canvas.bind("<B1-Motion>", self.draw_rect)
        self.roi_canvas.bind("<ButtonRelease-1>", self.end_rect)
        
        self.rect_start = None
        self.rect_id = None
        self.temp_roi = None

    def start_rect(self, event):
        self.rect_start = (event.x, event.y)
        if self.rect_id:
            self.roi_canvas.delete(self.rect_id)
            self.rect_id = None

    def draw_rect(self, event):
        if self.rect_start:
            x0, y0 = self.rect_start
            x1, y1 = event.x, event.y
            if self.rect_id:
                self.roi_canvas.delete(self.rect_id)
            self.rect_id = self.roi_canvas.create_rectangle(x0, y0, x1, y1, outline="red", width=2)

    def end_rect(self, event):
        if self.rect_start:
            x0, y0 = self.rect_start
            x1, y1 = event.x, event.y
            # Normalize coords
            x = min(x0, x1)
            y = min(y0, y1)
            w = abs(x1 - x0)
            h = abs(y1 - y0)
            
            if w > 10 and h > 10:
                # Scale back to original video size
                orig_x = int(x / self.roi_scale)
                orig_y = int(y / self.roi_scale)
                orig_w = int(w / self.roi_scale)
                orig_h = int(h / self.roi_scale)
                self.temp_roi = (orig_x, orig_y, orig_w, orig_h)
            else:
                self.temp_roi = None

    def confirm_roi(self):
        if self.temp_roi:
            self.roi = self.temp_roi
            self.lbl_roi_status.config(text=f"Zona: Definida ({self.roi[2]}x{self.roi[3]})", fg="#27ae60")
            
            # Unified Zoom Activation
            if self.var_enable_zoom.get():
                self.zoom_roi = self.roi
                self.open_zoom_monitor()
            
            self.roi_win.destroy()
        else:
            messagebox.showwarning("Aviso", "Por favor dibuje un recuadro válido.")

    def clear_roi(self):
        self.roi = None
        self.lbl_roi_status.config(text="Zona: Toda la pantalla", fg="#95a5a6")
        self.roi_win.destroy()

    def select_zoom_roi(self):
        # Re-use the ROI selection logic but for Zoom
        video_path = self.video_path_var.get()
        # Handle multiple files: use the first one
        if hasattr(self, "selected_video_paths") and self.selected_video_paths and "archivos seleccionados" in video_path:
             video_path = self.selected_video_paths[0]
        if not os.path.exists(video_path):
            messagebox.showerror("Error", "Seleccione un video válido primero.")
            return

        cap = cv2.VideoCapture(video_path)
        ret, frame = cap.read()
        cap.release()

        if not ret: return

        self.roi_win = tk.Toplevel(self)
        self.roi_win.title("Seleccionar Zona para Monitor de Zoom")
        self.roi_win.geometry("800x600")
        
        h, w = frame.shape[:2]
        scale = min(800/w, 600/h)
        new_w, new_h = int(w * scale), int(h * scale)
        self.roi_scale = scale
        
        resized_frame = cv2.resize(frame, (new_w, new_h))
        self.roi_img_cv = cv2.cvtColor(resized_frame, cv2.COLOR_BGR2RGB)
        self.roi_img_pil = Image.fromarray(self.roi_img_cv)
        self.roi_img_tk = ImageTk.PhotoImage(self.roi_img_pil)
        
        self.roi_canvas = tk.Canvas(self.roi_win, width=new_w, height=new_h, cursor="cross")
        self.roi_canvas.pack()
        self.roi_canvas.create_image(0, 0, anchor="nw", image=self.roi_img_tk)
        
        tk.Label(self.roi_win, text="Dibuje el recuadro a monitorear con Zoom.", bg="#8e44ad", fg="white").pack(fill="x")
        
        btn_frame = tk.Frame(self.roi_win)
        btn_frame.pack(pady=5)
        tk.Button(btn_frame, text="Confirmar Zoom", command=self.confirm_zoom_roi, bg="#27ae60", fg="white").pack(side="left", padx=5)
        
        self.rect_start = None
        self.rect_id = None
        self.temp_roi = None
        
        # Store Aspect Ratio for Zoom Selection
        self.video_aspect_ratio = w / h
        
        # Bind Zoom Specific Handlers
        self.roi_canvas.bind("<Button-1>", self.start_rect)
        self.roi_canvas.bind("<B1-Motion>", self.draw_rect_zoom)
        self.roi_canvas.bind("<ButtonRelease-1>", self.end_rect_zoom)

    def draw_rect_zoom(self, event):
        if self.rect_start:
            x0, y0 = self.rect_start
            x1 = event.x
            
            # Enforce Aspect Ratio (Height depends on Width)
            current_w = x1 - x0
            current_h = int(current_w / self.video_aspect_ratio)
            y1 = y0 + current_h
            
            if self.rect_id:
                self.roi_canvas.delete(self.rect_id)
            self.rect_id = self.roi_canvas.create_rectangle(x0, y0, x1, y1, outline="magenta", width=2)

    def end_rect_zoom(self, event):
        if self.rect_start:
            x0, y0 = self.rect_start
            x1 = event.x
            
            # Enforce Aspect Ratio
            current_w = x1 - x0
            current_h = int(current_w / self.video_aspect_ratio)
            y1 = y0 + current_h
            
            # Normalize
            x = min(x0, x1)
            y = min(y0, y1)
            w = abs(x1 - x0)
            h = abs(y1 - y0)
            
            if w > 10 and h > 10:
                # Scale back
                orig_x = int(x / self.roi_scale)
                orig_y = int(y / self.roi_scale)
                orig_w = int(w / self.roi_scale)
                orig_h = int(h / self.roi_scale)
                self.temp_roi = (orig_x, orig_y, orig_w, orig_h)
            else:
                self.temp_roi = None

    def confirm_zoom_roi(self):
        if self.temp_roi:
            self.zoom_roi = self.temp_roi
            self.roi_win.destroy()
            self.open_zoom_monitor()
        else:
            messagebox.showwarning("Aviso", "Dibuje un recuadro válido.")

    def reset_visuals(self):
        self.brightness_var.set(0)
        self.contrast_var.set(1.0)

    def update_zoom_monitor(self, frame):
        """Updates the zoom monitor window with the current frame."""
        if self.zoom_roi and self.lbl_zoom_view and self.zoom_window and self.zoom_window.winfo_exists():
            try:
                zx, zy, zw, zh = self.zoom_roi
                # Ensure bounds
                h, w = frame.shape[:2]
                zx = max(0, zx); zy = max(0, zy)
                zw = min(w - zx, zw); zh = min(h - zy, zh)
                
                if zw > 0 and zh > 0:
                    zoom_crop = frame[zy:zy+zh, zx:zx+zw]
                    
                    # Resize to fit window dynamically
                    win_w = self.zoom_window.winfo_width()
                    win_h = self.zoom_window.winfo_height()
                    if win_w > 1 and win_h > 1:
                        zoom_disp = cv2.resize(zoom_crop, (win_w, win_h))
                    else:
                        zoom_disp = cv2.resize(zoom_crop, (400, int(400 * (zh/zw))))
                        
                    # --- APPLY VISUAL ENHANCEMENTS (Zoom Only) ---
                    zoom_disp = self.apply_visual_enhancements(zoom_disp)
                    # ---------------------------------------------
                        
                    z_img = Image.fromarray(cv2.cvtColor(zoom_disp, cv2.COLOR_BGR2RGB))
                    z_imgtk = ImageTk.PhotoImage(image=z_img)
                    self.after(0, lambda i=z_imgtk: self.lbl_zoom_view.configure(image=i) if self.lbl_zoom_view else None)
                    self.zoom_ref = z_imgtk # Keep ref
            except Exception as e:
                pass

    def apply_visual_enhancements(self, frame):
        # Apply Brightness and Contrast ONLY for display
        # alpha = contrast (1.0-3.0), beta = brightness (-100 to 100)
        try:
            alpha = self.contrast_var.get()
            beta = self.brightness_var.get()
            # Optimization: only apply if changed from defaults
            if alpha == 1.0 and beta == 0:
                return frame
            return cv2.convertScaleAbs(frame, alpha=alpha, beta=beta)
        except:
            return frame



    def open_zoom_monitor(self):
        if self.zoom_window is None or not self.zoom_window.winfo_exists():
            self.zoom_window = tk.Toplevel(self)
            self.zoom_window.title("Monitor de Zoom")
            
            # Calculate Aspect Ratio based on zoom_roi
            w, h = 400, 400 # Default
            if self.zoom_roi:
                _, _, zw, zh = self.zoom_roi
                if zw > 0 and zh > 0:
                    aspect = zw / zh
                    # Base width 400
                    w = 400
                    h = int(w / aspect)
            
            self.zoom_window.geometry(f"{w}x{h}")
            self.lbl_zoom_view = tk.Label(self.zoom_window, bg="black")
            self.lbl_zoom_view.pack(fill="both", expand=True)
            
            # Reset on close
            def on_close():
                self.zoom_window.destroy()
                self.zoom_window = None
                self.lbl_zoom_view = None
            self.zoom_window.protocol("WM_DELETE_WINDOW", on_close)

    def toggle_login(self):
        if self.login_id == 0:
            # Login
            ip = self.ip_entry.get()
            port = int(self.port_entry.get())
            user = self.user_entry.get()
            pwd = self.pass_entry.get()

            in_param = NET_IN_LOGIN_WITH_HIGH_LEVEL_SECURITY()
            in_param.dwSize = sizeof(in_param)
            in_param.szIP = ip.encode()
            in_param.nPort = port
            in_param.szUserName = user.encode()
            in_param.szPassword = pwd.encode()

            out_param = NET_OUT_LOGIN_WITH_HIGH_LEVEL_SECURITY()
            out_param.dwSize = sizeof(out_param)

            self.log(f"Connecting to {ip}...")
            l_id = netsdk.CLIENT_LoginWithHighLevelSecurity(byref(in_param), byref(out_param))
            
            if l_id != 0:
                self.login_id = l_id
                self.set_status("Conectado", "#2ecc71")
                self.login_btn.config(text="Desconectar", bg="#c0392b")
                self.log("¡Login Exitoso!")
            else:
                err = netsdk.CLIENT_GetLastError()
                self.log(f"Fallo Login. Código Error: {err}")
                messagebox.showerror("Error Login", f"Fallo al conectar. Código error: {err}")
        else:
            # Logout
            netsdk.CLIENT_Logout(self.login_id)
            self.login_id = 0
            self.set_status("Desconectado", "red")
            self.login_btn.config(text="Conectar", bg="#27ae60")
            self.log("Desconectado.")

    def parse_time(self, time_str):
        try:
            dt = datetime.strptime(time_str, "%Y-%m-%d %H:%M:%S")
            return NET_TIME(dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second)
        except ValueError:
            return None

    def parse_dav_filename(self, filename):
        """
        Parses DAV filename to extract start and end datetime.
        Format: Cut0_YYYYMMDDHHMMSS_YYYYMMDDHHMMSS.dav
        Returns: (start_dt, end_dt) or (None, None)
        """
        try:
            basename = os.path.basename(filename)
            # Remove extension
            name_without_ext = os.path.splitext(basename)[0]
            parts = name_without_ext.split('_')
            
            if len(parts) >= 3:
                start_str = parts[-2]
                end_str = parts[-1]
                
                # Check length to ensure it matches YYYYMMDDHHMMSS (14 chars)
                if len(start_str) == 14 and len(end_str) == 14:
                    start_dt = datetime.strptime(start_str, "%Y%m%d%H%M%S")
                    end_dt = datetime.strptime(end_str, "%Y%m%d%H%M%S")
                    return start_dt, end_dt
            return None, None
        except Exception as e:
            print(f"Error parsing DAV filename: {e}")
            return None, None

    def stop_search(self):
        if self.is_searching:
            self.is_searching = False # Signal loop to stop
            self.stop_event.set()
            self.log("Deteniendo búsqueda...")
            self.stop_btn.config(state="disabled")
            # Force UI reset after a short delay to ensure buttons are re-enabled
            # even if the thread takes a moment to finish the current frame
            self.after(1000, self.reset_ui_after_search)

    def start_search(self):
        mode = self.search_mode.get()
        img_path = self.img_path_var.get()
        search_type = self.search_type_var.get()
        
        if search_type == "reference":
            # If we have a pre-loaded encoding (from DB), we don't need the file
            if self.ref_encoding is None and not os.path.exists(img_path):
                messagebox.showerror("Error", "Archivo de imagen no encontrado.")
                return

        if mode == "remote":
            if self.login_id == 0:
                messagebox.showwarning("Advertencia", "Por favor inicie sesión primero.")
                return

            start_t = self.parse_time(self.start_time_entry.get())
            end_t = self.parse_time(self.end_time_entry.get())
            
            if not start_t or not end_t:
                messagebox.showerror("Error", "Formato de fecha inválido. Use AAAA-MM-DD HH:MM:SS")
                return

            # Run search in thread to not freeze GUI
            self.stop_event.clear()
            self.is_searching = True
            self.search_id = uuid.uuid4() # Generate new ID
            self.search_btn.config(state="disabled")
            self.stop_btn.config(state="normal")
            threading.Thread(target=self._search_thread, args=(img_path, start_t, end_t, self.search_id)).start()
        
        elif mode == "local":
            video_input = self.video_path_var.get()
            video_paths = []
            
            if hasattr(self, "selected_video_paths") and self.selected_video_paths and "archivos seleccionados" in video_input:
                video_paths = self.selected_video_paths
            else:
                if video_input:
                    video_paths = [video_input]
            
            if not video_paths or not os.path.exists(video_paths[0]):
                messagebox.showerror("Error", "Archivo de video no encontrado.")
                return
            
            self.stop_event.clear()
            self.is_searching = True
            self.search_id = uuid.uuid4() # Generate new ID
            self.search_btn.config(state="disabled")
            self.stop_btn.config(state="normal")
            threading.Thread(target=self._search_local_thread, args=(img_path, video_paths, search_type, self.search_id)).start()

    def parse_seconds(self, time_str):
        if not time_str: return 0
        try:
            parts = list(map(int, time_str.strip().split(':')))
            if len(parts) == 3: # HH:MM:SS
                return parts[0]*3600 + parts[1]*60 + parts[2]
            elif len(parts) == 2: # MM:SS
                return parts[0]*60 + parts[1]
            elif len(parts) == 1: # SS
                return parts[0]
            else:
                return 0
        except:
            return 0

    def _update_video_label(self, img):
        if not self.winfo_exists(): return
        self.video_label.config(image=img)
        self.video_label.image = img

    def _update_time_ui(self, current_sec, time_str):
        if not self.winfo_exists(): return
        self.time_slider.set(current_sec)
        self.lbl_current_time.config(text=time_str)



    def update_match_preview(self, img_tk, timestamp):
        if not self.winfo_exists(): return
        self.lbl_match_img.configure(image=img_tk, text="")
        self.lbl_match_img.image = img_tk # Keep ref
        self.lbl_match_info.configure(text=f"Detectado en: {timestamp}")


    def _search_thread(self, img_path, start_t, end_t, my_search_id):
        self.log("Iniciando búsqueda...")
        
        with open(img_path, "rb") as f:
            img_data = f.read()
        
        img_buffer = create_string_buffer(img_data, len(img_data))

        in_param = NET_IN_STARTFIND_FACERECONGNITION()
        in_param.dwSize = sizeof(in_param)
        in_param.nChannelID = 0 # Default channel
        in_param.pBuffer = cast(img_buffer, c_void_p)
        in_param.nBufferLen = len(img_data)

        in_param.stFilterInfo.dwSize = sizeof(NET_FACERECOGNITION_FILTER_INFO)
        in_param.stFilterInfo.stStartTime = start_t
        in_param.stFilterInfo.stEndTime = end_t
        in_param.stFilterInfo.nChannelID = 0

        in_param.stMatchOptions.dwSize = sizeof(NET_FACERECOGNITION_MATCH_OPTIONS)
        in_param.stMatchOptions.nSimilarity = self.sim_scale.get()

        out_param = NET_OUT_STARTFIND_FACERECONGNITION()
        out_param.dwSize = sizeof(out_param)

        ret = netsdk.CLIENT_StartFindFaceRecognition(self.login_id, byref(in_param), byref(out_param), 5000)
        
        if ret:
            self.log(f"Búsqueda iniciada. Handle: {out_param.lFindHandle}")
            self.log(f"Total Coincidencias Encontradas: {out_param.nTotalCount}")
            
            # Here we would implement the DoFind loop to get results
            # For now, just stop
            netsdk.CLIENT_StopFindFaceRecognition(out_param.lFindHandle)
            self.log("Búsqueda finalizada.")
        else:
            self.log(f"Fallo al iniciar búsqueda. Error: {err}")
        
        self.is_searching = False
        self.after(0, self.reset_ui_after_search)

    def reset_ui_after_search(self):
        if not self.winfo_exists(): return
        self.search_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        
        # Re-enable image inputs if we are in reference mode
        if self.search_type_var.get() == "reference":
            self.ent_img_path.config(state="normal")
            self.btn_browse_img.config(state="normal")

    def save_match(self, session_id, session_dir, frame, face_location, timestamp, similarity, person_name=None):
        try:
            top, right, bottom, left = face_location
            ts_str = str(timedelta(seconds=int(timestamp)))
            
            # 1. Save Image to Disk
            filename = f"evidencia_{int(timestamp*1000)}.jpg"
            filepath = os.path.join(session_dir, filename)
            cv2.imwrite(filepath, frame)
            
            # 2. Calculate Hash
            file_hash = security_utils.calculate_file_hash(filepath)
            
            # 3. Save to DB
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Thumbnail
            _, buffer = cv2.imencode('.jpg', cv2.resize(frame, (320, 240)))
            thumb_blob = buffer.tobytes()
            
            # Convert face_location tuple to string "top,right,bottom,left"
            face_box_str = ",".join(map(str, face_location))
            
            cursor.execute("INSERT INTO coincidencias (sesion_id, timestamp_video, similitud, frame_captura, ruta_imagen_evidencia, hash_sha256, face_box, nombre_persona_detectada) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                           (session_id, ts_str, float(similarity), thumb_blob, filepath, file_hash, face_box_str, person_name))
            conn.commit()
            conn.close()

            # Update UI Preview (Thread-safe call)
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img_pil = Image.fromarray(frame_rgb)
            img_pil.thumbnail((300, 200))
            img_tk = ImageTk.PhotoImage(img_pil)
            
            self.after(0, lambda i=img_tk, t=ts_str: self.update_match_preview(i, t))
            
        except Exception as e:
            print(f"Error saving match: {e}")

    def toggle_pause(self):
        self.paused = not self.paused
        if self.paused:
            self.btn_pause.config(text="▶", bg="#27ae60") # Play icon
            self.btn_step.config(state="normal")
            self.log("Video Pausado.")
        else:
            self.btn_pause.config(text="⏸", bg="#f39c12") # Pause icon
            self.btn_step.config(state="disabled")
            self.log("Video Reanudado.")

    def step_frame(self):
        if self.paused:
            self.step_once = True

    def toggle_fast_forward(self):
        speeds = [1.0, 2.0, 4.0, 8.0, 16.0]
        try:
            current_idx = speeds.index(self.playback_speed)
            next_idx = (current_idx + 1) % len(speeds)
            self.playback_speed = speeds[next_idx]
        except ValueError:
            self.playback_speed = 1.0
        
        self.btn_ff.config(text=f"⏩ {int(self.playback_speed)}x")
        self.log(f"Velocidad de reproducción: {self.playback_speed}x")

    def toggle_mute(self):
        self.is_muted = not self.is_muted
        if self.is_muted:
            self.btn_mute.config(text="🔇", bg="#c0392b")
        else:
            self.btn_mute.config(text="🔊", bg="#95a5a6")

    def on_seek(self, event):
        # Event gives x coordinate, but we want the value from the scale
        try:
            val = self.time_slider.get()
            self.seek_request = float(val)
            self.log(f"Saltando a: {timedelta(seconds=int(val))}")
        except Exception as e:
            print(f"Seek error: {e}")

    def _search_local_thread(self, img_path, video_paths, search_mode, my_search_id):
        self.log("Iniciando búsqueda en video local...")
        
        # ... (rest of init code) ...

        # Process frames
        
        # 1. Load Reference / Database
        ref_encoding = None
        known_face_encodings = []
        known_face_names = []
        
        if search_mode == "reference":
            # Check if we already have a pre-loaded encoding (from DB search)
            if self.ref_encoding is not None:
                ref_encoding = self.ref_encoding
                self.log("Usando referencia cargada desde Base de Datos.")
            else:
                try:
                    ref_image = face_recognition.load_image_file(img_path)
                    ref_encodings = face_recognition.face_encodings(ref_image)
                    if not ref_encodings:
                        self.log("ERROR: No se encontró rostro en la imagen de referencia.")
                        return
                    ref_encoding = ref_encodings[0]
                except Exception as e:
                    self.log(f"Error procesando imagen referencia: {e}")
                    return
        elif search_mode == "database":
            self.log("Cargando Base de Datos de rostros...")
            try:
                conn = sqlite3.connect(DB_PATH)
                cursor = conn.cursor()
                cursor.execute("SELECT p.nombre, i.codificacion FROM personas p JOIN imagenes_persona i ON p.id = i.persona_id")
                rows = cursor.fetchall()
                for name, blob in rows:
                    if blob:
                        encoding = np.frombuffer(blob, dtype=np.float64)
                        known_face_encodings.append(encoding)
                        known_face_names.append(name)
                conn.close()
                self.log(f"Cargados {len(known_face_encodings)} rostros de la BD.")
            except Exception as e:
                self.log(f"Error cargando BD: {e}")
                return

        # 2. Create Session in DB and Directory
        session_id = None
        session_dir = None
        conn = None
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            start_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            # Create a summary of video paths for the DB
            if len(video_paths) == 1:
                video_summary = video_paths[0]
            else:
                video_summary = f"Lote de {len(video_paths)} videos: {os.path.basename(video_paths[0])}..."
                
            cursor.execute("INSERT INTO sesiones_busqueda (fecha_inicio, tipo, objetivo, configuracion) VALUES (?, ?, ?, ?)",
                           (start_time, "VIDEO_LOCAL", video_summary, "Default"))
            session_id = cursor.lastrowid
            conn.commit()
            
            # Create Directory
            session_dir = security_utils.create_session_directory(session_id=session_id)
            self.log(f"Directorio de resguardo creado: {session_dir}")
            
        except Exception as e:
            self.log(f"Error creando sesión/directorio: {e}")
        finally:
            if conn: conn.close()

        matches_found = 0
        # --- ITERATE OVER VIDEOS ---
        for v_idx, video_path in enumerate(video_paths):
            if not self.is_searching or self.search_id != my_search_id:
                break
                
            self.log(f"--- Procesando Video {v_idx+1}/{len(video_paths)}: {os.path.basename(video_path)} ---")

            cap = cv2.VideoCapture(video_path)
            if not cap.isOpened():
                self.log(f"Error al abrir el video: {video_path}")
                continue
    
            fps = cap.get(cv2.CAP_PROP_FPS)
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            duration_sec = total_frames / fps if fps > 0 else 0
            
            # Parse DAV filename for absolute time
            dav_start_dt, dav_end_dt = self.parse_dav_filename(video_path)
            if dav_start_dt:
                self.log(f"Video DAV detectado. Inicio: {dav_start_dt}")
            
            # Update Slider Range & Total Time Label
            self.time_slider.config(to=duration_sec)
            self.lbl_total_time.config(text=str(timedelta(seconds=int(duration_sec))))
    
            frame_count = 0
            self.last_frame = None # Store last valid frame for pause updates
            self.last_detection_time = 0 # Adaptive Speed Cooldown
            
            # Process frames
            while self.is_searching and self.search_id == my_search_id:
                # --- Playback Control Logic ---
                
                # 1. Handle Seek
                if self.seek_request is not None:
                    target_sec = self.seek_request
                    target_frame = int(target_sec * fps)
                    cap.set(cv2.CAP_PROP_POS_FRAMES, target_frame)
                    frame_count = target_frame
                    self.seek_request = None
                    # If paused, read one frame to update view then stay paused
                    if self.paused:
                        ret, frame = cap.read()
                        if ret:
                            # Update view logic (simplified copy from below)
                            try:
                                h, w = frame.shape[:2]
                                aspect_ratio = w / h
                                target_w, target_h = 320, 240
                                if w > h: new_w = target_w; new_h = int(target_w / aspect_ratio)
                                else: new_h = target_h; new_w = int(target_h * aspect_ratio)
                                display_frame = cv2.resize(frame, (new_w, new_h))
                                img = Image.fromarray(cv2.cvtColor(display_frame, cv2.COLOR_BGR2RGB))
                                imgtk = ImageTk.PhotoImage(image=img)
                                self.after(0, lambda: self._update_video_label(imgtk))
                            except: pass
                        continue
    
                # 2. Handle Pause
                if self.paused:
                    if self.step_once:
                        self.step_once = False
                        # Proceed to read ONE frame
                    else:
                        # If paused, try to update Zoom Monitor with last frame (in case user changes visual settings or opens zoom)
                        if self.last_frame is not None:
                             self.update_zoom_monitor(self.last_frame)
                        
                        time.sleep(0.1)
                        continue
    
                # 3. Handle Speed (Skip frames)
                # Adaptive Speed Logic
                current_effective_speed = self.playback_speed
                
                # Check for detection cooldown
                time_since_detection = time.time() - self.last_detection_time
                if time_since_detection < 2.0:
                    # Force speed to max 2x if we are in "detection mode"
                    # User asked: "baje a 2 x" -> If speed is > 2, set to 2. If it's 1, leave at 1?
                    # Let's cap at 2.0. If user is at 1.0, 2.0 is faster? 
                    # Usually "slow down" means cap processing speed. 
                    # But here the mechanism is skipping frames.
                    # 1x = 0 skips. 16x = 15 skips.
                    # If we force 2x, we skip 1 frame.
                    # If user was at 1x, we shouldn't speed up to 2x?
                    # "baje a 2x" -> Lower to 2x. So if speed > 2.0, make it 2.0.
                     if current_effective_speed > 2.0:
                        current_effective_speed = 2.0
                        
                skip_count = int(current_effective_speed) - 1
                for _ in range(skip_count):
                    cap.read() # Discard
                    frame_count += 1
                
                # Read the actual frame to process
                ret, frame = cap.read()
                if not ret:
                    break
                
                frame_count += 1
                self.last_frame = frame.copy() # Save for pause mode
                
                # Resize for speed
                scale_factor = 0.5
                
                # --- ROI LOGIC START ---
                process_frame = frame
                roi_offset_x = 0
                roi_offset_y = 0
                
                if self.roi:
                    rx, ry, rw, rh = self.roi
                    # Ensure bounds
                    h, w = frame.shape[:2]
                    rx = max(0, rx); ry = max(0, ry)
                    rw = min(w - rx, rw); rh = min(h - ry, rh)
                    
                    if rw > 0 and rh > 0:
                        process_frame = frame[ry:ry+rh, rx:rx+rw]
                        roi_offset_x = rx
                        roi_offset_y = ry
                # -----------------------
    
                small_frame = cv2.resize(process_frame, (0, 0), fx=scale_factor, fy=scale_factor)
                rgb_small_frame = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)
                
                # Detect Faces
                face_locations = face_recognition.face_locations(rgb_small_frame)
                face_encodings = face_recognition.face_encodings(rgb_small_frame, face_locations)
                
                match_found_in_frame = False
                matched_names_in_frame = []

                for (top, right, bottom, left), face_encoding in zip(face_locations, face_encodings):
                    # Scale back up for display RELATIVE TO PROCESS FRAME
                    rel_top = int(top / scale_factor)
                    rel_right = int(right / scale_factor)
                    rel_bottom = int(bottom / scale_factor)
                    rel_left = int(left / scale_factor)
                    
                    # Add ROI Offset to get GLOBAL coordinates (for drawing on original frame)
                    disp_top = rel_top + roi_offset_y
                    disp_right = rel_right + roi_offset_x
                    disp_bottom = rel_bottom + roi_offset_y
                    disp_left = rel_left + roi_offset_x
                    
                    name = "Desconocido"
                    color = (0, 255, 255) # Yellow
                    match_found = False
                    similarity = 0.0
    
                    if search_mode == "reference" and ref_encoding is not None:
                        # Compare with reference
                        # Adjust tolerance mapping: 80% sim -> ~0.45 tolerance (Strict but working)
                        # Formula: tolerance = 0.9 - (sim_scale / 100 * 0.6)
                        # 100% -> 0.3 (Very Strict)
                        # 80% -> 0.42 (Strict)
                        # 50% -> 0.6 (Standard)
                        # 0% -> 0.9 (Loose)
                        tol = 0.9 - (self.sim_scale.get() / 100.0 * 0.6)
                        
                        # Calculate distance first for debugging
                        dist = face_recognition.face_distance([ref_encoding], face_encoding)[0]
                        # print(f"DEBUG: Dist: {dist:.4f} | Tol: {tol:.4f}") # Uncomment for verbose debug
                        
                        if dist <= tol:
                            match_found = True
                            name = os.path.basename(img_path)
                            similarity = 1.0 - dist
    
                    elif search_mode == "database" and known_face_encodings:
                        # Compare with DB
                        tol = 0.9 - (self.sim_scale.get() / 100.0 * 0.6)
                        face_distances = face_recognition.face_distance(known_face_encodings, face_encoding)
                        best_match_index = np.argmin(face_distances)
                        dist = face_distances[best_match_index]
                        
                        if dist <= tol:
                            name = known_face_names[best_match_index]
                            match_found = True
                            similarity = 1.0 - dist
                    
                    # Draw Box (ALWAYS)
                    if match_found:
                        color = (0, 255, 0) # Green
                        match_found_in_frame = True
                        matched_names_in_frame.append(name)
                    
                    # Draw on frame BEFORE saving
                    cv2.rectangle(frame, (disp_left, disp_top), (disp_right, disp_bottom), color, 2)
                    cv2.putText(frame, name, (disp_left, disp_top - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
    
                    # Save Match (Now frame has the box)
                    if match_found and session_id:
                        self.save_match(session_id, session_dir, frame, (disp_top, disp_right, disp_bottom, disp_left), 
                                      frame_count/fps, similarity, person_name=name)

                # Update Detection Time if matches found
                if match_found_in_frame:
                    self.last_detection_time = time.time()
                
                # --- HANDLE UNRECOGNIZED FACES ---
                if not match_found_in_frame and len(face_locations) > 0:
                    # If there are faces but NO match found, we save them as "Unknown"
                    if session_id and session_dir:
                        try:
                            timestamp = frame_count / fps if fps > 0 else 0
                            ts_str = str(timedelta(seconds=int(timestamp)))
                            
                            # 1. Save Full Frame
                            filename_full = f"unknown_full_{int(timestamp*1000)}.jpg"
                            filepath_full = os.path.join(session_dir, "Desconocidos", "Full", filename_full)
                            cv2.imwrite(filepath_full, frame)
                            hash_full = security_utils.calculate_file_hash(filepath_full)
                            
                            # 2. Save Face Crops (for all faces in frame)
                            for i, (top, right, bottom, left) in enumerate(face_locations):
                                # Scale back up
                                disp_top = int(top / scale_factor)
                                disp_right = int(right / scale_factor)
                                disp_bottom = int(bottom / scale_factor)
                                disp_left = int(left / scale_factor)
                                
                                # Ensure bounds
                                h, w = frame.shape[:2]
                                disp_top = max(0, disp_top); disp_left = max(0, disp_left)
                                disp_bottom = min(h, disp_bottom); disp_right = min(w, disp_right)
                                
                                face_crop = frame[disp_top:disp_bottom, disp_left:disp_right]
                                if face_crop.size == 0: continue
                                
                                filename_crop = f"unknown_crop_{int(timestamp*1000)}_{i}.jpg"
                                filepath_crop = os.path.join(session_dir, "Desconocidos", "Crops", filename_crop)
                                cv2.imwrite(filepath_crop, face_crop)
                                hash_crop = security_utils.calculate_file_hash(filepath_crop)
                                
                                # 3. Save to DB
                                conn = sqlite3.connect(DB_PATH)
                                cursor = conn.cursor()
                                cursor.execute("INSERT INTO rostros_desconocidos (sesion_id, timestamp_video, ruta_full_frame, ruta_face_crop, hash_full, hash_face) VALUES (?, ?, ?, ?, ?, ?)",
                                               (session_id, ts_str, filepath_full, filepath_crop, hash_full, hash_crop))
                                conn.commit()
                                conn.close()
                                
                        except Exception as e:
                            print(f"Error saving unknown face: {e}")
                # ---------------------------------
    
                if match_found_in_frame:
                    matches_found += 1
                    timestamp = frame_count / fps if fps > 0 else 0
                    ts_str = str(timedelta(seconds=int(timestamp)))
                    names_str = ", ".join(set(matched_names_in_frame))
                    self.log(f"COINCIDENCIA ENCONTRADA: {names_str} en {ts_str} (Frame {frame_count})")
                    
                    # Play sound (Check Mute)
                    if not self.is_muted:
                        current_time = time.time()
                        if not hasattr(self, 'last_sound_time') or (current_time - self.last_sound_time > 2.0):
                            if os.path.exists(MATCH_SOUND_PATH):
                                try:
                                    winsound.PlaySound(MATCH_SOUND_PATH, winsound.SND_FILENAME | winsound.SND_ASYNC)
                                    self.last_sound_time = current_time
                                except Exception as e:
                                    print(f"Error playing sound: {e}")
                            else:
                                # Optional: Play system beep if file missing
                                # winsound.MessageBeep()
                                pass
    
                # --- DRAW ROI ON FRAME ---
                if self.roi:
                    rx, ry, rw, rh = self.roi
                    # Draw "French Blue" Box (BGR: 187, 114, 0)
                    cv2.rectangle(frame, (rx, ry), (rx+rw, ry+rh), (187, 114, 0), 5)
                    cv2.putText(frame, "Zona Busqueda", (rx, ry-10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (187, 114, 0), 2)
                # -------------------------
    
                # Update Video Preview
                try:
                    # Maintain aspect ratio
                    h, w = frame.shape[:2]
                    aspect_ratio = w / h
                    target_w, target_h = 320, 240
                    
                    if w > h:
                        new_w = target_w
                        new_h = int(target_w / aspect_ratio)
                    else:
                        new_h = target_h
                        new_w = int(target_h * aspect_ratio)
                        
                    display_frame = cv2.resize(frame, (new_w, new_h))
                    
                    # --- APPLY VISUAL ENHANCEMENTS (Display Only) ---
                    display_frame = self.apply_visual_enhancements(display_frame)
                    # ------------------------------------------------
                    
                    img = Image.fromarray(cv2.cvtColor(display_frame, cv2.COLOR_BGR2RGB))
                    imgtk = ImageTk.PhotoImage(image=img)
                    self.after(0, lambda: self._update_video_label(imgtk))
                    self.video_img_ref = imgtk 
                except Exception as e:
                    pass
                
                # --- UPDATE ZOOM MONITOR ---
                self.update_zoom_monitor(frame)
                # ---------------------------
                
                # Update Progress & Time
                current_sec = frame_count / fps if fps > 0 else 0
                
                # Calculate Absolute Time
                if dav_start_dt:
                    current_abs_time = dav_start_dt + timedelta(seconds=current_sec)
                    time_str = current_abs_time.strftime("%H:%M:%S")
                else:
                    time_str = str(timedelta(seconds=int(current_sec)))
                
                # Update UI (Thread-safe)
                self.after(0, lambda v=current_sec, t=time_str: self._update_time_ui(v, t))
            
            cap.release()
        self.log(f"Búsqueda finalizada. Coincidencias encontradas: {matches_found}")
        self.after(0, self.reset_ui_after_search)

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
            
            self.tree_matches.insert("", "end", values=(ts, name_str, f"{sim*100:.1f}%", filename, box_str, integrity_msg), iid=mid)
            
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

class AddPersonModal(tk.Toplevel):
    def __init__(self, parent, image_path=None, image_paths=None):
        super().__init__(parent)
        self.title("Añadir Persona")
        self.geometry("600x650")
        self.configure(bg="#2c3e50")
        self.parent = parent
        
        # Handle single vs multiple paths
        self.image_paths = []
        if image_paths:
            self.image_paths = image_paths
        elif image_path:
            self.image_paths = [image_path]
            
        self.processed_data = [] # List of dicts: {'path':, 'encoding':, 'landmarks':, 'blob':, 'age':}
        self.detected_age_sum = 0
        self.detected_count = 0
        
        self.create_widgets()
        
        if self.image_paths:
            # Auto-load batch
            self.after(500, lambda: threading.Thread(target=self.process_batch, args=(self.image_paths,)).start())

    def create_widgets(self):
        # Header
        tk.Label(self, text=f"Añadir Persona ({len(self.image_paths)} imágenes seleccionadas)", 
                 bg="#2c3e50", fg="white", font=("Arial", 12, "bold")).pack(pady=10)

        # Form
        form_frame = tk.Frame(self, bg="#2c3e50")
        form_frame.pack(fill="x", padx=20, pady=5)

        tk.Label(form_frame, text="Nombre:", bg="#2c3e50", fg="white").grid(row=0, column=0, sticky="w", pady=5)
        self.ent_name = tk.Entry(form_frame, width=30)
        self.ent_name.grid(row=0, column=1, pady=5)

        tk.Label(form_frame, text="Género:", bg="#2c3e50", fg="white").grid(row=1, column=0, sticky="w", pady=5)
        self.var_gender = tk.StringVar(value="Masculino")
        ttk.Combobox(form_frame, textvariable=self.var_gender, values=["Masculino", "Femenino"], state="readonly").grid(row=1, column=1, pady=5)

        tk.Label(form_frame, text="Edad:", bg="#2c3e50", fg="white").grid(row=2, column=0, sticky="w", pady=5)
        self.var_age = tk.IntVar(value=25)
        tk.Spinbox(form_frame, from_=1, to=120, textvariable=self.var_age, width=10).grid(row=2, column=1, pady=5, sticky="w")
        self.lbl_age_hint = tk.Label(form_frame, text="(Auto)", bg="#2c3e50", fg="#f1c40f", font=("Arial", 8))
        self.lbl_age_hint.grid(row=2, column=2, padx=5)

        # Image Upload (Manual Add)
        tk.Button(self, text="Cargar Foto Extra", command=self.load_image, bg="#3498db", fg="white").pack(pady=5)
        
        # Progress
        self.lbl_status = tk.Label(self, text="Esperando...", bg="#2c3e50", fg="#bdc3c7")
        self.lbl_status.pack()
        self.progress = ttk.Progressbar(self, orient="horizontal", length=400, mode="determinate")
        self.progress.pack(pady=5)
        
        # Split View Container for ONE Preview (Latest)
        self.preview_container = tk.Frame(self, bg="#2c3e50")
        self.preview_container.pack(fill="both", expand=True, padx=10)
        
        # Left: Original
        self.frame_orig = tk.Frame(self.preview_container, bg="#2c3e50")
        self.frame_orig.pack(side="left", expand=True, fill="both", padx=5)
        tk.Label(self.frame_orig, text="Última Procesada", bg="#2c3e50", fg="#bdc3c7").pack()
        self.lbl_original = tk.Label(self.frame_orig, text="Sin Imagen", bg="#34495e", fg="white", width=20, height=10)
        self.lbl_original.pack(fill="both", expand=True)

        # Right: Landmarks
        self.frame_land = tk.Frame(self.preview_container, bg="#2c3e50")
        self.frame_land.pack(side="right", expand=True, fill="both", padx=5)
        tk.Label(self.frame_land, text="Análisis Facial", bg="#2c3e50", fg="#bdc3c7").pack()
        self.lbl_landmarks = tk.Label(self.frame_land, text="Esperando...", bg="#34495e", fg="white", width=20, height=10)
        
        # Save
        self.btn_save = tk.Button(self, text="GUARDAR PERSONA", command=self.save_person, bg="#27ae60", fg="white", font=("Arial", 12, "bold"), state="disabled")
        self.btn_save.pack(pady=15)

    def load_image(self):
        filename = filedialog.askopenfilename(filetypes=[("Imágenes", "*.jpg *.jpeg *.png")])
        if not filename: return
        self.image_paths.append(filename)
        # Process just this one? Actually easiest to just append and run process on it.
        # But our batch logic handles list. Let's just run single process
        threading.Thread(target=self.process_batch, args=([filename],)).start()

    def process_batch(self, paths):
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
                # sort by area
                locs.sort(key=lambda x: (x[2]-x[0])*(x[1]-x[3]), reverse=True)
                top, right, bottom, left = locs[0]
                
                encoding = face_recognition.face_encodings(rgb_img, [locs[0]])[0]
                landmarks = face_recognition.face_landmarks(rgb_img, [locs[0]])[0]
                
                # Image Blob (Read raw bytes)
                with open(filename, "rb") as f:
                    img_blob = f.read()
                    
                # Age Detection (Optional/DeepFace)
                age = 0
                if DEEPFACE_AVAILABLE:
                    try:
                        objs = DeepFace.analyze(img_path=filename, actions=['age'], enforce_detection=False)
                        res = objs[0] if isinstance(objs, list) else objs
                        age = res['age']
                    except: pass
                
                data = {
                    'path': filename,
                    'encoding': encoding,
                    'landmarks': landmarks,
                    'blob': img_blob,
                    'age': age,
                    'box': (top, right, bottom, left),
                    'rgb': rgb_img # Keep for visualization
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
                
                cursor.execute("INSERT INTO imagenes_persona (persona_id, imagen_original, codificacion, rasgos_faciales) VALUES (?, ?, ?, ?)",
                               (person_id, data['blob'], encoding_blob, landmarks_json))
                count += 1
            
            conn.commit()
            messagebox.showinfo("Éxito", f"Persona '{name}' guardada con {count} imágenes de referencia.")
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
        self.geometry("800x500") # Wider for split view
        self.person_id = person_id
        
        self.create_widgets()
        self.load_data()
        
    def create_widgets(self):
        # Main container
        main_frame = tk.Frame(self, bg="#ecf0f1")
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        # Header Info
        self.lbl_name = tk.Label(main_frame, text="Cargando...", font=("Segoe UI", 14, "bold"), bg="#ecf0f1", fg="#2c3e50")
        self.lbl_name.pack(pady=5)
        
        # Split View Container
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
        
        # Controls
        btn_frame = tk.Frame(main_frame, bg="#ecf0f1")
        btn_frame.pack(fill="x", pady=5)
        
        tk.Button(btn_frame, text="Cerrar", command=self.destroy, bg="#95a5a6", fg="white").pack(side="right", padx=5)

    def load_data(self):
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Get Name
            cursor.execute("SELECT nombre FROM personas WHERE id=?", (self.person_id,))
            res = cursor.fetchone()
            if res:
                self.lbl_name.config(text=res[0])
            
            # Get Image and Landmarks
            cursor.execute("SELECT imagen_original, rasgos_faciales FROM imagenes_persona WHERE persona_id=? LIMIT 1", (self.person_id,))
            img_res = cursor.fetchone()
            
            if img_res and img_res[0]:
                blob = img_res[0]
                landmarks_json = img_res[1]
                
                image = Image.open(io.BytesIO(blob))
                
                # 1. Display Original
                img_preview = image.copy()
                img_preview.thumbnail((350, 350))
                self.tk_img = ImageTk.PhotoImage(img_preview)
                self.lbl_image.config(image=self.tk_img, text="")
                
                # 2. Display Landmarks
                if landmarks_json:
                    try:
                        landmarks = json.loads(landmarks_json)
                        img_vis = image.copy()
                        draw = ImageDraw.Draw(img_vis)
                        
                        for feature, points_list in landmarks.items():
                            # Convert to tuples of integers (JSON loads them as lists)
                            points = [tuple(map(int, p)) for p in points_list]
                            
                            # Draw lines
                            draw.line(points, fill="cyan", width=3)
                            # Draw points
                            for point in points:
                                draw.ellipse((point[0]-2, point[1]-2, point[0]+2, point[1]+2), fill="yellow")
                        
                        # Crop to face if possible? Or just show full image with landmarks?
                        # Let's show full image with landmarks for context, resized
                        img_vis.thumbnail((350, 350))
                        self.tk_landmarks = ImageTk.PhotoImage(img_vis)
                        self.lbl_landmarks.config(image=self.tk_landmarks, text="")
                        
                    except Exception as e:
                        print(f"Error drawing landmarks: {e}")
                        self.lbl_landmarks.config(text=f"Error: {e}")
                else:
                    self.lbl_landmarks.config(text="Sin datos biométricos guardados")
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
        
        # Toolbar
        toolbar = tk.Frame(right_panel, bg="#ecf0f1")
        toolbar.pack(fill="x", pady=5)
        tk.Button(toolbar, text="Añadir Nueva Foto", command=self.add_new_photo, bg="#3498db", fg="white").pack(side="left", padx=5)
        tk.Button(toolbar, text="Eliminar Foto Seleccionada", command=self.delete_selected_photo, bg="#e74c3c", fg="white").pack(side="left", padx=5)
        
        # Preview Panel (Packed at BOTTOM to ensure visibility)
        self.preview_frame = tk.LabelFrame(right_panel, text="Detalle y Análisis Facial", bg="#ecf0f1", height=250)
        self.preview_frame.pack(side="bottom", fill="x", padx=5, pady=5)
        self.preview_frame.pack_propagate(False) # Force height
        
        self.lbl_preview = tk.Label(self.preview_frame, text="Selecciona una imagen para ver el análisis", bg="#bdc3c7")
        self.lbl_preview.pack(expand=True, fill="both", padx=5, pady=5)

        # Gallery List (Treeview) - Takes remaining space
        self.tree_gallery = ttk.Treeview(right_panel, columns=("ID", "Tipo"), show="tree headings", height=10)
        self.tree_gallery.heading("#0", text="Miniatura")
        self.tree_gallery.column("#0", width=100, anchor="center")
        self.tree_gallery.heading("ID", text="ID")
        self.tree_gallery.column("ID", width=50)
        self.tree_gallery.heading("Tipo", text="Estado")
        self.tree_gallery.column("Tipo", width=100)
        
        style = ttk.Style()
        style.configure("Treeview", rowheight=80)


class PersonDetailModal(tk.Toplevel):
    def __init__(self, parent, person_id):
        super().__init__(parent)
        self.title("Detalles de Persona")
        self.geometry("800x500") # Wider for split view
        self.person_id = person_id
        
        self.create_widgets()
        self.load_data()
        
    def create_widgets(self):
        # Main container
        main_frame = tk.Frame(self, bg="#ecf0f1")
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        # Header Info
        self.lbl_name = tk.Label(main_frame, text="Cargando...", font=("Segoe UI", 14, "bold"), bg="#ecf0f1", fg="#2c3e50")
        self.lbl_name.pack(pady=5)
        
        # Split View Container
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
        
        # Controls
        btn_frame = tk.Frame(main_frame, bg="#ecf0f1")
        btn_frame.pack(fill="x", pady=5)
        
        tk.Button(btn_frame, text="Cerrar", command=self.destroy, bg="#95a5a6", fg="white").pack(side="right", padx=5)

    def load_data(self):
        conn = None
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Get Name
            cursor.execute("SELECT nombre FROM personas WHERE id=?", (self.person_id,))
            res = cursor.fetchone()
            if res:
                self.lbl_name.config(text=res[0])
            
            # Get Image and Landmarks
            cursor.execute("SELECT imagen_original, rasgos_faciales FROM imagenes_persona WHERE persona_id=? LIMIT 1", (self.person_id,))
            img_res = cursor.fetchone()
            
            if img_res and img_res[0]:
                blob = img_res[0]
                landmarks_json = img_res[1]
                
                image = Image.open(io.BytesIO(blob))
                
                # 1. Display Original
                img_preview = image.copy()
                img_preview.thumbnail((350, 350))
                self.tk_img = ImageTk.PhotoImage(img_preview)
                self.lbl_image.config(image=self.tk_img, text="")
                
                # 2. Display Landmarks
                if landmarks_json:
                    try:
                        landmarks = json.loads(landmarks_json)
                        img_vis = image.copy()
                        draw = ImageDraw.Draw(img_vis)
                        
                        for feature, points_list in landmarks.items():
                            # Convert to tuples of integers (JSON loads them as lists)
                            points = [tuple(map(int, p)) for p in points_list]
                            
                            # Draw lines
                            draw.line(points, fill="cyan", width=3)
                            # Draw points
                            for point in points:
                                draw.ellipse((point[0]-2, point[1]-2, point[0]+2, point[1]+2), fill="yellow")
                        
                        # Crop to face if possible? Or just show full image with landmarks?
                        # Let's show full image with landmarks for context, resized
                        img_vis.thumbnail((350, 350))
                        self.tk_landmarks = ImageTk.PhotoImage(img_vis)
                        self.lbl_landmarks.config(image=self.tk_landmarks, text="")
                        
                    except Exception as e:
                        print(f"Error drawing landmarks: {e}")
                        self.lbl_landmarks.config(text=f"Error: {e}")
                else:
                    self.lbl_landmarks.config(text="Sin datos biométricos guardados")
            else:
                self.lbl_image.config(text="Sin imagen guardada")
                
        except Exception as e:
            messagebox.showerror("Error", f"Error cargando detalles: {e}")
        finally:
            if conn: conn.close()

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
        
        # Toolbar
        toolbar = tk.Frame(right_panel, bg="#ecf0f1")
        toolbar.pack(fill="x", pady=5)
        tk.Button(toolbar, text="Añadir Nueva Foto", command=self.add_new_photo, bg="#3498db", fg="white").pack(side="left", padx=5)
        tk.Button(toolbar, text="Eliminar Foto Seleccionada", command=self.delete_selected_photo, bg="#e74c3c", fg="white").pack(side="left", padx=5)
        
        # Preview Panel (Packed at BOTTOM to ensure visibility)
        self.preview_frame = tk.LabelFrame(right_panel, text="Detalle y Análisis Facial", bg="#ecf0f1", height=250)
        self.preview_frame.pack(side="bottom", fill="x", padx=5, pady=5)
        self.preview_frame.pack_propagate(False) # Force height
        
        self.lbl_preview = tk.Label(self.preview_frame, text="Selecciona una imagen para ver el análisis", bg="#bdc3c7")
        self.lbl_preview.pack(expand=True, fill="both", padx=5, pady=5)

        # Gallery List (Treeview) - Takes remaining space
        self.tree_gallery = ttk.Treeview(right_panel, columns=("ID", "Tipo"), show="tree headings", height=10)
        self.tree_gallery.heading("#0", text="Miniatura")
        self.tree_gallery.column("#0", width=100, anchor="center")
        self.tree_gallery.heading("ID", text="ID")
        self.tree_gallery.column("ID", width=50)
        self.tree_gallery.heading("Tipo", text="Estado")
        self.tree_gallery.column("Tipo", width=100)
        
        style = ttk.Style()
        style.configure("Treeview", rowheight=80)
        
        self.tree_gallery.pack(side="top", fill="both", expand=True, pady=5)
        self.tree_gallery.bind("<<TreeviewSelect>>", self.on_gallery_select)

    def load_person_data(self):
        conn = None
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # Get Basic Info
            cursor.execute("SELECT nombre, genero, edad FROM personas WHERE id=?", (self.person_id,))
            row = cursor.fetchone()
            if row:
                self.ent_name.insert(0, row[0])
                self.var_gender.set(row[1])
                self.var_age.set(row[2])
            
            # Get Images
            self.gallery_images = {} # Keep references to PhotoImages
            self.gallery_data = {} # Keep data (blob, landmarks)
            
            cursor.execute("SELECT id, imagen_original, rasgos_faciales FROM imagenes_persona WHERE persona_id=?", (self.person_id,))
            rows = cursor.fetchall()
            
            for img_id, img_blob, landmarks_json in rows:
                if img_blob:
                    image = Image.open(io.BytesIO(img_blob))
                    image.thumbnail((80, 80))
                    tk_img = ImageTk.PhotoImage(image)
                    self.gallery_images[img_id] = tk_img
                    
                    self.gallery_data[str(img_id)] = {
                        'blob': img_blob,
                        'landmarks': json.loads(landmarks_json) if landmarks_json else None
                    }
                    
                    self.tree_gallery.insert("", "end", iid=str(img_id), text="", image=tk_img, values=(img_id, "Guardada"))
            
        except Exception as e:
            messagebox.showerror("Error", f"Error cargando datos: {e}")
        finally:
            if conn: conn.close()

    def add_new_photo(self):
        filename = filedialog.askopenfilename(filetypes=[("Archivos de Imagen", "*.jpg *.jpeg *.png *.bmp")])
        if not filename: return
        
        try:
            # Process Image (Detect Face & Landmarks)
            image = face_recognition.load_image_file(filename)
            face_locations = face_recognition.face_locations(image)
            
            if not face_locations:
                messagebox.showwarning("Error", "No se detectó ningún rostro en la imagen.")
                return
                
            # Use first face
            top, right, bottom, left = face_locations[0]
            face_encoding = face_recognition.face_encodings(image, [face_locations[0]])[0]
            face_landmarks = face_recognition.face_landmarks(image, [face_locations[0]])[0]
            
            # Create Thumbnail for Gallery
            pil_img = Image.open(filename)
            pil_img.thumbnail((80, 80))
            tk_img = ImageTk.PhotoImage(pil_img)
            
            # Generate Temp ID
            import uuid
            temp_id = f"new_{uuid.uuid4()}"
            self.gallery_images[temp_id] = tk_img
            
            self.tree_gallery.insert("", "end", iid=temp_id, text="", image=tk_img, values=("N/A", "Nueva (Pendiente)"))
            
            # Store Data for Saving
            with open(filename, "rb") as f:
                img_blob = f.read()
            
            self.new_images.append({
                'id': temp_id,
                'blob': img_blob,
                'encoding': face_encoding,
                'landmarks': face_landmarks
            })
            
            # Show larger preview with Landmarks
            preview_img = Image.open(filename)
            
            # Draw Landmarks
            draw = ImageDraw.Draw(preview_img)
            for feature, points_list in face_landmarks.items():
                draw.line(points_list, fill="cyan", width=3)
                for point in points_list:
                    draw.ellipse((point[0]-2, point[1]-2, point[0]+2, point[1]+2), fill="yellow")
            
            preview_img.thumbnail((200, 200))
            self.tk_preview = ImageTk.PhotoImage(preview_img)
            self.lbl_preview.config(image=self.tk_preview, text="Análisis Completo")
            
        except Exception as e:
            messagebox.showerror("Error", f"Error procesando imagen: {e}")

    def on_gallery_select(self, event):
        selected = self.tree_gallery.selection()
        if not selected: return
        
        item_id = selected[0]
        values = self.tree_gallery.item(item_id)['values']
        status = values[1]
        
        img_blob = None
        landmarks = None
        
        if status == "Guardada":
            if item_id in self.gallery_data:
                img_blob = self.gallery_data[item_id]['blob']
                landmarks = self.gallery_data[item_id]['landmarks']
        elif status == "Nueva (Pendiente)":
            # Find in new_images
            for img in self.new_images:
                if img['id'] == item_id:
                    img_blob = img['blob']
                    landmarks = img['landmarks']
                    break
        
        if img_blob:
            try:
                image = Image.open(io.BytesIO(img_blob))
                
                # Draw Landmarks
                if landmarks:
                    draw = ImageDraw.Draw(image)
                    if isinstance(landmarks, dict): # Format: {feature: [points]}
                        for feature, points_list in landmarks.items():
                            points = [tuple(map(int, p)) for p in points_list]
                            draw.line(points, fill="cyan", width=3)
                            for point in points:
                                draw.ellipse((point[0]-2, point[1]-2, point[0]+2, point[1]+2), fill="yellow")
                    elif isinstance(landmarks, list): # Legacy format?
                         pass
                
                image.thumbnail((200, 200))
                self.tk_preview = ImageTk.PhotoImage(image)
                self.lbl_preview.config(image=self.tk_preview, text="Análisis Visualizado")
            except Exception as e:
                print(f"Error showing preview: {e}")

    def delete_selected_photo(self):
        selected = self.tree_gallery.selection()
        if not selected: return
        
        item_id = selected[0]
        values = self.tree_gallery.item(item_id)['values']
        status = values[1]
        
        if status == "Guardada":
            # Mark for deletion from DB
            if messagebox.askyesno("Confirmar", "¿Marcar esta imagen para eliminar?"):
                self.images_to_delete.append(item_id)
                self.tree_gallery.item(item_id, values=(item_id, "A ELIMINAR"))
                # Visual feedback (maybe strike through text or change color? Treeview is limited)
        elif status == "Nueva (Pendiente)":
            # Remove from new_images list
            self.tree_gallery.delete(item_id)
            self.new_images = [img for img in self.new_images if img['id'] != item_id]

    def save_changes(self):
        conn = None
        try:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            
            # 1. Update Basic Info
            cursor.execute("UPDATE personas SET nombre=?, genero=?, edad=? WHERE id=?",
                           (self.ent_name.get(), self.var_gender.get(), self.var_age.get(), self.person_id))
            
            # 2. Delete Marked Images
            for img_id in self.images_to_delete:
                cursor.execute("DELETE FROM imagenes_persona WHERE id=?", (img_id,))
            
            # 3. Insert New Images
            print(f"DEBUG: Saving {len(self.new_images)} new images...")
            for img_data in self.new_images:
                encoding_blob = img_data['encoding'].tobytes()
                landmarks_json = json.dumps(img_data['landmarks'])
                
                cursor.execute("INSERT INTO imagenes_persona (persona_id, imagen_original, codificacion, rasgos_faciales) VALUES (?, ?, ?, ?)",
                               (self.person_id, img_data['blob'], encoding_blob, landmarks_json))
                print(f"DEBUG: Inserted image for person {self.person_id}")
            
            conn.commit()
            messagebox.showinfo("Éxito", "Cambios guardados correctamente.")
            self.parent.refresh_person_list()
            self.destroy()
            
        except Exception as e:
            messagebox.showerror("Error", f"Error guardando cambios: {e}")
        finally:
            if conn: conn.close()

if __name__ == "__main__":
    app = FaceSearchApp()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()
 