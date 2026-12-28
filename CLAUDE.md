# CLAUDE.md

Guidance for Claude Code (claude.ai/code) agents working in this repository.

## Always read `CODE_STYLE.md` first

Before creating, renaming or restructuring any file/class/function, **read [`CODE_STYLE.md`](./CODE_STYLE.md)**. It is the single source of truth for conventions: language, file organisation, naming, typing, properties vs `__init__`, imports, docstrings, comments, coordinator pattern, config/options/diagnostics layout, translations, lint workflow.

For user-facing topics (features, entities, setup, options), see [`README.md`](./README.md); for the development setup, checks and pull request workflow, see [`CONTRIBUTING.md`](./CONTRIBUTING.md).

This file deliberately avoids restating those rules — it only adds:

1. The verification workflow agents must run after every change.
2. The architectural reasoning that is not obvious from `CODE_STYLE.md` alone.

## Verification workflow

**After every code change, always run lint then tests, in that order, before declaring the task done:**

```bash
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run pytest
```

- Lint runs `ruff format`, `ruff check` and `mypy` — all configured in `pyproject.toml`. Fix any failure and re-run before moving on.
- `pytest` enforces a **90 % coverage gate** (`--cov-fail-under` in `pyproject.toml`).

Both gates mirror CI (`.github/workflows/ci.yml`). Skip this only when the change literally cannot affect lint or tests (e.g., README-only edits).

**Never test against the real cloud without being asked to.** It can lock an account that signs in too often, each sign-in ends the session of the mobile app, and the commands move the litter box.

## Home Assistant version

The repository always runs on the **latest stable** Home Assistant. Check PyPI and bump before any other change. The version is written in three places that must be equal, and `tests/test_versions.py` fails when they are not:

1. `pyproject.toml` `[dependency-groups] dev`: `homeassistant==<X.Y.Z>`.
2. The same group: `pytest-homeassistant[bluetooth]==<X.Y.Z>`. Home Assistant publishes the harness with its own version number. The `bluetooth` extra pins `habluetooth`, which the harness patches: without it, a new lock resolves an incompatible release and every test fails.
3. `hacs.json`: `"homeassistant": "<X.Y.Z>"`, the minimum HACS enforces.

`pytest` and `pytest-asyncio` are not pinned directly, because the harness pins them; `pytest-cov` is, because it does not.

## The `neakasa-litterbox-sdk` library

