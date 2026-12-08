# SPDX-License-Identifier: GPL-3.0-or-later
"""
Nerd Dictation: offline voice typing from the system tray, for Windows (also runs on Linux).

Press the hotkey (default Ctrl+Alt+D), speak, and each sentence is typed into the active window
when you pause. Uses the Whisper engine from ``nerd_dictation_whisper.py`` (in the folder above).

    pythonw nerd_dictation.pyw            # tray app
    python nerd_dictation.pyw --console   # no tray: dictate until Enter is pressed
"""

import argparse
import gc
import json
import os
import queue
import socket
import subprocess
import sys
import threading
import time

APP_NAME = "Nerd Dictation"
VERSION = "1.2"
# Packaged as an .exe by PyInstaller (see windows/build/), its files are unpacked in sys._MEIPASS.
FROZEN = getattr(sys, "frozen", False)
HERE = os.path.dirname(os.path.realpath(__file__))
_CONFIG_BASE = os.environ.get("APPDATA") or os.path.expanduser("~/.config")
# On Linux ~/.config/nerd-dictation belongs to nerd-dictation itself, keep this app's files apart.
CONFIG_DIR = os.path.join(_CONFIG_BASE, "nerd-dictation") if os.environ.get("APPDATA") else \
    os.path.join(_CONFIG_BASE, "nerd-dictation", "windows-app")
_OLD_CONFIG_DIR = os.path.join(_CONFIG_BASE, "whisper-dictation")  # Before the app was renamed.
if os.path.isdir(_OLD_CONFIG_DIR) and not os.path.exists(CONFIG_DIR):
    try:
        os.rename(_OLD_CONFIG_DIR, CONFIG_DIR)
    except OSError:
        pass
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")
LOG_FILE = os.path.join(CONFIG_DIR, "log.txt")
# Speech models: in Nerd Dictation's own app data on Windows (Local, not Roaming, they're big),
# so the uninstaller can remove them. Elsewhere the shared Hugging Face cache, like nerd-dictation.
MODELS_DIR = os.path.join(os.environ["LOCALAPPDATA"], "nerd-dictation", "models") if os.environ.get("LOCALAPPDATA") \
    else None

# `pythonw` has no console: keep messages (including the engine's) in a log file instead.
if sys.stderr is None or sys.stdout is None:
    os.makedirs(CONFIG_DIR, exist_ok=True)
    _log = open(LOG_FILE, "a", encoding="utf-8", buffering=1)
    sys.stderr = sys.stderr or _log
    sys.stdout = sys.stdout or _log

# The Whisper engine is shared with nerd-dictation, in the repository root.
sys.path.insert(0, os.path.dirname(HERE))
import nerd_dictation_whisper as engine  # noqa: E402

SAMPLE_RATE = engine.WHISPER_SAMPLE_RATE
# Any free local port, held only to stop a second copy of the app running.
SINGLE_INSTANCE_PORT = 47321

DEFAULT_CONFIG = {
    "hotkey": "<ctrl>+<alt>+d",
    "model": "auto",
    "device": "auto",
    "language": "en",
    "pause": 0.6,
    "keep_model_loaded": False,
    "ignore_words": "the, a, uh, um, huh, hmm",
    "input_device": "",
    "auto_stop_seconds": 30,
    "sounds": True,
}

CONFIG_HELP = {
    "hotkey": "Starts and stops dictation, e.g. <ctrl>+<alt>+d or <ctrl>+<shift>+<space>.",
    "model": "auto (large-v3-turbo with an NVIDIA GPU, otherwise small), or large-v3-turbo, "
             "distil-large-v3 (English only), medium, small, base, tiny.",
    "device": "auto (NVIDIA GPU when available), cuda or cpu. AMD and Intel GPUs aren't supported, they use the CPU.",
    "language": "Language code like en, hi, es, or empty to detect it (slower).",
    "pause": "Seconds of silence that end a sentence, which is then typed.",
    "keep_model_loaded": "true keeps the model in memory between dictations: instant start, but uses memory.",
    "ignore_words": "A sentence made up only of these words is dropped (noise).",
    "input_device": "Part of the microphone's name, or empty for the default microphone.",
    "auto_stop_seconds": "Stop dictating when no words are heard for this many seconds, 0 to keep listening.",
    "sounds": "Chime when dictation is ready and when it stops.",
}


# -----------------------------------------------------------------------------
# Settings


def load_config():
    config = dict(DEFAULT_CONFIG)
    try:
        with open(CONFIG_FILE, encoding="utf-8") as fh:
            config.update({k: v for k, v in json.load(fh).items() if k in DEFAULT_CONFIG})
    except (OSError, ValueError) as ex:
        if os.path.exists(CONFIG_FILE):
            sys.stderr.write("Can't read {:s} ({:s}), using the defaults.\n".format(CONFIG_FILE, str(ex)))
    return config


def save_config(config):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as fh:
        json.dump(dict(config, _help=CONFIG_HELP), fh, indent=2)


def config_mtime():
    try:
        return os.path.getmtime(CONFIG_FILE)
    except OSError:
        return None


CPU_MODEL = "small"
GPU_MODEL = "large-v3-turbo"
# NVIDIA's libraries that CTranslate2 needs to use the GPU on Windows, they aren't part of the app (over 1 GB).
CUDA_LIBRARIES = ("cublas64_12", "cudnn64_9")


