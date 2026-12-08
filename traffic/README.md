# Master-Promt owner traffic dashboard

This dashboard uses your GitHub username and GitHub's own authentication rather than storing a new password. It is **local-only** because the repository is public. Do not upload the report or its data to this repository.

## Setup

1. Install Python 3 and [GitHub CLI](https://cli.github.com/).
2. Clone this repository and enter its root directory.
3. Run `gh auth login --hostname github.com --web` and sign in as the repository owner.
4. Run `python3 traffic/dashboard.py` (Windows: `py traffic/dashboard.py`).

The dashboard opens in your default browser after a successful API fetch. GitHub CLI stores its own credentials; no passwords or tokens belong in this repository. The script checks the authenticated username and requires access to GitHub's repository traffic API. If the API denies access, consult [GitHub traffic API permissions](https://docs.github.com/en/rest/metrics/traffic) and configure an appropriately scoped credential locally through GitHub CLI. Never paste a token into chat, source code, or command history.

## What you see

- Total repository views, unique visitors, clones and unique cloners over GitHub's rolling 14-day window.
- Daily UTC history, merged by date rather than double-counting overlapping windows.
- Last successful refresh, with no fabricated zeros or estimated usage.

Run the same command daily to retain older history locally. `--no-open` supports local scheduled execution, but no scheduler is installed. Daily unique counts cannot be summed into unique people over longer periods. Traffic is not proof of active usage.

The files are saved in `~/.master-promt-traffic/`. The HTML is not a hosted website or a multi-user login portal; anyone with access to the local report file can read it. An internet-accessible owner portal would require a private authenticated backend. No traffic is published to Actions logs, artifacts, Pages, or the public repository.

[Native GitHub traffic page](https://github.com/1oldguyinaz-glitch/Master-Promt/graphs/traffic)
