import os

file_path = r"j:\PySearchFacePro\face_search_tk.py"

with open(file_path, "r", encoding="utf-8") as f:
    lines = f.readlines()

new_lines = []
i = 0

while i < len(lines):
    line = lines[i]
    stripped = line.strip()
    
    # 1. __init__: Add self.selected_video_paths = []
    if 'self.ref_encoding = None # Initialize ref_encoding' in line:
        new_lines.append(line)
        new_lines.append('        self.selected_video_paths = [] # Store list of selected video files\n')
        i += 1
        continue
        
    # 2. browse_video: Update
    if 'def browse_video(self):' in line:
        new_lines.append(line)
        new_lines.append('        filenames = filedialog.askopenfilenames(filetypes=[("Archivos de Video", "*.mp4 *.avi *.mkv *.dav *.mov")])\n')
        new_lines.append('        if filenames:\n')
        new_lines.append('            self.selected_video_paths = list(filenames)\n')
        new_lines.append('            if len(filenames) == 1:\n')
        new_lines.append('                self.video_path_var.set(filenames[0])\n')
        new_lines.append('            else:\n')
        new_lines.append('                self.video_path_var.set(f"{len(filenames)} archivos seleccionados")\n')
        
        i += 1
        while i < len(lines):
            if lines[i].strip().startswith('def '):
                break
            if lines[i].strip().startswith('filename =') or lines[i].strip().startswith('if filename:') or lines[i].strip().startswith('self.video_path_var.set'):
                 i += 1
                 continue
            break
        continue

    # 3. select_roi: Update
    if 'def select_roi(self):' in line:
        new_lines.append(line)
        new_lines.append('        video_path = self.video_path_var.get()\n')
        new_lines.append('        # Handle multiple files: use the first one\n')
        new_lines.append('        if hasattr(self, "selected_video_paths") and self.selected_video_paths and "archivos seleccionados" in video_path:\n')
        new_lines.append('             video_path = self.selected_video_paths[0]\n')
        new_lines.append('        if not os.path.exists(video_path):\n')
        new_lines.append('            messagebox.showerror("Error", "Seleccione un video válido primero.")\n')
        new_lines.append('            return\n')
        
        i += 1
        while i < len(lines):
             l = lines[i].strip()
             if l.startswith('video_path =') or l.startswith('if not os.path.exists') or l.startswith('messagebox.showerror') or l.startswith('return'):
                 i += 1
                 continue
             break
        continue

    # 4. select_zoom_roi: Update
    if 'def select_zoom_roi(self):' in line:
        new_lines.append(line)
        new_lines.append('        # Re-use the ROI selection logic but for Zoom\n')
        new_lines.append('        video_path = self.video_path_var.get()\n')
        new_lines.append('        # Handle multiple files: use the first one\n')
        new_lines.append('        if hasattr(self, "selected_video_paths") and self.selected_video_paths and "archivos seleccionados" in video_path:\n')
        new_lines.append('             video_path = self.selected_video_paths[0]\n')
        new_lines.append('        if not os.path.exists(video_path):\n')
        new_lines.append('            messagebox.showerror("Error", "Seleccione un video válido primero.")\n')
        new_lines.append('            return\n')
        
        i += 1
        while i < len(lines):
             l = lines[i].strip()
             if l.startswith('# Re-use') or l.startswith('video_path =') or l.startswith('if not os.path.exists') or l.startswith('messagebox.showerror') or l.startswith('return'):
                 i += 1
                 continue
             break
        continue

    # 5. start_search: Update
    if 'elif mode == "local":' in line:
        new_lines.append(line)
        new_lines.append('            video_input = self.video_path_var.get()\n')
        new_lines.append('            video_paths = []\n')
        new_lines.append('            \n')
        new_lines.append('            if hasattr(self, "selected_video_paths") and self.selected_video_paths and "archivos seleccionados" in video_input:\n')
        new_lines.append('                video_paths = self.selected_video_paths\n')
        new_lines.append('            else:\n')
        new_lines.append('                if video_input:\n')
        new_lines.append('                    video_paths = [video_input]\n')
        new_lines.append('            \n')
        new_lines.append('            if not video_paths or not os.path.exists(video_paths[0]):\n')
        new_lines.append('                messagebox.showerror("Error", "Archivo de video no encontrado.")\n')
        new_lines.append('                return\n')
        
        i += 1
        while i < len(lines):
             l = lines[i].strip()
             if l.startswith('video_path =') or l.startswith('if not os.path.exists') or l.startswith('messagebox.showerror') or l.startswith('return'):
                 i += 1
                 continue
             break
        continue

    # 6. start_search thread call
    if 'target=self._search_local_thread' in line:
        new_lines.append(line.replace('video_path', 'video_paths'))
        i += 1
        continue

    # 7. _search_local_thread signature
    if 'def _search_local_thread(self, img_path, video_path, search_mode, my_search_id):' in line:
        new_lines.append('    def _search_local_thread(self, img_path, video_paths, search_mode, my_search_id):\n')
        i += 1
        continue

    # 8. _search_local_thread DB insert
    if 'cursor.execute("INSERT INTO sesiones_busqueda' in line:
        new_lines.append('            # Create a summary of video paths for the DB\n')
        new_lines.append('            if len(video_paths) == 1:\n')
        new_lines.append('                video_summary = video_paths[0]\n')
        new_lines.append('            else:\n')
        new_lines.append('                video_summary = f"Lote de {len(video_paths)} videos: {os.path.basename(video_paths[0])}..."\n')
        new_lines.append('                \n')
        new_lines.append('            cursor.execute("INSERT INTO sesiones_busqueda (fecha_inicio, tipo, objetivo, configuracion) VALUES (?, ?, ?, ?)",\n')
        new_lines.append('                           (start_time, "VIDEO_LOCAL", video_summary, "Default"))\n')
        
        i += 1
        if i < len(lines): i += 1 
        continue

    # 9. _search_local_thread LOOP
    if 'cap = cv2.VideoCapture(video_path)' in line:
        # Init matches_found outside loop
        new_lines.append('        matches_found = 0\n')
        new_lines.append('        # --- ITERATE OVER VIDEOS ---\n')
        new_lines.append('        for v_idx, video_path in enumerate(video_paths):\n')
        new_lines.append('            if not self.is_searching or self.search_id != my_search_id:\n')
        new_lines.append('                break\n')
        new_lines.append('                \n')
        new_lines.append('            self.log(f"--- Procesando Video {v_idx+1}/{len(video_paths)}: {os.path.basename(video_path)} ---")\n')
        new_lines.append('\n')
        
        new_lines.append('            cap = cv2.VideoCapture(video_path)\n')
        i += 1
        
        while i < len(lines):
            l = lines[i]
            if 'cap.release()' in l:
                new_lines.append('            cap.release()\n')
                i += 1
                break
            
            # Handle error return
            if 'self.log("Error al abrir el video.")' in l:
                 new_lines.append('            self.log(f"Error al abrir el video: {video_path}")\n')
                 i += 1
                 if i+2 < len(lines) and 'return' in lines[i+2]:
                     i += 3
                     new_lines.append('            continue\n')
                 continue
            
            # Handle matches_found = 0 inside loop
            if 'matches_found = 0' in l:
                # Skip it, we initialized outside.
                # But we need frame_count = 0
                # If frame_count is on previous line, it was already added.
                # If they are in same block, we just skip matches_found.
                i += 1
                continue

            new_lines.append('    ' + l) # Add 4 spaces
            i += 1
        continue

    new_lines.append(line)
    i += 1

with open(file_path, "w", encoding="utf-8") as f:
    f.writelines(new_lines)

print("Applied multi-video patch successfully.")
