# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['j:/PySearchFacePro/main.py'],
    pathex=[],
    binaries=[],
    datas=[('j:/PySearchFacePro/Bin', 'Bin'), ('j:/PySearchFacePro/Sounds', 'Sounds'), ('j:/PySearchFacePro/ui', 'ui'), ('j:/PySearchFacePro/core', 'core'), ('j:/PySearchFacePro/services', 'services'), ('j:/PySearchFacePro/sdk', 'sdk'), ('j:/PySearchFacePro/yolov8n-face.onnx', '.'), ('j:/PySearchFacePro/yolov8n-face.pt', '.'), ('j:/PySearchFacePro/config.py', '.')],
    hiddenimports=['face_recognition', 'face_recognition_models', 'onnxruntime', 'ultralytics'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='BuscadorFacialPro',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='BuscadorFacialPro',
)
