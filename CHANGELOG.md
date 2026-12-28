# Changelog

This project follows a small Keep a Changelog style.

## [0.6.7] - 2026-12-28

### Fixed

- Validated rewritten multi-device commands against unambiguous aliases of Assist-exposed entities.

## [0.6.6] - 2026-12-28

### Fixed

- Preserved shared area context when validating multi-device commands without treating distinct room targets as duplicate entities.
- Renamed the Home Assistant conversation agent and built-in answer identity to Nabu.

## [0.6.5] - 2026-12-28

### Fixed

- Added high-level rewrite routing for Home Assistant control, current data queries, general knowledge, and unclear requests.
- Kept a safety gate that routes detected weather and current measurement queries to Home Assistant if the rewrite model misclassifies them as general knowledge.
- Added one-shot options to replace saved rewrite and answer prompts with the current built-in templates.

## [0.6.4] - 2026-12-27

### Fixed

- Blocked device-like percentage/setting fragments from entering the general-knowledge fallback when the rewrite model returns `WISSEN`.
- Updated the offline trace check for the separated prompt and response display.

## [0.6.3] - 2026-12-27

### Changed

- Improved request diagnostics with visually separated entries, individual prompt and model-response code blocks, and available token, cache, and generation-speed metrics.

## [0.6.2] - 2026-12-27

### Changed

- Updated the integration icon and logo with the turquoise Assist artwork.

## [0.6.1] - 2026-12-27

### Added

- Added Home Assistant config-entry reconfiguration for the model server address, model alias, and optional API key. Leaving the key blank retains the saved key.
- Made rewrite and fallback answer token limits independently configurable from 16 to 512, defaulting to 64 and 96.
- Added the `ai_voice` Marketplace category and the supplied integration icon and logo.

### Changed

- Clarified that the endpoint accepts a URL containing an IP address or hostname.

## [0.6.0] - baseline

Imported from the supplied GitHub 0.6.0 archive. The GitHub archive is the source of truth because the remote repository had no Git history. It contains command planning, sequential native-agent calls, room lookup, optional prompt warmup, fallback streaming, and offline smoke tests. See [ARCHITECTURE.md](ARCHITECTURE.md) for audited behavior and archive differences.

### Repository preparation

The following work is tracked in a separate local repository-preparation commit and is not a new integration release:

- Added English and German project documentation, architecture audit, contributor guidance, roadmap, and agent constraints.
- Added test dependencies, an additional offline command-planning test, HACS validation, and Hassfest validation.
- Completed repository metadata and translation labels without changing the integration version.

