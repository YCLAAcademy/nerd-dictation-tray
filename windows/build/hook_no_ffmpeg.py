# PyInstaller runtime hook: FFmpeg (the av package, ~67 MB) is left out of the build.
# faster-whisper imports it at startup but only uses it to decode audio files,
# Nerd Dictation passes the microphone's samples directly, so an empty module is enough.
import sys
import types

sys.modules.setdefault("av", types.ModuleType("av"))
