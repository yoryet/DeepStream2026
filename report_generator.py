from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from reportlab.lib import colors
import os
from datetime import datetime

class ReportGenerator:
    def __init__(self, file_path):
        self.file_path = file_path
        self.c = canvas.Canvas(file_path, pagesize=letter)
        self.width, self.height = letter
        self.y = self.height - 50

    def draw_header(self, title, session_info):
        self.c.setFont("Helvetica-Bold", 18)
        self.c.drawString(50, self.y, title)
        self.y -= 30
        
        self.c.setFont("Helvetica", 10)
        self.c.drawString(50, self.y, f"Fecha Reporte: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        self.y -= 15
        
        for key, value in session_info.items():
            self.c.drawString(50, self.y, f"{key}: {value}")
            self.y -= 15
            
        self.c.line(50, self.y, self.width - 50, self.y)
        self.y -= 20

    def add_match(self, timestamp, similarity, image_path, hash_status="Integro"):
        # Check space
        if self.y < 150:
            self.c.showPage()
            self.y = self.height - 50
            
        # Draw Thumbnail
        if os.path.exists(image_path):
            try:
                img = ImageReader(image_path)
                img_w, img_h = 100, 75 # Aspect ratio might vary, fixed for now
                self.c.drawImage(img, 50, self.y - img_h, width=img_w, height=img_h, preserveAspectRatio=True)
            except Exception as e:
                self.c.drawString(50, self.y - 40, "[Error Imagen]")
        else:
            self.c.drawString(50, self.y - 40, "[Imagen No Encontrada]")
            
        # Draw Info
        text_x = 170
        self.c.setFont("Helvetica-Bold", 12)
        self.c.drawString(text_x, self.y - 20, f"Coincidencia en: {timestamp}")
        
        self.c.setFont("Helvetica", 10)
        self.c.drawString(text_x, self.y - 35, f"Similitud: {similarity}%")
        
        # Integrity Status
        if hash_status == "Integro":
            self.c.setFillColor(colors.green)
        else:
            self.c.setFillColor(colors.red)
        self.c.drawString(text_x, self.y - 50, f"Integridad: {hash_status}")
        self.c.setFillColor(colors.black)
        
        self.y -= 100

    def save(self):
        self.c.save()

def generate_session_report(session_data, matches, output_path):
    """
    Genera un reporte PDF para una sesión.
    session_data: dict con info de la sesión.
    matches: lista de dicts con info de coincidencias (timestamp, similarity, image_path, hash_status).
    """
    report = ReportGenerator(output_path)
    report.draw_header(f"Reporte de Búsqueda Facial - Sesión {session_data.get('id', '?')}", session_data)
    
    for match in matches:
        report.add_match(
            match['timestamp'],
            match['similarity'],
            match['image_path'],
            match.get('hash_status', 'Desconocido')
        )
        
    report.save()