[`neakasa-litterbox-sdk`](https://pypi.org/project/neakasa-litterbox-sdk/) (repository `neakasa-litterbox-sdk`) owns everything that talks to the cloud. Read its source before changing `api/` or `push/`.

- The pin is in **two places**: the `dev` group of `pyproject.toml` (what the tests run) and `requirements` of `manifest.json` (what Home Assistant installs). On Dependabot's pull requests `.github/workflows/manifest-requirements.yml` pushes a commit that carries the new pin into `manifest.json`. Any other bump updates both by hand, plus `uv.lock`, in one `fix(deps)` commit; `tests/test_manifest.py` fails when they drift.
- Import only what its top-level package exports.
- **It signs in on its own.** When the gateway rejects the IoT token (401), it renews it with a four step handshake, and when that fails it signs in and tries the handshake again, all inside the call that was rejected. `NeakasaApiClient` recognizes a failure in there by the `SessionExpiredError` in the `__context__` of the error.
- **It drops the session before a new one is ready.** After a sign-in that fails, `login_result` is `None`, or lacks the IoT token when only the handshake failed. Every call then raises a plain `NeakasaError`, `watch_status()` included.
- It does not wrap the `ValueError` of an answer that is not JSON. `api/client.py` does.
- It answers with `[]` when a list has the wrong shape, which looks like an account without cats.
- `RecordType.OTHER` is a leveling cycle.

## Architecture

The integration follows the HA `DataUpdateCoordinator` pattern, plus a push stream that overlays the status of the boxes in real time; the packages are listed in `CODE_STYLE.md`. `models/` never imports `api/` or `coordinators/` at runtime, only under `TYPE_CHECKING`, which is what keeps the packages free of import cycles.

### Sign-ins

A session has two parts: the REST session, which the requests for cats and records use, and the IoT token, which everything else uses. The cloud keeps one session per account: signing in ends the one of the mobile app, and the app ends ours.

- **A poll signs in at most once**, counting the sign-ins of the SDK. `NeakasaApiClient.sign_in_attempts` grows with each one, whoever makes it, and the coordinator compares it with the value from the start of the poll. `tests/coordinators/test_sign_ins.py` tries every pair of lasting faults. The one thing left is a cloud that rejects a token it issued in the same poll and refuses the handshake too: only the SDK could avoid that second sign-in.
- **Requests to the gateway take turns**, with a lock in the client, and the litter boxes are fetched one after the other. Two rejected at the same time would make the SDK sign in twice. Cats and records run next to the status, since they never sign in.
- **A failed request waits for the ones sent with it** (`gather(return_exceptions=True)`) before the session is replaced.
- **A sign-in that did not help pauses the polls somebody asks for**, for half an interval. The scheduled ones always run.
- **After refused credentials the client sends nothing**, for a command either, until the entry is reloaded, which the reauthentication does and which builds a new client.
- **A setup that signed in and failed waits** 10, 20, 40 and then 60 minutes, or the polling interval when it is longer (`coordinators/setup_retry.py`). Home Assistant would start retrying after five seconds. A sign-in that failed for the network counts too, since nothing tells whether it arrived. A setup that resumed its session and failed for the network keeps the normal retry.
- **Only a refused sign-in is `NeakasaApiClientAuthenticationError`.** The cloud answers its own faults with codes the SDK maps to `AuthenticationError` (1001 `SystemError`), so the same class on a request is `NeakasaApiClientSessionRejectedError`. A handshake refused after the credentials were accepted is `NeakasaApiClientSignInFailedError`, and the next poll only completes that session.

### Session store

Signing in takes several seconds. `NeakasaSessionStore` persists the SDK's `LoginResult` in a private `Store` (`neakasa_litterbox.<entry_id>.session`) and `async_setup_entry` resumes it with `login(cached=...)`, which makes no request. The client reports the session after every call through `session_listener`; the store keeps only sessions with an IoT token, writes when the object changes, and writes again on unload so a reload reads the latest. A session belongs to the username and region that created it and is ignored after either changes. A stale one needs no special path: the poll replaces it like any other.

### Polling and push

- **Visits, records, cats and photos only come from the poll.** `async_set_updated_data` would start the interval again on every push, so nothing uses it. `async_update_status` replaces `data` and calls the listeners. It leaves `last_update_success` alone: a push says nothing about the polls, and marking them as good made the entities come and go during an outage of the REST side.
- **A poll keeps what changed after it began.** The changes received since then are applied over its result, those of a command included. The status can still be the old one when it is read right after a change.
- **One failed poll keeps the last values**, and a second one in a row makes the entities unavailable.
- **One owner reconnects**: `NeakasaPushSupervisor`. The stream is built with `reconnect=None`, so `run_forever()` raises on the first drop, and each connection starts from a new stream with the current session. Everything it does is inside its `try`.
- **The pauses go from 1 second to 2 minutes** and start again after a connection that lasted 10 seconds, which is past the connection and the binding. A link that drops every minute is back a second later, and one the broker refuses costs three requests every two minutes. Connecting never signs in.
- **Only an outage of 30 seconds or more polls once the stream is back.** Polling after each drop would multiply the requests on a connection that drops all the time, and a change hidden by a shorter one shows on the next poll.
- The SDK reports every way an MQTT connection ends, except for an unexpected error inside its own dispatcher. Nothing public tells that one, and then the entry relies on polling until it is reloaded.
- Unloading cancels the background task of the supervisor, and Home Assistant waits for it to close the stream. A stream that is still opening is closed later, by a task that outlives the entry: `aiomqtt` connects in a thread, and the SDK loses track of a connection it did not wait for.

### Commands

Every command goes through `async_run_command`. A switch, the cleaning schedule and the calibration show the new value at once and do not poll: for a moment the cloud still answers with the previous one, and the push stream confirms the change. After a failure it polls, in the background, only when the command may have arrived or the session has to be replaced.

It receives a coroutine that already exists, so anything that can refuse the call has to run before the coroutine is created, as the search for the cat in `services/set_cat_weight.py` does.

### Cat devices

Each cat is a `ChildDeviceInfo` of its litter box, which is what the devices page nests under the parent. A child device needs its parent registered first, and platforms are forwarded concurrently, so `NeakasaCatEntity.device_info` creates the litter box device when none of its entities got to it yet. Both base entities describe it with `litter_box_device_info`: a litter box registered without its name takes the title of the entry, the email of the account, and passes it on to the entity ids. Home Assistant converts a cat registered as a full device by an earlier version and keeps its id, so entities, names and areas carry over.

`NeakasaStaleCatRemover` removes the device of a cat, and with it its entities, once a litter box left it out of more than `STALE_CAT_POLLS` polls in a row, which is an hour at the shortest interval. A failed poll does not count and a restart starts again, so neither removes anything. Cats of a litter box missing from the payload stay: the user deletes the box through `async_remove_config_entry_device`, which takes its children along. `NeakasaEntityAdder` asks the entity registry when a cat or a box returns, so one that lost its device gets all of its entities back.

### Cat photo

`NeakasaCatPhotoImage` serves the photo set in the mobile app. The cloud signs `Cat.avatar` anew on every answer, while `Cat.path` only moves when the photo is replaced, so `path` decides when the photo changed and `avatar` is only what gets downloaded. The signed URL stays out of states and attributes, since Home Assistant proxies the bytes.

### Activity events

`NeakasaActivityEvent` turns the cloud's `ToiletRecord`s into `cat_visit`, `cleaning_completed` and `leveling_completed` events. The records are the single source of truth, including for leveling: every type 3 record lines up with a `LEVELING` period of the operating state, with start and end reported by the device. Observing `operating_state` instead would mean reconciling pushes with polls and could not measure a cycle it only saw part of. The state is written before the events, so automations can leave out the recovery of the entity, which shows its last event again. At startup they wait for the entity to be added, because Home Assistant ignores what is written before.

`NeakasaActivityRecordTracker` decides what is new. It keeps one cursor per device and record type in a `Store`, because each type has its own id sequence, so comparing against a single last id would hide records. A device without cursors only seeds them, which keeps the first run from replaying the lookback window.

### Flows

- The unique id is the username. It is checked before the credentials are tested, since the test signs in.
- There is no update listener. `NeakasaOptionsFlow` extends `OptionsFlowWithReload`, and reauth and reconfigure reload through `async_update_reload_and_abort`; a listener next to them reloads the entry twice.
- `NeakasaConfigData` and `NeakasaOptionsData` are indexed with **string literals**, not the `CONF_*` constants: mypy rejects a non-literal TypedDict key.

### Tests

`tests/cloud.py` is a cloud that answers under the real SDK: only its HTTP and MQTT transports are replaced, and it counts every request. Make it fail with the codes and errors the real one gives. The clock only moves with `freezer` and `pass_time`. `tests/test_compatibility.py` holds what existing installations have stored and may only change together with a migration.
