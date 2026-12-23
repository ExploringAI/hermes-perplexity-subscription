# Security policy

## What this plugin does with your data

`perplexity-subscription-cli` is an unofficial model-provider plugin. It never stores, reads or
refreshes credentials itself: sign-in is owned by the official Perplexity CLI,
which keeps its own session. The plugin reads only `login --status`'s `state`
field and never prints account metadata.

Every request sends the full conversation — system instructions, tool schemas
and tool results — to Perplexity cloud over the official CLI. Treat anything
in a session as sent to that vendor.

See the README's *Privacy and security* section for the complete disclosure
list.

## Reporting a vulnerability

Report security issues privately through GitHub's *Report a vulnerability* form
on this repository (Security → Advisories), or by email to the maintainer
listed in `plugin.yaml` if private advisories are unavailable.

Please include:

- the affected version (or commit SHA) and operating system,
- steps to reproduce, and the impact you believe it has,
- any logs with credentials, account identifiers and conversation content
  removed.

Do not open a public issue for a vulnerability, and do not include real
Perplexity account data in a report.

## What to expect

- Acknowledgement within 7 days.
- A fix or a written assessment within 30 days for confirmed issues.
- Credit in the release notes if you want it.

## Scope

In scope: this plugin's own code (`__init__.py`, `transport.py`, `effort.py`,
`benchmark.py`) and its manifest dependencies.

Out of scope: the Perplexity CLI itself, Perplexity Computer and the
Perplexity service (report those to Perplexity), and Hermes core (report to
NousResearch/hermes-agent).
