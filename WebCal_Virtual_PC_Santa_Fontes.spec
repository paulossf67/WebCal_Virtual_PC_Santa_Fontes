# -*- mode: python ; coding: utf-8 -*-
# WebCal_Virtual_PC_Santa_Fontes.spec - PyInstaller 6, modo onedir, nome WebCal_Virtual_PC_Santa_Fontes.
# Conferido na documentacao oficial do PyInstaller 6.22.3:
# https://pyinstaller.org/en/stable/spec-files.html
# Palavras conferidas: Analysis, PYZ, EXE, COLLECT, datas (lista de
# tuplas), hiddenimports, collect_all (de PyInstaller.utils.hooks).
# A doc diz que, ao compilar a partir de um spec, as opcoes de linha
# de comando sao ignoradas, exceto --upx-dir, --distpath, --workpath,
# --noconfirm, --clean e --log-level. Por isso --onedir, --onefile e
# --name NAO vao na linha de comando do gerar_exe.bat: o modo onedir
# e o nome estao aqui, no spec.
# O pyvirtualcam e importado so na hora de ligar a webcam virtual
# (import preguicoso em webcam_virtual.py), entao ele TEM que estar
# em hiddenimports e no collect_all, senao o exe falha na hora de
# ligar a webcam. O mesmo vale para o cv2 (collect_all('cv2')).

from PyInstaller.utils.hooks import collect_all

cv2_datas, cv2_binaries, cv2_hiddenimports = collect_all("cv2")
pvc_datas, pvc_binaries, pvc_hiddenimports = collect_all("pyvirtualcam")

a = Analysis(
    ["seisa_webcam.py"],
    pathex=[],
    binaries=cv2_binaries + pvc_binaries,
    datas=[("LEIA-ME.txt", ".")] + cv2_datas + pvc_datas,
    hiddenimports=[
        "cv2",
        "numpy",
        "PIL",
        "PIL.Image",
        "PIL.ImageTk",
        "pyvirtualcam",
        "camera_seisa",
        "webcam_virtual",
        "busca_rede",
        "registro",
    ] + cv2_hiddenimports + pvc_hiddenimports,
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
    name="WebCal_Virtual_PC_Santa_Fontes",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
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
    name="WebCal_Virtual_PC_Santa_Fontes",
)
