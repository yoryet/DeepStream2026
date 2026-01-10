import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import cv2
from PIL import Image, ImageTk
import threading
import os
import person_tracker

class TrackingTab:
    def __init__(self, notebook):
        self.frame = tk.Frame(notebook, bg="#2c3e50")
        notebook.add(self.frame, text="Seguimiento (Beta)")
        
        self.tracker = None
        self.is_tracking = False
        self.track_video_path = tk.StringVar()
        self.seek_frame = None # Variable to store seek request
        self.total_frames = 0
        self.is_seeking = False
        
        self.setup_ui()

    def setup_ui(self):
        # --- Top Control Panel ---
        control_frame = ttk.LabelFrame(self.frame, text="Configuración de Rastreo")
        control_frame.pack(fill="x", padx=10, pady=5)
        
        grid = tk.Frame(control_frame, bg="#2c3e50")
        grid.pack(fill="x", padx=5, pady=5)
        
        # 1. Video Selection
        ttk.Label(grid, text="Video Local:").grid(row=0, column=0, sticky="w")
        tk.Entry(grid, textvariable=self.track_video_path, width=40).grid(row=0, column=1, padx=5)
        tk.Button(grid, text="Examinar...", command=self.browse_track_video).grid(row=0, column=2, padx=5)
        
        # 2. Target Selection
        ttk.Label(grid, text="Objetivo:").grid(row=1, column=0, sticky="w", pady=5)
        
        btn_frame = tk.Frame(grid, bg="#2c3e50")
        btn_frame.grid(row=1, column=1, columnspan=2, sticky="w")
        
        tk.Button(btn_frame, text="Cargar Foto Ref.", command=self.load_track_target_img, bg="#3498db", fg="white").pack(side="left", padx=2)
        tk.Button(btn_frame, text="Seleccionar en Video (ROI)", command=self.select_track_roi, bg="#e67e22", fg="white").pack(side="left", padx=2)
        
        self.lbl_track_target_status = tk.Label(grid, text="Sin Objetivo", fg="#e74c3c", bg="#2c3e50", font=("Arial", 9, "bold"))
        self.lbl_track_target_status.grid(row=1, column=3, padx=10)

        self.lbl_track_target_status.grid(row=1, column=3, padx=10)

        # 3. Options
        self.show_only_target_var = tk.BooleanVar(value=True)
        tk.Checkbutton(grid, text="Mostrar Solo Objetivo", variable=self.show_only_target_var, bg="#2c3e50", fg="white", selectcolor="#2c3e50", activebackground="#2c3e50", activeforeground="white").grid(row=2, column=0, columnspan=2, sticky="w")

        ttk.Label(grid, text="Umbral Similitud:").grid(row=2, column=2, sticky="e", padx=5)
        self.threshold_scale = tk.Scale(grid, from_=0.4, to=0.9, resolution=0.05, orient="horizontal", bg="#2c3e50", fg="white", highlightthickness=0)
        self.threshold_scale.set(0.6) # Default
        self.threshold_scale.grid(row=2, column=3, sticky="ew", padx=5)

        # 4. Tracking Mode
        ttk.Label(grid, text="Modo Rastreo:").grid(row=3, column=0, sticky="w", pady=5)
        self.track_mode_var = tk.StringVar(value="appearance")
        
        mode_frame = tk.Frame(grid, bg="#2c3e50")
        mode_frame.grid(row=3, column=1, columnspan=3, sticky="w")
        
        tk.Radiobutton(mode_frame, text="Ropa/Cuerpo (Recomendado)", variable=self.track_mode_var, value="appearance", bg="#2c3e50", fg="white", selectcolor="#2c3e50", activebackground="#2c3e50", activeforeground="white").pack(side="left", padx=5)
        tk.Radiobutton(mode_frame, text="Rostro (Facial)", variable=self.track_mode_var, value="face", bg="#2c3e50", fg="white", selectcolor="#2c3e50", activebackground="#2c3e50", activeforeground="white").pack(side="left", padx=5)

        # 5. Start/Stop
        self.btn_start_track = tk.Button(grid, text="INICIAR RASTREO", command=self.start_tracking, bg="#27ae60", fg="white", font=("Arial", 10, "bold"))
        self.btn_start_track.grid(row=0, column=4, rowspan=2, padx=10, sticky="ns")
        
        self.btn_stop_track = tk.Button(grid, text="DETENER", command=self.stop_tracking, bg="#c0392b", fg="white", font=("Arial", 10, "bold"), state="disabled")
        self.btn_stop_track.grid(row=0, column=5, rowspan=2, padx=5, sticky="ns")

        # --- Video Display ---
        self.track_video_frame = tk.Frame(self.frame, bg="black")
        self.track_video_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        self.lbl_track_video = tk.Label(self.track_video_frame, bg="black", text="Vista Previa")
        self.lbl_track_video.pack(expand=True)

        # --- Timeline / Progress Bar ---
        self.progress_var = tk.DoubleVar()
        self.progress_scale = ttk.Scale(self.frame, variable=self.progress_var, from_=0, to=100, orient="horizontal", command=self.on_seek_drag)
        self.progress_scale.pack(fill="x", padx=10, pady=5)
        
        # Bind release event to trigger actual seek (optional, but better for performance)
        self.progress_scale.bind("<ButtonRelease-1>", self.on_seek_release)

    def on_seek_drag(self, value):
        self.is_seeking = True

    def on_seek_release(self, event):
        # Calculate frame based on percentage
        if self.total_frames > 0:
            val = self.progress_var.get()
            target_frame = int((val / 100) * self.total_frames)
            self.seek_frame = target_frame
        self.is_seeking = False

    def browse_track_video(self):
        filename = filedialog.askopenfilename(filetypes=[("Video", "*.mp4 *.avi *.mkv *.dav")])
        if filename:
            self.track_video_path.set(filename)

    def load_track_target_img(self):
        filename = filedialog.askopenfilename(filetypes=[("Imagen", "*.jpg *.png *.jpeg")])
        if filename:
            if self.tracker is None:
                self.tracker = person_tracker.PersonTracker()
            
            if self.tracker.set_target_from_image(filename):
                self.lbl_track_target_status.config(text="Objetivo Cargado (Imagen)", fg="#2ecc71")
            else:
                messagebox.showerror("Error", "No se pudo cargar el objetivo.")

    def select_track_roi(self):
        video_path = self.track_video_path.get()
        if not os.path.exists(video_path):
            messagebox.showerror("Error", "Seleccione un video válido.")
            return
            
        self.select_roi_for_tracking(video_path)

    def select_roi_for_tracking(self, video_path):
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            messagebox.showerror("Error", "No se pudo abrir el video.")
            return

        window_name = "Seleccionar Objetivo (ESPACIO para Pausar y Seleccionar)"
        cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(window_name, 800, 600)

        print("Instrucciones: Presione ESPACIO para pausar y seleccionar el objetivo. 'q' para salir.")
        
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break

            cv2.imshow(window_name, frame)
            
            # Esperar 30ms o tecla
            key = cv2.waitKey(30) & 0xFF
            
            if key == ord('q'): # Salir
                break
            elif key == ord(' ') or key == 13: # Espacio o Enter -> Pausar y Seleccionar
                # Pausado
                r = cv2.selectROI(window_name, frame, fromCenter=False, showCrosshair=True)
                
                # Si se seleccionó algo válido (w>0, h>0)
                if int(r[2]) > 0 and int(r[3]) > 0:
                    x, y, w, h = int(r[0]), int(r[1]), int(r[2]), int(r[3])
                    crop = frame[y:y+h, x:x+w]
                    
                    if self.tracker is None:
                        self.tracker = person_tracker.PersonTracker()
                        
                    if self.tracker.set_target_from_crop(crop):
                        self.lbl_track_target_status.config(text="Objetivo Cargado (ROI)", fg="#2ecc71")
                        messagebox.showinfo("Éxito", "Objetivo seleccionado correctamente.")
                        break # Salir del loop y cerrar ventana
                else:
                    print("Selección cancelada o inválida. Continuando video...")
        
        cap.release()
        cv2.destroyWindow(window_name)

    def start_tracking(self):
        video_path = self.track_video_path.get()
        if not os.path.exists(video_path):
            messagebox.showerror("Error", "Video no encontrado.")
            return
            
        if self.tracker is None:
            self.tracker = person_tracker.PersonTracker()
            
        self.is_tracking = True
        self.btn_start_track.config(state="disabled")
        self.btn_stop_track.config(state="normal")
        
        threading.Thread(target=self.tracking_loop, args=(video_path,), daemon=True).start()

    def stop_tracking(self):
        self.is_tracking = False

    def tracking_loop(self, video_path):
        cap = cv2.VideoCapture(video_path)
        
        cap = cv2.VideoCapture(video_path)
        self.total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        while self.is_tracking and cap.isOpened():
            # Handle Seeking
            if self.seek_frame is not None:
                cap.set(cv2.CAP_PROP_POS_FRAMES, self.seek_frame)
                self.seek_frame = None
            
            ret, frame = cap.read()
            if not ret: break
            
            # Update Progress Bar (moved to update_ui for thread safety)
            
            # Process Frame
            # Update threshold dynamically
            self.tracker.similarity_threshold = self.threshold_scale.get()
            
            show_only = self.show_only_target_var.get()
            mode = self.track_mode_var.get()
            
            annotated_frame = self.tracker.process_frame(frame, show_only_target=show_only, mode=mode)
            
            # Update GUI
            # Update GUI
            # Resize for display
            display_h = 500
            h, w = annotated_frame.shape[:2]
            ratio = display_h / h
            display_w = int(w * ratio)
            
            resized = cv2.resize(annotated_frame, (display_w, display_h))
            rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
            img_tk = ImageTk.PhotoImage(Image.fromarray(rgb))
            
            # Calculate progress
            current_progress = 0
            if self.total_frames > 0:
                current_pos = int(cap.get(cv2.CAP_PROP_POS_FRAMES))
                current_progress = (current_pos / self.total_frames) * 100
            
            # Use after to update UI from thread safely
            self.lbl_track_video.after(0, self.update_ui, img_tk, current_progress)
            
            # Check stop
            if not self.is_tracking: break
            
        cap.release()
        self.is_tracking = False
        self.btn_start_track.after(0, lambda: self.btn_start_track.config(state="normal"))
        self.btn_stop_track.after(0, lambda: self.btn_stop_track.config(state="disabled"))
        self.lbl_track_video.after(0, lambda: self.lbl_track_video.configure(image=""))

    def update_ui(self, img_tk, progress):
        self.lbl_track_video.configure(image=img_tk)
        self.lbl_track_video.image = img_tk
        
        # Update progress bar if not seeking
        if not self.is_seeking:
            self.progress_scale.set(progress)
