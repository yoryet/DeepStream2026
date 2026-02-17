import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import cv2
from PIL import Image, ImageTk, ImageDraw
import os
import threading
import time
from datetime import datetime, timedelta
import uuid
from ctypes import *
import numpy as np
import sqlite3

from config import DB_PATH
import security_utils

# Optional imports handled gracefully
try:
    import face_recognition
    from PIL import Image, ImageTk, ImageDraw
except ImportError:
    face_recognition = None

try:
    from deepface import DeepFace
    DEEPFACE_AVAILABLE = True
except ImportError:
    DEEPFACE_AVAILABLE = False


# SDK Structures needed for Remote Search
from sdk.structures import (
    NET_IN_STARTFIND_FACERECONGNITION,
    NET_FACERECOGNITION_FILTER_INFO,
    NET_FACERECOGNITION_MATCH_OPTIONS,
    NET_OUT_STARTFIND_FACERECONGNITION,
    NET_TIME
)
from services.detectors import YoloDetector

class SearchTab:
    def __init__(self, notebook, app_context):
        self.notebook = notebook
        self.app = app_context # Reference to main app for shared resources (sdk, login_id, logging)
        
        self.tab = tk.Frame(self.notebook, bg="#2c3e50")
        self.notebook.add(self.tab, text="Búsqueda")
        
        # State Variables
        self.search_mode = tk.StringVar(value="remote")
        self.search_type_var = tk.StringVar(value="reference")
        self.img_path_var = tk.StringVar()
        self.video_path_var = tk.StringVar()
        self.model_var = tk.StringVar(value="Default (dlib)")
        self.high_precision_var = tk.BooleanVar(value=False)
        self.brightness_var = tk.DoubleVar(value=0)
        self.contrast_var = tk.DoubleVar(value=1.0)
        self.sim_scale = None # initialized in UI
        
        self.is_searching = False
        self.stop_event = threading.Event()
        self.search_id = None
        
        # Video State
        self.paused = False
        self.step_once = False
        self.playback_speed = 1.0
        self.is_muted = False
        self.seek_request = None
        self.last_frame = None
        self.last_detection_time = 0
        
        # ROI & Zoom
        self.roi = None
        self.zoom_roi = None
        self.zoom_window = None
        self.lbl_zoom_view = None
        
        # Reference Data
        self.ref_encoding = None
        self.ref_encoding = None
        self.selected_video_paths = []
        
        # Initialize Detector (Accelerated)
        try:
            self.detector = YoloDetector() 
            self.app.log("SearchTab: YoloDetector inicializado.")
        except:
             self.detector = None
             self.app.log("SearchTab: Falló inicialización YoloDetector. Usando fallback.")

        self.setup_ui()
        self.toggle_mode() # Init state

    def setup_ui(self):
        main_frame = self.tab
        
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
        
        if face_recognition is None:
            self.rb_local.config(state="disabled")
            ttk.Label(self.mode_frame, text="(Falta face_recognition)", foreground="orange").pack(side="left")

        # --- Login Section ---
        self.login_frame = ttk.LabelFrame(main_frame, text="Conexión al Dispositivo")
        self.login_frame.pack(fill="x", pady=5)
        
        grid_frame = tk.Frame(self.login_frame, bg="#2c3e50")
        grid_frame.pack(fill="x", padx=10, pady=10)
        
        ttk.Label(grid_frame, text="IP:").grid(row=0, column=0, padx=5)
        self.ip_entry = ttk.Entry(grid_frame); self.ip_entry.insert(0, "192.168.1.108")
        self.ip_entry.grid(row=0, column=1, padx=5)
        
        ttk.Label(grid_frame, text="Port:").grid(row=0, column=2, padx=5)
        self.port_entry = ttk.Entry(grid_frame, width=10); self.port_entry.insert(0, "37777")
        self.port_entry.grid(row=0, column=3, padx=5)
        
        ttk.Label(grid_frame, text="Usuario:").grid(row=0, column=4, padx=5)
        self.user_entry = ttk.Entry(grid_frame); self.user_entry.insert(0, "admin")
        self.user_entry.grid(row=0, column=5, padx=5)
        
        ttk.Label(grid_frame, text="Clave:").grid(row=0, column=6, padx=5)
        self.pass_entry = ttk.Entry(grid_frame, show="*")
        self.pass_entry.grid(row=0, column=7, padx=5)
        
        self.login_btn = tk.Button(grid_frame, text="Conectar", command=self.toggle_login, bg="#27ae60", fg="white")
        self.login_btn.grid(row=0, column=8, padx=10)
        
        self.status_lbl = tk.Label(grid_frame, text="Desconectado", fg="red", bg="#2c3e50")
        self.status_lbl.grid(row=0, column=9, padx=10)

        # --- Top Container ---
        top_container = tk.Frame(main_frame, bg="#2c3e50")
        top_container.pack(fill="x", pady=10)
        
        # Search Params (Left)
        search_frame = ttk.LabelFrame(top_container, text="Parámetros de Búsqueda")
        search_frame.pack(side="left", fill="both", expand=True, padx=(0, 5))
        
        s_grid = tk.Frame(search_frame, bg="#2c3e50")
        s_grid.pack(fill="both", expand=True, padx=10, pady=10)
        
        # Image Selection
        ttk.Label(s_grid, text="Imagen Rostro:").grid(row=0, column=0, sticky="w")
        self.ent_img_path = tk.Entry(s_grid, textvariable=self.img_path_var, width=40)
        self.ent_img_path.grid(row=0, column=1, padx=5)
        self.btn_browse_img = tk.Button(s_grid, text="Examinar...", command=self.browse_image)
        self.btn_browse_img.grid(row=0, column=2, padx=5)
        
        # Mode
        ttk.Label(s_grid, text="Modo Búsqueda:").grid(row=1, column=0, sticky="w")
        mode_frame = tk.Frame(s_grid, bg="#2c3e50")
        mode_frame.grid(row=1, column=1, sticky="w", columnspan=2)
        tk.Radiobutton(mode_frame, text="Imagen Ref.", variable=self.search_type_var, value="reference", bg="#2c3e50", fg="white", selectcolor="#2c3e50", command=self.update_ui_for_search_type).pack(side="left")
        tk.Radiobutton(mode_frame, text="Base de Datos", variable=self.search_type_var, value="database", bg="#2c3e50", fg="white", selectcolor="#2c3e50", command=self.update_ui_for_search_type).pack(side="left")

        # Video Select
        self.lbl_video = ttk.Label(s_grid, text="Archivo Video:")
        self.lbl_video.grid(row=2, column=0, sticky="w")
        self.ent_video = tk.Entry(s_grid, textvariable=self.video_path_var, width=40)
        self.ent_video.grid(row=2, column=1, padx=5)
        
        self.vid_btn_frame = tk.Frame(s_grid, bg="#2c3e50")
        self.vid_btn_frame.grid(row=2, column=2, padx=5, sticky="w")
        tk.Button(self.vid_btn_frame, text="Examinar...", command=self.browse_video).pack(side="left", padx=2)
        tk.Button(self.vid_btn_frame, text="Seleccionar Zona", command=self.select_roi, bg="#e67e22", fg="white").pack(side="left", padx=2)
        # Zoom Monitor button kept as manual backup, but improved logic in select_roi makes it redundant if used there.
        # Keeping it for manual toggle.
        tk.Button(self.vid_btn_frame, text="Monitor Zoom", command=self.open_zoom_monitor, bg="#8e44ad", fg="white").pack(side="left", padx=2)

        self.lbl_roi_status = tk.Label(s_grid, text="Zona: Toda la pantalla", bg="#2c3e50", fg="#95a5a6", font=("Arial", 8))
        self.lbl_roi_status.grid(row=3, column=1, sticky="w", padx=5)

        # Date/Time (Remote)
        self.lbl_start = ttk.Label(s_grid, text="Inicio (A-M-D H:M:S):")
        self.lbl_start.grid(row=2, column=0, sticky="w", pady=5)
        self.start_time_entry = ttk.Entry(s_grid); self.start_time_entry.insert(0, "2024-01-01 00:00:00")
        self.start_time_entry.grid(row=2, column=1, sticky="w", padx=5)
        
        self.lbl_end = ttk.Label(s_grid, text="Fin (A-M-D H:M:S):")
        self.lbl_end.grid(row=3, column=0, sticky="w", pady=5)
        self.end_time_entry = ttk.Entry(s_grid); self.end_time_entry.insert(0, "2024-01-02 23:59:59")
        self.end_time_entry.grid(row=3, column=1, sticky="w", padx=5)

        # Similitud
        ttk.Label(s_grid, text="Similitud (%):").grid(row=5, column=0, sticky="w", pady=5)
        self.sim_scale = tk.Scale(s_grid, from_=1, to=100, orient="horizontal", bg="#2c3e50", fg="white", highlightthickness=0)
        self.sim_scale.set(80)
        self.sim_scale.grid(row=5, column=1, sticky="ew", padx=5)
        
        # Extras (Model/Precision)
        extras_frame = tk.Frame(s_grid, bg="#2c3e50")
        extras_frame.grid(row=5, column=2, sticky="w", padx=5)
        tk.Label(extras_frame, text="Modelo IA:", bg="#2c3e50", fg="white").pack(side="left")
        models = ["Default (dlib)"]
        if DEEPFACE_AVAILABLE: models.extend(["VGG-Face", "Facenet", "Facenet512", "OpenFace", "DeepFace", "DeepID", "ArcFace", "Dlib", "SFace"])
        self.cb_model = ttk.Combobox(extras_frame, textvariable=self.model_var, values=models, state="readonly", width=15)
        self.cb_model.pack(side="left", padx=2)
        tk.Checkbutton(extras_frame, text="Alta Precisión", variable=self.high_precision_var, bg="#2c3e50", fg="white", selectcolor="#2c3e50").pack(side="left", padx=5)

        # Actions
        btn_zone = tk.Frame(s_grid, bg="#2c3e50")
        btn_zone.grid(row=6, column=0, columnspan=3, pady=10)
        self.search_btn = tk.Button(btn_zone, text="▶ INICIAR BÚSQUEDA", command=self.start_search, bg="#2980b9", fg="white", font=("Arial", 10, "bold"), width=20)
        self.search_btn.pack(side="left", padx=10)
        self.stop_btn = tk.Button(btn_zone, text="⏹ DETENER", command=self.stop_search, bg="#c0392b", fg="white", font=("Arial", 10, "bold"), width=15, state="disabled")
        self.stop_btn.pack(side="left", padx=10)
        
        # Visuals
        vis_frame = tk.LabelFrame(main_frame, text="Mejoras Visuales", bg="#2c3e50", fg="white")
        vis_frame.pack(fill="x", padx=10, pady=5)
        tk.Label(vis_frame, text="Brillo:", bg="#2c3e50", fg="white").pack(side="left", padx=5)
        tk.Scale(vis_frame, from_=-100, to=100, orient="horizontal", variable=self.brightness_var, bg="#2c3e50", fg="white", showvalue=0).pack(side="left", padx=5)
        tk.Label(vis_frame, text="Contraste:", bg="#2c3e50", fg="white").pack(side="left", padx=5)
        tk.Scale(vis_frame, from_=0.5, to=3.0, resolution=0.1, orient="horizontal", variable=self.contrast_var, bg="#2c3e50", fg="white", showvalue=0).pack(side="left", padx=5)
        tk.Button(vis_frame, text="Reset", command=lambda: [self.brightness_var.set(0), self.contrast_var.set(1.0)], bg="#7f8c8d", fg="white").pack(side="left", padx=10)

        # Ref Analysis (Right)
        ref_frame = ttk.LabelFrame(top_container, text="Análisis de Referencia")
        ref_frame.pack(side="right", fill="both", expand=True, padx=(5, 0))
        ref_c = tk.Frame(ref_frame, bg="#2c3e50")
        ref_c.pack(fill="both", expand=True, padx=5, pady=5)
        self.lbl_ref_orig = ttk.Label(ref_c, text="Sin Imagen", background="#2c3e50", foreground="white")
        self.lbl_ref_orig.pack(side="left", padx=10, expand=True)
        self.lbl_ref_det = ttk.Label(ref_c, text="Rostro No Detectado", background="#2c3e50", foreground="white")
        self.lbl_ref_det.pack(side="left", padx=10, expand=True)

        # --- Split View (Main Content) ---
        self.layout = tk.PanedWindow(main_frame, orient="horizontal", bg="#2c3e50", sashwidth=5)
        self.layout.pack(fill="both", expand=True, pady=5)
        
        # Left: Video
        self.left_col = tk.Frame(self.layout, bg="#2c3e50")
        self.layout.add(self.left_col, minsize=600)
        
        self.video_label = tk.Label(self.left_col, bg="black")
        self.video_label.pack(side="top", fill="both", expand=True)
        
        # Controls
        ctrl_frame = tk.Frame(self.left_col, bg="#2c3e50")
        ctrl_frame.pack(side="bottom", fill="x", pady=5)
        
        self.lbl_curr = tk.Label(ctrl_frame, text="00:00:00", bg="#2c3e50", fg="white", font=("Consolas", 10))
        self.lbl_curr.pack(side="left", padx=5)
        self.time_slider = tk.Scale(ctrl_frame, from_=0, to=100, orient="horizontal", bg="#2c3e50", fg="white", highlightthickness=0)
        self.time_slider.pack(side="left", fill="x", expand=True, padx=5)
        self.time_slider.bind("<ButtonRelease-1>", self.on_seek)
        self.lbl_total = tk.Label(ctrl_frame, text="00:00:00", bg="#2c3e50", fg="white", font=("Consolas", 10))
        self.lbl_total.pack(side="right", padx=5)
        
        btns = tk.Frame(ctrl_frame, bg="#2c3e50")
        btns.pack(side="bottom", fill="x", pady=2)
        self.btn_mute = tk.Button(btns, text="🔊", command=self.toggle_mute, width=3, bg="#95a5a6", fg="white")
        self.btn_mute.pack(side="left", padx=5)
        
        center_btns = tk.Frame(btns, bg="#2c3e50")
        center_btns.pack(side="left", expand=True)
        self.btn_pause = tk.Button(center_btns, text="⏸", command=self.toggle_pause, width=4, bg="#f39c12", fg="white")
        self.btn_pause.pack(side="left", padx=5)
        self.btn_step = tk.Button(center_btns, text="⏯", command=self.step_frame, width=4, bg="#3498db", fg="white", state="disabled")
        self.btn_step.pack(side="left", padx=5)
        self.btn_ff = tk.Button(center_btns, text="⏩ 1x", command=self.toggle_fast_forward, width=6, bg="#9b59b6", fg="white")
        self.btn_ff.pack(side="left", padx=5)

        # Right: Match & Logs
        self.right_col = tk.Frame(self.layout, bg="#2c3e50")
        self.layout.add(self.right_col, minsize=300)
        
        self.match_frame = ttk.LabelFrame(self.right_col, text="Última Coincidencia")
        self.match_frame.pack(side="top", fill="x", padx=5, pady=5)
        self.lbl_match_img = tk.Label(self.match_frame, text="Esperando...", bg="#2c3e50", fg="#bdc3c7")
        self.lbl_match_img.pack(fill="both", expand=True, padx=5, pady=5)
        self.lbl_match_info = tk.Label(self.match_frame, text="", bg="#2c3e50", fg="#f1c40f")
        self.lbl_match_info.pack(fill="x")
        
        log_f = ttk.LabelFrame(self.right_col, text="Registros")
        log_f.pack(side="bottom", fill="both", expand=True, padx=5, pady=5)
        self.log_text = tk.Text(log_f, height=10, bg="#ecf0f1", fg="#2c3e50", font=("Consolas", 9))
        self.log_text.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(log_f, command=self.log_text.yview)
        sb.pack(side="right", fill="y")
        self.log_text.config(yscrollcommand=sb.set)

    def log(self, message):
        if not self.tab.winfo_exists(): return
        self.log_text.insert(tk.END, f"[{datetime.now().strftime('%H:%M:%S')}] {message}\n")
        self.log_text.see(tk.END)

    def toggle_mode(self):
        mode = self.search_mode.get()
        if mode == "remote":
            self.login_frame.pack(fill="x", pady=5)
            self.lbl_video.grid_remove(); self.ent_video.grid_remove(); self.vid_btn_frame.grid_remove()
            self.lbl_roi_status.grid_remove()
            self.lbl_start.grid(); self.start_time_entry.grid(); self.lbl_end.grid(); self.end_time_entry.grid()
            self.layout.pack_forget()
        else:
            self.login_frame.pack_forget()
            self.lbl_video.grid(); self.ent_video.grid(); self.vid_btn_frame.grid()
            self.lbl_roi_status.grid()
            self.lbl_start.grid_remove(); self.start_time_entry.grid_remove()
            self.lbl_end.grid_remove(); self.end_time_entry.grid_remove()
            self.layout.pack(fill="both", expand=True, pady=5)

    def update_ui_for_search_type(self):
        if self.search_type_var.get() == "database":
            self.ent_img_path.config(state="disabled")
            self.btn_browse_img.config(state="disabled")
            self.img_path_var.set("")
        else:
            self.ent_img_path.config(state="normal")
            self.btn_browse_img.config(state="normal")

    def toggle_login(self):
        # Delegate to APP or handle here? App has logic. 
        # But for modularity, let's keep logic in App OR import client here.
        # Let's use self.app.netsdk_client provided by App
        if self.app.login_id == 0:
            ip = self.ip_entry.get()
            port = int(self.port_entry.get())
            user = self.user_entry.get()
            pwd = self.pass_entry.get()
            self.log(f"Conectando a {ip}...")
            # Assuming app has reference to client wrapper or we import it
            # self.app.netsdk_client should exist
            lid, _ = self.app.netsdk_client.login(ip, port, user, pwd)
            if lid != 0:
                self.app.login_id = lid
                self.status_lbl.config(text="Conectado", fg="green")
                self.login_btn.config(text="Desconectar", bg="red")
                self.log("Login OK")
            else:
                self.log("Fallo Login")
        else:
            self.app.netsdk_client.logout(self.app.login_id)
            self.app.login_id = 0
            self.status_lbl.config(text="Desconectado", fg="red")
            self.login_btn.config(text="Conectar", bg="green")
            self.log("Desconectado")

    def browse_image(self):
        f = filedialog.askopenfilename(filetypes=[("Imágenes", "*.jpg *.png *.jpeg")])
        if f:
            self.img_path_var.set(f)
            self.process_ref_image(f)

    def browse_video(self):
        fs = filedialog.askopenfilenames(filetypes=[("Video", "*.mp4 *.avi *.dav *.mkv")])
        if fs:
            self.selected_video_paths = list(fs)
            self.video_path_var.set(fs[0] if len(fs)==1 else f"{len(fs)} archivos")

    def process_ref_image(self, path):
        try:
            img = cv2.imread(path)
            if img is None: return
            rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(rgb)
            
            # Thumb
            thumb = pil_img.copy()
            thumb.thumbnail((150, 150))
            tk_orig = ImageTk.PhotoImage(thumb)
            self.lbl_ref_orig.config(image=tk_orig, text="")
            self.lbl_ref_orig.image = tk_orig
            
            # Detect
            if face_recognition:
                locs = face_recognition.face_locations(rgb)
                if locs:
                    top, right, bottom, left = locs[0]
                    face = pil_img.crop((left, top, right, bottom))
                    face.thumbnail((150, 150))
                    tk_det = ImageTk.PhotoImage(face)
                    self.lbl_ref_det.config(image=tk_det, text="")
                    self.lbl_ref_det.image = tk_det
                else:
                    self.lbl_ref_det.config(text="No Rostro")
        except Exception as e:
            self.log(f"Error procesando img: {e}")

    # --- ROI Logic ---
    def select_roi(self):
        self._generic_roi_selector("Búsqueda", lambda r: self._set_roi(r))

    # Old select_zoom_roi removed/redirected as it was confusing.
    # Logic now integrated into generic selector via checkbox or manual button.

    def _set_roi(self, r):
        self.roi = r
        self.zoom_roi = r # Sync zoom with search ROI
        self.lbl_roi_status.config(text=f"Zona: {r[2]}x{r[3]}", fg="green")

    def _set_zoom_roi(self, r):
        self.zoom_roi = r
        self.open_zoom_monitor()

    def _generic_roi_selector(self, title, callback):
        vid = self.video_path_var.get()
        if self.selected_video_paths: vid = self.selected_video_paths[0]
        if not os.path.exists(vid): return
        
        cap = cv2.VideoCapture(vid)
        ret, frame = cap.read()
        cap.release()
        if not ret: return
        
        win = tk.Toplevel(self.tab)
        win.title(f"Seleccionar Zona - {title}")
        h, w = frame.shape[:2]
        scale = min(800/w, 600/h)
        nw, nh = int(w*scale), int(h*scale)
        
        im = cv2.cvtColor(cv2.resize(frame, (nw, nh)), cv2.COLOR_BGR2RGB)
        imt = ImageTk.PhotoImage(Image.fromarray(im))
        
        c = tk.Canvas(win, width=nw, height=nh, cursor="cross")
        c.pack()
        c.create_image(0, 0, anchor="nw", image=imt)
        c.image = imt # keep ref
        
        rect = [None, None] # start, id
        
        def on_down(e):
            rect[0] = (e.x, e.y)
            if rect[1]: c.delete(rect[1])

        def on_drag(e):
            if rect[0]:
                c.delete(rect[1]) if rect[1] else None
                rect[1] = c.create_rectangle(rect[0][0], rect[0][1], e.x, e.y, outline="red", width=2)
                
        def on_up(e):
            if rect[0]:
                x0, y0 = rect[0]
                x1, y1 = e.x, e.y
                # Calc real coords
                rx = int(min(x0, x1) / scale)
                ry = int(min(y0, y1) / scale)
                rw = int(abs(x1-x0) / scale)
                rh = int(abs(y1-y0) / scale)
                if rw>10 and rh>10:
                    callback((rx, ry, rw, rh))
                    
                    # Logic to open Zoom Monitor if checked
                    if self.chk_open_monitor_var.get():
                         self.open_zoom_monitor()
                         
                    win.destroy()
        
        c.bind("<Button-1>", on_down)
        c.bind("<B1-Motion>", on_drag)
        c.bind("<ButtonRelease-1>", on_up)

        # --- ROI Selection Controls ---
        ctrl_frame = tk.Frame(win, bg="#2c3e50")
        ctrl_frame.pack(fill="x", side="bottom")

        # Checkbox to Open Zoom Monitor automatically
        self.chk_open_monitor_var = tk.BooleanVar(value=True)
        tk.Checkbutton(ctrl_frame, text="Abrir Monitor de Zoom al confirmar", variable=self.chk_open_monitor_var,
                       bg="#2c3e50", fg="white", selectcolor="#2c3e50").pack(side="left", padx=10, pady=5)

        tk.Label(ctrl_frame, text="Arrastra para seleccionar zona.", bg="#2c3e50", fg="#bdc3c7").pack(side="right", padx=10)
        # ------------------------------

    def open_zoom_monitor(self):
        if self.zoom_window is None or not self.zoom_window.winfo_exists():
            self.zoom_window = tk.Toplevel(self.tab)
            self.zoom_window.title("Monitor Zoom")
            self.zoom_window.geometry("400x400")
            self.lbl_zoom_view = tk.Label(self.zoom_window, bg="black")
            self.lbl_zoom_view.pack(fill="both", expand=True)

    def update_zoom(self, frame):
        # Run on main thread to access GUI properties safely
        def _do_update():
            if self.zoom_roi and self.lbl_zoom_view and self.zoom_window and self.zoom_window.winfo_exists():
                # Get current window dimensions
                win_w = self.zoom_window.winfo_width()
                win_h = self.zoom_window.winfo_height()
                if win_w < 10 or win_h < 10: return

                x, y, w, h = self.zoom_roi
                H, W = frame.shape[:2]
                x=max(0,x); y=max(0,y); w=min(W-x,w); h=min(H-y,h)
                if w>0 and h>0:
                    crop = frame[y:y+h, x:x+w]
                    # Resize to fit the window exactly
                    disp = cv2.resize(crop, (win_w, win_h))
                    
                    im = Image.fromarray(cv2.cvtColor(disp, cv2.COLOR_BGR2RGB))
                    imt = ImageTk.PhotoImage(im)
                    self.lbl_zoom_view.config(image=imt)
                    self.lbl_zoom_view.image = imt
        
        self.tab.after(0, _do_update)

    # --- Search Logic ---
    def start_search(self):
        mode = self.search_mode.get()
        if mode == "local":
            vid = self.video_path_var.get()
            paths = [vid] if not self.selected_video_paths else self.selected_video_paths
            if not os.path.exists(paths[0]): return
            
            self.is_searching = True
            self.search_id = uuid.uuid4()
            self.search_btn.config(state="disabled")
            self.stop_btn.config(state="normal")
            
            threading.Thread(target=self._search_loop, args=(paths, self.search_id)).start()

    def stop_search(self):
        self.is_searching = False
        self.stop_event.set()
        self.stop_btn.config(state="disabled")

    def _search_loop(self, video_paths, my_id):
        self.log("Iniciando búsqueda...")
        
        # Load Ref / DB
        stype = self.search_type_var.get()
        known_encs = []
        known_names = []
        ref_enc = None
        
        if stype == "reference":
            ipath = self.img_path_var.get()
            ref_name = os.path.splitext(os.path.basename(ipath))[0]
            if os.path.exists(ipath) and face_recognition:
                im = face_recognition.load_image_file(ipath)
                encs = face_recognition.face_encodings(im)
                if encs: ref_enc = encs[0]
                else: 
                    self.log("No rostro en referencia")
                    self.is_searching = False
                    return
        elif stype == "database":
             conn = sqlite3.connect(DB_PATH)
             c = conn.cursor()
             c.execute("SELECT p.nombre, i.codificacion FROM personas p JOIN imagenes_persona i ON p.id=i.persona_id")
             for n, b in c.fetchall():
                 if b:
                     known_encs.append(np.frombuffer(b, dtype=np.float64))
                     known_names.append(n)
             conn.close()
        
        # Session
        sess_id = None
        sess_dir = None
        try:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            start = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            c.execute("INSERT INTO sesiones_busqueda (fecha_inicio, tipo, objetivo, configuracion) VALUES (?, ?, ?, ?)",
                      (start, "VIDEO_LOCAL", video_paths[0], "Refactored"))
            sess_id = c.lastrowid
            conn.commit()
            conn.close()
            sess_dir = security_utils.create_session_directory(session_id=sess_id)
        except Exception as e:
            self.log(f"Error Session: {e}")

        # Loop Videos
        for vpath in video_paths:
            if not self.is_searching: break
            
            cap = cv2.VideoCapture(vpath)
            fps = cap.get(cv2.CAP_PROP_FPS)
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            dur = total / fps if fps else 0
            
            self.tab.after(0, lambda: self.time_slider.config(to=dur))
            
            frame_cnt = 0
            
            while self.is_searching and my_id == self.search_id:
                # Seek
                if self.seek_request is not None:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, int(self.seek_request * fps))
                    frame_cnt = int(self.seek_request * fps)
                    self.seek_request = None
                
                # Pause
                if self.paused and not self.step_once:
                    self.update_zoom(self.last_frame) if self.last_frame is not None else None
                    time.sleep(0.1)
                    continue
                self.step_once = False # consume step
                
                # Speed (Skip)
                skip = int(self.playback_speed) - 1
                for _ in range(skip): cap.read(); frame_cnt +=1
                
                ret, frame = cap.read()
                frame_cnt += 1
                if not ret: break
                
                self.last_frame = frame.copy()
                
                # Update UI
                disp = cv2.resize(frame, (600, 400)) # Simple resize for UI
                # Visuals
                # alpha = self.contrast_var.get(); beta = self.brightness_var.get()
                # disp = cv2.convertScaleAbs(disp, alpha=alpha, beta=beta)
                
                dim = Image.fromarray(cv2.cvtColor(disp, cv2.COLOR_BGR2RGB))
                dimt = ImageTk.PhotoImage(dim)
                ts_str = str(timedelta(seconds=int(frame_cnt/fps))) if fps else "00:00"
                self.tab.after(0, lambda i=dimt, t=ts_str: [self.video_label.config(image=i), self.video_label.__setattr__('image', i), self.lbl_curr.config(text=t)])
                self.update_zoom(frame)
                
                # Recognition (ROI aware)
                proc_frame = frame
                off_x, off_y = 0, 0
                if self.roi:
                    rx, ry, rw, rh = self.roi
                    h, w = frame.shape[:2]
                    # bounds check...
                    if rw > 0 and rh > 0:
                        proc_frame = frame[ry:ry+rh, rx:rx+rw]
                        off_x, off_y = rx, ry
                        
                        # DRAW ROI (After extraction, just for visualization)
                        # Color: Azul Francia (Royal Blue) -> BGR: (225, 105, 65)
                        cv2.rectangle(frame, (rx, ry), (rx+rw, ry+rh), (225, 105, 65), 3)
                
                # DeepFace or FaceRec
                # Simplified FaceRec flow
                # DeepFace or FaceRec or YOLO
                detect_source = "dlib"
                
                # PREPARE IMAGE (Common for all detectors)
                rgb_s = None
                if proc_frame is not None:
                    rgb_s = cv2.cvtColor(proc_frame, cv2.COLOR_BGR2RGB)

                # PRE-DETECTION STEP
                flocs = []
                
                # 1. Try Accelerated Detector First
                if self.detector and rgb_s is not None:
                    try:
                        # detect_faces returns [(box), score]
                        raw_dets = self.detector.detect_faces(rgb_s)
                        flocs = [d[0] for d in raw_dets]
                        detect_source = "yolo"
                    except Exception as e:
                        # print(f"Yolo Error: {e}") # Log only once or critical errors to avoid flood
                        flocs = []

                # 2. Fallback to dlib if Yolo failed or returned nothing
                if not flocs and self.detector is None and face_recognition and rgb_s is not None:
                     flocs = face_recognition.face_locations(rgb_s)
                     detect_source = "dlib"

                if flocs and face_recognition and rgb_s is not None:
                    fencs = face_recognition.face_encodings(rgb_s, flocs)
                    
                    found = False
                    for (top, right, bottom, left), enc in zip(flocs, fencs):
                        name = "Desconocido"
                        match = False
                        sim_pct = 0.0
                        
                        # Compare
                        if stype == "reference" and ref_enc is not None:
                            dist = face_recognition.face_distance([ref_enc], enc)[0]
                            # Tolerance roughly: scale 80 -> tol 0.42. loose 0.6
                            tol = 0.9 - (self.sim_scale.get()/100.0 * 0.6)
                            if dist < tol: 
                                match = True; name = ref_name
                                sim_pct = (1.0 - dist) * 100
                        elif stype == "database" and known_encs:
                            dists = face_recognition.face_distance(known_encs, enc)
                            if len(dists) > 0:
                                idx = np.argmin(dists)
                                dist = dists[idx]
                                tol = 0.9 - (self.sim_scale.get()/100.0 * 0.6)
                                if dist < tol: 
                                    match = True; name = known_names[idx]
                                    sim_pct = (1.0 - dist) * 100
                        
                        # Scale back up
                        s_factor = 1.0
                        t = int(top / s_factor) + off_y
                        r = int(right / s_factor) + off_x
                        b = int(bottom / s_factor) + off_y
                        l = int(left / s_factor) + off_x
                        
                        # Draw on FRAME
                        is_roi = self.roi is not None
                        color = (0, 255, 0) if match else (0, 255, 255) # Green vs Yellow (BGR)
                        cv2.rectangle(frame, (l, t), (r, b), color, 2)
                        
                        label = f"{name} {sim_pct:.1f}%" if match else name
                        cv2.putText(frame, label, (l, t-10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

                        if match:
                            found = True
                            # Format face_box string: "top,right,bottom,left"
                            fbox_str = f"{t},{r},{b},{l}"
                            self.save_match(sess_id, sess_dir, frame, frame_cnt/fps, name, fbox_str, sim_pct/100.0)

                # Update UI AFTER drawing
                disp = cv2.resize(frame, (600, 400))
                # Add Visuals here if needed
                
                dim = Image.fromarray(cv2.cvtColor(disp, cv2.COLOR_BGR2RGB))
                dimt = ImageTk.PhotoImage(dim)
                ts_str = str(timedelta(seconds=int(frame_cnt/fps))) if fps else "00:00"
                self.tab.after(0, lambda i=dimt, t=ts_str: [self.video_label.config(image=i), self.video_label.__setattr__('image', i), self.lbl_curr.config(text=t)])
                self.update_zoom(frame)
                    
            cap.release()
            
        self.is_searching = False
        self.tab.after(0, lambda: [self.search_btn.config(state="normal"), self.stop_btn.config(state="disabled")])
        self.log("Búsqueda finalizada.")

    def save_match(self, sid, sdir, frame, ts, name, face_box, sim):
        try:
             fname = f"match_{int(ts*1000)}.jpg"
             path = os.path.join(sdir, fname)
             cv2.imwrite(path, frame)
             
             conn = sqlite3.connect(DB_PATH)
             c = conn.cursor()
             # Store face_box and similarity
             c.execute("INSERT INTO coincidencias (sesion_id, timestamp_video, ruta_imagen_evidencia, nombre_persona_detectada, face_box, similitud) VALUES (?, ?, ?, ?, ?, ?)",
                       (sid, str(timedelta(seconds=int(ts))), path, name, face_box, sim))
             conn.commit()
             conn.close()
             
             # Update Match UI
             # ...
             self.log(f"Match: {name} at {ts}")
        except: pass

    # Controls
    def toggle_pause(self): self.paused = not self.paused; self.btn_pause.config(text="▶" if self.paused else "⏸")
    def step_frame(self): self.step_once = True
    def toggle_fast_forward(self):
        speeds = [1.0, 2.0, 4.0, 8.0, 16.0]
        try:
            curr = speeds.index(self.playback_speed)
            nxt = speeds[(curr + 1) % len(speeds)]
            self.playback_speed = nxt
        except:
            self.playback_speed = 1.0
        self.btn_ff.config(text=f"⏩ {int(self.playback_speed)}x")

    def toggle_mute(self): pass
    def on_seek(self, e): self.seek_request = float(self.time_slider.get())
