# Antigravity - Búsqueda Facial Pro
## Manual de Usuario v2.0

Bienvenido al sistema avanzado de reconocimiento y gestión facial. Este manual detalla todas las funcionalidades disponibles, incluyendo las últimas mejoras en análisis de video y creación de perfiles.

---

## 1. Pestaña Principal: Búsqueda
Esta es la interfaz de operación diaria para identificar personas.

### Funciones:
*   **Modo**: "Video Local" (archivos) o "Remoto" (Cámaras IP/DVR).
*   **Tipo de Búsqueda**:
    *   **Referencia**: Carga una foto de una persona y el sistema buscará coincidencias en el video.
    *   **Todos**: Detecta y registra todos los rostros que aparecen en el video.
*   **Similitud Mínima**: Control deslizante para ajustar qué tan estricta es la coincidencia (Sugerido: 70-80%).
*   **Resultados**:
    *   **Coincidencias**: Aparecen en la lista principal con la hora exacta y porcentaje de similitud.
    *   **Rostros Desconocidos**: Si se selecciona "Todos", aparecerán aquí los rostros no identificados.

---

## 2. Pestaña: Análisis de Video (¡NUEVO!)
Herramienta potente para escanear videos y extraer perfiles biométricos de alta calidad para alimentar la base de datos.

### Pasos para Escanear:
1.  **Cargar Video**: Usa el botón "Examinar" para seleccionar un archivo.
2.  **Configurar Calidad**:
    *   **Sensibilidad (Cluster)**: Qué tan "diferentes" deben ser los rostros para considerarse personas distintas (Sugerido: 0.25 - 0.35).
    *   **Calidad Mínima**: Filtra imágenes borrosas. Observa el valor "Blur" en la vista previa para ajustar (Sugerido: 60-100).
3.  **Iniciar Escaneo**:
    *   Presiona **INICIAR**. Verás el video en la "Vista Previa".
    *   Los rostros detectados se marcarán con cuadros **Verdes** (Aceptados) o **Rojos** (Descartados por calidad).
    *   Puedes desactivar "Mostrar Vista Previa" para mayor velocidad.

### Galería de Resultados:
Al finalizar, verás una galería con las personas detectadas.
*   **Selección Inteligente**:
    1.  Haz **Doble Clic** en la imagen de una persona.
    2.  Verás una cuadrícula con todas las capturas de esa persona.
    3.  **Selección Múltiple**: Haz clic en 3-10 imágenes (se marcarán en verde). Intenta variar los ángulos (perfil, frente).
    4.  Presiona "Confirmar Selección".

---

## 3. Añadir Persona (Inteligente)
Al confirmar una selección desde el Análisis (o manualmente desde el menú):

*   **Procesamiento por Lotes**: El sistema procesará todas las fotos seleccionadas.
*   **Edad Automática**: Calculará la edad promedio basada en todas las tomas.
*   **Guardado Contextual**:
    *   Las primeras **3 imágenes** seleccionadas se guardarán completas (cuerpo/entorno) para referencia contextual.
    *   El resto se guardará como recortes faciales optimizados.
*   Esto crea un "Super Perfil" que mejora drásticamente la capacidad del sistema para reconocer a esa persona en futuros videos, incluso de lado o con diferente iluminación.

---

## 4. Pestaña: Gestión de Base de Datos
Administra las personas registradas.
*   **Buscar**: Filtra por nombre.
*   **Editar/Eliminar**: Click derecho o botones inferiores para modificar datos.
*   **Ver Detalles**: Doble clic para ver las imágenes de entrenamiento y datos biométricos almacenados.

---

## 5. Menú Ayuda
*   **Manual de Usuario**: Abre este documento.
*   **Acerca de**: Información de la versión.

---
© 2026 Antigravity AI - Documentación Confidencial
