# Perplexity subscription for Hermes

Unofficial `perplexity` model provider for Perplexity Computer. Uses the vendor CLI, not a Sonar API key. Requires a plan with Computer access and a Hermes version supporting in-process model-provider clients. Do not load alongside another provider named `perplexity`.

## Setup

Run `hermes model` and select **Perplexity (subscription)** after installing the plugin. Setup checks `login --status` with an eight-second timeout and shows guidance if not ready. Repeat the selection to recheck. The CLI may return account metadata; the plugin uses only the state and never prints the email. Setup does not start a login, download software or run inference.

The desktop app alone is not enough. The plugin never downloads or installs the CLI. Follow [Perplexity’s official setup guide](https://www.perplexity.ai/help-center/en/articles/2026121103-install-update-and-uninstall-the-perplexity-cli) or paste this into an agent **using another working provider**:

> Check for the official `perplexity` CLI (not `pplx`) on PATH and in ~/.local/bin as the Hermes user, inside the default WSL distribution on Windows. Reuse it if present. If missing, show me the official Perplexity installation instructions and ask before installing. Use only the official signed installer, verify its pinned release checksum against the publisher’s metadata, and stop if verification fails. Do not install WSL, elevate privileges or change my shell profile without permission. Let me sign in privately with `perplexity login --account-only`. Never read credentials or request codes. Verify with `perplexity computer models` and report whether models are available. Do not run inference.

Verify model discovery first:

- Linux/macOS or Hermes inside WSL: `perplexity computer models`. Put the trusted executable on the PATH visible to Hermes.
- Native Windows: install inside the default WSL distribution as its default user. In PowerShell run `wsl.exe --cd '~' --exec .local/bin/perplexity computer models`. The CLI must be in that user's `~/.local/bin`.

From this directory, review the files and run `hermes plugins install .` in the intended profile. Restart Hermes and select **Perplexity (subscription)** via `hermes model`. Try `light`, `standard`, `high`, `ultra` or a discovered `pplx_` ID supported by your plan. If discovery fails, repeat the relevant CLI check above. To remove, switch providers first and run `hermes plugins uninstall perplexity`.

## Data and limits

The CLI receives the conversation including system messages, tool schemas and results on stdin and sends it to Perplexity cloud. Subscription usage applies. Do not send secrets. The plugin does not read login files; the external CLI manages its own session. Profiles sharing that OS account may share its login. Incognito, no asset saving and interaction denial are requested; the prompt against remote tools is not a sandbox. Review connected services before use.

Hermes handles host approvals and execution. One schema-checked function request per reply; no native token streaming (buffered chunks), usage accounting or sampling controls. Two concurrent requests per process; 90-second CLI timeout and 110-second process timeout. Runs in-process because Hermes needs a live client.

## Effort and reliability

Leave reasoning effort unset for CLI defaults. Explicit levels must match `perplexity computer models --efforts --json`. Host tools use a translated JSON protocol, not native calls. Replay requires matched IDs and complete results.

`python benchmark.py` previews the catalog without inference. `python benchmark.py --live --model pplx_asi_gpt_6_2_sol_fast --trials 3 --max-requests 9 --reasoning-effort low` spends subscription usage. Repeat `--model` to compare. Each trial tests text and a synthetic lookup with a random result. Budgets count requests, not costs.

## Checks

In a disposable Hermes environment with the manifest dependencies:

```sh
hermes plugins validate . --install-deps
hermes plugins doctor --ci .
python -B -m unittest discover -s tests
```

Validation can install dependencies. Tests mock the CLI unless `LIVE_LIGHT=1` is explicitly set; that test submits two cloud requests and may consume quota.
