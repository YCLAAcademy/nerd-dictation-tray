# Nerd Dictation (Windows)

Offline voice typing from the system tray, using the same Whisper engine as nerd-dictation
(`nerd_dictation_whisper.py` in the folder above, keep both together).
Press **Ctrl+Alt+D**, speak, and each sentence is typed into the active window when you pause,
with punctuation and capitals. Press Ctrl+Alt+D again to stop.

It's written for Windows and also runs on Linux (X11). nerd-dictation and its tray app are Linux only.

## Install

In PowerShell or Command Prompt:

```bat
winget install Git.Git Python.Python.3.12 Microsoft.VCRedist.2015+.x64
git clone https://github.com/YCLAAcademy/nerd-dictation-tray.git
cd nerd-dictation-tray
py -m pip install -r windows\requirements.txt
```

(Open a new terminal after `winget install` so `git` and `py` are found. If `py` still isn't found, install the
**Python Install Manager** from the Microsoft Store and run `py install 3.12`.)

The Microsoft Visual C++ Redistributable is needed by Whisper's engine; without it you get
"Could not find module ...ctranslate2.dll". If it's missing, the app opens
[Microsoft's download page](https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist) the first time you dictate:
install the X64 version and try again.

## Test

```bat
py windows\nerd_dictation.pyw --list-mics
py windows\nerd_dictation.pyw --console --print
```

`--console --print` shows what it hears in the terminal instead of typing it: wait for
"Speak now", speak a sentence, pause, and press Enter to stop. The first run downloads the model
(`small` is ~480 MB, `large-v3-turbo` 1.6 GB), after that it works offline.

## Run

```bat
pyw windows\nerd_dictation.pyw
```

A grey microphone appears in the tray (it may be under the **^** arrow). Its colour shows the state:
grey stopped, orange loading the model, green listening. Left-click it, or press Ctrl+Alt+D, to start
and stop. Right-click for Settings, the log and Exit.

### Start menu and login

```bat
py windows\nerd_dictation.pyw --install
```

adds **Nerd Dictation** to the Start menu, with the microphone icon. Add `--startup` to also start it
when you log in, and `--uninstall` removes both shortcuts. Run it again with the same Python if you move the folder.

## GPU or CPU

| Laptop | Model (`auto`) | Speed |
|---|---|---|
| NVIDIA GPU | `large-v3-turbo` | ~0.5 s per sentence |
| AMD or Intel graphics (CPU only) | `small` | about a second per sentence, depends on the CPU |

faster-whisper only uses NVIDIA GPUs, AMD and Intel GPUs aren't supported so the CPU is used.
Bigger models on a CPU are slow (`large-v3-turbo` took ~9 s per sentence on a laptop CPU),
use `small`, `base` or `distil-large-v3` (English only). For NVIDIA on Windows, the CUDA 12 cuBLAS and
cuDNN 9 libraries are also needed, without them it falls back to the CPU.

## Settings

Right-click → **Settings…** opens the Settings window, with the same tabs as the Linux tray app:
**General** (shortcut, stop after silence, keep the model loaded, start when you log in), **Speech engine**
(model, GPU or CPU, language, pause), **Noise** (microphone, stray words), **Sounds** (chimes, with a preview)
and **About**. Click **Save** and the changes apply (the model changes on the next dictation).

The settings are stored in `%APPDATA%\nerd-dictation\config.json` (About → **Open settings file**),
each one is explained in its `_help` section:

| Setting | Default | |
|---|---|---|
| `hotkey` | `<ctrl>+<alt>+d` | Start/stop key, e.g. `<ctrl>+<shift>+<space>` |
| `model` | `auto` | `large-v3-turbo` with an NVIDIA GPU, otherwise `small` |
| `device` | `auto` | `auto`, `cuda` or `cpu` |
| `language` | `en` | Language code, empty to detect it (slower) |
| `pause` | `0.6` | Seconds of silence that end a sentence |
| `keep_model_loaded` | `false` | `true`: instant start, but the model stays in memory |
| `ignore_words` | `the, a, uh, um, huh, hmm` | A sentence made up only of these is dropped |
| `input_device` | empty | Part of the microphone's name (see `--list-mics`), empty for the default |
| `auto_stop_seconds` | `30` | Stop when no words are heard for this long (noise doesn't count), `0` to keep listening |
| `sounds` | `true` | Chime when ready and when stopped (`tray\sounds\`) |

Problems are written to `%APPDATA%\nerd-dictation\log.txt` (right-click → **Open log**).
Windows' own noise suppression (Settings → System → Sound → your microphone → Audio enhancements)
helps in noisy rooms.
