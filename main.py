import sys
import os
import tkinter as tk
from face_search_tk import FaceSearchApp

def main():
    """
    Punto de entrada principal para Antigravity - Búsqueda Facial Pro.
    """
    try:
        app = FaceSearchApp()
        
        # Configurar manejo de cierre
        app.protocol("WM_DELETE_WINDOW", app.on_closing)
        
        # Iniciar bucle principal
        app.mainloop()
        
    except Exception as e:
        print(f"Error crítico al iniciar la aplicación: {e}")
        # En producción podríamos mostrar un messagebox o loguear a archivo
        input("Presione Enter para salir...")

if __name__ == "__main__":
    main()
