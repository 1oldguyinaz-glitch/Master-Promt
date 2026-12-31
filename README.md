# Master-Promt — AXIS OMNI

Canonical entry point for the AXIS OMNI operating protocol, registered agents,
reference runtime, and single-owner back office. The repository contains
prototypes and reference implementations; not every integration is live.

## Start here

- [Master prompt](axis-omni-commerce/prompts/AXIS_OMNI_MASTER_PROMPT.md)
- [Global operating protocol](axis-omni-commerce/prompts/MASTER_PROMPTER_OPERATING_PROTOCOL.md)
- [Agent registry](axis-omni-commerce/config/agent-registry-v3.json)
- [Commerce runtime](axis-omni-commerce/README.md)
- [Back-office setup](back-office/README.md)
- [Documentation dashboard](docs/index.html)
- [DoorDash optimizer](doordash-optimizer/README.md)
- [Traffic dashboard](traffic/README.md)
- [Organization handoff and audit](docs/REPOSITORY_MAINTENANCE.md)

## Test locally

```sh
python -m unittest discover -s axis-omni-commerce/tests -p 'test_*.py'
python -m unittest discover -s back-office -p 'test_*.py'
python scripts/check_repo.py
```

No credentials, customer data, or owner-only operating records should be added
to this public repository. Keep organization ownership and access explicit.
