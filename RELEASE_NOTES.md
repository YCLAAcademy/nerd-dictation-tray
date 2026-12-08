# Release Notes

## 1.2

- Smaller Windows download: the installer is about 55 MB instead of 76 MB
  (FFmpeg and an optional download accelerator are left out, dictation doesn't need them).
- Speech models are kept in Nerd Dictation's own folder (`%LOCALAPPDATA%\nerd-dictation\models`),
  models downloaded by earlier versions are moved there. Uninstalling asks whether to delete them.
- NVIDIA PCs without NVIDIA's CUDA libraries get the small model on the CPU (~1 s per sentence)
  instead of the big one (~9 s), the same as AMD and Intel PCs.
- Opening Nerd Dictation while it's already running now says so and where to find it, instead of nothing.
- Install a specific version with that release's `install.ps1`:
  `irm https://github.com/YCLAAcademy/nerd-dictation-tray/releases/download/v1.2/install.ps1 | iex`
- The one-line install no longer waits after the installer has finished.

## 1.1

Windows without Python: an installer and a portable version.

- **NerdDictation-Setup-1.1.exe**: installs for your user only (no administrator rights), adds Nerd Dictation
  to the Start menu, can start it when you log in, uninstall from Settings > Apps.
- **NerdDictation-Portable-1.1.zip**: no installation, extract it and double-click `Nerd Dictation.exe`.
- Both include the Microsoft Visual C++ runtime, nothing else to install.
- Asks before downloading the speech model (once, then it works offline).
- The app isn't code-signed, so Windows may say "Windows protected your PC": click More info > Run anyway.
- README: short Windows and Linux sections, the command-line reference moved to `readme-command-line.rst`.

## 1.0

The first release of Nerd Dictation Tray: offline voice typing for Linux and Windows, from the system tray.
Built on [nerd-dictation](https://github.com/ideasman42/nerd-dictation) by Campbell Barton.

### Linux tray app

- Microphone icon in the system tray: grey when off, green while listening.
  Left-click to start and stop, right-click for Start, Stop, Settings and Exit.
- Global shortcuts (Ctrl+Alt+D by default). The same keys for start and stop make it a toggle.
- Settings window with General, Speech engine, Noise, Sounds and About tabs, and Reset to defaults.
- Rising and falling chimes when dictation is ready and when it has stopped.
- Stops by itself when no words are heard for a while (30 seconds by default, adjustable or off).
  Background noise and stray words don't keep it running.
- Noise suppression: dictate through a filtered copy of the microphone (WebRTC) that removes background
  noise and breathing, while other apps keep the normal mic.
- Ignores stray words picked up from noise ("the", "uh", "um", ...).
- Start on login, and `tray/install.sh` adds it to the applications menu.

### Whisper engine

- Optional [faster-whisper](https://github.com/SYSTRAN/faster-whisper) engine next to VOSK
  (`--engine=WHISPER`, or "Use Whisper" in Settings): much more accurate, with punctuation and capitals.
  Each sentence is typed when you pause.
- Runs on an NVIDIA GPU (float16) when there is one, otherwise on the CPU in int8, which is faster and
  uses about a quarter of the memory.
- Models are downloaded once, then it works offline.

### Windows app

- The same tray experience on Windows, using the Whisper engine: shortcut, chimes, auto-stop,
  noise word filter.
- Settings window with the same tabs as on Linux.
- `--install` adds Nerd Dictation to the Start menu, `--startup` starts it when you log in.
- If the Microsoft Visual C++ runtime is missing, it says so and opens Microsoft's download page.

### nerd-dictation

- `--timeout` counts only recognized words as speech, so noise no longer keeps dictation running.
- `--ignore-words` drops utterances made up only of the given words.
- Fixed `end` and `begin` when nerd-dictation isn't (or is already) running.
