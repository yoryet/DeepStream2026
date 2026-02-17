# Guía de Compilación con Auto Py To Exe

Sigue estos pasos para compilar la aplicación **PySearchFacePro** en un ejecutable portable.

## 1. Abrir Auto Py To Exe
Abre una terminal y ejecuta:
```bash
auto-py-to-exe
```
(Si no abre, instala primero: `pip install auto-py-to-exe`)

## 2. Configuración Principal
Una vez abierta la ventana:

1.  **Script Location (Ubicación del Script)**: 
    *   Selecciona el archivo: `j:/PySearchFacePro/main.py`
2.  **Onefile (Un Archivo) vs One Directory (Un Directorio)**:
    *   Selecciona **One Directory** (Carpeta).
    *   *¿Por qué?*: "OneFile" es muy lento al iniciar porque tiene que descomprimir librerías pesadas como PyTorch y ONNX cada vez que abres la app. "One Directory" es instantáneo y más estable.
3.  **Console Window (Ventana de Consola)**:
    *   Selecciona **Window Based (Hide the console)** (Basado en Ventana).

## 3. Additional Files (Archivos Adicionales)
Esta es la parte más importante. Debes agregar las carpetas y archivos necesarios.

Haz clic en **"Add Folder" (Añadir Carpeta)** para cada uno:
| Carpeta Origen | Destino (Escribir tal cual) | Importancia |
| :--- | :--- | :--- |
| `j:/PySearchFacePro/Bin` | `Bin` | **Crítico** (SDK Cámaras) |
| `j:/PySearchFacePro/Sounds` | `Sounds` | Sonidos de alerta |
| `j:/PySearchFacePro/ui` | `ui` | Interfaz Gráfica |
| `j:/PySearchFacePro/core` | `core` | Base de Datos |
| `j:/PySearchFacePro/services` | `services` | Lógica de Escaneo |
| `j:/PySearchFacePro/sdk` | `sdk` | Cliente SDK |

Haz clic en **"Add Files" (Añadir Archivos)** para modelos y config:
| Archivo Origen | Destino | Importancia |
| :--- | :--- | :--- |
| `j:/PySearchFacePro/yolov8n-face.onnx` | `.` (Punto = Raíz) | **Crítico** (IA Rápida) |
| `j:/PySearchFacePro/yolov8n-face.pt` | `.` | Modelo Respaldo |
| `j:/PySearchFacePro/config.py` | `.` | Configuración |

## 4. Advanced (Avanzado) -> Hidden Imports
Algunas librerías no se detectan automáticamente. En la sección **--hidden-import**, añade una por una (dale al más `+`):

*   `face_recognition`
*   `face_recognition_models`
*   `onnxruntime`
*   `ultralytics`
*   `numpy`
*   `PIL`
*   `cv2`
*   `sqlite3`

## 5. Compilar
1.  Haz clic en el botón grande azul **CONVERT .PY TO .EXE**.
2.  Espera unos minutos.
3.  Al finalizar, haz clic en **OPEN OUTPUT FOLDER**.
4.  Verás una carpeta llamada `main` (puedes renombrarla a `BuscadorFacial`). Dentro está el ejecutable `main.exe`.

---

## Opción Rápida (Línea de Comandos)
Si prefieres no configurar todo manualmente, simplemente copia y pega este comando en tu terminal dentro de la carpeta del proyecto:

```powershell
pyinstaller --noconfirm --onedir --windowed --name "BuscadorFacialPro" --add-data "j:/PySearchFacePro/Bin;Bin" --add-data "j:/PySearchFacePro/Sounds;Sounds" --add-data "j:/PySearchFacePro/ui;ui" --add-data "j:/PySearchFacePro/core;core" --add-data "j:/PySearchFacePro/services;services" --add-data "j:/PySearchFacePro/sdk;sdk" --add-data "j:/PySearchFacePro/yolov8n-face.onnx;." --add-data "j:/PySearchFacePro/yolov8n-face.pt;." --add-data "j:/PySearchFacePro/config.py;." --hidden-import "face_recognition" --hidden-import "face_recognition_models" --hidden-import "onnxruntime" --hidden-import "ultralytics" "j:/PySearchFacePro/main.py"
```
