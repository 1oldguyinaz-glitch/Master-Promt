# AXIS OMNI back office — local v1

Chat-style workspace for the repository owner. It loads the agent registry, supports separate threads and stores messages in local SQLite.

## Start on your desktop

Install Python 3 and GitHub CLI. Clone or update Master-Promt, then from its root run:

```sh
gh auth login --hostname github.com --web
python3 back-office/server.py
```

Windows: use `py back-office/server.py`. Open http://127.0.0.1:8765 and enter the GitHub username and session code displayed in the terminal. The server checks the GitHub account at startup, uses a temporary session code and listens only on localhost. Do not expose it to the internet.

Optional model: install and run Ollama locally, pull a model compatible with your hardware, and set the AXIS_OLLAMA_MODEL environment variable to its installed name before starting. Without it, messages are saved as assignments without AI replies. Model replies are advisory only; no external tool execution is connected.

Conversation data is stored under ~/.master-promt-office and never committed. Run the existing traffic collector to populate repository analytics. CRM, finance, integrations and fulfillment tabs are placeholders. File uploads, autonomous execution, remote access and multi-user login are not implemented in v1.

This is an initial implementation, not a production hosted authentication system.
