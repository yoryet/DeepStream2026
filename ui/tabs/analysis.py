import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
import uuid
import cv2
import threading
import tempfile
import shutil
from datetime import datetime, timedelta
from PIL import Image, ImageTk
import numpy as np

from ui.modals import AddPersonModal

# Adjust imports based on project structure
# Assuming we can importing 'config' from root?
# We might need to handle imports carefully if running from root.
# face_search_tk runs from root, so imports should be relative to root.

class AnalysisTab:
    def __init__(self, notebook, app_context):
        """
        app_context: Reference to the main FaceSearchApp instance (to access scanner, etc.)
        """
        self.app = app_context
        self.tab = tk.Frame(notebook, bg="#2c3e50")
        notebook.add(self.tab, text="Análisis de Video")
        
        # State Data
        self.clusters_data = []
        self.selected_cluster_ids = set()
        self.cluster_ui_refs = {}
        self.anl_images_ref = []
        
        # UI vars
        self.anl_video_path_var = tk.StringVar()
        self.anl_grouping_threshold = tk.DoubleVar(value=0.6)
        self.anl_min_quality = tk.IntVar(value=100)
        self.anl_min_quality = tk.IntVar(value=100)
        self.show_preview_var = tk.BooleanVar(value=True)
        self.anl_fast_mode = tk.BooleanVar(value=True) # Default to Fast Mode
        self.min_face_size_var = tk.StringVar(value="Todos (>5%)") # Variable para el Combobox
        
        self.setup_ui()

    def setup_ui(self):
        # Main Container
        main_tab = self.tab
        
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
        self.ent_anl_video = tk.Entry(controls_frame, textvariable=self.anl_video_path_var, width=50)
        self.ent_anl_video.grid(row=0, column=1, padx=5, pady=5, columnspan=2)
        tk.Button(controls_frame, text="Examinar...", command=self.browse_analysis_video, bg="#3498db", fg="white").grid(row=0, column=3, padx=5, pady=5)
        
        # Parameters
        tk.Label(controls_frame, text="Sensibilidad Agrupamiento:", bg="#2c3e50", fg="white").grid(row=1, column=0, padx=5, pady=5, sticky="e")
        tk.Scale(controls_frame, from_=0.3, to=0.8, resolution=0.05, orient="horizontal", variable=self.anl_grouping_threshold, 
                 bg="#2c3e50", fg="white", highlightthickness=0).grid(row=1, column=1, sticky="ew", padx=5)
        
        tk.Label(controls_frame, text="Calidad Mínima:", bg="#2c3e50", fg="white").grid(row=1, column=2, padx=5, pady=5, sticky="e")
        tk.Scale(controls_frame, from_=0, to=250, orient="horizontal", variable=self.anl_min_quality, 
                 bg="#2c3e50", fg="white", highlightthickness=0, label="Nitidez (Score)").grid(row=1, column=3, sticky="ew", padx=5)

        # Filtro de Tamaño de Rostro
        tk.Label(controls_frame, text="Tamaño Mín. Rostro:", bg="#2c3e50", fg="white").grid(row=2, column=0, padx=5, pady=5, sticky="e")
        self.combo_size = ttk.Combobox(controls_frame, textvariable=self.min_face_size_var, state="readonly", width=15)
        self.combo_size['values'] = ("Todos (>0%)", "Pequeño (>10%)", "Mediano (>25%)", "Grande (>50%)")
        self.combo_size.grid(row=2, column=1, padx=5, pady=5, sticky="w")
        
        # Actions Frame
        actions_subframe = tk.Frame(controls_frame, bg="#2c3e50")
        actions_subframe.grid(row=3, column=0, columnspan=4, pady=10)

        self.cb_preview = tk.Checkbutton(actions_subframe, text="Mostrar Vista Previa", variable=self.show_preview_var, 
                                         bg="#2c3e50", fg="white", selectcolor="#2c3e50", activebackground="#2c3e50", activeforeground="white")
        self.cb_preview.pack(side="top", pady=(0, 5))

        self.cb_fast = tk.Checkbutton(actions_subframe, text="Modo Velocidad (Saltar Frames)", variable=self.anl_fast_mode, 
                                         bg="#2c3e50", fg="white", selectcolor="#2c3e50", activebackground="#2c3e50", activeforeground="white")
        self.cb_fast.pack(side="top", pady=(0, 5))

        self.btn_start_scan = tk.Button(actions_subframe, text="▶ INICIAR ESCANEO", command=self.start_video_scan, 
                                        bg="#27ae60", fg="white", font=("Arial", 11, "bold"), width=20)
        self.btn_start_scan.pack(side="left", padx=5)

        self.btn_stop_scan = tk.Button(actions_subframe, text="⏹ DETENER", command=self.stop_video_scan, 
                                       bg="#c0392b", fg="white", font=("Arial", 11, "bold"), width=15, state="disabled")
        self.btn_stop_scan.pack(side="left", padx=5)
        
        # Progress Bar
        self.anl_progress = ttk.Progressbar(controls_frame, orient="horizontal", length=100, mode="determinate")
        self.anl_progress.grid(row=4, column=0, columnspan=4, sticky="ew", padx=10, pady=5)
        
        self.lbl_anl_status = tk.Label(controls_frame, text="Listo para escanear.", bg="#2c3e50", fg="#bdc3c7")
        self.lbl_anl_status.grid(row=5, column=0, columnspan=4)
        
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
        self.app.is_scanning = True # Sync with app state if needed, or manage here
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
        
        # Delegate to APP's scanner service (which runs in background)
        # We define callbacks here to update THIS tab's UI
        
        config = {
             'grouping_threshold': self.anl_grouping_threshold.get(),
             'min_quality': self.anl_min_quality.get(),
             'show_preview': self.show_preview_var.get(),
             'frame_skip': 15 if self.anl_fast_mode.get() else 5,
             'min_face_size_str': self.min_face_size_var.get()
        }
        
        callbacks = {
             'on_status': lambda msg: self.update_status(msg),
             'on_progress': lambda val: self.update_progress(val),
             'on_preview': lambda img: self.update_preview(img),
             'on_finish': lambda c: self.on_scan_finish(c),
             'on_error': lambda err: self.on_scan_error(err)
        }
        
        # Run scanner via App's scanner instance
        threading.Thread(target=self.app.scanner.scan, args=(video_path, config, callbacks), daemon=True).start()

    def stop_video_scan(self):
        self.app.scanner.stop()
        self.lbl_anl_status.config(text="Deteniendo escaneo...")
        self.btn_stop_scan.config(state="disabled")

    # --- UI Update Callbacks (Thread Safe via .after called by scanner service? No, scanner service calls directly from thread, so we must use .after here if service doesn't)
    # Actually, let's assume service calls these plain. We need .after.
    # WAIT: In the previous implementation, I put .after inside the callbacks definition!
    # Let's do the same pattern here.
    
    def update_status(self, msg):
        self.tab.after(0, lambda: self.lbl_anl_status.config(text=msg))

    def update_progress(self, val):
        self.tab.after(0, lambda: self.anl_progress.configure(value=val))

    def update_preview(self, pil_img):
        def _update():
            tk_img = ImageTk.PhotoImage(pil_img)
            self.anl_video_label.config(image=tk_img)
            self.anl_video_label.image = tk_img 
        self.tab.after(0, _update)

    def on_scan_finish(self, clusters):
        def _finish():
            self.clusters_data = clusters
            self._display_analysis_results()
            self.reset_scan_ui()
        self.tab.after(0, _finish)

    def on_scan_error(self, err):
        def _error():
            messagebox.showerror("Error", err)
            self.reset_scan_ui()
        self.tab.after(0, _error)

    def reset_scan_ui(self):
        self.btn_start_scan.config(state="normal", text="▶ INICIAR ESCANEO")
        self.btn_stop_scan.config(state="disabled")
        self.app.is_scanning = False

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
        dialog = CandidateSelectionDialog(self.tab, cluster, self.app)
        self.tab.wait_window(dialog)
        
    def toggle_cluster_selection(self, cluster_id):
        if cluster_id in self.selected_cluster_ids:
            self.selected_cluster_ids.remove(cluster_id)
            bg_color = "#2c3e50"; bd_width = 2
        else:
            self.selected_cluster_ids.add(cluster_id)
            bg_color = "#27ae60"; bd_width = 4
            
        if cluster_id in self.cluster_ui_refs:
            frame, lbl_info = self.cluster_ui_refs[cluster_id]
            try:
                frame.config(bg=bg_color, bd=bd_width)
                lbl_info.config(bg=bg_color)
            except Exception: pass 

        if len(self.selected_cluster_ids) >= 2:
            self.btn_merge_clusters.config(state="normal")
        else:
            self.btn_merge_clusters.config(state="disabled")

    def merge_selected_clusters(self):
        if len(self.selected_cluster_ids) < 2: return
        
        to_merge = [c for c in self.clusters_data if c["id"] in self.selected_cluster_ids]
        if len(to_merge) < 2: return
        
        new_id = str(uuid.uuid4())
        all_candidates = []
        all_timestamps = []
        total_count = 0
        
        for c in to_merge:
            all_candidates.extend(c["candidates"])
            all_timestamps.extend(c["timestamps"])
            total_count += c["count"]
            
        all_candidates.sort(key=lambda x: x["score"], reverse=True)
        if len(all_candidates) > 50: all_candidates = all_candidates[:50]
            
        best_cluster = max(to_merge, key=lambda c: c["best_image"]["score"])
        final_best_image = best_cluster["best_image"]
        all_timestamps.sort()
        
        new_cluster = {
            "id": new_id,
            "best_image": final_best_image,
            "candidates": all_candidates,
            "count": total_count,
            "timestamps": all_timestamps
        }
        
        self.clusters_data = [c for c in self.clusters_data if c["id"] not in self.selected_cluster_ids]
        self.clusters_data.append(new_cluster)
        self.clusters_data.sort(key=lambda x: x["count"], reverse=True)
        
        self.selected_cluster_ids.clear()
        self.btn_merge_clusters.config(state="disabled")
        self._display_analysis_results()
        
        messagebox.showinfo("Éxito", f"Se han unificado {len(to_merge)} grupos en un nuevo perfil.")


