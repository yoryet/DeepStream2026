
import sys
import os

print("--- DIAGNOSTICO DE ENTORNO GPU ---")

# 1. Check Python & OS
import platform
print(f"OS: {platform.system()} {platform.release()}")
print(f"Python: {sys.version}")

# 2. Check Torch (CUDA)
try:
    import torch
    print(f"\n[PyTorch]")
    print(f"  Version: {torch.__version__}")
    if torch.cuda.is_available():
        print(f"  CUDA Available: YES")
        print(f"  Device Name: {torch.cuda.get_device_name(0)}")
        print(f"  CUDA Version: {torch.version.cuda}")
    else:
        print(f"  CUDA Available: NO")
except ImportError:
    print("\n[PyTorch] Not installed")

# 3. Check OpenCV
try:
    import cv2
    print(f"\n[OpenCV]")
    print(f"  Version: {cv2.__version__}")
    
    # Check for CUDA backend support in DNN (Deep Neural Network module)
    try:
        count = cv2.cuda.getCudaEnabledDeviceCount()
        print(f"  CUDA Devices Found: {count}")
        if count > 0:
            cv2.cuda.printCudaDeviceInfo(0)
    except AttributeError:
        print("  CUDA module not available in this OpenCV build (standard pip install usually lacks CUDA)")

except ImportError:
    print("\n[OpenCV] Not installed")

# 4. Check Dlib (used by face_recognition)
try:
    import dlib
    print(f"\n[Dlib]")
    print(f"  Version: {dlib.__version__}")
    if dlib.DLIB_USE_CUDA:
        print(f"  CUDA Support: YES")
        print(f"  Cuda Devices: {dlib.cuda.get_num_devices()}")
    else:
        print(f"  CUDA Support: NO (This is the main bottleneck for recognition)")
except ImportError:
    print("\n[Dlib] Not installed")

# 5. Check Ultralytics (YOLO)
try:
    import ultralytics
    print(f"\n[Ultralytics YOLO]")
    print(f"  Version: {ultralytics.__version__}")
    # Ultralytics uses PyTorch, so it inherits its CUDA support
except ImportError:
    print("\n[Ultralytics] Not installed")

print("\n--- FIN DEL DIAGNOSTICO ---")
