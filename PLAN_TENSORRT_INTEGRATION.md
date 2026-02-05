# Plan de Integración de Aceleración GPU y TensorRT

Este documento detalla los pasos para migrar el motor de reconocimiento facial actual (basado en CPU/`face_recognition`) a una arquitectura de alto rendimiento acelerada por GPU usando **NVIDIA TensorRT**.

## Fase 1: Verificación de Entorno y Prerrequisitos

Antes de instalar nada, debemos asegurar que el hardware y controladores están listos.

1.  **Verificar Controlador NVIDIA**:
    *   Comando en terminal (PowerShell): `nvidia-smi`
    *   Objetivo: Ver la versión de CUDA soportada (ej. 11.8, 12.1).

2.  **Instalar CUDA Toolkit y CuDNN**:
    *   Se requiere tener instaladas las librerías DLL de CUDA y CuDNN en el sistema o en el entorno virtual.
    *   *Nota:* PyTorch suele traer sus propias binarios, pero TensorRT requiere librerías del sistema a menudo.

3.  **Verificar soporte actual (`dlib` / `OpenCV`)**:
    *   Ejecutar script de prueba para ver si `dlib` ya está usando CUDA. Si sí, quizas solo con optimizar eso sea suficiente para una mejora inmediata.

## Fase 2: Aceleración de DETECCIÓN (El mayor cuello de botella)

Actualmente `face_recognition.face_locations()` usa HOG (CPU) o CNN (Lento si no está optimizado).
**Propuesta:** Reemplazar el detector de rostros por **YOLOv8-Face** convertido a TensorRT.

### Pasos:
1.  **Exportar Modelo YOLOv8 a ONNX y TensorRT**:
    *   Descargar modelo YOLOv8n-face (nano, muy rápido).
    *   Convertir `.pt` -> `.onnx` -> `.engine` (Formato TensorRT).
    *   *Script de ayuda:* Crear `export_tensorrt.py`.
- [x] **Paso 3: Exportación**: Completada (formato ONNX generado exitosamente).
- [x] **Paso 4: Integración en Código**: `detectors.py` y `search.py` actualizados para usar ONNX Runtime.
- [x] **Paso 5: Instalación de Dependencias**: `onnxruntime-gpu` instalado correctamente.

**Estado Final:**
El sistema está **totalmente operativo** con aceleración por hardware mediante **ONNX Runtime**.
- Detección: Ultra-rápida (YOLOv8-Face ONNX).
- Reconocimiento: Acelerado (Dlib CUDA / DeepFace).
- UI: Barra de estado informativa implementada.

2.  **Crear clase `TensorRTDetector`**:
    *   Crear un nuevo servicio en `services/detectors.py`.
    *   Implementar carga del motor `.engine`.
    *   Implementar pre-procesamiento (resize, normalización) usando GPU (si es posible con `cupy` o `torch`) o CPU rápida.

3.  **Integrar en `VideoScanner`**:
    *   Modificar `services/scanner.py` para usar `TensorRTDetector` en lugar de `face_recognition.face_locations`.

## Fase 3: Aceleración de RECONOCIMIENTO (Embeddings)

Actualmente `face_recognition.face_encodings()` genera vectores de 128 dimensiones.
**Desafío:** Si cambiamos el modelo de reconocimiento (ej. a ArcFace TensorRT), los vectores de la base de datos antigua **dejarán de ser compatibles**.

### Estrategia:
*   **Opción A (Conservadora):** Mantener `face_recognition` para los encodings pero asegurar que `dlib` tenga soporte CUDA activado.
*   **Opción B (Total):** Migrar a **ArcFace (InsightFace) con TensorRT**.
    *   Requiere re-escanear las fotos de las personas para generar nuevos vectores.

## Plan de Acción Inmediato (Lo que haremos hoy)

Nos enfocaremos en la **Fase 2 (Detección)** que es donde se gana más velocidad (FPS) sin romper la base de datos.

1.  Crear script de diagnóstico (`check_gpu_env.py`).
2.  Instalar librerías necesarias: `ultralytics`, `tensorrt` (si es posible en Windows, a veces es complejo instalar `tensorrt` nativo, usaremos `ultralytics` export mode).
3.  Convertir YOLOv8 a TensorRT.

---

### Instrucciones para el Usuario

¿Empezamos con el **Paso 1: Diagnóstico**? Por favor confirma para ejecutar el script de chequeo.
