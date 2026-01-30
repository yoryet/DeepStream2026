import os
import shutil
import sys

# Configuration
SOURCE_SITE_PACKAGES = r"C:\Users\JPeralta\AppData\Local\Programs\Python\Python312\Lib\site-packages"
DEST_INTERNAL = r"j:\PySearchFacePro\dist\FaceSearchPro\_internal"

LIBS_TO_COPY = [
    'torch', 
    'torchvision', 
    'torchaudio', 
    'tensorflow', 
    'tensorboard', 
    'keras', 
    'tf_keras',
    'scipy',
    'deepface',
    'ultralytics',
    'sklearn',
    'requests',
    'chardet',
    'urllib3',
    'idna',
    'certifi'
]

def copy_lib(lib_name):
    src = os.path.join(SOURCE_SITE_PACKAGES, lib_name)
    dst = os.path.join(DEST_INTERNAL, lib_name)
    
    if not os.path.exists(src):
        print(f"[WARN] Source not found: {src}")
        return

    if os.path.exists(dst):
        print(f"[INFO] Removing existing: {dst}")
        shutil.rmtree(dst)
        
    print(f"[INFO] Copying {lib_name}...")
    try:
        shutil.copytree(src, dst)
        print(f"[OK] Copied {lib_name}")
    except Exception as e:
        print(f"[ERR] Failed to copy {lib_name}: {e}")

def copy_assets():
    project_dir = r"j:\PySearchFacePro"
    dest_dir = r"j:\PySearchFacePro\dist\FaceSearchPro"
    
    # Files
    files = ['face_search.db', 'yolov8n.pt', 'face.ico']
    for f in files:
        src = os.path.join(project_dir, f)
        dst = os.path.join(dest_dir, f)
        if os.path.exists(src):
            print(f"[INFO] Copying {f}...")
            shutil.copy2(src, dst)
        else:
            print(f"[WARN] Asset not found: {f}")

    # Folders
    folders = ['Sounds', 'Bin']
    for f in folders:
        src = os.path.join(project_dir, f)
        dst = os.path.join(dest_dir, f)
        if os.path.exists(dst):
             shutil.rmtree(dst)
        if os.path.exists(src):
            print(f"[INFO] Copying {f}...")
            shutil.copytree(src, dst)
        else:
            print(f"[WARN] Asset folder not found: {f}")

if __name__ == "__main__":
    if not os.path.exists(DEST_INTERNAL):
        print(f"[ERR] Destination _internal folder not found: {DEST_INTERNAL}")
        # Create it if it doesn't exist (for retry)
        # os.makedirs(DEST_INTERNAL, exist_ok=True)
        # sys.exit(1)
        
    for lib in LIBS_TO_COPY:
        copy_lib(lib)
    
    copy_assets()
        
    print("Manual copy process finished.")
