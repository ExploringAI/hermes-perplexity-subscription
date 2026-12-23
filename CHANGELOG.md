# Changelog

All notable changes to this plugin are documented here. The version in
`plugin.yaml` is the version of the code in the repository; catalog listings
pin an exact commit SHA.

## 1.4.0

Reliability and diagnostics release, driven by the CLI's own agent docs
(`docs/automation/headless-exec.md`, `docs/reference/cli-commands.md`).

- Read `exec --json` events instead of plain stdout: the answer comes from
  `item.completed`/`answer_markdown`, and `turn.failed`, `turn.cancelled`,
  `error.code` and `session.started.web_url` are now visible. Plain text stays
  a fallback for older CLIs.
- Map the documented exit statuses to actionable errors: `2` bad arguments,
  `3`/`4` sign-in, `5` session waiting for input (with the session link), `6`
  CLI access not enabled, `7` temporarily unavailable (one retry), `8` update
  required (`perplexity update`), `9` credits or spending limit, `124` timeout.
  CLI messages are kept but absolute paths are replaced with `<path>`.
- Retry unusable tool output up to three attempts with a corrective
  instruction; a rejected payload still never reaches the host as a call.
- Sign-in is probed only after a failure, cached for 30 s, so the request path
  never pays for a second CLI process.
- `--no-project` (sessions no longer file themselves into Projects), `--usage`
  for per-turn credits, and the credit-pool balance in setup status.
- Discover models, modes and speeds from `computer models --json --efforts`
  in one call instead of parsing formatted columns; effort verification uses
  the same structured data.
- `HERMES_PPLX_TIMEOUT` (e.g. `2m`, default `90s`) bounds each session; the
  process is bounded 20 s later.
- Specific validation errors (`Unsupported Perplexity model id`,
  `Unsupported message role`, `Invalid tool schema`, `Prompt too large`), and
  an unexpected tool result now raises instead of crashing on a `KeyError`.
- No token counts are reported: the CLI exposes credits and reads, not tokens,
  so inventing `prompt_tokens` would be fiction.

## 1.3.0

**Breaking:** the plugin and provider id changed from `perplexity` to
`perplexity-subscription-cli`. Hermes already uses `perplexity` for its own
Perplexity web-search provider, so the generic name invited exactly the
collision the catalog review flagged. Anything pinned to
`model.provider: perplexity` (or `--provider perplexity`) must use the new id;
the display name stays **Perplexity (subscription)**, and the transport, tools
and behaviour are unchanged.

- `plugin.yaml` `name`, the `register_provider()` id, the README commands, the
  local-copy path, `SECURITY.md` and the catalog entry filename all follow the
  new id. The vendor CLI binary is still `perplexity`.

## 1.2.1

- Add a GitHub Actions workflow: the offline tests and a dependency release
  quarantine on every push, plus `hermes plugins validate` and
  `hermes plugins doctor` against a Hermes Agent checkout. Publishing token
  permissions were the only reason 1.2.0 shipped without it.

## 1.2.0

Packaging, documentation and tool-call reliability release.

- Repeat the tool-call protocol instruction after the conversation. Live
  testing through the Hermes agent loop showed the model answering with a
  plan instead of calling the tool when a long host system prompt preceded
  the single instruction; with the trailing reminder, 3/3 runs issued the
  call and the host executed it. Regression test added.
- Correct the installation instructions: `hermes plugins install` takes a
  catalog name, Git URL or `owner/repo` shorthand, not a local directory.
- Declare `requires_hermes: ">=0.22.6"` in `plugin.yaml`: the first release
  whose `ProviderProfile` carries every hook this plugin implements
  (`setup_reasoning_efforts`, `setup_status`, `discover_models`,
  `create_client`, `supports_streaming`) and whose setup flow calls them.
- Add README sections for architecture, supported systems, billing limits,
  model discovery, reasoning effort, tool-calling limits, privacy, and
  troubleshooting; state the unofficial status explicitly.
- Add `SECURITY.md`, `CHANGELOG.md`, `.gitignore` and an MIT `LICENSE`.

## 1.1.0

- Guided onboarding: `setup_status()` and `missing_command_hint()` report a
  missing or signed-out CLI with the official installation guide instead of a
  bare transport error.
- Model discovery via `discover_models()` so the picker shows the account's
  own `pplx_` models.
- Reasoning-effort verification against `perplexity computer models --efforts
  --json`, with unsupported values rejected before a request is launched.
- 14 offline tests (one live test gated behind `LIVE_LIGHT=1`).

## 1.0.0

- First release: `perplexity` model provider over the official Perplexity
  Computer CLI, with a translated single-call JSON tool protocol, schema
  validation, bounded concurrency and a benchmark harness.
