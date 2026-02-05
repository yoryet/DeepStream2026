# Changelog

## [2.1.0] - 2026-01-30

### Añadido
- **Aceleración por Hardware (GPU)**: Integración completa de YOLOv8-Face para detección ultrarrápida de rostros utilizando ONNX Runtime y TensorRT.
- **Barra de Estado**: Nueva barra inferior que muestra en tiempo real el motor de detección activo, el tipo de aceleración y el hardware utilizado.
- **Soporte ONNX**: Capacidad de cargar modelos `.onnx` optimizados automáticamente si están presentes.
- **Script de Diagnóstico**: `check_gpu_env.py` para verificar compatibilidad de hardware y librerías.
- **Script de Exportación**: `export_tensorrt.py` para descargar y convertir modelos YOLO a formatos optimizados.

### Cambios
- **Refactorización de Búsqueda**: La pestaña de "Búsqueda" ahora utiliza el detector acelerado en lugar de `face_recognition` (CPU), mejorando drásticamente el rendimiento.
- **Detección Robusta**: Implementación de fallback automático a CPU/PyTorch si faltan librerías de aceleración.

### Corregido
- **Selección de Candidatos**: Solucionado error que impedía abrir la ventana de selección de candidatos tras un escaneo de video.
- **Gestión de Dependencias**: Mejorada la gestión de `onnxruntime` y su instalación automática.
