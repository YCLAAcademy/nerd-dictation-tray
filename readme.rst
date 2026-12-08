###################
Nerd Dictation Tray
###################

*Offline voice typing for Linux and Windows, from the system tray.*

Press a shortcut, speak, and your words are typed into whatever window you're working in.
Everything runs on your own computer: no account, no cloud, no audio leaves the machine.

.. image:: tray/screenshots/cover.png
   :alt: The tray icon off and listening, its right-click menu, and a sentence being typed into an editor

Windows
=======

In PowerShell, this downloads the latest installer and runs it (no administrator rights or Python needed):

.. code-block:: powershell

   irm https://raw.githubusercontent.com/YCLAAcademy/nerd-dictation-tray/main/windows/install.ps1 | iex

For a specific version, pass it as the first argument:

.. code-block:: powershell

   & ([scriptblock]::Create((irm https://raw.githubusercontent.com/YCLAAcademy/nerd-dictation-tray/main/windows/install.ps1))) 1.1

Then open **Nerd Dictation** from the Start menu and press **Ctrl+Alt+D** to dictate.
The first time, it asks to download the speech model.

Or download from the `latest release <https://github.com/YCLAAcademy/nerd-dictation-tray/releases/latest>`__:
**NerdDictation-Setup-<version>.exe** (installer), or **NerdDictation-Portable-<version>.zip** if you can't install
programs: extract it and double-click ``Nerd Dictation.exe``.
Windows may say "Windows protected your PC" (the app isn't code-signed): click **More info**, **Run anyway**.

More in the `Windows guide <windows/README.md>`_, including running it from source.

Linux
=====

.. code-block:: sh

   sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-xapp-1.0 gir1.2-keybinder-3.0 xdotool
   pip3 install vosk faster-whisper
   git clone https://github.com/YCLAAcademy/nerd-dictation-tray.git
   cd nerd-dictation-tray
   tray/install.sh          # adds Nerd Dictation to the applications menu
   tray/nerd-dictation-tray

Press **Ctrl+Alt+D** and speak. Tick **Use Whisper** in Settings for punctuation and capitals
(its model downloads on first use), VOSK needs a model, see `Install <readme-command-line.rst#install>`__.
Needs X11, global shortcuts don't work on Wayland. More in the `Tray app guide <tray/README.md>`_.


What It Adds
============

This is a fork of `nerd-dictation <https://github.com/ideasman42/nerd-dictation>`__ by Campbell Barton,
the command-line dictation tool for Linux. It keeps that tool and adds:

Tray App (Linux)
   A microphone icon in the system tray. Start and stop with a global shortcut (``Ctrl+Alt+D`` by default)
   or a click, and change everything in a settings window instead of on the command line.
Whisper Engine
   Optional `faster-whisper <https://github.com/SYSTRAN/faster-whisper>`__ recognition, much more accurate than VOSK,
   with punctuation and capitals. Each sentence is typed when you pause.
   Runs on an NVIDIA GPU when there is one, otherwise on the CPU.
Auto-Stop
   Dictation stops by itself when no words are heard for a while (30 seconds by default, adjustable or off).
   Background noise and stray "um"s don't keep it running.
Chimes
   A rising chime when it's ready to listen and a falling one when it has stopped.
Noise Suppression
   Dictate through a filtered copy of your microphone that removes background noise and breathing,
   while other apps keep the normal mic.
Windows App
   The same tray experience on Windows, using the Whisper engine.


Which Engine?
=============

=================  ==============================  ==========================================
\                  VOSK (default on Linux)         Whisper
=================  ==============================  ==========================================
Accuracy           Good                            Very good
Punctuation        No, all lower-case              Yes, with capitals
Typing             Word by word as you speak       Each sentence when you pause
Model size         50 MB (small) to 1.8 GB         ~480 MB (``small``) to 1.6 GB
Best on            Any computer                    NVIDIA GPU; ``small`` model on a CPU
Platforms          Linux                           Linux and Windows
=================  ==============================  ==========================================


Command Line
============

The Linux tray runs the original ``nerd-dictation`` script, which you can also use and script directly
(VOSK models, user configuration in Python, numbers as digits, all options):
see `nerd-dictation command line <readme-command-line.rst>`_.


Credits and License
===================

Based on `nerd-dictation <https://github.com/ideasman42/nerd-dictation>`__ by Campbell Barton.
The tray apps, Whisper engine and Windows app are additions in this fork.
Licensed under the GNU General Public License v3, see `LICENSE <LICENSE>`_.
