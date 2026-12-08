# PyInstaller recipe for "Nerd Dictation.exe", run from the repository root:
#   pyinstaller windows/build/nerd_dictation.spec
# The result is the folder dist/Nerd Dictation/, which installer.iss packs into a setup program.
import glob
import os

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

ROOT = os.path.abspath(os.path.join(SPECPATH, "..", ".."))

datas = [(os.path.join(ROOT, "tray", "sounds", "*.wav"), "sounds")]
datas += collect_data_files("faster_whisper")  # The voice activity model (silero_vad*.onnx).
binaries = collect_dynamic_libs("ctranslate2")

# The Visual C++ runtime that ctranslate2.dll needs, so users don't have to install it.
system32 = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
for pattern in ("msvcp140*.dll", "vcruntime140*.dll", "vcomp140.dll", "concrt140.dll"):
    binaries += [(path, ".") for path in glob.glob(os.path.join(system32, pattern))]

a = Analysis(
    [os.path.join(ROOT, "windows", "nerd_dictation.pyw")],
    pathex=[ROOT],  # For nerd_dictation_whisper.py.
    binaries=binaries,
    datas=datas,
    hiddenimports=["pystray._win32", "pynput.keyboard._win32", "pynput.mouse._win32", "nerd_dictation_whisper"],
    # av: FFmpeg, only for decoding audio files (see hook_no_ffmpeg.py). hf_xet: optional faster downloads.
    excludes=["av", "hf_xet", "matplotlib", "pandas", "scipy", "IPython", "pytest"],
    runtime_hooks=[os.path.join(SPECPATH, "hook_no_ffmpeg.py")],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Nerd Dictation",
    icon=os.path.join(SPECPATH, "nerd-dictation.ico"),
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Nerd Dictation", upx=False)
