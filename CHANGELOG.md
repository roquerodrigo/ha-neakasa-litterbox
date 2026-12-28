# Changelog

## [2.1.1](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v2.1.0...v2.1.1) (2026-12-28)

### Bug fixes

- Cat entity ids no longer use the account email instead of the litter box name. Existing ids are unchanged and can be renamed manually. ([#163](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/163))

## [2.1.0](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v2.0.0...v2.1.0) (2026-12-28)

### New features

- New configuration entities set each litter box to clean after each visit (Smart) or at fixed intervals (Cycle), with an adjustable waiting time. ([#161](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/161))

### Improvements

- The neakasa-litterbox-sdk library is updated to version 0.2.6. ([#161](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/161))

## [2.0.0](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.9.0...v2.0.0) (2026-12-26)

This release requires Home Assistant 2026.12.3 or newer and improves the reliability of updates, sign-ins, activity events and cat devices.

### Breaking changes

- Home Assistant 2026.12.3 or newer is now required, so update it before installing this version. The existing setup is kept. ([#158](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/158))

### Improvements

- A single failed update no longer makes entities unavailable, and the last known values are kept. ([#158](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/158))
- Sand calibration now accepts 1 to 100% in steps of 1, and no longer offers 0, which the litter box refuses. ([#158](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/158))
- Cat weight is now limited to 0.1 to 100 in both the entity and the set_cat_weight action. ([#158](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/158))
- Each field in the setup and options forms now has a description. ([#158](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/158))

### Bug fixes

- An update now signs in at most once, and a failing setup waits longer between attempts, reducing the risk of an account lock. ([#158](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/158))
- After the password is refused, the integration no longer tries to sign in again until new credentials are provided. ([#158](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/158))
- The integration now recovers from a sign-in that failed because of a network problem, without needing a reload. ([#158](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/158))
- Live updates no longer stop until a reload after a connection error. ([#158](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/158))
- Frequent reports from the litter box no longer postpone regular updates, which delayed visits, cat weights and activity events. ([#158](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/158))
- A regular update already in progress no longer replaces a newly reported value with an older one. ([#158](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/158))
- Reports from the litter box no longer make entities flip between available and unavailable during a cloud outage. ([#158](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/158))
- Failed commands now explain the error instead of showing "Unknown error". ([#158](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/158))
- Cats briefly missing from cloud responses are no longer deleted; removal now requires more than 60 consecutive updates without them. ([#158](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/158))
- A litter box that returns after its device was deleted now gets all its entities back without a reload. ([#158](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/158))
- Activity that happened while Home Assistant was off is now reported in full, not only the last record. ([#158](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/158))
- Automations that ignore recovery from unavailability no longer miss new activity events that arrive as the entity recovers. ([#158](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/158))
- Adding an already configured account no longer signs in first, which ended the active session, including in the mobile app. ([#158](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/158))
- Changing the options or credentials now reloads the integration once instead of twice. ([#158](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/158))
- Diagnostics no longer include the account email or device identifiers, and can now be downloaded when setup has failed. ([#158](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/158))

## [1.9.0](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.8.4...v1.9.0) (2026-12-05)

### New features

- The Status sensor now shows "Cleaning interrupted" when a cleaning cycle stops before completing, instead of an unknown state, with Spanish and Brazilian Portuguese translations. ([#151](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/151))

### Improvements

- Updated neakasa-litterbox-sdk to 0.2.5, which reports failed requests with a readable error such as "request timed out" instead of an empty message. ([#151](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/151))

### Bug fixes

- The Status sensor options now follow every state the SDK knows, so a state added by a later SDK release no longer leaves the sensor with a value Home Assistant rejects. ([#151](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/151))

## [1.8.4](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.8.3...v1.8.4) (2026-11-26)

### Bug fixes

- Occasional cloud gateway timeouts are now retried before the update fails, so litter box entities no longer become unavailable until the next poll. ([#147](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/147))

## [1.8.3](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.8.2...v1.8.3) (2026-11-19)

### Bug fixes

- A temporary Neakasa cloud server error no longer triggers a reauthentication prompt; entities now recover on their own, and a reauth starts only if signing in again with the stored credentials is refused. ([#140](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/140))

## [1.8.2](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.8.1...v1.8.2) (2026-11-17)

### Improvements

- A lost push connection is now logged as a warning that includes the cause, instead of an info message. ([#135](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/135))

### Bug fixes

- Status updates now resume on their own after a long connection outage; previously the integration fell back to polling only, with no log message, until the entry was reloaded. ([#135](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/135))

## [1.8.1](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.8.0...v1.8.1) (2026-11-08)

Setup is faster because the cloud session is kept across restarts, and the Neakasa cloud SDK is updated to 0.2.4.

### Improvements

- Updates the Neakasa cloud SDK to 0.2.4, which renews an expired cloud session faster. ([#130](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/130))
- The cloud session is kept across restarts, so the integration no longer signs in again at every start while the cloud accepts it. ([#128](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/128))
- Setup finishes faster, because the live push connection now opens in the background instead of delaying the entities. ([#128](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/128))

## [1.8.0](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.7.0...v1.8.0) (2026-11-07)

### New features

- The integration now includes a Spanish translation for setup, reauthentication, options, entity names and states, and action messages. ([#126](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/126))

## [1.7.0](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.6.0...v1.7.0) (2026-11-05)

Cat profile weights can now be saved from Home Assistant, and cats deleted in the Neakasa app are removed automatically.

### New features

- A new action, neakasa_litterbox.set_cat_weight, saves a weight to a cat's profile, which the litter box uses to tell cats apart. ([#121](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/121))
- Each cat gets a Weight entity that shows the weight saved in its profile and can be changed from Home Assistant. ([#121](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/121))

### Improvements

- The sensor showing the weight measured on a cat's latest visit is renamed Measured weight; its entity id stays the same. ([#121](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/121))
- A cat deleted in the Neakasa app is removed from Home Assistant with its entities on the next poll or at startup, instead of staying behind. ([#123](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/123))
- A cat listed again in the Neakasa app gets its entities back without reloading the integration. ([#123](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/123))
- The Neakasa Litterbox SDK dependency is updated to version 0.2.3. ([#121](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/121))

## [1.6.0](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.5.0...v1.6.0) (2026-11-01)

This release adds an Activity event entity for each litter box and a Photo entity for each cat, and nests cat devices under their litter box.

### New features

- New Activity event entity per litter box fires once for each cat visit, completed cleaning and completed leveling recorded by the Neakasa cloud. ([#110](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/110))
- Activity events are not repeated across polls or restarts, and activity that happened while Home Assistant was stopped is reported on startup. ([#110](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/110))
- New Photo image entity for each cat shows the picture set in the Neakasa app and updates only when the photo is replaced. ([#113](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/113))

### Improvements

- Cat devices are now nested under their litter box on the devices page; existing cat devices keep their entities, entity IDs and custom names. ([#112](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/112))
- Home Assistant 2026.10.0 or later is now required; downgrading to an earlier release of this integration requires removing the cat devices first. ([#112](https://github.com/roquerodrigo/ha-neakasa-litterbox/pull/112))

## [1.5.0](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.4.3...v1.5.0) (2026-10-30)


### Features

* **sensor:** add per-cat time in box today sensor ([ef8ba2a](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/ef8ba2af9e1494bc503e25b52f7ab5140f2f7127))


### Bug Fixes

* **coordinator:** de-duplicate toilet records by record_id ([2ef7d8b](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/2ef7d8b3ace0e294b1f2ae8fe3e0dd2cebf40c52))


### Miscellaneous Chores

* **release:** keep only user-facing changes in the changelog ([878d1f3](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/878d1f3f591703cb75cd95ebff691a4d3b47caac))

## [1.4.3](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.4.2...v1.4.3) (2026-09-21)


### Bug Fixes

* **api:** ignore devices that are not litter boxes ([1f5c314](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/1f5c314cfdff8a823ffd161aa9ae2dcfe60f4b4d)), closes [#89](https://github.com/roquerodrigo/ha-neakasa-litterbox/issues/89)


### Dependencies

* **deps:** bump anyio from 4.13.0 to 4.14.2 ([710fe92](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/710fe92932de641bea5798fc7320b802b0086b4e))


### Development Dependencies

* **deps-dev:** bump ruff in the python-deps group ([4ee5328](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/4ee5328066cec2cf079de3d158dabd08928c1f77))

## [1.4.2](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.4.1...v1.4.2) (2026-09-08)


### Bug Fixes

* link cat devices through via_device_id ([ff14617](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/ff14617b8dbfe59cbad9209ebe8e26f98d0338ad))

## [1.4.1](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.4.0...v1.4.1) (2026-09-08)


### Bug Fixes

* preserve cat weight units ([fb4735b](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/fb4735b3b54e560d85187837fd4cf621217b4b27))


### Dependencies

* **deps:** bump pip from 26.1.2 to 26.2 ([e2b8b25](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/e2b8b256a6ed7802f95bdf822b6072b22748f21e))


### Development Dependencies

* **deps-dev:** bump ruff ([d0a02dc](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/d0a02dcd0bd97e4d1c6884af78c57483cbbc4d8a))


### Documentation

* add GitHub Sponsors button and support section ([2ddb367](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/2ddb3672d8d6c4c97fa11ea368f05044d33fb366))
* record the dedicated session-expired error ([54a6711](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/54a67117d5480ab88cb9f3928006aafe8d869a90))

## [1.4.0](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.3.4...v1.4.0) (2026-08-24)


### Features

* **hacs:** ship the install zip with every release ([0819e1b](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/0819e1b09562b3a074c27634645638c62b6bd0b0))


### Development Dependencies

* **deps-dev:** bump the python-deps group across 1 directory with 3 updates ([c5a555f](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/c5a555fc1a7b1a499801083517d206b3def1f364))


### Documentation

* normalize README header layout ([6ee1234](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/6ee123414c8aea61e36ef573600dbb2229629bdd))

## [1.3.4](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.3.3...v1.3.4) (2026-08-07)


### Bug Fixes

* **deps:** bump neakasa-litterbox-sdk to 0.2.2 ([b8dc821](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/b8dc8213bcf1a3f0ec615018e4490f3b2aef490b))


### Tests

* fail when the manifest and dev-group SDK pins drift ([a554c17](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/a554c173c4060d9d1456da715ccab7305397b646))

## [1.3.3](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.3.2...v1.3.3) (2026-08-07)


### Bug Fixes

* abort reauth and reconfigure when credentials belong to another account ([24d837b](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/24d837bcdf438fc26ef39ff53c17ac523015e9e3))
* bind the SDK session, push supervisor and coordinator to the entry lifecycle ([47b06d1](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/47b06d1a8d09ccb89cf71fb79fdc1a6191a8490e))


### Code Refactoring

* remove blueprint leftovers and split data and entity modules into packages ([0c24e36](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/0c24e364ed712efd24076907382a285eb6f74be0))


### Dependencies

* bump the paired Home Assistant pins to 2026.8.0 ([b30d598](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/b30d598b25ff758d69f725e4b939c90300b7c1db))


### Development Dependencies

* **deps-dev:** Bump ruff ([a216280](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/a2162804fe39b9b2d46e9820449ce760130e8d37))


### Documentation

* describe the code as it is and make quality scale claims honest ([414fdbe](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/414fdbee8e1579e2de74ac12d7201ae951365619))


### Continuous Integration

* run checks on pull requests targeting any branch ([7e46bff](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/7e46bffcc01e770429bdcd390accacaece7bc5d0))
* run code scanning on pull requests targeting any branch ([9af7732](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/9af7732600b8384644328138785bd21cc34ac1d8))


### Miscellaneous Chores

* move CI to the shared workflows repository ([6c40e2f](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/6c40e2f38c12cbcf3b7028a724154462a89201ef))
* release on every conventional commit type ([71ee60e](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/71ee60e18a6aa0013ea0dd5e8e73991cfaa7837e))
* repair scripts/setup and pin pre-commit hooks to the project toolchain ([92b6bef](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/92b6befe8621c604a18c8875cfe3caa382ec84ef))

## [1.3.2](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.3.1...v1.3.2) (2026-08-02)


### Bug Fixes

* recover automatically when a cloud request times out ([3e49d9c](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/3e49d9cb23ea7c38049f0a08867d80025c702021))

## [1.3.1](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.3.0...v1.3.1) (2026-08-02)


### Bug Fixes

* sign in again when the cloud drops the session ([f7dc675](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/f7dc675108c7d0a649cbb3545d0e21aecd879fab))

## [1.3.0](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.2.4...v1.3.0) (2026-08-01)


### Features

* allow removing devices the cloud no longer reports ([7b070cc](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/7b070ccef22b7dd2a7c0ceb3f9d766b67fb72baa))

## [1.2.4](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.2.3...v1.2.4) (2026-08-01)


### Bug Fixes

* verify the MQTT broker's TLS chain ([f9725f9](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/f9725f94f7955c2ac3c0a8d779f8a37af6cf5c81))


### Documentation

* update CLAUDE.md ([1e9f364](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/1e9f364066e5b64e9eb78763d1870b463e43c951))

## [1.2.3](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.2.2...v1.2.3) (2026-07-15)


### Bug Fixes

* **deps:** bump neakasa-litterbox-sdk to 0.1.12 ([03b1516](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/03b151602eccd95bec1136b23b220a19c179d4d5))
* **deps:** bump neakasa-litterbox-sdk to 0.1.12 ([a120c7a](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/a120c7ae6b35686c1a365d7ea2c3d461081c9832))

## [1.2.2](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.2.1...v1.2.2) (2026-06-23)


### Bug Fixes

* discover EU devices via regional Aliyun gateway (SDK 0.1.11) ([717e5b7](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/717e5b73982d32ae16bdf96957653b2648fd1fd7))
* discover EU devices via regional Aliyun gateway (SDK 0.1.11) ([b430ff8](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/b430ff82698c98fbd9fab26696a3683eff2b2794))

## [1.2.1](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.2.0...v1.2.1) (2026-06-22)


### Bug Fixes

* EU login — bump neakasa-litterbox-sdk to 0.1.10 ([735a3fc](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/735a3fc1b59f568be44a5d9fcb7aac3c2da7c0bb))

## [1.2.0](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.1.0...v1.2.0) (2026-06-01)


### Features

* add "Cat appears" state to the Status sensor (SDK 0.1.9) ([7e58330](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/7e583303d4dce0c9614b243754cc3a0858b38be6))
* map operating_state "cat_appears" (cat inside) in the Status sensor ([00868dd](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/00868ddee1bfdda305066855e819641f89bd7b00))

## [1.1.0](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.0.6...v1.1.0) (2026-06-01)


### Features

* add operating-state (Status) sensor + keep entities alive mid-cycle ([b6096f5](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/b6096f53beb1c47bf3ce6b4f586583a3367e2d38))
* add operating-state sensor + keep entities alive mid-cycle ([0fae620](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/0fae620f9dd6b25fdf3d0278895fdc8f5a5d37c4))

## [1.0.6](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.0.5...v1.0.6) (2026-06-01)


### Bug Fixes

* **deps:** bump neakasa-litterbox-sdk to 0.1.6 ([088eb4a](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/088eb4abb71107a75746d82c3e55534296251635))
* **deps:** bump neakasa-litterbox-sdk to 0.1.6 ([9993daf](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/9993daf662f2c8cd16b0a7f9bd8440863153b5f5))

## [1.0.5](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.0.4...v1.0.5) (2026-05-25)


### Documentation

* fix CI badge and drop license badge ([028bed0](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/028bed0134eb66f65bf4283ccb861c7a7ce32923))
* fix CI badge and drop license badge ([eb5748b](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/eb5748b437ae9389750d3a693b8fe23f30d2c973))

## [1.0.4](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.0.3...v1.0.4) (2026-05-24)


### Bug Fixes

* **setup:** catch all non-auth errors as ConfigEntryNotReady ([3df3dfa](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/3df3dfa53c5128c56e4ef37b4fab183b7a6a6ec5))
* **setup:** catch all non-auth errors as ConfigEntryNotReady ([cc3d52b](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/cc3d52b570fe9c4700b8fc98574656926ab6f7ea))

## [1.0.3](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.0.2...v1.0.3) (2026-05-22)


### Bug Fixes

* **binary_sensor:** clear "needs cleaning" once a clean runs after the visit ([645aa9c](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/645aa9cd97c41150a764ee0b6c56708515e91f1f))

## [1.0.2](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.0.1...v1.0.2) (2026-05-22)


### Bug Fixes

* **deps:** bump neakasa-litterbox-sdk to 0.1.3 ([9e58d4a](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/9e58d4a5ca2319786d75667f28257d87b54eb35f))

## [1.0.1](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v1.0.0...v1.0.1) (2026-05-21)


### Bug Fixes

* auto-reconnect MQTT push and retry transient coordinator errors ([26dc435](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/26dc435173546ce2ee30e46391f4d4f2cb41a055))
* **deps:** bump neakasa-litterbox-sdk to 0.1.2 ([d1d2c7e](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/d1d2c7ecd8ce7d76678bdb16fddd099b2ba8ecc8))

## [1.0.0](https://github.com/roquerodrigo/ha-neakasa-litterbox/compare/v0.1.3...v1.0.0) (2026-05-20)


### Features

* replace blueprint with Neakasa Litterbox cloud integration ([d56641d](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/d56641db5175e988afe83fdfa082e54851c53b89))


### Bug Fixes

* **ci:** unblock hassfest, release-please and HACS validation ([af7a47c](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/af7a47c8791abc7f296d958ac488f25011db5163))


### Miscellaneous Chores

* bump to 1.0.0 ([11f83b3](https://github.com/roquerodrigo/ha-neakasa-litterbox/commit/11f83b3acb6fa97995957507733d72285830a923))

## Changelog
