# Contributing to Fernando AI

Thanks for your interest in improving this local Windows assistant.

This project is distributed under the MIT license. Please review `LICENSE` before contributing.

## Getting started

1. Use Python 3.10+ on Windows and install the dependencies from `requirements.txt`.
2. Install Ollama locally. The suggested models are `qwen2.5:3b` and `qwen3-vl:2b`.
3. Run `python -m unittest -v test_safety.py` before proposing changes.
4. Open an issue describing the problem or improvement and send a focused pull request.

## Privacy and security rules

- Never commit API keys, passwords, bearer tokens, `.env` files, saved conversations, project notes, local databases, screenshots or documents containing personal information.
- Use only synthetic example data in tests, screenshots and bug reports.
- Do not add telemetry or external network requests without clearly documenting the behavior and obtaining explicit user consent.
- Preserve the explicit approval flow for commands, browser navigation and desktop observation.
- Treat local model output as untrusted. Do not execute arbitrary model-proposed commands without independent user approval.

## Pull request checklist

- [ ] Tests pass.
- [ ] No personal data or credentials are included.
- [ ] Changes and any new dependencies are documented.
- [ ] Windows behavior has been checked when the change affects the desktop interface.
