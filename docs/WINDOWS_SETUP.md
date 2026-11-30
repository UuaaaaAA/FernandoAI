# Windows installation guide

The current release is **source code**, not a prebuilt Windows `.exe`. Do not download executables claiming to be official unless they are published and verified by this repository's maintainer.

## Requirements

- Windows 10 or 11.
- Python 3.10+ with the `py` launcher and Tkinter included.
- [Ollama for Windows](https://ollama.com/download/windows) installed and running.
- Enough free disk space for the selected local models. Model performance depends on your CPU, RAM and GPU.

## Guided setup

1. Download and extract this repository to a normal folder (not a temporary ZIP preview).
2. Double-click `PREPARAR_WINDOWS.bat`.
3. Confirm whether to install **Pillow** and download the suggested **Ollama models**. Both operations require an internet connection and are **optional**; the script asks before each.
4. Ensure Ollama is running, then double-click `INICIAR_WINDOWS.bat`.
5. Press **Testar ligação** in the application and choose a working model if needed.

## Manual setup

Open PowerShell inside the extracted folder:

~~~powershell
py -3 --version
py -3 -m pip install -r requirements.txt
ollama pull qwen2.5:3b
ollama pull qwen3-vl:2b
ollama list
py -3 app.py
~~~

The default chat model is `qwen2.5:3b`; the default vision model is `qwen3-vl:2b`. You can edit both names in the GUI to match models already installed in Ollama.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `py` is not recognized | Install Python with the Windows Python Launcher enabled. |
| Connection to Ollama fails | Start Ollama and verify that `ollama list` works. The local API is expected on `127.0.0.1:11434`. |
| Model is not installed | Run `ollama pull <model-name>` using the model name displayed by the app. |
| Image loading fails | Install Pillow with `py -3 -m pip install -r requirements.txt`. |
| Vision request is slow or runs out of memory | Try a smaller image, wait for the local model, or select a lighter compatible vision model. |
| A command approval appears | Read the entire command before accepting. A command may affect files outside the selected workspace. |

## Privacy reminder

The application can save local history and screenshots. Do not upload its user-data folders, private screenshots, account credentials or saved conversations when reporting issues.
