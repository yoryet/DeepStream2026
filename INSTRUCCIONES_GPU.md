# Guía de Activación de Aceleración GPU (Modo TURBO)

Hemos implementado un sistema híbrido que permite usar **YOLOv8** para la detección de rostros, aprovechando tu tarjeta gráfica NVIDIA GT 1030 para acelerar el proceso.

## Paso 1: Descargar el Modelo Neural

Para que el sistema active el "Modo TURBO", necesita un archivo de modelo específico. Sin este archivo, la aplicación seguirá funcionando en modo normal (CPU).

1.  **Descarga el archivo `yolov8n-face.pt`**.
    *   Puedes buscarlo en repositorios de GitHub como `derronqi/yolov8-face`.
    *   O usa este enlace directo a un release común (verifica que sea seguro): [yolov8n-face.pt](https://github.com/derronqi/yolov8-face/releases/download/v1.0.0/yolov8n-face.pt)
    
2.  **Copia el archivo** en la carpeta principal del proyecto:
    `J:\PySearchFacePro\yolov8n-face.pt`

## Paso 2: Verificar Dependencias

El sistema usa la librería `ultralytics` que ya parece estar instalada.
Si al iniciar ves errores sobre `ultralytics`, abre una terminal en la carpeta del proyecto y ejecuta:
```bash
pip install ultralytics
```

## Paso 3: Ejecutar

Simplemente abre tu aplicación como siempre (`python face_search_tk.py`).
*   Al escanear un video, fíjate en la barra de estado.
*   Si todo está bien, dirá: **"Modo TURBO: YOLOv8-Face (GPU) Activado"**.
*   Si falta el archivo, dirá: **"Modo Estándar: CPU"**.

## Notas Técnicas
*   **Detección**: Ahora se hace en GPU (muy rápido).
*   **Reconocimiento**: Se sigue haciendo en CPU (face_recognition) por compatibilidad con tu base de datos actual.
*   **Integridad**: Si notas que el nuevo detector encuentra caras donde no las hay, puedes ajustar el "conf_thres" en `services/detectors.py`.
