import torch
import tensorflow as tf
import cv2

print("--- PyTorch (Ultralytics) ---")
print(f"CUDA available: {torch.cuda.is_available()}")
if torch.cuda.is_available():
    print(f"GPU Name: {torch.cuda.get_device_name(0)}")

print("\n--- TensorFlow (DeepFace) ---")
gpus = tf.config.list_physical_devices('GPU')
print(f"GPUs detected: {len(gpus)}")
for gpu in gpus:
    print(f"Device: {gpu}")

print("\n--- OpenCV ---")
print(f"OpenCV version: {cv2.__version__}")
# OpenCV doesn't easily show CUDA support without trying to use it, but we can check build info
# print(cv2.getBuildInformation())