class CandidateSelectionDialog(tk.Toplevel):
    def __init__(self, parent, cluster, app_context):
        super().__init__(parent)
        self.title("Selección de Candidatos")
        self.geometry("900x700")
        self.config(bg="#2c3e50")
        
        self.cluster = cluster
        self.app = app_context
        self.candidates = cluster.get("candidates", [])
        self.selected_indices = set()
        
        # Pre-select top 10 by score
        for i in range(min(len(self.candidates), 10)):
            self.selected_indices.add(i)
            
        self.setup_ui()
        
    def setup_ui(self):
        # Header
        header = tk.Frame(self, bg="#2c3e50")
        header.pack(fill="x", padx=10, pady=10)
        tk.Label(header, text="Seleccione las mejores capturas para el perfil", 
                 bg="#2c3e50", fg="white", font=("Arial", 12, "bold")).pack()
        tk.Label(header, text="Recomendación: Elija ángulos variados. Las imágenes seleccionadas se usarán para crear el perfil.", 
                 bg="#2c3e50", fg="#bdc3c7").pack()

        # Canvas for Grid
        container = tk.Frame(self, bg="#34495e")
        container.pack(fill="both", expand=True, padx=10, pady=5)
        
        self.canvas = tk.Canvas(container, bg="#34495e", highlightthickness=0)
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=self.canvas.yview)
        
        self.grid_frame = tk.Frame(self.canvas, bg="#34495e")
        
        self.canvas.create_window((0, 0), window=self.grid_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        
        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        self.grid_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        
        # Items
        cols = 5
        self.check_vars = {}
        self.tk_imgs = [] # Keep refs
        
        for i, cand in enumerate(self.candidates):
            row = i // cols
            col = i % cols
            
            frame = tk.Frame(self.grid_frame, bg="#2c3e50", bd=2, relief="groove")
            frame.grid(row=row, column=col, padx=5, pady=5)
            
            # Convert CV2 to PIL
            cv_img = cand["frame"] # These are crops
            cv_img = cv2.resize(cv_img, (150, 150))
            pil_img = Image.fromarray(cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB))
            tk_img = ImageTk.PhotoImage(pil_img)
            self.tk_imgs.append(tk_img)
            
            lbl = tk.Label(frame, image=tk_img, bg="black")
            lbl.pack(padx=2, pady=2)
            
            var = tk.BooleanVar(value=(i in self.selected_indices))
            self.check_vars[i] = var
            
            cb = tk.Checkbutton(frame, text=f"Score: {cand['score']:.1f}", variable=var, 
                                bg="#2c3e50", fg="white", selectcolor="#2c3e50", activebackground="#2c3e50", activeforeground="white")
            cb.pack()

        # Footer Actions
        footer = tk.Frame(self, bg="#2c3e50")
        footer.pack(fill="x", padx=10, pady=10)
        
        tk.Button(footer, text="Cancelar", command=self.destroy, bg="#c0392b", fg="white").pack(side="right", padx=5)
        tk.Button(footer, text="Continuar a Guardar Persona ➤", command=self.confirm_selection, 
                  bg="#27ae60", fg="white", font=("Arial", 11, "bold")).pack(side="right", padx=5)

    def confirm_selection(self):
        selected_candidates = [self.candidates[i] for i, var in self.check_vars.items() if var.get()]
        
        if not selected_candidates:
            messagebox.showwarning("Atención", "Seleccione al menos una imagen.")
            return
            
        # Save to temp
        temp_dir = os.path.join(tempfile.gettempdir(), "face_search_pro_candidates")
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)
        os.makedirs(temp_dir)
        
        file_paths = []
        try:
            for i, cand in enumerate(selected_candidates):
                # Use scan frame crop
                # Ideally we might want the full frame context, but the crop is what we have readily as "best_image" logic usually focuses on face.
                # cand['frame'] is the face crop.
                # If we want better recognition, maybe a slightly larger crop?
                # The scanner already includes margins? Let's assume yes or sufficient.
                
                path = os.path.join(temp_dir, f"candidate_{i}.jpg")
                img_bgr = cand["frame"]
                cv2.imwrite(path, img_bgr)
                file_paths.append(path)
                
            # Open Add Dialog
            # We need to close this dialog first, or keep it as parent?
            self.destroy()
            
            # Invoke AddPersonModal
            # We need reference to main app to anchor it properly or just self.master?
            # AnalysisTab -> self.tab is master.
            
            # Issue: AddPersonModal constructs.
            AddPersonModal(self.master, image_paths=file_paths)
            
        except Exception as e:
            messagebox.showerror("Error", f"Error preparando imágenes: {e}")
