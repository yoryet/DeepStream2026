# Guía de Compilación - FaceSearchPro Portable

## Ubicación del Ejecutable
El ejecutable final se encuentra en:
`j:\PySearchFacePro\dist\FaceSearchPro\FaceSearchPro.exe`

Esta carpeta es **totalmente portable**. Puede copiarse a cualquier PC con Windows (se recomienda NVIDIA GPU para optimizar PyTorch/TensorFlow, pero funciona en CPU).

## Estrategia de Compilación Exitosa: "Híbrida Ajustada"
Para superar los conflictos entre PyInstaller y las librerías científicas pesadas, se utilizó el siguiente proceso:

1.  **Configuración de PyInstaller (`onedir_build.spec`)**:
    - **Inclusión Automática**: Numpy, OpenCV, Pandas, Matplotlib, PIL. (PyInstaller maneja sus DLLs correctamente).
    - **Exclusión Explícita**: PyTorch, TensorFlow, Scipy, Deepface. (Estas causaban bloqueos o inflaban el análisis indefinidamente).

2.  **Compilación en Dos Pasos**:
    - **Paso 1**: Ejecutar `pyinstaller onedir_build.spec --noconfirm --clean`. Esto crea el ejecutable base y las librerías estándar.
    - **Paso 2**: Ejecutar `python copy_libs.py`. Este script copia manualmente las carpetas de `torch`, `tensorflow`, `scipy` y los recursos (`Sounds`, `Bin`, `face_search.db`) a la carpeta `dist`.

## Receta para Re-compilar
Si se actualiza el código, siga estos pasos:

1.  **Limpiar**: Borrar carpetas `build` y `dist` para evitar caché corrupto.
2.  **Compilar**:
    ```bash
    pyinstaller onedir_build.spec --noconfirm --clean
    ```
3.  **Completar**:
    ```bash
    python copy_libs.py
    ```
4.  **Probar**: Ejecutar `dist\FaceSearchPro\FaceSearchPro.exe`.

## Notas Importantes
- La carpeta `_internal` contiene todas las dependencias. No borrar.
- `Bin`: Contiene DLLs del SDK de Dahua.
- `Sounds`: Contiene archivos de audio para alertas.
