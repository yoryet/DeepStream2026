import os
import sys
import subprocess
import shutil

def build():
    print("=== Iniciando compilación de FaceSearchPro ===")
    
    # Limpiar builds anteriores si existen
    if os.path.exists('dist/FaceSearchPro'):
        print("Limpiando directorio dist/FaceSearchPro...")
        shutil.rmtree('dist/FaceSearchPro', ignore_errors=True)
    
    if os.path.exists('build/FaceSearchPro'):
        print("Limpiando directorio build/FaceSearchPro...")
        shutil.rmtree('build/FaceSearchPro', ignore_errors=True)

    # Comando PyInstaller
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--clean",
        "--noconfirm",
        "main_build.spec"
    ]
    
    print(f"Ejecutando: {' '.join(cmd)}")
    
    try:
        subprocess.check_call(cmd)
        print("\n=== Compilación Exitosa ===")
        print("El ejecutable se encuentra en: dist/FaceSearchPro/FaceSearchPro.exe")
    except subprocess.CalledProcessError as e:
        print(f"\n=== Error en la compilación ===\nCódigo de salida: {e.returncode}")
    except Exception as e:
        print(f"\n=== Error inesperado ===\n{e}")

if __name__ == "__main__":
    build()
