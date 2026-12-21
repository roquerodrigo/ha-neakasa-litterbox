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
uv run ruff format . && uv run ruff check . --fix && uv run mypy custom_components/neakasa_litterbox && uv run pytest
```

- The lint commands run `ruff format`, `ruff check --fix` and `mypy` (config in `pyproject.toml`). Fix any failure and re-run before moving on.
- `pytest` enforces a **90 % coverage gate** (`pyproject.toml`).

Both gates mirror CI (`.github/workflows/ci.yml`). Skip this only when the change literally cannot affect lint or tests (e.g., README-only edits).

## Bumping the Home Assistant version

The Home Assistant version is pinned in three places and **must be updated together**, otherwise CI, HACS and the test harness drift apart:

1. `pyproject.toml` — `homeassistant==<X.Y.Z>` in `[dependency-groups] dev` (runtime/CI lint + mypy).
2. `hacs.json` — `"homeassistant": "<X.Y.Z>"` (minimum HA core enforced by HACS).
3. `pyproject.toml` — `pytest-homeassistant-custom-component==<matching release>` in `[dependency-groups] dev` (the test harness ships its own pinned `homeassistant`; the two pins must come from the same HA release, otherwise lint and tests resolve different cores).

Verify the pairing on PyPI before committing: the `requires_dist` of `pytest-homeassistant-custom-component` must list the same `homeassistant==<X.Y.Z>` you pinned in `pyproject.toml`.

`pytest`, `pytest-asyncio` and `pytest-cov` are not pinned directly: the harness pins them, so they move with it. Dependabot ignores both `homeassistant` and the harness.

## Bumping `neakasa-litterbox-sdk`

This integration is a thin wrapper around the [`neakasa-litterbox-sdk`](https://pypi.org/project/neakasa-litterbox-sdk/) PyPI package (companion repo `neakasa-litterbox-sdk`). The pin lives in two places that **must move together**, same failure mode as the HA version above:

1. `custom_components/neakasa_litterbox/manifest.json` — `requirements: ["neakasa-litterbox-sdk==<X.Y.Z>"]` (what HA installs at runtime).
2. `pyproject.toml` — `neakasa-litterbox-sdk==<X.Y.Z>` in `[dependency-groups] dev` (what lint/mypy/pytest resolve against).

Past bumps landed as a single `fix(deps)` commit touching both files plus `uv.lock` (e.g. `b8dc821`) — copy that pattern rather than editing only one. `tests/test_packaging.py` fails when the two pins drift. Dependabot's `uv` updates bump only `pyproject.toml` and `uv.lock`; on its own pull requests `.github/workflows/manifest-requirements.yml` pushes a follow-up `deps(manifest)` commit that carries each exact (`==`) pin over to `manifest.json`, so a Dependabot bump needs no manual manifest edit. A hand bump still has to edit both files.

The integration only imports from the SDK's public surface, so an SDK release is safe as long as it doesn't rename/remove these:

- `api.py` — `NeakasaClient` (wrapped by `NeakasaApiClient`) and its `watch_status()` method, which returns the `StatusStream` used by `push.py`; `Region` (looked up by name from the configured region).
- `api.py` / `session_store.py` — `LoginResult`, `NeakasaClient.login(cached=...)` and `NeakasaClient.login_result` (the persisted session; see Session store below).
- `push.py` — `StatusStream`, `StatusUpdate`, `DeviceStatus`.
- `coordinator.py` — `Cat`, `Device`, `DeviceStatus`, `ToiletRecord`, `RecordType`.
- `sensor/operating_state.py` — `OperatingState` (the enum sensor's options are built from its lowercased member names).
- `exceptions/` — `_translate_errors` in `api.py` catches the SDK's `NeakasaError`, `ApiError` (branching on its `.code`), `TransportError`, `InvalidCredentialsError`, `SessionExpiredError`, `AuthenticationError`. If the SDK adds/renames an exception class or changes an error code (e.g. the `29003` "device busy" code, or the `20056` gateway timeout retried as a communication error), update this mapping or the integration will surface the wrong HA exception (or none).

## Architecture

The integration follows the HA `DataUpdateCoordinator` pattern (polling as a fallback) plus an MQTT push channel (`push.py`) that merges status deltas into coordinator data in real time. Each platform is a package: `<platform>/__init__.py` holds `async_setup_entry` + dynamic device/cat discovery, one file per entity class otherwise.

### Entry typing

The `data/` package defines `NeakasaConfigEntry = ConfigEntry[NeakasaData]` and the `NeakasaData(client, coordinator, integration, push, activity_record_tracker)` dataclass (`data/runtime.py`), plus the config/options TypedDicts, the coordinator payload dataclasses and the diagnostics shapes, one concern per module, all re-exported from `data/__init__.py`. State lives on `entry.runtime_data` (auto-discarded on unload), never on `hass.data`.

### Config flow surface

`config_flow.py` implements four user-facing steps; all share one `_validate` helper and one `_credentials_schema` builder:

- `async_step_user` — initial setup; sets unique_id from username, aborts on duplicate.
- `async_step_reauth` / `async_step_reauth_confirm` — fired when the coordinator raises `ConfigEntryAuthFailed`. `async_update_reload_and_abort` rotates credentials in place.
- `async_step_reconfigure` — lets the user edit credentials via the integration's three-dot menu, no delete-and-re-add cycle.
- `async_get_options_flow` — returns `NeakasaOptionsFlow` from `options_flow.py` (one class per file).

### Options flow

`options_flow.py` (`NeakasaOptionsFlow`) exposes two options:

- `scan_interval` (seconds; min 60, default 600) — the coordinator's polling fallback cadence.
- `statistics_lookback_days` (days; min 1, max 30, default 7) — the coordinator's `ToiletRecord` lookback window for per-cat last-visit/visits-today sensors.

Changing either triggers `async_reload_entry`, which re-instantiates the coordinator with the new `update_interval`/lookback.

### Push client

`push.py` (`NeakasaPushClient`) opens the SDK's `StatusStream` (MQTT, `watch_status()`) and merges each `StatusUpdate` delta into coordinator data as it arrives. The SDK retries a dropped connection on its own (`ReconnectPolicy`) and only reports the failure once its attempts run out, by making `run_forever()` raise; a supervisor task waits on `run_forever()` and, as a fallback, polls the live transport's private dispatch task, treating either ending as a death (the window in which the SDK reconnects, holding no transport, is not one). It logs the cause at warning level and respawns the stream with exponential backoff (5 s → up to 300 s cap) when it dies, resetting the backoff once a connection has been stable for 60 s. `async_setup_entry` starts the supervisor right after the coordinator's first refresh without waiting for the first connection, which takes over a second and which the platforms do not need; the supervisor opens it in the background, refreshing the coordinator only after a connection it lost or never got. `push.async_stop` (registered via `entry.async_on_unload`) cancels and awaits the supervisor, and a stream that finished connecting as the cancellation landed is closed on the way out.

### Session store

Signing in takes several seconds: the REST login, then a four step Aliyun handshake whose first call goes to `cn-shanghai`. `session_store.py` (`NeakasaSessionStore`) persists the SDK's `LoginResult` in a private `Store` (`neakasa_litterbox.<entry_id>.session`) and `async_setup_entry` resumes it with `login(cached=...)`, which makes no network call. `NeakasaApiClient` reports the session after every call through `session_listener`, because the SDK replaces it on its own when the gateway answers 401; the store keeps only sessions with an IoT token and writes when the object changes, then again on unload so a reload reads the latest. A session belongs to the username and region that created it and is ignored after either changes. A stale session needs no special path: the SDK re-mints the IoT token on a 401, and the coordinator signs in again on any auth-shaped rejection of the REST session, exactly as when the cloud drops a session mid run. The cloud also answers server faults with codes the SDK maps to `AuthenticationError` (1001 `SystemError`), so only a refused sign-in raises `ConfigEntryAuthFailed`; a rejection that persists after a successful sign-in is `UpdateFailed`. `async_remove_entry` deletes the file.

### Cat devices

Each cat is a `ChildDeviceInfo` of its litter box, which is what the devices page nests under the parent; a `via_device_id` link would list every cat as a top-level row. A child device needs its parent registered first, and platforms are forwarded concurrently, so `NeakasaCatEntity.device_info` creates the litter box device when none of its entities got to it yet. Home Assistant converts a cat device an earlier version registered as a full device and keeps its id, so entities, names and areas carry over. The conversion is one way: a version that registers cats as full devices again would be rejected for overlapping a child device.

`stale_cat_devices.py` removes a cat device, and with it its entities, once a litter box the cloud still reports stops listing that cat. It runs right after the first refresh, to catch cats deleted while Home Assistant was down, and then as a coordinator listener. Cats of a litter box missing from the payload stay: the user deletes the box through `async_remove_config_entry_device`, which takes its children along. The platforms forget a dropped cat id too, so a cat listed again gets new entities without a reload.

### Cat photo

`image/cat_photo.py` (`NeakasaCatPhotoImage`) serves the photo set in the mobile app. The cloud signs `Cat.avatar` anew on every `list_cats` response, while `Cat.path` only moves when the photo is replaced, so `path` decides when the photo changed and `avatar` is only what gets downloaded. Comparing the URLs would report a new photo and fire a state change on every poll. The signed URL stays out of states and attributes, since Home Assistant proxies the bytes.

### Activity events

`event/activity.py` (`NeakasaActivityEvent`) turns the cloud's `ToiletRecord`s into `cat_visit`, `cleaning_completed` and `leveling_completed` events. The records are the single source of truth, including for leveling: every type 3 record (`RecordType.OTHER` in the SDK) lines up with a `LEVELING` period of the operating state, whether or not the `Level now` button started the cycle, with device-reported start and end. Observing `operating_state` transitions instead would mean reconciling MQTT with stale polls and could not measure a cycle it only saw part of.

`NeakasaActivityRecordTracker` (`activity_record_tracker.py`) decides what is new. It keeps one cursor per device and record type in a `Store`, because each type has its own id sequence (visits around 248 million, cleanings around 193 million, leveling around 10 million), so comparing against a single last id would hide records. A device without cursors only seeds them, which keeps the first run from replaying the lookback window. `async_remove_entry` deletes the file.

### API client

`api.py` exposes `NeakasaApiClient`, a thin async wrapper around the SDK's `NeakasaClient`. The `_translate_errors` context manager maps SDK exceptions to the integration's own hierarchy (`exceptions/`):

- `NeakasaApiClientError` (base) ← `NeakasaError`, or `ApiError` for any code other than the two below
- `NeakasaApiClientCommunicationError` ← `TransportError`, or `ApiError` with code `20056` (`gateway.hsf.invoke.timeout`: the gateway's own backend did not answer in time and the same call normally succeeds moments later, so it is retried like a network failure)
- `NeakasaApiClientSessionExpiredError` ← `SessionExpiredError` (its own class, caught before the auth branch)
- `NeakasaApiClientAuthenticationError` ← `InvalidCredentialsError`, `AuthenticationError`
- `NeakasaApiClientDeviceBusyError` ← `ApiError` with code `29003` — the cloud rejects a property readback while the box is mid-cycle (cleaning/restoring/leveling); this is expected and transient, so the coordinator can keep-last on it instead of surfacing an error.

### Actions

`services.py` registers `set_cat_weight` from `async_setup`, so the action exists even while no entry is loaded and fails with a validation error instead of disappearing. The `device_id` is resolved to a cat by matching its identifiers against the cats the coordinator still reports, which rejects litter box devices and cats deleted in the app with the same `not_a_cat` error. The cat's `Weight` number (`number/cat_profile_weight.py`) writes the same field. Both go through `cat_profile_weight.async_save_cat_weight`, which sends the local UTC offset the cloud expects, maps API failures to a translated `HomeAssistantError` and refreshes the coordinator so the profile is read back. The number's native unit is the profile's own (`kg`/`lb`, falling back to `kg`, the same rule the visit weight sensor uses), so a value set in another display unit is converted back before it is saved.

### Diagnostics

`diagnostics.py` returns `NeakasaDiagnosticsPayload`. `username`/`password` are redacted via `async_redact_data` (driven by `TO_REDACT: frozenset[str]`). `.github/ISSUE_TEMPLATE/bug.yml` asks users to attach the dump.