def cuda_libraries_found():
    if sys.platform != "win32":
        return True  # On Linux, CTranslate2's wheels find them through pip's nvidia-* packages or the system.
    import ctypes.util

    folders = [os.path.join(os.environ[v], "bin") for v in ("CUDA_PATH",) if os.environ.get(v)]
    for name in CUDA_LIBRARIES:
        if not ctypes.util.find_library(name) and \
                not any(os.path.exists(os.path.join(f, name + ".dll")) for f in folders):
            return False
    return True


def gpu_usable(config):
    """An NVIDIA GPU that Whisper can actually use (with NVIDIA's CUDA libraries installed)."""
    if config["device"] == "cpu":
        return False
    try:
        import ctranslate2

        if ctranslate2.get_cuda_device_count() == 0:
            return False
    except Exception:
        return False
    if not cuda_libraries_found():
        sys.stderr.write("NVIDIA GPU found, but not NVIDIA's CUDA 12 and cuDNN 9 libraries: using the CPU.\n")
        return False
    return True


def resolve_model(config):
    if config["model"] != "auto":
        return config["model"]
    # The big model is only fast on a GPU, on a CPU it takes ~9 s per sentence.
    return GPU_MODEL if gpu_usable(config) else CPU_MODEL


def open_in_editor(path):
    if sys.platform == "win32":
        subprocess.Popen(["notepad.exe", path])
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-t", path])
    else:
        subprocess.Popen(["xdg-open", path])


# -----------------------------------------------------------------------------
# Sounds


# The same rising/falling chimes as the Linux tray app.
SOUNDS_DIR = os.path.join(sys._MEIPASS, "sounds") if FROZEN else os.path.join(os.path.dirname(HERE), "tray", "sounds")


