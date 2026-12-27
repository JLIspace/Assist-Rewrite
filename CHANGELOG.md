# Changelog

This project follows a small Keep a Changelog style. Version 0.6.0 remains the functional baseline; repository preparation does not change the integration version.

## [0.6.0] - baseline

Imported from the supplied GitHub 0.6.0 archive. The GitHub archive is the source of truth because the remote repository had no Git history. It contains command planning, sequential native-agent calls, room lookup, optional prompt warmup, fallback streaming, and offline smoke tests. See [ARCHITECTURE.md](ARCHITECTURE.md) for audited behavior and archive differences.

### Repository preparation

The following work is tracked in a separate local repository-preparation commit and is not a new integration release:

- Added English and German project documentation, architecture audit, contributor guidance, roadmap, and agent constraints.
- Added test dependencies, an additional offline command-planning test, HACS validation, and Hassfest validation.
- Completed repository metadata and translation labels without changing the integration version.

## Unreleased

- Added Home Assistant config-entry reconfiguration for the model server address, model alias, and optional API key. Leaving the key blank retains the saved key.
- Made rewrite and fallback answer token limits independently configurable from 16 to 512, defaulting to 64 and 96.
- Clarified that the endpoint accepts a URL containing an IP address or hostname.
