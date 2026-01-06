import os
import ctypes
from ctypes import *
import time

# --- CONFIGURACIÓN DE RUTAS ---
SDK_PATH = r"r:\C plus plus\General_NetSDK_Eng_Win64_IS_V3.060.0000001.0.R.250812\Bin"
# Asegurarse de que las DLLs sean encontradas
if hasattr(os, 'add_dll_directory'):
    os.add_dll_directory(SDK_PATH)
else:
    os.environ['PATH'] = SDK_PATH + os.pathsep + os.environ['PATH']

try:
    netsdk = ctypes.WinDLL(os.path.join(SDK_PATH, "dhnetsdk.dll"))
    print("SDK cargado correctamente.")
except Exception as e:
    print(f"Error al cargar el SDK: {e}")
    exit()

# --- CONSTANTES Y TIPOS ---
LLONG = c_longlong
BYTE = c_ubyte

# Callbacks
fDisConnect = WINFUNCTYPE(None, LLONG, c_char_p, c_int, c_void_p)
fHaveReConnect = WINFUNCTYPE(None, LLONG, c_char_p, c_int, c_void_p)

# Estructuras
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

# --- APP CLASS ---
class FaceSearchApp:
    def __init__(self):
        self.login_id = 0
        self.init_sdk()

    def init_sdk(self):
        def disconnect_cb(lLoginID, pchDVRIP, nDVRPort, dwUser):
            print(f"\n[!] Dispositivo desconectado: {pchDVRIP.decode()}")
        
        self._cb_disconnect = fDisConnect(disconnect_cb)
        netsdk.CLIENT_Init(self._cb_disconnect, None)
        
        # Configurar logs para debug
        # netsdk.CLIENT_LogOpen(...) # Opcional

    def login(self, ip, port, user, pwd):
        in_param = NET_IN_LOGIN_WITH_HIGH_LEVEL_SECURITY()
        in_param.dwSize = sizeof(in_param)
        in_param.szIP = ip.encode()
        in_param.nPort = port
        in_param.szUserName = user.encode()
        in_param.szPassword = pwd.encode()

        out_param = NET_OUT_LOGIN_WITH_HIGH_LEVEL_SECURITY()
        out_param.dwSize = sizeof(out_param)

        self.login_id = netsdk.CLIENT_LoginWithHighLevelSecurity(byref(in_param), byref(out_param))
        if self.login_id != 0:
            print(f"[*] Login exitoso en {ip}")
            return True
        else:
            err = netsdk.CLIENT_GetLastError()
            print(f"[X] Error en Login: {err}")
            return False

    def search_face(self, image_path, start_dt, end_dt, channel=0):
        if not os.path.exists(image_path):
            print(f"[X] Imagen no encontrada: {image_path}")
            return

        with open(image_path, "rb") as f:
            img_data = f.read()
        
        img_buffer = create_string_buffer(img_data, len(img_data))

        in_f = NET_IN_STARTFIND_FACERECONGNITION()
        in_f.dwSize = sizeof(in_f)
        in_f.nChannelID = channel
        in_f.pBuffer = cast(img_buffer, c_void_p)
        in_f.nBufferLen = len(img_data)

        in_f.stFilterInfo.dwSize = sizeof(NET_FACERECOGNITION_FILTER_INFO)
        in_f.stFilterInfo.stStartTime = NET_TIME(*start_dt)
        in_f.stFilterInfo.stEndTime = NET_TIME(*end_dt)
        in_f.stFilterInfo.nChannelID = channel

        in_f.stMatchOptions.dwSize = sizeof(NET_FACERECOGNITION_MATCH_OPTIONS)
        in_f.stMatchOptions.nSimilarity = 80

        out_f = NET_OUT_STARTFIND_FACERECONGNITION()
        out_f.dwSize = sizeof(out_f)

        print(f"[*] Iniciando búsqueda en canal {channel}...")
        ret = netsdk.CLIENT_StartFindFaceRecognition(self.login_id, byref(in_f), byref(out_f), 5000)
        
        if ret:
            print(f"[*] Búsqueda iniciada. Handle: {out_f.lFindHandle}, Total: {out_f.nTotalCount}")
            # Aquí iría el DoFind para traer los resultados
            netsdk.CLIENT_StopFindFaceRecognition(out_f.lFindHandle)
        else:
            print(f"[X] Error en StartFind: {netsdk.CLIENT_GetLastError()}")

    def cleanup(self):
        if self.login_id:
            netsdk.CLIENT_Logout(self.login_id)
        netsdk.CLIENT_Cleanup()
        print("[*] SDK Limpiado.")

if __name__ == "__main__":
    app = FaceSearchApp()
    
    # --- DATOS DE PRUEBA (MODIFICAR) ---
    IP = "192.168.1.108"
    PORT = 37777
    USER = "admin"
    PWD = "password123"
    
    IMG = "test_face.jpg"
    START = (2024, 1, 1, 0, 0, 0)
    END = (2024, 1, 2, 23, 59, 59)
    # ----------------------------------

    if app.login(IP, PORT, USER, PWD):
        app.search_face(IMG, START, END)
    
    app.cleanup()
