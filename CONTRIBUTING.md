# Contributing

Please read [AGENTS.md](AGENTS.md) and [ARCHITECTURE.md](ARCHITECTURE.md) before changing request flow, prompt content, native-agent dispatch, streaming, or diagnostics.

## Local checks

Use Python 3.12 or newer and install the small offline-test dependency set:

```sh
python -m pip install -r requirements_test.txt
python tests/check.py
python tests/rooms.py
python -m unittest discover -s tests -p 'test_*.py'
```

`tests/check.py` runs a simulated Home Assistant conversation flow against a local aiohttp test server. `tests/rooms.py` supplies fake registries. These tests do not exercise a Home Assistant Core instance, a real voice satellite, or Piper. Do not report them as integration tests.

The repository workflows also run HACS validation and Home Assistant Hassfest. Both must pass without ignored checks before HACS catalog submission. The current project has not yet run those workflows on GitHub.

## Upstream references

- [Home Assistant conversation entities](https://developers.home-assistant.io/docs/creating_component_index/conversation/)
- [Home Assistant config entries and options flow](https://developers.home-assistant.io/docs/creating_component_index/config_entries_options_flow/)
- [Home Assistant integration manifest](https://developers.home-assistant.io/docs/creating_component_index/manifest/)
- [HACS integration requirements](https://hacs.xyz/docs/publish/integration/)
- [HACS validation action](https://hacs.xyz/docs/publish/action/)
- [Home Assistant Hassfest action](https://github.com/home-assistant/actions#hassfest)

## Change expectations

- Keep all integration code under `custom_components/assist_rewrite`.
- Add automated coverage for behavior changes, especially no-action cases, negation, partial failure, and cancellation.
- Keep example hosts, rooms, entities, and credentials fictional. Do not commit Home Assistant config, trace output, model files, ZIP snapshots, or secrets.
- Update `README.md`, `README.de.md`, translations, and architecture notes when user-visible behavior changes.
- Do not change the project license, publish a release, or push changes without the repository owner's instruction.
