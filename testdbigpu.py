import dlib
print(f"Soporte CUDA: {dlib.DLIB_USE_CUDA}")
print(f"GPUs Detectadas: {dlib.cuda.get_num_devices()}")