def play_sound(started):
    def play():
        path = os.path.join(SOUNDS_DIR, "dictation-start.wav" if started else "dictation-stop.wav")
        if sys.platform == "win32":
            import winsound

            if os.path.exists(path):
                winsound.PlaySound(path, winsound.SND_FILENAME)
            else:
                for tone in (660, 880) if started else (880, 660):
                    winsound.Beep(tone, 90)
            return
        if os.path.exists(path):
            subprocess.call(["paplay", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    threading.Thread(target=play, daemon=True).start()


# -----------------------------------------------------------------------------
# Dictation


def is_noise(text, ignore_words):
    words = {w.strip(".,!?;:\"'").lower() for w in text.split()}
    ignore = {w.strip().lower() for w in ignore_words.replace(",", " ").split()}
    return bool(ignore) and words <= ignore


def find_input_device(name):
    """Return the index of the first microphone whose name contains ``name``, otherwise None (the default)."""
    if not name:
        return None
    import sounddevice

    for index, device in enumerate(sounddevice.query_devices()):
        if device["max_input_channels"] > 0 and name.lower() in device["name"].lower():
            return index
    sys.stderr.write("No microphone named {!r}, using the default.\n".format(name))
    return None



VC_RUNTIME_URL = "https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist"
VC_RUNTIME_HINT = (
    "Whisper's engine (ctranslate2.dll) can't load: the Microsoft Visual C++ Redistributable is missing. "
    "Microsoft's download page is open in your browser ({:s}): install the X64 version and try again."
).format(VC_RUNTIME_URL)
_vc_runtime_opened = False


def open_vc_runtime_download():
    # Once per run, so retrying doesn't open it again and again.
    global _vc_runtime_opened
    if _vc_runtime_opened:
        return
    _vc_runtime_opened = True
    try:
        import webbrowser

        webbrowser.open(VC_RUNTIME_URL)
    except Exception as ex:
        sys.stderr.write("Couldn't open {:s}: {:s}\n".format(VC_RUNTIME_URL, str(ex)))


def missing_vc_runtime(ex):
    # On a fresh Windows, ctranslate2.dll fails to load without the Visual C++ runtime.
    return sys.platform == "win32" and isinstance(ex, OSError) and "ctranslate2" in str(ex).lower()


MODEL_SIZES = {
    "tiny": "75 MB", "base": "145 MB", "small": "480 MB", "medium": "1.5 GB",
    "distil-large-v3": "1.5 GB", "large-v3-turbo": "1.6 GB", "large-v3": "3 GB",
}


class DownloadDeclined(Exception):
    pass


def move_models_from_shared_cache():
    """Models downloaded by earlier versions are in the Hugging Face cache, move them to MODELS_DIR (once)."""
    if not MODELS_DIR:
        return
    shared = os.path.join(os.environ.get("HF_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "huggingface"),
                          "hub")
    try:
        names = [n for n in os.listdir(shared) if n.startswith("models--") and "faster-whisper" in n]
    except OSError:
        return
    for name in names:
        target = os.path.join(MODELS_DIR, name)
        if os.path.exists(target):
            continue
        try:
            os.makedirs(MODELS_DIR, exist_ok=True)
            os.rename(os.path.join(shared, name), target)
            sys.stderr.write("Moved the speech model {:s} to {:s}\n".format(name, MODELS_DIR))
        except OSError as ex:
            sys.stderr.write("Can't move {:s} ({:s}), it will be downloaded again.\n".format(name, str(ex)))


def model_downloaded(model):
    if os.path.isdir(model):
        return True
    try:
        from faster_whisper.utils import download_model

        download_model(model, local_files_only=True, cache_dir=MODELS_DIR)
        return True
    except Exception:
        return False


def ask_to_download(model):
    """Ask before downloading a speech model (only needed once). True to go ahead."""
    text = (
        "Nerd Dictation needs to download the speech model \"{:s}\" ({:s}) once.\n\n"
        "After that it works offline, nothing you say ever leaves your computer.\n\nDownload it now?"
    ).format(model, MODEL_SIZES.get(model, "size unknown"))
    if sys.platform != "win32":
        return True
    import ctypes

    MB_YESNO, MB_ICONQUESTION, MB_SETFOREGROUND, MB_TOPMOST, IDYES = 0x4, 0x20, 0x10000, 0x40000, 6
    flags = MB_YESNO | MB_ICONQUESTION | MB_SETFOREGROUND | MB_TOPMOST
    return ctypes.windll.user32.MessageBoxW(None, text, APP_NAME, flags) == IDYES


class Dictation:
    """Records the microphone and types what's said, on a background thread."""

    def __init__(self, type_text, on_state, on_error, confirm_download=None):
        # Called with the model name before it's downloaded, returns False to cancel.
        self.confirm_download = confirm_download
        self.type_text = type_text
        self.on_state = on_state
        self.on_error = on_error
        self.state = "idle"  # idle, loading, listening, stopping
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._rec = None
        self._rec_key = None

    def _set_state(self, state):
        self.state = state
        self.on_state(state)

    def start(self, config):
        if self.state != "idle":
            return
        self._stop.clear()
        self._set_state("loading")
        threading.Thread(target=self._run, args=(dict(config),), daemon=True).start()

    def stop(self):
        if self.state in ("loading", "listening"):
            self._stop.set()
            self._set_state("stopping")

    def toggle(self, config):
        if self.state == "idle":
            self.start(config)
        else:
            self.stop()

    def preload(self, config):
        """Load the model in the background ("keep model loaded")."""
        threading.Thread(target=self._recognizer, args=(dict(config),), daemon=True).start()

    def unload(self):
        with self._lock:
            self._rec = self._rec_key = None
        gc.collect()

    def _recognizer(self, config):
        model = resolve_model(config)
        key = (model, config["device"], config["language"], float(config["pause"]))
        with self._lock:
            if self._rec is not None and self._rec_key == key:
                self._rec.Reset()
                return self._rec
            self._rec = self._rec_key = None
            gc.collect()
            if self.confirm_download is not None and not model_downloaded(model):
                if not self.confirm_download(model):
                    raise DownloadDeclined(
                        "The speech model wasn't downloaded, dictation needs it. "
                        "Start dictation again to download it, or pick a smaller model in Settings.")
            options = dict(model=model, language=config["language"], pause=float(config["pause"]), verbose=1,
                           download_root=MODELS_DIR)
            # With "auto", ask for the GPU explicitly so a failure comes back here (the engine's own
            # fallback would keep the big model on the CPU).
            device = "cuda" if config["device"] == "auto" and model == GPU_MODEL and config["model"] == "auto" \
                else config["device"]
            try:
                rec = engine.WhisperRecognizer(SAMPLE_RATE, device=device, **options)
            except Exception as ex:
                if config["device"] != "auto" or missing_vc_runtime(ex):
                    raise
                # e.g. NVIDIA libraries missing: the CPU always works, with the model that suits it.
                sys.stderr.write("Whisper failed on the GPU ({:s}), using the CPU.\n".format(str(ex)))
                if config["model"] == "auto" and options["model"] != CPU_MODEL:
                    options["model"] = CPU_MODEL
                    if self.confirm_download is not None and not model_downloaded(CPU_MODEL) and \
                            not self.confirm_download(CPU_MODEL):
                        raise DownloadDeclined("The speech model wasn't downloaded, dictation needs it.")
                rec = engine.WhisperRecognizer(SAMPLE_RATE, device="cpu", **options)
            self._rec, self._rec_key = rec, key
            return rec

    def _run(self, config):
        import sounddevice

        audio = queue.Queue()
        typed_any = False

        def on_audio(data, _frames, _time, _status):
            audio.put(bytes(data))

        auto_stop = float(config["auto_stop_seconds"] or 0)
        voice_time = time.monotonic()

        def emit(json_text):
            nonlocal typed_any, voice_time
            text = json.loads(json_text)["text"]
            if not text:
                return
            if is_noise(text, config["ignore_words"]):
                sys.stderr.write("Ignored: {:s}\n".format(text))
                return
            self.type_text((" " if typed_any else "") + text)
            typed_any = True
            voice_time = time.monotonic()

        try:
            stream = sounddevice.RawInputStream(
                samplerate=SAMPLE_RATE, channels=1, dtype="int16", blocksize=SAMPLE_RATE // 10,
                device=find_input_device(config["input_device"]), callback=on_audio,
            )
            # Record while the model loads, so nothing said is lost.
            stream.start()
            try:
                rec = self._recognizer(config)
                if not self._stop.is_set():
                    self._set_state("listening")
                    if config["sounds"]:
                        play_sound(True)
                voice_time = time.monotonic()
                while not self._stop.is_set():
                    # Only typed words count as voice, noise doesn't keep it listening.
                    # Speech still being heard is typed after stopping.
                    if auto_stop > 0 and time.monotonic() - voice_time > auto_stop:
                        sys.stderr.write("No voice for {:g} s, stopping.\n".format(auto_stop))
                        self.stop()
                        break
                    try:
                        data = audio.get(timeout=0.1)
                    except queue.Empty:
                        continue
                    if rec.AcceptWaveform(data):
                        emit(rec.FinalResult())
            finally:
                stream.stop()
                stream.close()
            # Finish what was said before stopping.
            while not audio.empty():
                if rec.AcceptWaveform(audio.get_nowait()):
                    emit(rec.FinalResult())
            emit(rec.FinalResult())
        except Exception as ex:
            message = str(ex)
            if missing_vc_runtime(ex):
                message = VC_RUNTIME_HINT + "\n\n" + message
                open_vc_runtime_download()
            sys.stderr.write("Dictation failed: {:s}\n".format(message))
            self.on_error(message)
        finally:
            if not config["keep_model_loaded"]:
                # Free the (GPU) memory until the next dictation.
                self.unload()
            if config["sounds"]:
                play_sound(False)
            self._set_state("idle")


# -----------------------------------------------------------------------------
# Tray app

STATE_COLORS = {"idle": (128, 128, 128), "loading": (230, 159, 0), "listening": (46, 173, 75), "stopping": (230, 159, 0)}
STATE_TEXT = {
    "idle": "stopped ({hotkey} to start)",
    "loading": "loading the speech model…",
    "listening": "listening ({hotkey} to stop)",
    "stopping": "typing the last words…",
}


def make_icon(state):
    from PIL import Image, ImageDraw

    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((2, 2, 62, 62), fill=STATE_COLORS[state])
    white = (255, 255, 255)
    draw.rounded_rectangle((24, 12, 40, 38), radius=8, fill=white)  # Microphone.
    draw.arc((17, 20, 47, 46), start=0, end=180, fill=white, width=4)
    draw.line((32, 46, 32, 53), fill=white, width=4)
    draw.line((23, 53, 41, 53), fill=white, width=4)
    return image


def shortcut_paths(name=APP_NAME):
    programs = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs")
    return (os.path.join(programs, name + ".lnk"), os.path.join(programs, "Startup", name + ".lnk"))


def remove_old_shortcuts():
    # Shortcuts from before the app was renamed, they point to whisper_dictation.pyw which is gone.
    for link in shortcut_paths("Whisper Dictation"):
        if os.path.exists(link):
            os.remove(link)
            print("Removed", link)


def app_command():
    """The program and arguments that start this app without a console window."""
    if FROZEN:
        return sys.executable, []
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return (pythonw if os.path.exists(pythonw) else sys.executable), [os.path.realpath(__file__)]


def create_shortcuts(links):
    program, args = app_command()
    os.makedirs(CONFIG_DIR, exist_ok=True)
    icon = os.path.join(CONFIG_DIR, "icon.ico")
    make_icon("idle").save(icon, sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])

    def ps_quote(text):
        return "'" + text.replace("'", "''") + "'"

    script = "$s = New-Object -ComObject WScript.Shell\n"
    for link in links:
        script += (
            "$l = $s.CreateShortcut({link}); $l.TargetPath = {target}; $l.Arguments = {args}; "
            "$l.WorkingDirectory = {cwd}; $l.IconLocation = {icon}; $l.Description = {desc}; $l.Save()\n"
        ).format(
            link=ps_quote(link), target=ps_quote(program), args=ps_quote(" ".join('"{:s}"'.format(a) for a in args)),
            cwd=ps_quote(os.path.dirname(program) if FROZEN else HERE), icon=ps_quote(icon), desc=ps_quote("Offline voice typing from the system tray"),
        )
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script], check=True,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def set_startup(enabled):
    """Start the app when logging in, or not (the Startup folder shortcut)."""
    link = shortcut_paths()[1]
    if enabled:
        create_shortcuts([link])
    elif os.path.exists(link):
        os.remove(link)


def install_shortcuts(startup):
    """Add the app to the Start menu (and optionally start it at login), like the Linux tray's install.sh."""
    if sys.platform != "win32":
        sys.exit("--install is for Windows, on Linux use tray/install.sh.")
    remove_old_shortcuts()
    start_menu, startup_link = shortcut_paths()
    links = [start_menu] + ([startup_link] if startup else [])
    create_shortcuts(links)
    for link in links:
        print("Created", link)


def uninstall_shortcuts():
    remove_old_shortcuts()
    for link in shortcut_paths():
        if os.path.exists(link):
            os.remove(link)
            print("Removed", link)


def hotkey_label(hotkey):
    return "+".join(part.strip("<>").capitalize() for part in hotkey.split("+"))


class TrayApp:
    def __init__(self):
        import pystray
        from pynput import keyboard

        self.pystray = pystray
        self.keyboard = keyboard
        self.typer = keyboard.Controller()
        self.config = load_config()
        if not os.path.exists(CONFIG_FILE):
            save_config(self.config)
        self.config_mtime = config_mtime()
        self.hotkeys = None
        self.dictation = Dictation(self.typer.type, self.on_state, self.on_error, confirm_download=ask_to_download)

        menu = pystray.Menu(
            pystray.MenuItem(
                lambda _item: "Stop dictation" if self.dictation.state != "idle" else "Start dictation",
                lambda: self.dictation.toggle(self.config), default=True,
            ),
            pystray.MenuItem("Settings…", open_settings),
            pystray.MenuItem("Open log", lambda: open_in_editor(LOG_FILE)),
            pystray.MenuItem("Exit", self.quit),
        )
        self.icon = pystray.Icon("nerd-dictation", make_icon("idle"), APP_NAME, menu)
        self.on_state("idle")

    def run(self):
        self.bind_hotkey()
        if self.config["keep_model_loaded"]:
            self.dictation.preload(self.config)
        threading.Thread(target=self.watch_config, daemon=True).start()
        self.icon.run()

    def on_state(self, state):
        self.icon.icon = make_icon(state)
        self.icon.title = "{:s}: {:s}".format(APP_NAME, STATE_TEXT[state].format(hotkey=hotkey_label(self.config["hotkey"])))
        self.icon.update_menu()

    def on_error(self, message):
        try:
            self.icon.notify(message, APP_NAME)
        except Exception:
            pass

    def bind_hotkey(self):
        if self.hotkeys is not None:
            self.hotkeys.stop()
        try:
            self.hotkeys = self.keyboard.GlobalHotKeys({self.config["hotkey"]: lambda: self.dictation.toggle(self.config)})
            self.hotkeys.start()
        except Exception as ex:
            self.hotkeys = None
            self.on_error("Can't use the hotkey {!r}: {:s}".format(self.config["hotkey"], str(ex)))

    def watch_config(self):
        """Apply settings when config.json is saved."""
        while True:
            time.sleep(1.0)
            mtime = config_mtime()
            if mtime == self.config_mtime:
                continue
            self.config_mtime = mtime
            old, self.config = self.config, load_config()
            if self.config["hotkey"] != old["hotkey"]:
                self.bind_hotkey()
            if self.dictation.state == "idle":
                if self.config["keep_model_loaded"]:
                    self.dictation.preload(self.config)
                else:
                    self.dictation.unload()
            self.on_state(self.dictation.state)

    def answer_second_copies(self, lock):
        while True:
            try:
                conn, _addr = lock.accept()
                conn.close()
            except OSError:
                return
            self.on_error(ALREADY_RUNNING.format(hotkey=hotkey_label(self.config["hotkey"])))

    def quit(self):
        self.dictation.stop()
        if self.hotkeys is not None:
            self.hotkeys.stop()
        self.icon.stop()


# -----------------------------------------------------------------------------
# Settings window


SETTINGS_INSTANCE_PORT = SINGLE_INSTANCE_PORT + 1
REPO_URL = "https://github.com/YCLAAcademy/nerd-dictation-tray"
UPSTREAM_URL = "https://github.com/ideasman42/nerd-dictation"
MODELS = ["auto", "large-v3-turbo", "distil-large-v3", "medium", "small", "base", "tiny"]
DEVICES = [("auto", "Auto (NVIDIA GPU when available)"), ("cuda", "GPU (NVIDIA)"), ("cpu", "CPU")]
LANGUAGES = [
    ("", "Detect automatically"), ("en", "English"), ("hi", "Hindi"), ("ta", "Tamil"), ("te", "Telugu"),
    ("kn", "Kannada"), ("ml", "Malayalam"), ("mr", "Marathi"), ("bn", "Bengali"), ("ur", "Urdu"),
    ("es", "Spanish"), ("fr", "French"), ("de", "German"), ("it", "Italian"), ("pt", "Portuguese"),
    ("nl", "Dutch"), ("ru", "Russian"), ("ar", "Arabic"), ("zh", "Chinese"), ("ja", "Japanese"), ("ko", "Korean"),
]
MODIFIER_KEYS = {
    "Control_L": "<ctrl>", "Control_R": "<ctrl>", "Alt_L": "<alt>", "Alt_R": "<alt>",
    "Shift_L": "<shift>", "Shift_R": "<shift>", "Win_L": "<cmd>", "Win_R": "<cmd>",
    "Super_L": "<cmd>", "Super_R": "<cmd>", "Meta_L": "<cmd>", "Meta_R": "<cmd>",
}
MODIFIER_ORDER = ["<ctrl>", "<alt>", "<shift>", "<cmd>"]


def microphone_names():
    """Input device names, without the duplicates Windows lists once per audio API."""
    try:
        import sounddevice

        names = []
        for device in sounddevice.query_devices():
            name = device["name"].strip()
            if device["max_input_channels"] > 0 and name not in names:
                names.append(name)
        return names
    except Exception as ex:
        sys.stderr.write("Can't list the microphones: {:s}\n".format(str(ex)))
        return []


def hotkey_from_keys(modifiers, keysym):
    """A pynput hotkey like ``<ctrl>+<alt>+d`` from a Tk key press, or None for keys that can't be used."""
    if len(keysym) == 1 and keysym.isalnum():
        key = keysym.lower()
    elif keysym.lower() in ("space", "tab", "home", "end", "insert", "pause") or \
            (keysym[:1] in "Ff" and keysym[1:].isdigit()):
        key = "<{:s}>".format(keysym.lower())
    else:
        return None
    # A plain letter would fire while typing, it needs a modifier (function keys don't).
    if not modifiers and not key.startswith("<f"):
        return None
    return "+".join([m for m in MODIFIER_ORDER if m in modifiers] + [key])


class SettingsWindow:
    """The tray's Settings: edits config.json, which the running tray app applies when it's saved."""

    def __init__(self):
        import tkinter as tk
        from tkinter import ttk

        self.tk, self.ttk = tk, ttk
        self.root = tk.Tk()
        self.root.title("Nerd Dictation Settings")
        self.root.resizable(False, False)
        try:
            from PIL import ImageTk

            self._icon = ImageTk.PhotoImage(make_icon("listening"))
            self.root.iconphoto(True, self._icon)
        except Exception:
            pass
        self.vars = {}
        self.hotkey = DEFAULT_CONFIG["hotkey"]
        self.capturing = False
        self.held = set()

        notebook = ttk.Notebook(self.root)
        notebook.pack(fill="both", expand=True, padx=10, pady=(10, 0))
        for title, build in (("General", self._page_general), ("Speech engine", self._page_engine),
                             ("Noise", self._page_noise), ("Sounds", self._page_sounds), ("About", self._page_about)):
            page = ttk.Frame(notebook, padding=16)
            page.columnconfigure(1, weight=1)
            build(page)
            notebook.add(page, text=title)

        buttons = ttk.Frame(self.root, padding=10)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Reset to defaults", command=lambda: self.load(DEFAULT_CONFIG)).pack(side="left")
        ttk.Button(buttons, text="Save", command=self.save, default="active").pack(side="right")
        ttk.Button(buttons, text="Cancel", command=self.root.destroy).pack(side="right", padx=(0, 6))
        self.root.bind("<Escape>", lambda _e: None if self.capturing else self.root.destroy())

        self.load(load_config())
        self.vars["startup"].set(os.path.exists(shortcut_paths()[1]))

    # ---- Layout helpers ----

    def _heading(self, page, row, text):
        self.ttk.Label(page, text=text, font=("Segoe UI", 10, "bold")).grid(
            row=row, column=0, columnspan=3, sticky="w", pady=(0 if row == 0 else 12, 4))

    def _note(self, page, row, text):
        self.ttk.Label(page, text=text, foreground="#666666", wraplength=440, justify="left").grid(
            row=row, column=0, columnspan=3, sticky="w", pady=(2, 4))

    def _row(self, page, row, label, widget):
        self.ttk.Label(page, text=label).grid(row=row, column=0, sticky="w", padx=(0, 12), pady=4)
        widget.grid(row=row, column=1, columnspan=2, sticky="we", pady=4)

    def _var(self, name, kind):
        self.vars[name] = kind()
        return self.vars[name]

    # ---- Pages ----

    def _page_general(self, page):
        tk, ttk = self.tk, self.ttk
        self._heading(page, 0, "Keyboard shortcut")
        self.hotkey_button = ttk.Button(page, command=self.capture_hotkey, width=28)
        self._row(page, 1, "Start / stop dictation:", self.hotkey_button)
        self._note(page, 2, "Click the button, then press the keys (e.g. Ctrl+Alt+D). Esc cancels.")

        self._heading(page, 3, "Dictation")
        auto = ttk.Frame(page)
        ttk.Checkbutton(auto, text="Stop when no voice is heard for:", variable=self._var("auto_stop", tk.BooleanVar)
                        ).pack(side="left")
        ttk.Spinbox(auto, from_=5, to=600, increment=5, width=6, textvariable=self._var("auto_stop_seconds", tk.IntVar)
                    ).pack(side="left", padx=6)
        ttk.Label(auto, text="seconds").pack(side="left")
        auto.grid(row=4, column=0, columnspan=3, sticky="w", pady=4)
        ttk.Checkbutton(page, text="Keep the model loaded (instant start, uses more memory)",
                        variable=self._var("keep_model_loaded", tk.BooleanVar)).grid(
            row=5, column=0, columnspan=3, sticky="w", pady=4)
        ttk.Separator(page).grid(row=6, column=0, columnspan=3, sticky="we", pady=10)
        ttk.Checkbutton(page, text="Start Nerd Dictation when I log in", variable=self._var("startup", tk.BooleanVar)
                        ).grid(row=7, column=0, columnspan=3, sticky="w")

    def _page_engine(self, page):
        tk, ttk = self.tk, self.ttk
        self._heading(page, 0, "Whisper")
        self._row(page, 1, "Model:", ttk.Combobox(page, values=MODELS, textvariable=self._var("model", tk.StringVar)))
        self._note(page, 2, "auto picks large-v3-turbo with an NVIDIA GPU, otherwise small. "
                            "Bigger models are more accurate but slower on a CPU. Downloaded on first use.")
        self._row(page, 3, "Run on:", ttk.Combobox(page, state="readonly", values=[d[1] for d in DEVICES],
                                                   textvariable=self._var("device", tk.StringVar)))
        self._row(page, 4, "Language:", ttk.Combobox(page, state="readonly", values=[n for _c, n in LANGUAGES],
                                                     textvariable=self._var("language", tk.StringVar)))
        pause = ttk.Frame(page)
        value = ttk.Label(pause, width=6)
        ttk.Scale(pause, from_=0.3, to=2.0, variable=self._var("pause", tk.DoubleVar),
                  command=lambda v: value.config(text="{:.1f} s".format(float(v)))).pack(side="left", fill="x", expand=True)
        value.pack(side="left", padx=(6, 0))
        self.vars["pause"].trace_add("write", lambda *_a: value.config(text="{:.1f} s".format(self.vars["pause"].get())))
        self._row(page, 5, "Pause before typing:", pause)
        self._note(page, 6, "How long a silence ends a sentence, which is then typed. "
                            "Raise it if sentences get split while you think.")

    def _page_noise(self, page):
        tk, ttk = self.tk, self.ttk
        self._heading(page, 0, "Microphone")
        self.mic_names = ["Default microphone"] + microphone_names()
        self._row(page, 1, "Microphone:", ttk.Combobox(page, state="readonly", values=self.mic_names,
                                                       textvariable=self._var("input_device", tk.StringVar)))
        self._note(page, 2, "Windows' own noise suppression helps in noisy rooms: Settings > System > Sound > "
                            "your microphone > Audio enhancements.")
        self._heading(page, 3, "Stray words")
        ttk.Checkbutton(page, text="Ignore stray words picked up from noise",
                        variable=self._var("ignore_enabled", tk.BooleanVar)).grid(
            row=4, column=0, columnspan=3, sticky="w", pady=4)
        self._row(page, 5, "Words:", ttk.Entry(page, textvariable=self._var("ignore_words", tk.StringVar)))
        self._note(page, 6, "When nothing but these words is heard (like a lone \"the\" after a breath), "
                            "it's dropped. The same words inside normal sentences are still typed.")

    def _page_sounds(self, page):
        tk, ttk = self.tk, self.ttk
        ttk.Checkbutton(page, text="Play a sound when dictation is ready and when it has stopped",
                        variable=self._var("sounds", tk.BooleanVar)).grid(row=0, column=0, columnspan=3, sticky="w")
        for row, (label, started) in enumerate((("Start sound:", True), ("Stop sound:", False)), start=1):
            ttk.Label(page, text=label).grid(row=row, column=0, sticky="w", padx=(0, 12), pady=(12, 0))
            ttk.Button(page, text="▶  Play", command=lambda s=started: play_sound(s)).grid(
                row=row, column=1, sticky="w", pady=(12, 0))

    def _page_about(self, page):
        ttk = self.ttk
        page.columnconfigure(0, weight=1)
        ttk.Label(page, text="Nerd Dictation " + VERSION, font=("Segoe UI", 14, "bold")).grid(row=0, column=0, pady=(8, 2))
        ttk.Label(page, text="Offline voice typing from your system tray.").grid(row=1, column=0)
        ttk.Label(page, text="Created by YCLA Academy").grid(row=2, column=0, pady=(10, 0))
        self._link(page, 3, REPO_URL)
        ttk.Label(page, text="Built on nerd-dictation by Campbell Barton (ideasman42), using the Whisper "
                             "(faster-whisper) speech engine.", wraplength=420, justify="center",
                  foreground="#666666").grid(row=4, column=0, pady=(16, 0))
        self._link(page, 5, UPSTREAM_URL)
        files = ttk.Frame(page)
        ttk.Button(files, text="Open settings file", command=lambda: open_in_editor(CONFIG_FILE)).pack(side="left")
        ttk.Button(files, text="Open log", command=lambda: open_in_editor(LOG_FILE)).pack(side="left", padx=6)
        files.grid(row=6, column=0, pady=(18, 0))

    def _link(self, page, row, url):
        import webbrowser

        link = self.ttk.Label(page, text=url, foreground="#0066cc", cursor="hand2")
        link.bind("<Button-1>", lambda _e: webbrowser.open(url))
        link.grid(row=row, column=0, pady=(4, 0))

    # ---- Shortcut capture ----

    def capture_hotkey(self):
        self.capturing = True
        self.held = set()
        self.hotkey_button.config(text="Press the keys…")
        self.root.bind("<KeyPress>", self._on_key_press)
        self.root.bind("<KeyRelease>", self._on_key_release)
        self.hotkey_button.focus_set()

    def _end_capture(self):
        self.capturing = False
        self.root.unbind("<KeyPress>")
        self.root.unbind("<KeyRelease>")
        self.hotkey_button.config(text=hotkey_label(self.hotkey))

    def _on_key_press(self, event):
        if event.keysym == "Escape":
            self._end_capture()
            return "break"
        if event.keysym in MODIFIER_KEYS:
            self.held.add(MODIFIER_KEYS[event.keysym])
            return "break"
        hotkey = hotkey_from_keys(self.held, event.keysym)
        if hotkey:
            self.hotkey = hotkey
            self._end_capture()
        return "break"

    def _on_key_release(self, event):
        self.held.discard(MODIFIER_KEYS.get(event.keysym))
        return "break"

    # ---- Load / save ----

    def load(self, config):
        v = self.vars
        self.hotkey = config["hotkey"]
        self.hotkey_button.config(text=hotkey_label(self.hotkey))
        seconds = int(config["auto_stop_seconds"] or 0)
        v["auto_stop"].set(seconds > 0)
        v["auto_stop_seconds"].set(seconds if seconds > 0 else DEFAULT_CONFIG["auto_stop_seconds"])
        v["keep_model_loaded"].set(bool(config["keep_model_loaded"]))
        v["model"].set(config["model"])
        v["device"].set(dict(DEVICES).get(config["device"], DEVICES[0][1]))
        v["language"].set(dict(LANGUAGES).get(config["language"], config["language"]))
        v["pause"].set(float(config["pause"]))
        mic = config["input_device"]
        matches = [n for n in self.mic_names[1:] if mic and mic.lower() in n.lower()]
        v["input_device"].set(matches[0] if matches else self.mic_names[0])
        v["ignore_enabled"].set(bool(config["ignore_words"].strip()))
        v["ignore_words"].set(config["ignore_words"] or DEFAULT_CONFIG["ignore_words"])
        v["sounds"].set(bool(config["sounds"]))

    def save(self):
        v = self.vars
        config = load_config()
        try:
            seconds = int(v["auto_stop_seconds"].get())
        except Exception:
            seconds = DEFAULT_CONFIG["auto_stop_seconds"]
        language = {n: c for c, n in LANGUAGES}.get(v["language"].get(), v["language"].get())
        mic = v["input_device"].get()
        config.update(
            hotkey=self.hotkey,
            auto_stop_seconds=max(5, seconds) if v["auto_stop"].get() else 0,
            keep_model_loaded=v["keep_model_loaded"].get(),
            model=v["model"].get().strip() or "auto",
            device={n: c for c, n in DEVICES}.get(v["device"].get(), "auto"),
            language=language,
            pause=round(float(v["pause"].get()), 1),
            input_device="" if mic == self.mic_names[0] else mic,
            ignore_words=v["ignore_words"].get().strip() if v["ignore_enabled"].get() else "",
            sounds=v["sounds"].get(),
        )
        save_config(config)
        if sys.platform == "win32" and v["startup"].get() != os.path.exists(shortcut_paths()[1]):
            try:
                set_startup(v["startup"].get())
            except Exception as ex:
                sys.stderr.write("Can't change start on login: {:s}\n".format(str(ex)))
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def open_settings():
    """Open the Settings window in its own process (Tk and the tray icon each need their own main loop)."""
    program, args = app_command()
    subprocess.Popen([program] + args + ["--settings"])


ALREADY_RUNNING = (
    "Nerd Dictation is already running: its microphone is in the tray (under the ^ arrow if it's hidden). "
    "Press {hotkey} or click it to dictate."
)


def notify_running_instance():
    """Opened again while running: ask the running copy to say so, or say it here if it doesn't answer."""
    try:
        with socket.create_connection(("127.0.0.1", SINGLE_INSTANCE_PORT), timeout=2):
            return
    except OSError:
        pass
    if sys.platform == "win32":
        import ctypes

        message = ALREADY_RUNNING.format(hotkey=hotkey_label(load_config()["hotkey"]))
        ctypes.windll.user32.MessageBoxW(None, message, APP_NAME, 0x40 | 0x10000)  # Information, foreground.


def run_settings():
    lock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        lock.bind(("127.0.0.1", SETTINGS_INSTANCE_PORT))
    except OSError:
        return  # Already open.
    SettingsWindow().run()


# -----------------------------------------------------------------------------
# Console mode (no tray)


def run_console(print_only):
    config = load_config()
    if print_only:
        type_text = lambda text: print(text, end="", flush=True)  # noqa: E731
    else:
        from pynput import keyboard

        type_text = keyboard.Controller().type
    done = threading.Event()

    def on_state(state):
        sys.stderr.write("[{:s}]\n".format(state))
        if state == "listening":
            sys.stderr.write("Speak now, press Enter to stop.\n")
        elif state == "idle":
            done.set()

    dictation = Dictation(type_text, on_state, lambda message: None)
    dictation.start(config)

    def stop_on_enter():
        try:
            input()
        except EOFError:
            pass
        dictation.stop()

    # Also ends when dictation stops by itself (`auto_stop_seconds`).
    threading.Thread(target=stop_on_enter, daemon=True).start()
    done.wait()
    print()


def self_check():
    """Load everything the app needs (used by the installer build), return the exit code."""
    failed = 0
    for name in ("faster_whisper", "ctranslate2", "onnxruntime", "sounddevice", "pystray", "pynput.keyboard",
                 "tkinter", "PIL.ImageTk"):
        try:
            __import__(name)
            sys.stderr.write("ok      {:s}\n".format(name))
        except Exception as ex:
            failed = 1
            sys.stderr.write("FAILED  {:s}: {:s}\n".format(name, str(ex)))
    for path in (os.path.join(SOUNDS_DIR, "dictation-start.wav"),):
        if not os.path.exists(path):
            failed = 1
            sys.stderr.write("MISSING {:s}\n".format(path))
    try:
        import faster_whisper.vad as vad

        vad.get_vad_model()
        sys.stderr.write("ok      voice activity model\n")
    except Exception as ex:
        failed = 1
        sys.stderr.write("FAILED  voice activity model: {:s}\n".format(str(ex)))
    return failed


def main():
    parser = argparse.ArgumentParser(description=APP_NAME)
    parser.add_argument("--version", action="version", version="{:s} {:s}".format(APP_NAME, VERSION))
    parser.add_argument("--console", action="store_true", help="No tray icon: dictate until Enter is pressed.")
    parser.add_argument("--print", dest="print_only", action="store_true",
                        help="With --console, print the text instead of typing it.")
    parser.add_argument("--list-mics", action="store_true", help="List the microphones and exit.")
    parser.add_argument("--install", action="store_true", help="Add Nerd Dictation to the Start menu.")
    parser.add_argument("--startup", action="store_true", help="With --install, also start it when you log in.")
    parser.add_argument("--uninstall", action="store_true", help="Remove the Start menu and login shortcuts.")
    parser.add_argument("--settings", action="store_true", help="Open the Settings window.")
    parser.add_argument("--check", action="store_true", help=argparse.SUPPRESS)  # Checks a build loads its parts.
    args = parser.parse_args()

    if args.settings:
        run_settings()
        return

    if args.install:
        install_shortcuts(args.startup)
        return
    if args.uninstall:
        uninstall_shortcuts()
        return

    if args.check:
        sys.exit(self_check())
    if args.list_mics:
        import sounddevice

        print(sounddevice.query_devices())
        return
    if args.console:
        run_console(args.print_only)
    else:
        lock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            lock.bind(("127.0.0.1", SINGLE_INSTANCE_PORT))
        except OSError:
            sys.stderr.write("{:s} is already running.\n".format(APP_NAME))
            notify_running_instance()
            return
        lock.listen(4)
        move_models_from_shared_cache()
        app = TrayApp()
        # Opening the app again (Start menu) tells this copy to show where it is.
        threading.Thread(target=app.answer_second_copies, args=(lock,), daemon=True).start()
        app.run()
    sys.stdout.flush()
    sys.stderr.flush()
    # Skip interpreter shutdown, the speech engine's threads can abort it ("terminate called...").
    os._exit(0)


if __name__ == "__main__":
    main()
