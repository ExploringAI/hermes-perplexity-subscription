# Changelog

All notable changes to this plugin are documented here. The version in
`plugin.yaml` is the version of the code in the repository; catalog listings
pin an exact commit SHA.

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
