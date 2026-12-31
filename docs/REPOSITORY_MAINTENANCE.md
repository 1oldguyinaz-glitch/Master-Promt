# Repository maintenance and organization handoff

The root README is the canonical entry point. Keep paths relative to the
repository. Run the root checks and both test suites on each change. The checks
cover static local links, not external website uptime or GitHub permissions.

## Transfer with GitHub Desktop

1. Review the audit branch and tests; merge the approved pull request.
2. Fetch origin in GitHub Desktop and pull the updated default branch.
3. In GitHub repository settings, use Transfer ownership to the intended
   organization; the owner must choose the destination and verify permissions.
4. Update the Desktop remote to the new repository URL. Test the new root
   README, Pages site, workflows, secrets, integrations, access and default branch.
5. Before moving a public repository, review historical lead data, personal
   identifiers, owner URLs, and credentials. Moving alone does not erase history.

The runtime is an executable reference kernel. Model adapters and external
CRM/email/voice integrations require explicit authorization and live testing.
Never claim production readiness from unit tests alone. Keep canonical CRM
state outside public Git history; handoffs should carry scoped references.
