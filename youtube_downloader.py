import tkinter as tk
from tkinter import filedialog, messagebox
import ttkbootstrap as ttk
from ttkbootstrap.constants import *
import yt_dlp
import threading
import os

class YouTubeDownloaderApp(ttk.Window):
    def __init__(self):
        super().__init__(themename="superhero")
        self.title("YouTube Downloader")
        self.geometry("600x450")
        self.resizable(False, False)

        self.download_folder = tk.StringVar(value=os.path.join(os.path.expanduser("~"), "Downloads"))
        self.download_type = tk.StringVar(value="video")
        self.url_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Listo")
        self.is_downloading = False

        self.create_widgets()

    def create_widgets(self):
        # Main Container
        main_frame = ttk.Frame(self, padding=20)
        main_frame.pack(fill=BOTH, expand=YES)

        # Title
        title_label = ttk.Label(main_frame, text="Descargador de YouTube", font=("Helvetica", 18, "bold"))
        title_label.pack(pady=(0, 20))

        # URL Input
        url_frame = ttk.Labelframe(main_frame, text="URL del Video", padding=10)
        url_frame.pack(fill=X, pady=5)
        
        self.url_entry = ttk.Entry(url_frame, textvariable=self.url_var, width=50)
        self.url_entry.pack(side=LEFT, fill=X, expand=YES, padx=(0, 10))
        
        analyze_btn = ttk.Button(url_frame, text="Analizar", command=self.analyze_link, bootstyle=INFO)
        analyze_btn.pack(side=RIGHT)

        # Settings
        settings_frame = ttk.Labelframe(main_frame, text="Configuración", padding=10)
        settings_frame.pack(fill=X, pady=10)

        # Type Selection
        type_frame = ttk.Frame(settings_frame)
        type_frame.pack(fill=X, pady=5)
        
        ttk.Label(type_frame, text="Tipo:").pack(side=LEFT, padx=(0, 10))
        ttk.Radiobutton(type_frame, text="Video", variable=self.download_type, value="video", command=self.update_options).pack(side=LEFT, padx=5)
        ttk.Radiobutton(type_frame, text="Audio", variable=self.download_type, value="audio", command=self.update_options).pack(side=LEFT, padx=5)

        # Quality Selection
        quality_frame = ttk.Frame(settings_frame)
        quality_frame.pack(fill=X, pady=5)
        
        ttk.Label(quality_frame, text="Calidad:").pack(side=LEFT, padx=(0, 10))
        self.quality_combo = ttk.Combobox(quality_frame, state="readonly", width=20)
        self.quality_combo.pack(side=LEFT)
        self.quality_combo.set("Mejor disponible")

        # Folder Selection
        folder_frame = ttk.Frame(settings_frame)
        folder_frame.pack(fill=X, pady=5)
        
        ttk.Label(folder_frame, text="Carpeta:").pack(side=LEFT, padx=(0, 10))
        ttk.Entry(folder_frame, textvariable=self.download_folder, state="readonly").pack(side=LEFT, fill=X, expand=YES, padx=(0, 10))
        ttk.Button(folder_frame, text="Examinar", command=self.browse_folder, bootstyle=SECONDARY).pack(side=RIGHT)

        # Progress
        self.progress = ttk.Progressbar(main_frame, length=100, mode='determinate', bootstyle=SUCCESS)
        self.progress.pack(fill=X, pady=20)

        # Status and Download Button
        bottom_frame = ttk.Frame(main_frame)
        bottom_frame.pack(fill=X, pady=5)
        
        self.status_label = ttk.Label(bottom_frame, textvariable=self.status_var, font=("Helvetica", 9), bootstyle=SECONDARY)
        self.status_label.pack(side=LEFT)

        self.download_btn = ttk.Button(bottom_frame, text="Descargar", command=self.start_download, bootstyle=PRIMARY, width=20)
        self.download_btn.pack(side=RIGHT)

        self.update_options()

    def update_options(self):
        if self.download_type.get() == "video":
            self.quality_combo['values'] = ["Mejor disponible", "1080p", "720p", "480p", "360p"]
        else:
            self.quality_combo['values'] = ["Mejor calidad (MP3)", "192 kbps", "128 kbps"]
        self.quality_combo.current(0)

    def browse_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.download_folder.set(folder)

    def analyze_link(self):
        url = self.url_var.get()
        if not url:
            messagebox.showwarning("Aviso", "Por favor ingrese una URL primero.")
            return
        
        self.status_var.set("Analizando enlace...")
        self.create_thread(self._analyze_thread, url)

    def _analyze_thread(self, url):
        try:
            ydl_opts = {'quiet': True}
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                title = info.get('title', 'Video desconocido')
                self.after(0, lambda: self.status_var.set(f"Encontrado: {title}"))
        except Exception as e:
            self.after(0, lambda: self.status_var.set(f"Error al analizar"))
            self.after(0, lambda: messagebox.showerror("Error", f"No se pudo analizar el video:\n{str(e)}"))

    def start_download(self):
        if self.is_downloading:
            return
            
        url = self.url_var.get()
        if not url:
            messagebox.showwarning("Aviso", "Por favor ingrese una URL.")
            return

        self.is_downloading = True
        self.download_btn.configure(state="disabled")
        self.progress['value'] = 0
        self.status_var.set("Iniciando descarga...")
        
        self.create_thread(self._download_thread, url)

    def create_thread(self, target, *args):
        thread = threading.Thread(target=target, args=args)
        thread.daemon = True
        thread.start()

    def _progress_hook(self, d):
        if d['status'] == 'downloading':
            try:
                p = d.get('_percent_str', '0%').replace('%', '')
                progress = float(p)
                self.after(0, lambda: self.progress.configure(value=progress))
                self.after(0, lambda: self.status_var.set(f"Descargando: {progress}%"))
            except:
                pass
        elif d['status'] == 'finished':
            self.after(0, lambda: self.status_var.set("Procesando descarga final..."))

    def _download_thread(self, url):
        folder = self.download_folder.get()
        dtype = self.download_type.get()
        quality_sel = self.quality_combo.get()

        ydl_opts = {
            'outtmpl': os.path.join(folder, '%(title)s.%(ext)s'),
            'progress_hooks': [self._progress_hook],
            'quiet': True,
            'no_warnings': True,
        }

        if dtype == "audio":
            ydl_opts.update({
                'format': 'bestaudio/best',
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                }],
            })
            # Simple mapping for quality settings
            if "128" in quality_sel:
                ydl_opts['postprocessors'][0]['preferredquality'] = '128'
        else:
            # Video
            if quality_sel == "Mejor disponible":
                ydl_opts['format'] = 'bestvideo+bestaudio/best'
            else:
                # Try to get specific height, fallback to best
                height = quality_sel.replace('p', '')
                ydl_opts['format'] = f'bestvideo[height<={height}]+bestaudio/best[height<={height}]/best'

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
            
            self.after(0, lambda: self.status_var.set("¡Descarga completada!"))
            self.after(0, lambda: messagebox.showinfo("Éxito", "La descarga se completó correctamente."))
        except Exception as e:
            self.after(0, lambda: self.status_var.set("Error en la descarga"))
            self.after(0, lambda: messagebox.showerror("Error", f"Ocurrió un error:\n{str(e)}"))
        finally:
            self.is_downloading = False
            self.after(0, lambda: self.download_btn.configure(state="normal"))
            self.after(0, lambda: self.progress.configure(value=0))

if __name__ == "__main__":
    app = YouTubeDownloaderApp()
    app.mainloop()
