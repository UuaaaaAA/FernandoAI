# Security and privacy

Fernando AI is an experimental local desktop assistant, not a security boundary or sandbox for arbitrary commands.

## Sensitive local information

The app can store conversation history and project notes in a local `state.json` file. It can also save screenshots under the selected workspace's `capturas` directory. These files are not part of the source-code distribution and must never be published.

The `.gitignore` reduces the risk of adding some generated and sensitive files to Git, but it does not prevent deliberate force-adds or remove data already committed. Inspect the complete staged changes before every public push.

## Local actions

- Language and vision model requests are sent to the local Ollama endpoint at `127.0.0.1:11434`.
- Running commands requires confirmation, but an approved command may read or modify files outside the selected workspace.
- Opening external websites and observing windows or screenshots require explicit approval.
- Screenshots may include private data from multiple monitors. Check them before sharing.

## Reporting security issues

Do not post secret values, private screenshots, personal data or exploit details in public issues. If GitHub private vulnerability reporting is enabled for the repository, use it for sensitive reports.
