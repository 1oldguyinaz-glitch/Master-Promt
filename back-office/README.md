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

## Experimental: Connect your AI (ChatGPT plan)

The local owner workspace now offers **Connect your AI → Continue with ChatGPT**. It uses OpenAI's documented open-source OAuth flow, not a ChatGPT password or API key. This integration is a prototype and has not completed a live sign-in or inference test yet.

1. Update your local repository (`git pull --ff-only`).
2. Install the JWT verification dependency: `python -m pip install "PyJWT[crypto]>=2.10,<3"` (Windows: use `py -m pip`).
3. Start the local server as described above and sign into the owner workspace.
4. Select Connect your AI → Continue with ChatGPT. Review OpenAI's permission screen and authorize eligible plan usage if you choose.
5. Return to the local office, select an available model and submit a non-sensitive test assignment. Confirm the reply is displayed and saved.
6. Disconnect using the Integrations panel or the ChatGPT account's Login connections.

Credentials remain in process memory, never in the public page or GitHub. Restarting requires authorization again. The runtime sends selected conversation context and agent instructions to OpenAI for a reply. It does not read existing ChatGPT conversations or memories. The user's plan limits apply; no API billing fallback is configured. No autonomous background work or external tool actions are enabled. The local owner sign-in remains required.

Do not expose this prototype to the internet. The GitHub HTML preview contains a setup link only. A commercial hosted sign-in integration requires OpenAI approval, and plan usage must not be paywalled under the current Sign in with ChatGPT terms. Do not reuse one user's subscription for another user's requests.

References:
- https://developers.openai.com/siwc/quickstart
- https://developers.openai.com/siwc/token-sharing-open-source/sign-in
- https://openai.com/policies/sign-in-with-chatgpt-terms/
