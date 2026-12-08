###################
Nerd Dictation Tray
###################

*Offline voice typing for Linux and Windows, from the system tray.*

Press a shortcut, speak, and your words are typed into whatever window you're working in.
Everything runs on your own computer: no account, no cloud, no audio leaves the machine.

.. image:: tray/screenshots/cover.png
   :alt: The tray icon off and listening, its right-click menu, and a sentence being typed into an editor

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


Quick Start
===========

Linux
-----

.. code-block:: sh

   sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-xapp-1.0 gir1.2-keybinder-3.0 xdotool
   pip3 install vosk faster-whisper
   git clone https://github.com/YCLAAcademy/nerd-dictation-tray.git
   cd nerd-dictation-tray
   tray/nerd-dictation-tray

The tray needs X11 (global shortcuts don't work on Wayland). ``tray/install.sh`` adds it to the applications menu.
VOSK needs a model, see `Install`_ below; or tick **Use Whisper** in Settings, which downloads its model on first use.
All settings, with screenshots, are described in the `Tray app guide <tray/README.md>`_.

Windows
-------

Download from the `latest release <https://github.com/YCLAAcademy/nerd-dictation-tray/releases/latest>`__:

- **NerdDictation-Setup-<version>.exe**: the installer, no administrator rights needed.
- **NerdDictation-Portable-<version>.zip**: no installation, extract it and double-click ``Nerd Dictation.exe``.

Python isn't needed for either. To run it from source instead, in PowerShell:

.. code-block:: bat

   winget install Git.Git Python.Python.3.12 Microsoft.VCRedist.2015+.x64
   git clone https://github.com/YCLAAcademy/nerd-dictation-tray.git
   cd nerd-dictation-tray
   py -m pip install -r windows\requirements.txt
   pyw windows\nerd_dictation.pyw

See the `Windows guide <windows/README.md>`_ for testing, start-on-login and settings.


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


The ``nerd-dictation`` Command
==============================

The tray apps are front-ends; underneath, Linux uses the original single-file ``nerd-dictation`` script,
which you can also run and script directly.

Simple
   This is a single file Python script with minimal dependencies.
Hackable
   User configuration lets you manipulate text using Python string operations.
Zero Overhead
   As this relies on manual activation there are no background processes.

It's suggested to bind begin/end/cancel to shortcut keys.

.. code-block:: sh

   nerd-dictation begin

.. code-block:: sh

   nerd-dictation end

For details see ``nerd-dictation --help`` and ``nerd-dictation begin --help``.


Features
--------

Numbers as Digits
   Optional conversion from numbers to digits.

   So ``Three million five hundred and sixty second`` becomes ``3,000,562nd``.

   A series of numbers (such as reciting a phone number) is also supported.

   So ``Two four six eight`` becomes ``2,468``.

Time Out
   End dictation by itself when no words are recognized for a given number of seconds
   (without an explicit call to ``end``, which is otherwise required).

Output Type
   Output can simulate keystroke events (default) or simply print to the standard output.

User Configuration Script
   User configuration is just a Python script which can be used to manipulate text using Python's full feature set.

Suspend/Resume
   Initial load time can be an issue for users on slower systems or with some of the larger language-models,
   in this case suspend/resume can be useful.
   While suspended all data is kept in memory and the process is stopped.
   Audio recording is stopped and restarted on resume.


Dependencies
------------

- Python 3.6 (or newer).
- The VOSK-API, and optionally faster-whisper.
- An audio recording utility (``parec`` by default).
- An input simulation utility (``xdotool`` by default).

Audio recording utilities, pick one:

- ``parec`` command for recording from pulse-audio.
- ``sox`` command as alternative, see the guide: `Using sox with nerd-dictation <readme-sox.rst>`_.
- ``pw-cat`` command for recording from pipewire.

Input simulation utilities, pick one:

- `xdotool <https://github.com/jordansissel/xdotool>`__ command to simulate input in X11.
- `ydotool <https://github.com/ReimuNotMoe/ydotool>`__ command to simulate input anywhere (X11/Wayland/TTYs).
  See the setup guide: `Using ydotool with nerd-dictation <readme-ydotool.rst>`_.
- `dotool <https://git.sr.ht/~geb/dotool>`__ command to simulate input anywhere (X11/Wayland/TTYs).
- `wtype <https://github.com/atx/wtype>`__ to simulate input in Wayland.


Install
-------

.. code-block:: sh

   pip3 install vosk
   git clone https://github.com/YCLAAcademy/nerd-dictation-tray.git
   cd nerd-dictation-tray
   wget https://alphacephei.com/kaldi/models/vosk-model-small-en-us-0.15.zip
   unzip vosk-model-small-en-us-0.15.zip
   mv vosk-model-small-en-us-0.15 model

To test dictation:

.. code-block:: sh

   ./nerd-dictation begin --vosk-model-dir=./model &
   # Start speaking.
   ./nerd-dictation end

To avoid having to pass ``--vosk-model-dir``, move the model to the default path:

.. code-block:: sh

   mkdir -p ~/.config/nerd-dictation
   mv ./model ~/.config/nerd-dictation

Larger, more accurate VOSK models are available `here <https://alphacephei.com/vosk/models>`__.
If you prefer to use a package, see: `Packaging <package/readme.rst>`_.


Whisper from the Command Line
-----------------------------

.. code-block:: sh

   pip3 install faster-whisper
   ./nerd-dictation begin --engine=WHISPER --whisper-language=en &
   # Start speaking.
   ./nerd-dictation end

The model (``--whisper-model``, default ``large-v3-turbo``, 1.6 GB) is downloaded on first use,
after that it works offline. Each sentence is typed after a pause (``--whisper-pause``, default 0.6 seconds).
The engine lives in ``nerd_dictation_whisper.py``, keep it next to ``nerd-dictation``.


Configuration
=============

This is an example of a trivial configuration file which simply makes the input text uppercase.

.. code-block:: python

   # ~/.config/nerd-dictation/nerd-dictation.py
   def nerd_dictation_process(text):
       return text.upper()


A more comprehensive configuration is included in the ``examples/`` directory.

Hints
-----

- The processing function can be used to implement your own actions using keywords of your choice.
  Simply return a blank string if you have implemented your own text handling.

- Context sensitive actions can be implemented using command line utilities to access the active window.


Paths
=====

Local Configuration
   ``~/.config/nerd-dictation/nerd-dictation.py``
Language Model
   ``~/.config/nerd-dictation/model``

   Note that ``--vosk-model-dir=PATH`` can be used to override the default.


Command Line Arguments
======================

.. BEGIN HELP TEXT

Output of ``nerd-dictation --help``

usage::

       nerd-dictation [-h]  ...

This is a utility that activates speech to text on Linux.
While it could use any system currently it uses the VOSK-API.

positional arguments:

    :begin:               Begin dictation.
    :end:                 End dictation.
    :cancel:              Cancel dictation.
    :suspend:             Suspend the dictation process.
    :resume:              Resume the dictation process.

options:
  -h, --help            show this help message and exit

Subcommand: ``begin``
---------------------

usage::

       nerd-dictation begin [-h] [--cookie FILE_PATH] [--config FILE]
                            [--vosk-model-dir DIR] [--engine ENGINE]
                            [--whisper-model NAME_OR_DIR]
                            [--whisper-device DEVICE]
                            [--whisper-compute-type TYPE]
                            [--whisper-language CODE]
                            [--whisper-pause SECONDS]
                            [--vosk-grammar-file DIR] [--ignore-words WORDS]
                            [--pulse-device-name IDENTIFIER]
                            [--sample-rate HZ] [--defer-output] [--continuous]
                            [--timeout SECONDS] [--idle-time SECONDS]
                            [--delay-exit SECONDS] [--suspend-on-start]
                            [--punctuate-from-previous-timeout SECONDS]
                            [--full-sentence] [--numbers-as-digits]
                            [--numbers-use-separator]
                            [--numbers-min-value NUMBERS_MIN_VALUE]
                            [--numbers-no-suffix] [--input INPUT_METHOD]
                            [--output OUTPUT_METHOD]
                            [--simulate-input-tool SIMULATE_INPUT_TOOL]
                            [--verbose VERBOSE] [- ...]

This creates the directory used to store internal data, so other commands such as sync can be performed.

options:
  -h, --help            show this help message and exit
  --cookie FILE_PATH    Location for writing a temporary cookie (this file is monitored to begin/end dictation).
  --config FILE         Override the file used for the user configuration.
                        Use an empty string to prevent the users configuration being read.
  --vosk-model-dir DIR  Path to the VOSK model, see: https://alphacephei.com/vosk/models
  --engine ENGINE       Speech recognition engine.

                        - ``VOSK`` (default) types word by word as you speak.
                        - ``WHISPER`` (faster-whisper) is more accurate and adds punctuation,
                          it types each sentence after you pause. Needs: pip install faster-whisper
  --whisper-model NAME_OR_DIR
                        Whisper model name (downloaded once, e.g. large-v3-turbo, medium, small, base)
                        or the path to a converted model folder. Defaults to large-v3-turbo.
  --whisper-device DEVICE
                        Run Whisper on: auto (GPU when available, default), cuda or cpu.
  --whisper-compute-type TYPE
                        Whisper precision: default (float16 on a GPU, int8 on the CPU), or e.g. float16, int8_float16, int8.
  --whisper-language CODE
                        Language code for Whisper (e.g. en, de), detected automatically when empty.
  --whisper-pause SECONDS
                        Silence (in seconds) that ends a sentence, which is then typed. Defaults to 0.6.
  --vosk-grammar-file DIR
                        Path to a JSON grammar file.  This restricts the phrases recognized by VOSK for
                        better accuracy.  See `vosk_recognizer_new_grm` in the API reference:
                        https://github.com/alphacep/vosk-api/blob/master/src/vosk_api.h
  --ignore-words WORDS  Comma separated words, an utterance made up of only these words is ignored.
                        Useful to drop words VOSK detects in background noise, e.g. "the,uh,um".
                        Has no effect on progressive (partial) output.
  --pulse-device-name IDENTIFIER
                        The name of the pulse-audio device to use for recording.
                        See the output of "pactl list sources" to find device names (using the identifier following "Name:").
  --sample-rate HZ      The sample rate to use for recording (in Hz).
                        Defaults to 44100 (16000 for the Whisper engine).
  --defer-output        When enabled, output is deferred until exiting.

                        This prevents text being typed during speech (implied with ``--output=STDOUT``)
  --continuous          Enable this option, when you intend to keep the dictation process enabled for extended periods of time.
                        without this enabled, the entirety of this dictation session will be processed on every update.
                        Only used when ``--defer-output`` is disabled.
  --timeout SECONDS     Time out recording when no speech is processed for the time in seconds.
                        This can be used to avoid having to explicitly exit (zero disables).
                        Only recognized words count as speech, not noise or ``--ignore-words``.
  --idle-time SECONDS   Time to idle between processing audio from the recording.
                        Setting to zero is the most responsive at the cost of high CPU usage.
                        The default value is 0.1 (processing 10 times a second), which is quite responsive in practice
                        (the maximum value is clamped to 0.5)
  --delay-exit SECONDS  The time to continue running after an end request.
                        this can be useful so "push to talk" setups can be released while you finish speaking
                        (zero disables).
  --suspend-on-start    Start the process and immediately suspend.
                        Intended for use when nerd-dictation is kept open
                        where resume/suspend is used for dictation instead of begin/end.
  --punctuate-from-previous-timeout SECONDS
                        The time-out in seconds for detecting the state of dictation from the previous recording,
                        this can be useful so punctuation it is added before entering the dictation(zero disables).
  --full-sentence       Capitalize the first character.
                        This is also used to add either a comma or a full stop when dictation is performed under the
                        ``--punctuate-from-previous-timeout`` value.
  --numbers-as-digits   Convert numbers into digits instead of using whole words.
  --numbers-use-separator
                        Use a comma separators for numbers.
  --numbers-min-value NUMBERS_MIN_VALUE
                        Minimum value for numbers to convert from whole words to digits.
                        This provides for more formal writing and prevents terms like "no one"
                        from being turned into "no 1".
  --numbers-no-suffix   Suppress number suffixes when --numbers-as-digits is specified.
                        For example, this will prevent "first" from becoming "1st".
  --input INPUT_METHOD  Specify input method to be used for audio recording. Valid methods: PAREC, SOX, PW-CAT.

                        - ``PAREC`` (external command, default)
                          See --pulse-device-name option to use a specific pulse-audio device.
                        - ``SOX`` (external command)
                          For help on setting up sox, see ``readme-sox.rst`` in the nerd-dictation repository.
                        - ``PW-CAT`` (external command)
  --output OUTPUT_METHOD
                        Method used to at put the result of speech to text.

                        - ``SIMULATE_INPUT`` simulate keystrokes (default).
                        - ``STDOUT`` print the result to the standard output.
                          Be sure only to handle text from the standard output
                          as the standard error may be used for reporting any problems that occur.
  --simulate-input-tool SIMULATE_INPUT_TOOL
                        Program used to simulate keystrokes (default).

                        - ``XDOTOOL`` Compatible with the X server only (default).
                        - ``DOTOOL`` Compatible with all Linux distributions and Wayland.
                        - ``DOTOOLC`` Same as DOTOOL but for use with the `dotoold` daemon.
                        - ``YDOTOOL`` Compatible with all Linux distributions and Wayland but requires some setup.
                        - ``WTYPE`` Compatible with Wayland.
                        - ``STDOUT`` Bare stdout with Ctrl-H for backspaces.
                          For help on setting up ydotool, see ``readme-ydotool.rst`` in the nerd-dictation repository.
  --verbose VERBOSE     Verbosity level, defaults to zero (no output except for errors)

                        - Level 1: report top level actions (dictation started, suspended .. etc).
                        - Level 2: report internal details (may be noisy).
  ``-`` ...             End argument parsing.
                        This can be used for user defined arguments which configuration scripts may read from the ``sys.argv``.

Subcommand: ``end``
-------------------

usage::

       nerd-dictation end [-h] [--cookie FILE_PATH]

This ends dictation, causing the text to be typed in.


options:
  -h, --help          show this help message and exit
  --cookie FILE_PATH  Location for writing a temporary cookie (this file is monitored to begin/end dictation).

Subcommand: ``cancel``
----------------------

usage::

       nerd-dictation cancel [-h] [--cookie FILE_PATH]

This cancels dictation.

options:
  -h, --help          show this help message and exit
  --cookie FILE_PATH  Location for writing a temporary cookie (this file is monitored to begin/end dictation).

Subcommand: ``suspend``
-----------------------

usage::

       nerd-dictation suspend [-h] [--cookie FILE_PATH]

Suspend recording audio & the dictation process.

This is useful on slower systems or when large language models take longer to load.
Recording audio is stopped and the process is paused to remove any CPU overhead.

options:
  -h, --help          show this help message and exit
  --cookie FILE_PATH  Location for writing a temporary cookie (this file is monitored to begin/end dictation).

Subcommand: ``resume``
----------------------

usage::

       nerd-dictation resume [-h] [--cookie FILE_PATH]

Resume recording audio & the dictation process.

This is to be used to resume after the 'suspend' command.
When nerd-dictation is not suspended, this does nothing.

options:
  -h, --help          show this help message and exit
  --cookie FILE_PATH  Location for writing a temporary cookie (this file is monitored to begin/end dictation).

.. END HELP TEXT


Details
=======

- Typing in results will **never** press enter/return.
- Recording and speech to text is performed in parallel.


Examples
========


Store the result of speech to text as a variable in the shell:

.. code-block:: sh

   SPEECH="$(nerd-dictation begin --timeout=1.0 --output=STDOUT)"


Example Configurations
----------------------

These are example configurations you may use as a reference.

- `Word Replacement
  <examples/default/nerd-dictation.py>`__.
- `Start/Finish Commands
  <examples/begin_end_commands/nerd-dictation.py>`__.


Other Software
==============

- `Elograf <https://github.com/papoteur-mga/elograf>`__ - nerd-dictation GUI front-end that runs as a tray icon.
- `Numen <https://numen.johngebbie.com>`__ - voice input for desktop computing that also uses VOSK.


Limitations
===========

- Text from VOSK is all lower-case,
  while the user configuration can be used to set the case of common words like ``I`` this isn't very convenient
  (see the example configuration for details). The Whisper engine doesn't have this limitation.

- For some users the delay in start up may be noticeable on systems with slower hard disks
  especially when running for the 1st time (a cold start).

  This is a limitation with the choice not to use a service that runs in the background.
  Recording begins before any the speech-to-text components are loaded to mitigate this problem.


Credits and License
===================

Based on `nerd-dictation <https://github.com/ideasman42/nerd-dictation>`__ by Campbell Barton.
The tray apps, Whisper engine and Windows app are additions in this fork.
Licensed under the GNU General Public License v3, see `LICENSE <LICENSE>`_.
