# Code Style Guide

Style conventions for the `ha-neakasa-litterbox` project. Before committing,
run `uv run ruff format --check .`, `uv run ruff check .` and
`uv run mypy` — all must exit cleanly.
`uv run pytest` (with the 90 % coverage gate) follows.

**Always read this file before adding or restructuring code.**

## Quality scale target

This integration applies the **Bronze/Silver/Gold** rules of the
[Home Assistant Integration Quality Scale](https://developers.home-assistant.io/docs/core/integration-quality-scale/)
that are pertinent to it; Platinum is an aspiration, not a claim.
Each tier inherits every rule from the previous one:

- **Bronze** — UI setup via `config_flow`, config-flow tests, user-facing docs.
- **Silver** — active code owner, automatic recovery from connection errors,
  reauth flow, no log spam on transient failures.
- **Gold** — full test coverage, entity translations, reconfigure flow,
  diagnostics download, optional discovery.
- **Platinum** — strict typing, fully async code base, efficient data handling
  (no redundant polling or state-machine writes).

`quality_scale.yaml` at the integration root lists each rule as
`done` / `todo` / `exempt` (with a reason) and must stay **honest**: a rule is
`done` only when the code actually implements it. Update the file in the same
PR that satisfies (or removes) a rule.

## Language

- Code is written in **English**: file names, class names, function names,
  variable names, dictionary keys, identifier strings.
- The conversation language with the user can be Portuguese or anything else;
  what is committed to disk stays English.
- User-facing strings live in `custom_components/neakasa_litterbox/translations/{en,pt-BR,es}.json`
  only — never hardcoded in Python.

## File organization

- **The root of the integration holds only the modules Home Assistant looks up
  by name** (`__init__.py`, `config_flow.py`, `diagnostics.py`), plus `const.py`.
  Everything else lives in a package named after its concept:

  | Package | Holds |
  |---|---|
  | `api/` | `client.py`, over the SDK, and `exceptions/` |
  | `cats/` | the units of weight and how the weight of a profile is saved |
  | `coordinators/` | the coordinator, `command.py`, which every entity and action sends its commands through, and `setup_retry.py`, the pause after a setup that signed in and failed |
  | `devices/` | the registry entry of a litter box, the identifiers of the devices and the removal of the ones of deleted cats |
  | `entities/` | the base entities and `entity_adder.py`, which every platform uses |
  | `flows/` | the options flow and the form schema of the credentials |
  | `models/` | the data types, grouped by subject (`config/`, `diagnostics/`, `litter_box/`) |
  | `push/` | the supervisor of the push stream |
  | `services/` | one handler per action |
  | `statistics/` | the totals calculated from the activity history |
  | `storage/` | one `Store` per file |
  | `binary_sensor/`, `button/`, `event/`, `image/`, `number/`, `select/`, `sensor/`, `switch/` | one entity per file, and `__init__.py` with `PARALLEL_UPDATES` and `async_setup_entry` |

- **One top-level class per file, with no exceptions**: entities, models,
  TypedDicts, enums and exceptions. A platform is a package even with a single
  entity.
- Group by concept, then by kind. Split a package that starts to mix two
  subjects, and do not repeat its name in the files inside it.
- A package re-exports in `__init__.py` what the outside uses.
- A helper function lives in the file of the class that uses it, or in a file
  named after what it does. `type` aliases live next to the model they
  describe; the JSON ones are in `models/json_types.py`.
- **`__init__.py` of the integration package** wires `async_setup` (action
  registration), `async_setup_entry`, `async_unload_entry`, the entry and device
  removal hooks and nothing else.

## Models

- A model is a **clean value**: `@dataclass(frozen=True, slots=True)` with
  fields, and at most properties that only read them.
- No conversion inside it (`from_api`, `to_dict`), no I/O and no Home Assistant.
  The SDK parses the answers of the cloud into its own frozen dataclasses
  (`DeviceStatus`, `Cat`, `ToiletRecord`), which the models hold as they are, and
  `statistics/snapshot.py` calculates the rest. A missing value is `None`, never
  0 or an empty string.
- `TypedDict` only for what really is JSON: the entry data, the options, the
  diagnostics, the stored session and the attributes of an event.

## Entities: one class per entity

- **One class per entity.** Every entity gets its own dedicated class — never
  share a generic class parameterized by an `EntityDescription` subclass with
  callable fields like `value_fn` or `action_fn`. Encode the entity's behaviour
  directly in its class via `@property` and class-level `_attr_*` constants.
  - Don't write an `<DOMAIN><Platform>Description` subclass with a
    `value_fn` / `action_fn` field.
  - Do write `<DOMAIN><Name><Platform>` (e.g. `NeakasaSandPercentSensor`,
    `NeakasaCleanNowButton`, `NeakasaBucketFullBinarySensor`).
- The reason: each entity is a discrete contract; mixing them through a
  generic class hides the contract behind indirection and discourages per-entity
  refinement (icons, state attributes, custom logic).
- **Everything that describes an entity is declared in its class**, the icon
  included: `_attr_icon` when it is fixed, an `icon` property when it follows
  the state. Only names and state labels live elsewhere, in `translations/`,
  because each language has its own. `icons.json` holds only the icon of the
  action, which Home Assistant reads from there.

## Naming

- Public classes are prefixed with `Neakasa`.
- Concrete platform entities end with the entity type:
  `NeakasaSandPercentSensor`, `NeakasaNeedsCleaningBinarySensor`,
  `NeakasaChildLockSwitch`.
- Exception classes end with `Error`: `NeakasaApiClientError`,
  `…CommunicationError`, `…AuthenticationError`.
- Private attributes / functions are prefixed with `_`.

## Typing

**Strict typing. No generics, no `Any`.** Mypy (`uv run mypy`) enforces this.

Banned: `typing.Any`, `object` as a value type, bare `dict` / `list` / `tuple` /
`set`, `dict[str, Any]`, `Mapping[str, Any]`.

Required:

- Frozen dataclasses for the models and `TypedDict` for persisted JSON (see
  "Models").
- Named `type` aliases for recursive / shared shapes — `JsonPrimitive`,
  `JsonValue`, `JsonObject` in `models/json_types.py`.
- `frozenset[str]` / `tuple[str, ...]` for fixed string collections.
- `cast("TypedDictName", value)` at HA framework boundaries that hand us a
  permissive type (e.g. `entry.data` is `MappingProxyType[str, Any]`).

When narrowing an HA-provided callback signature (e.g. `async_step_user`),
mypy reports `[override]` (Liskov violation). Add `# type: ignore[override]`
with a one-line comment explaining the deliberate narrowing — see
`config_flow.py` for the canonical example.

## Properties and `__init__`

- **A fixed value is an `_attr_*` constant of the class; a value that can change
  is a `@property`.** `translation_key`, `icon`, `device_class`, units and `options` are
  constants. `unique_id`, `device_info`, `available` and the state are
  properties. `sensor/sand_percent.py` is the example.
- **Never assign `_attr_*` in `__init__` or in a method.** State the entity owns
  itself is a private field read by a property.
- When the body of `__init__` would only call `super().__init__(...)`, omit
  `__init__` entirely and let Python inherit the parent.

## Imports

- No `from __future__ import annotations`. Python 3.14 evaluates annotations
  only when they are read, so a name imported under `TYPE_CHECKING` needs no
  quotes. Quotes remain in `cast("Name", value)` and in the brackets of a base
  class.
- Relative imports (`from .module import …`, `from ..models import …`) are the
  convention, and `TID252` is ignored for the whole project.
- Move type-only imports into a `TYPE_CHECKING` block (Ruff `TC001`/`TC003`).
- `noqa` comments are reserved for unavoidable framework constraints (e.g.
  `# noqa: ARG001` for HA-framework callback parameters that must exist but go
  unused). Document the reason inline if non-obvious. Never silence to "make
  ruff happy" — fix the underlying code.

## Docstrings

- Every public class, function, method (including `@property`) and `__init__`
  has a docstring. Ruff enforces this via `D102`/`D107`.
- A single sentence is usually enough. Describe the *contract* or the *why*,
  not the obvious implementation.
- Module-level docstring at the top of every `.py` file.
- Avoid restating the type — the signature already does that.

## Comments

- Default to **no comments**. Add one only when the *why* is not obvious from
  the code: a hidden constraint, a workaround, a subtle invariant, or a
  deliberate type-system override.
- Never describe *what* the code does — well-named identifiers handle that.
- **No section dividers** like `# --- API payloads ---` to group related
  declarations. If a file has so many sections that you feel the need for
  visual separators, split it into multiple files instead.

## Logging

- Each module uses the package-level `LOGGER` from `const.py`
  (`LOGGER: Logger = getLogger(__package__)`); never call `logging.getLogger(...)`
  ad-hoc.
- Use **lazy `%`-formatting**, never f-strings — they force string interpolation
  even when the level is filtered:

  ```python
  LOGGER.warning("Refresh failed: %s", exception)   # ✓
  LOGGER.warning(f"Refresh failed: {exception}")    # ✗
  ```

- Levels:
  - `debug` — successful fetch summaries, every-poll diagnostics.
  - `info` — one-shot lifecycle (the push stream is back, a device was removed).
  - `warning` — recoverable failures (transient API error, falling back).
  - `error` / `exception` — unrecoverable in current cycle; pair `exception`
    with caught exceptions inside `except` blocks for full tracebacks.
- Never log secrets (`token`, `password`, `key`, full headers), nor what the
  diagnostics redact: the email, the ids of the litter boxes and the names of the
  cats. The
  `Coordinator → UpdateFailed` mapping should swallow the original exception's
  string form when it could expose them.

## Error messages

- Format: `"Failed to <verb> <object>: <cause>"` where `<cause>` is the
  exception or a short reason. Keep them short and grep-able.
- `NeakasaApiClientError` is the base of every error of the client:

  | Error | Means |
  |---|---|
  | `…CommunicationError` | no answer, or the gateway gave up waiting for its backend |
  | `…DeviceBusyError` | the box is in the middle of a cycle and does not tell its status |
  | `…SessionRejectedError` | the session of a request was rejected, which says nothing of the password |
  | `…SignInFailedError` | a sign-in was attempted and left no usable session, for a fault of the cloud |
  | `…AuthenticationError` | the cloud refused the email and the password; only this one opens a reauthentication |

- The client wraps the errors of the SDK, the `ValueError` of an answer that is
  not JSON included; nothing above it catches one of the SDK.
- What reaches the user is translated: `ConfigEntryAuthFailed`,
  `ConfigEntryNotReady`, `UpdateFailed` and `HomeAssistantError` always carry a
  `translation_key`.

## Coordinator and runtime data

- All API state flows through `entry.runtime_data: NeakasaData`
  (`models/runtime_data.py`), assigned complete after the first refresh. Never
  store integration state in `hass.data`.
- `NeakasaLitterBoxCoordinator` is a `DataUpdateCoordinator["NeakasaPayload"]`
  with `always_update=False`: the payload is made of frozen dataclasses, so Home
  Assistant skips the listeners when nothing changed.
- Never call `async_set_updated_data`: it starts the polling interval again and
  marks the last poll as good. What is known between two polls goes through
  `async_update_status`.
- Error mapping inside `_async_update_data`:
  - A failure serves the last known data. When the poll before it failed too, it
    raises `UpdateFailedUnreachable` for a
    `…CommunicationError`, which Home Assistant logs as information, and
    `UpdateFailed` for the rest.
  - `…AuthenticationError` → `ConfigEntryAuthFailed`, at once.
- A poll signs in at most once. Read "Sign-ins" in `CLAUDE.md` before changing
  anything about it.

## Commands

Every command goes through `async_run_command`, from the base entity
(`async_change_status`) when what it changes is known, so the failure is
translated and the state is read again when that can help.

## Config / options / diagnostics

- `config_flow.py` carries `user`, `reauth`, `reauth_confirm` and `reconfigure`
  steps, all sharing one `_async_validate` helper and the schema builder in
  `flows/credentials_schema.py`.
- `flows/options_flow.py` holds the single `NeakasaOptionsFlow` class, an
  `OptionsFlowWithReload`. New options keys go into the `NeakasaOptionsData`
  TypedDict in `models/config/options_data.py`.
- `diagnostics.py` returns `NeakasaDiagnosticsPayload`. Sensitive keys go into the
  `TO_REDACT: frozenset[str]` constant. The entry title is left out, because it is
  the email.

## Translations

- Three locales: `en.json`, `pt-BR.json` and `es.json`. `tests/test_translations.py`
  parametrizes over every locale and fails if their nested key sets, or the
  placeholders of a message, diverge.
- Options strings live under `options.step.init`; flow strings under
  `config.step.<step_id>`; entity names under `entity.<platform>.<key>.name`;
  errors shown to the user under `exceptions.<key>.message`. Every form field has
  a `data_description`.

## HACS publishing requirements

[Home Assistant Autopilot](https://github.com/marketplace/actions/home-assistant-autopilot)
validates the repository shape on every push: `hassfest`, the catalog checks of
the [Home Assistant Marketplace](https://contributors.home-assistant.io/marketplace/),
`hacs.json` and the versions it declares. Every check must stay green:

- **One integration per repository**, located in `custom_components/<domain>/`.
- `manifest.json` must declare `domain`, `name`, `version`, `documentation`,
  `issue_tracker`, `codeowners`. The `version` key is **mandatory for custom
  integrations** (omit it in core integrations only) and must parse as
  `AwesomeVersion` — CalVer or SemVer.
- `integration_type` is `hub`: an entry is an account, which brings several litter
  boxes.
- `loggers` is left out on purpose. It would add the SDK to **Enable debug
  logging**, and at that level the SDK logs the answers of the cloud whole,
  the session included, while people attach that log to public issues.
- `hacs.json` at the repo root pins the minimum HA core via the
  `homeassistant` key, always the latest release (see `CLAUDE.md`).
- Brand assets live in `custom_components/neakasa_litterbox/brand/`, which Home
  Assistant serves directly. There is nothing to submit anywhere.
- A `README.md` at the repo root is required; HACS surfaces it as the
  integration description.

[Release Autopilot](https://github.com/marketplace/actions/release-autopilot) tags a release each time the
release pull request merges into `main`; HACS surfaces the five most recent
GitHub releases to users, so keep the changelog grep-able.

## Pre-commit hooks

`pre-commit` is a dev dependency (`pyproject.toml`) and `.pre-commit-config.yaml`
mirrors the lint commands (ruff format, ruff check, mypy) through local
`uv run` hooks, so the hook always runs the exact tool versions pinned in
`pyproject.toml`/`uv.lock`. Install once per clone:

```bash
uv run pre-commit install
```

The hook runs the same gates as CI on every commit. Skip it only on
emergency `git commit --no-verify` and immediately re-run the lint commands
(`uv run ruff format .`, `uv run ruff check .`, `uv run mypy`).

## Conventional commits

All commits follow [Conventional Commits](https://www.conventionalcommits.org/),
which Release Autopilot parses to bump the version and write the release notes
and `CHANGELOG.md`:

| Type | Meaning | Bump |
|---|---|---|
| `feat` | New feature | minor |
| `fix` | Bug fix | patch |
| `perf` | Performance improvement | patch |
| `deps` | Dependency bump | patch |
| `docs` | Documentation only | none |
| `refactor` | Refactor without behavior change | none |
| `test` | Test-only change | none |
| `ci` | CI / tooling change | none |
| `chore` | Anything else (rarely) | none |

- Subject line: imperative mood, lowercase, no trailing period.
- Use scopes when useful: `fix(sensor): map non-enum interface values to None`.
- A `BREAKING CHANGE:` footer (or `!` after type) bumps the major version.

## Linting and verification

- Ruff configuration lives in `pyproject.toml` (`[tool.ruff]`) with
  `select = ["ALL"]`, and mypy configuration in `[tool.mypy]`.
- After every change run `uv run ruff format --check .`, `uv run ruff check .`,
  `uv run mypy` and `uv run pytest`. They mirror CI (`.github/workflows/ci.yml`).
- Tests live in `tests/`, mirroring the production layout, and run the real SDK
  against `tests/cloud.py`. The 90 % coverage gate (`pyproject.toml`) prevents
  untested code from sneaking in. When a test exercises a state that is impossible
  under the new types, update or remove it — never weaken the type to satisfy the
  test.
