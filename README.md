# Fernando AI

**A local-first AI desktop assistant for Windows, powered by Ollama.**

Fernando AI is an experimental Python/Tkinter application for chatting with local language models, working with files in a user-selected workspace, and optionally asking a local vision model to describe an image. Sensitive actions require explicit confirmation.

[Português (Portugal)](README.pt-PT.md) · [Windows setup](docs/WINDOWS_SETUP.md) · [Safe demo](docs/DEMO.md) · [MIT License](LICENSE)

## Features

- **Local AI chat:** connects to Ollama at `127.0.0.1:11434`; no cloud API key is required for the suggested models.
- **Two modes:** *Conversar* (conversation only) and *Executar* (approved tools for workspace files, commands and URLs).
- **Workspace boundary:** file-listing, reading and writing tools are restricted to a selected folder. Replacing an existing file requires approval.
- **Human approval:** running an operating-system command or opening a URL requires confirmation. Approved commands can still affect files outside the workspace.
- **Local project memory:** selected project notes and chat history are stored on the user's computer.
- **Optional desktop observation:** list window titles or capture the screen only after confirmation.
- **Local image analysis:** resize a selected image and send it to the local Ollama vision model after confirmation.

This is **not** an autonomous desktop controller: the application does not click, type or move the mouse on your behalf. It should not be treated as a security sandbox for commands.

## Quick start on Windows

Requirements: Windows, Python **3.10+**, [Ollama](https://ollama.com/) and an Ollama-compatible local model. Vision requires the Python package Pillow.

1. Download the source code using **Code → Download ZIP** and extract it, or clone this repository.
2. Install Python and Ollama if they are not installed already.
3. Double-click **`PREPARAR_WINDOWS.bat`** to check Python and optionally install the Python dependency and local Ollama models. The script asks before downloading anything.
4. Start Ollama, then double-click **`INICIAR_WINDOWS.bat`**.
5. In Fernando AI, select **Testar ligação**. Use **Conversar** to start with a local conversation.

Manual setup is also possible:

~~~powershell
py -3 -m pip install -r requirements.txt
ollama pull qwen2.5:3b
ollama pull qwen3-vl:2b
py -3 app.py
~~~

The suggested chat model is `qwen2.5:3b`; the optional vision model is `qwen3-vl:2b`. Both model selections are editable in the app. Image analysis may be slow on computers with limited resources.

For troubleshooting and Windows-specific details, see [docs/WINDOWS_SETUP.md](docs/WINDOWS_SETUP.md).

## Try a safe demo

The [demo guide](docs/DEMO.md) explains how to:

1. Ask a general question in conversation mode.
2. Create and read a harmless text file inside an empty test workspace, with appropriate confirmation.
3. Test local image understanding using a screen containing no private information.

No fabricated screenshots or usage statistics are included. Real screenshots will be added only after privacy review and user testing.

## Privacy and security

- The Python application calls Ollama through the local loopback address, not a hosted model API. Opening external links is a separate, user-approved action.
- The app can store chat history and project notes in `%LOCALAPPDATA%\FernandoAI\state.json` on Windows. The default workspace is under the user's home directory.
- Screenshots are saved to the `capturas` directory in the selected workspace. A screenshot may contain private content from multiple monitors.
- Do **not** commit `state.json`, screenshots, credentials, private prompts, documents or personal information. `.gitignore` is only a safeguard; inspect staged files before publishing.
- Always review command and URL approval prompts. Confirming a command may allow it to act outside the selected workspace.

See [SECURITY.md](SECURITY.md) for additional details.

## Development and tests

The core app uses Python's standard library. The optional vision feature uses Pillow.

~~~powershell
py -3 -m pip install -r requirements.txt
py -3 -m unittest -v test_safety.py
~~~

The tests cover path restrictions, memory serialization, tool-call handling and simulated Ollama responses. They do not prove that the visual model or every Windows configuration will work correctly. Continuous integration is configured to run tests on Windows for pull requests and pushes.

## Contributing

This project is at an early stage. Feedback, reproducible bug reports, documentation fixes and small pull requests are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) and never include private images or secrets in issues.

## Roadmap

- Improve the first-run experience and error messages.
- Add reproducible Windows demonstrations and privacy-reviewed screenshots.
- Increase test coverage for tool approvals and edge cases.
- Gather real-world feedback before expanding capabilities.

## License

MIT © 2026 UuaaaaAA. See [LICENSE](LICENSE).
