
import cv2
import time
import os
import dlib
import torch
import numpy as np

print("=== CHECKING ACCELERATION ===")

# 1. DLIB Check
print(f"\n[DLIB]")
print(f"Dlib version: {dlib.__version__}")
try:
    print(f"Dlib compiled with CUDA: {dlib.DLIB_USE_CUDA}")
    print(f"Dlib CUDA devices: {dlib.cuda.get_num_devices()}")
except Exception as e:
    print(f"Error checking Dlib CUDA: {e}")

# 2. ONNX Runtime Check
print(f"\n[ONNX RUNTIME]")
try:
    import onnxruntime as ort
    print(f"ONNX Runtime version: {ort.__version__}")
    print(f"Available Providers: {ort.get_available_providers()}")
    if 'CUDAExecutionProvider' in ort.get_available_providers():
        print("CUDA Provider is AVAILABLE.")
    else:
        print("CUDA Provider is NOT available (CPU only?).")
except ImportError:
    print("onnxruntime not installed.")

# 3. YOLO Benchmark
print(f"\n[YOLO BENCHMARK]")
try:
    from ultralytics import YOLO
    
    # Create dummy image
    img = np.zeros((640, 640, 3), dtype=np.uint8)
    
    # PT
    pt_path = "yolov8n-face.pt"
    if os.path.exists(pt_path):
        print(f"Loading {pt_path}...")
        model_pt = YOLO(pt_path)
        # Warmup
        model_pt(img, verbose=False)
        
        start = time.time()
        for _ in range(10):
            model_pt(img, verbose=False)
        end = time.time()
        print(f"PyTorch (PT) Avg Inference: {((end-start)/10)*1000:.2f} ms")
    
    # ONNX
    onnx_path = "yolov8n-face.onnx"
    if os.path.exists(onnx_path):
        print(f"Loading {onnx_path}...")
        model_onnx = YOLO(onnx_path) # Ultralytics handles loading
        # Warmup
        model_onnx(img, verbose=False)
        
        start = time.time()
        for _ in range(10):
            model_onnx(img, verbose=False)
        end = time.time()
        print(f"ONNX Avg Inference: {((end-start)/10)*1000:.2f} ms")
        
except Exception as e:
    print(f"Error benchmarking YOLO: {e}")

