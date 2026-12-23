# Perplexity subscription for Hermes

**Unofficial community integration.** Not affiliated with, endorsed by, or
supported by Perplexity or Nous Research. It is a model-provider plugin for
[Hermes Agent](https://github.com/NousResearch/hermes-agent) that lets Hermes
use a **Perplexity Computer subscription** through the vendor's own CLI,
instead of a separately billed Sonar API key.

Requires a Perplexity plan with Computer access, the official `perplexity` CLI
(not `pplx`), and Hermes `>=0.22.6`. The provider id is
`perplexity-subscription-cli`; Hermes's own `perplexity` web-search provider is
a different thing, and only one provider of this id may be active at a time.

## Architecture

```
Hermes AIAgent
  └─ provider profile "perplexity-subscription-cli"  (auth_type: external_process, in-process client)
       └─ Client.create()  →  transport.complete()
            ├─ _prepare()   validate model id, message roles, tool-call history,
            │               tool schemas (JSON Schema 2020-12)
            ├─ _run()       encode prompt + conversation, launch the CLI,
            │               forward --effort only when verified
            └─ _translate() one schema-checked function request back to a
                            ChatCompletion with finish_reason="tool_calls"
```

- `__init__.py` — the `ProviderProfile` (`Subscription`) and the OpenAI-shaped
  `Client` Hermes calls. Registers the profile; no core code is patched.
- `transport.py` — CLI invocation, request validation, prompt construction,
  response translation, timeouts and concurrency.
- `effort.py` — reasoning-effort vocabulary and per-model verification.
- `benchmark.py` — offline plan preview and, with `--live`, a budgeted
  multi-model smoke test.

Everything runs in one Hermes process: the plugin supplies a live
`create_client()` client, which `hermes plugins validate` reports as
`in-process only`.

## Supported systems

| Host | Status | Requirement |
|---|---|---|
| Linux | supported | `perplexity` on the `PATH` that Hermes sees |
| macOS | supported | `perplexity` on the `PATH` that Hermes sees |
| Windows | supported via WSL | CLI at `~/.local/bin/perplexity` inside the default WSL distribution, as its default user |
| Hermes running inside WSL | supported | as Linux |

Windows invocation is `wsl.exe --cd '~' --exec .local/bin/perplexity computer
…`; a native Windows install of the CLI is not used. The child process gets a
minimal environment (`SystemRoot`, `USERPROFILE`, `LOCALAPPDATA` on Windows;
`HOME`, `PATH`, `LANG`, `LC_ALL`, `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `TMPDIR`
elsewhere), so unrelated secrets in the parent environment are not inherited.

## Official CLI requirements

The plugin **never downloads, installs or updates** the CLI, and bundles no
binaries. Install it from Perplexity's official guide:
<https://www.perplexity.ai/help-center/en/articles/2026121103-install-update-and-uninstall-the-perplexity-cli>.

Verify it before touching Hermes:

- Linux/macOS or Hermes inside WSL: `perplexity computer models`
- Native Windows (PowerShell): `wsl.exe --cd '~' --exec .local/bin/perplexity
  computer models`

## Guided onboarding

The provider implements `setup_status()` and `missing_command_hint()`, so
`hermes model` tells you what is wrong instead of failing during the first
inference:

- **CLI missing** → the official installation guide plus a copyable prompt to
  hand to an agent running on another provider.
- **CLI present but signed out** → `perplexity login --account-only`, then
  re-select the provider to recheck.
- **Status timeout** (8 s) → reported as a timeout, distinct from a missing
  install.

Setup only reads the `state` field of `login --status`; the account metadata
the CLI may return is never printed. Setup never starts a login, downloads
software or runs inference.

## Installation

Once the plugin is listed in the Hermes catalog:

```sh
hermes plugins install perplexity-subscription-cli
```

Until then, install straight from GitHub at a pinned commit:

```sh
hermes plugins install https://github.com/ExploringAI/hermes-perplexity-subscription \
  --ref <40-character-commit-sha> --yes-deps --enable
```

Then select **Perplexity (subscription)** in `hermes model`, or run it
directly:

```sh
hermes chat --provider perplexity-subscription-cli -m light -q "Reply only CHECK_OK. No tools."
```

`hermes plugins install` accepts a catalog name, a Git URL or an
`owner/repo` shorthand — not a local directory. To run uncommitted code, copy
the tree into the Hermes home instead:

```sh
cp -r . "$HERMES_HOME/plugins/perplexity-subscription-cli"
```

Each Hermes home (profile) needs its own install.

### Removal

Switch to another provider first, then:

```sh
hermes plugins uninstall perplexity-subscription-cli
```

Removal touches only the plugin directory and its registration; no Hermes
configuration, session data or CLI state is modified. Re-installing restores
it.

## Subscription, billing and limits

- Requests are billed as **Perplexity Computer usage/credits**, not Sonar API
  calls. Plan tier, credit balance and fairness limits are Perplexity's, not
  the plugin's.
- **No paid API fallback exists.** There is no Sonar API key path in the code,
  so exhaustion or outage surfaces as an error instead of silently spending on
  a different product.
- Exhausted credits, an expired session or a vendor-side outage each get their
  own message (see *Failure messages*); nothing is retried against another
  provider by the plugin.
- Every request runs with `--device cloud --incognito --no-save-assets
  --on-interaction deny --no-project --usage --json`, with at most two
  concurrent requests per process. `--no-project` stops throwaway sessions
  filing themselves into your Projects.
- Each session is bounded by `--timeout` (default `90s`, override with
  `HERMES_PPLX_TIMEOUT=2m`), and the child process 20 s later.
- The vendor reports **credits and reads**, not tokens. Setup status shows the
  top-up credit pool; per-turn `turn.usage` is read but not turned into fake
  token counts.

## Model discovery

`discover_models()` reads `computer models --json --efforts`, so the picker
lists the four **modes** (`light`, `standard`, `high`, `ultra`), your account's
`pplx_…` models and their speed variants — not a hardcoded list that drifts.
One structured call feeds both discovery and reasoning-effort verification.
The four modes are always accepted as model ids; anything else must match a
discovered `pplx_…` id. If discovery fails, the provider reports no models
rather than inventing some — run `perplexity computer models --json` and
compare.

## Reasoning effort

Reasoning **effort** is separate from the model's mode/speed. Leave it unset
and the CLI default applies. An explicit level is forwarded only after
`perplexity computer models --efforts --json` confirms the model supports it:

- Supported vocabulary: `minimal`, `low`, `medium`, `high`, `xhigh`, `max`.
- An unsupported explicit level, a conflicting pair of effort settings, or a
  `reasoning.max_tokens` setting is **rejected before launch** — no request is
  spent discovering the mismatch.
- Unverifiable effort support (CLI absent, unparsable output) is an error, not
  a silent downgrade.

## Tool-calling limitations

Hermes tools are not native to the Perplexity CLI, so they cross a translated
JSON protocol:

- The model is asked to reply with exactly one object,
  `{"tool": "<name>", "arguments": {…}}`, and nothing else. The instruction is
  repeated after the conversation, because a long host system prompt otherwise
  lets the model answer with a plan instead of calling the tool.
- Hermes validates the tool name against the tools it offered and the
  arguments against that tool's JSON Schema before anything is executed; the
  call id is minted host-side.
- Rejected: prose mixed with a call, malformed or duplicate-key JSON, unknown
  tool names, invalid arguments, more than one call per reply, unmatched or
  incomplete tool-result history, and message roles outside
  `system`/`developer`/`user`/`assistant`/`tool`.
- Unusable output is retried up to **3 attempts** with a corrective
  instruction ("the previous response was rejected and no action was
  executed…"). A rejected payload never reaches the host as a call, and the
  retry budget is fixed so a confused model cannot spend your subscription
  indefinitely.
- A rejected payload produces no host action. **Approval and execution stay in
  Hermes** — the plugin never auto-approves, never disables a guard and never
  spawns Hermes to run commands.
- No native streaming: the CLI delivers the complete answer in one event, so
  chunks are buffered and replayed. No token counts either — the CLI reports
  credits and reads, not tokens, and inventing `prompt_tokens` would be fiction.
  Sampling controls are absent rather than faked.

The model can still be wrong about *which* tool to call — schema validity is
not correctness. Approvals and read-only defaults are what bound the damage.

## Privacy and security

Everything below is what a user should know before installing:

- **Third-party transmission.** Each request sends the whole conversation —
  system instructions, tool schemas and tool results included — to Perplexity
  cloud via the official CLI. Do not put secrets in a session you route here.
- **Cloud execution requested.** The plugin asks for `--device cloud`,
  `--incognito` and `--no-save-assets`, and denies interactive requests. These
  are requests to a vendor service, not a sandbox: Perplexity Computer is
  autonomous, and prompt instructions do not constrain its remote tools.
  Review which connectors/services your account has enabled.
- **Credentials.** The plugin reads no credential store, `.env`, `auth.json`,
  keychain or CLI token file, and does not refresh or rotate tokens. The CLI
  owns the session; profiles that share an OS account may share that login.
- **Local execution surface.** One child process per request (`perplexity` or
  `wsl.exe`), no shell (`shell=False`), argv passed directly, prompt on stdin,
  bounded lifetime, minimal inherited environment.
- **No telemetry.** The plugin reports nothing anywhere except the vendor CLI
  call itself.
- **No self-update.** It fetches no code, checks for no updates and installs
  nothing at load, discovery or inference time.
- **Auditing.** The whole plugin is ~640 lines of readable Python with no
  binary payload; catalog listings pin an exact commit SHA.

Security reports: see [SECURITY.md](SECURITY.md).

## Failure messages

The CLI documents its exit statuses, and the plugin turns each one into an
instruction instead of a shrug. The vendor's own `error` text is kept, with
absolute paths replaced by `<path>`, and the session link is appended when the
run created one:

| Exit | Message you will see | What to do |
|---|---|---|
| 2 | `Perplexity rejected the request (bad arguments): …` | usually a model id or flag the plan does not accept |
| 3 / 4 | `Perplexity CLI is not signed in…` / `rejected the sign-in` | `perplexity login --account-only`, then retry |
| 5 | `The Perplexity session is waiting for input…` | answer at the session link, or `perplexity computer exec --resume <session>` |
| 6 | `Perplexity CLI access is not enabled for this account` | CLI access is part of the plan; check the account |
| 7 | `temporarily unavailable; retry later` | retried once automatically, then surfaced |
| 8 | `This Perplexity CLI no longer works; run: perplexity update` | retrying without updating cannot succeed |
| 9 | `credits or spending limit exhausted` | billing is web-only; there is no API fallback here |
| 124 | `Perplexity timed out` | raise `HERMES_PPLX_TIMEOUT` (e.g. `2m`) or shorten the task |
| 1 | `Perplexity request failed: …` | read the vendor message; sign-in is probed and reported if it is the cause |

A sign-in probe runs **only** after a failure and is cached for 30 s, so the
normal request path never pays a second CLI process.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `Cannot verify CLI.` at setup | `perplexity` not found where Hermes looks | install per the official guide; on Windows confirm `wsl.exe --cd '~' --exec .local/bin/perplexity computer models` works |
| Setup says signed out | CLI session missing/expired | `perplexity login --account-only`, then re-select the provider |
| Setup shows `credit pool 0 (exhausted)` | top-up credits are empty | the plan allowance is separate and still serves turns; only top-ups need billing |
| `Status timed out` | CLI hangs on `login --status` | retry; if it persists, run the status command by hand and check WSL/network health |
| No models in the picker | discovery failed or plan lacks Computer access | `perplexity computer models --json`; check the plan tier |
| `Unsupported reasoning effort; supported: …` | effort not offered by that model | pick a listed level, or unset effort |
| `Perplexity busy` | more than two concurrent requests | retry; concurrency is capped per process |
| `Invalid host tool response` after 3 attempts | model kept emitting unusable calls | retry the turn; Hermes executed nothing |
| Very slow turns | prompt above ~10k tokens, or cold WSL | see *Speed* below |

## Speed

Measured on Windows + WSL, `light` mode, medians of three runs: a request at
**~8k prompt tokens takes ~2.4 s**, at **~11k it takes ~6.9 s**, at ~13k ~7.3 s.
Cost jumps roughly threefold across that threshold, and every tool step pays it
again because the text protocol re-sends the whole conversation on a fresh
cloud session. Practical consequences:

- Keep sessions under ~10k tokens (fewer toolsets per chat, `/new` more often,
  don't paste large files) — that is the single biggest win.
- The first request after WSL has idled pays ~4.6 s to boot the distro; warm
  invocations are ~0.15 s.
- Streaming is not available from this CLI, so a turn is silent until it ends.
- `light` is the fastest mode; `standard`, `high` and `ultra` are slower by
  design.

## Checks

Offline tests mock the CLI; the live test runs only when `LIVE_LIGHT=1` is
explicitly set and may consume quota.

```sh
hermes plugins validate . --install-deps
hermes plugins doctor --ci .
env -u PYTHONPATH uv run --isolated --with jsonschema python -B -m unittest discover -s tests -v
```

`benchmark.py` previews the plan without inference; `--live` spends
subscription requests and is capped by `--max-requests`:

```sh
python benchmark.py
python benchmark.py --live --model pplx_asi_gpt_6_3_astra --trials 1 --max-requests 6
```

Budgets count requests, not credits. Report per-model pass counts and the
failure reasons before drawing conclusions from a single trial.

## Compatibility notes

- Provider id: `perplexity-subscription-cli` (renamed from `perplexity` in
  1.3.0 so it cannot collide with Hermes's own `perplexity` web-search
  provider). Update any `model.provider: perplexity` or
  `--provider perplexity` reference.
- `requires_hermes: ">=0.22.6"` — the first release with every hook this
  plugin implements (`setup_reasoning_efforts`, `setup_status`,
  `discover_models`, `create_client`, `supports_streaming`) and a setup flow
  that calls them. Validated on Hermes 1.0.7.
- `missing_command_hint()` is only consulted by Hermes `>=1.0.4`; on older
  versions the setup status text carries the same guidance.
- Dependencies: `jsonschema>=4.18,<5`, `referencing>=0.30,<1` (both bounded).

## License

MIT — see [LICENSE](LICENSE).
