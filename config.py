import os
import sys

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
        if getattr(sys, 'frozen', False) and not hasattr(sys, '_MEIPASS'):
             internal_path = os.path.join(os.path.dirname(sys.executable), "_internal")
             if os.path.exists(internal_path):
                 base_path = internal_path
    return os.path.join(base_path, relative_path)

# --- RUTAS ---
MATCH_SOUND_PATH = resource_path(os.path.join("Sounds", "sweetener.wav"))
SDK_PATH = resource_path("Bin")
DEFAULT_ICON = resource_path("face.ico")

# Fallback para SDK en desarrollo
if not os.path.exists(SDK_PATH):
     SDK_PATH = r"r:\C plus plus\General_NetSDK_Eng_Win64_IS_V3.060.0000001.0.R.250812\Bin"

# --- BASE DE DATOS ---
if getattr(sys, 'frozen', False):
    ROOT_DB = os.path.join(os.path.dirname(sys.executable), "face_search.db")
    INTERNAL_DB = os.path.join(os.path.dirname(sys.executable), "_internal", "face_search.db")
    
    if os.path.exists(INTERNAL_DB):
        DB_PATH = INTERNAL_DB
    elif os.path.exists(ROOT_DB):
        DB_PATH = ROOT_DB
    else:
        DB_PATH = ROOT_DB
else:
    if os.path.exists("face_search.db"):
        DB_PATH = os.path.abspath("face_search.db")
    else:
        # Retrocompatibilidad
        DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "face_search.db"))

print(f"[CONFIG] Usando Base de Datos en: {DB_PATH}")

# --- UI CONSTANTS ---
THEME_BG = "#2c3e50"
THEME_FG = "white"
HEADER_BG = "#34495e"
ACCENT_COLOR = "#3498db"
SUCCESS_COLOR = "#27ae60"
ERROR_COLOR = "#c0392b"
