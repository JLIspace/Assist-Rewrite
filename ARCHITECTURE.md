# Architecture and 0.6.0 audit

## Request path

1. Home Assistant invokes the integration's `ConversationEntity`.
2. The integration resolves the satellite area, gathers the current Assist-exposed entity vocabulary, and sends one non-streaming rewrite request to the configured OpenAI-compatible endpoint.
3. The response selects a high-level route: `STEUERUNG`, `ABFRAGE`, `WISSEN`, or `UNKLAR`. Untagged corrected sentences from older custom prompts remain accepted as control requests.
4. `STEUERUNG` and `ABFRAGE` sentences go to the native Home Assistant conversation agent after multi-command checks. The integration uses `dataclasses.replace` on the original user input to preserve context.
5. If rewrite mistakenly returns `WISSEN` for a detected weather or current-measurement query, a deterministic safety gate routes the original request to Home Assistant's native agent. Preview shows the route without calling the agent.
6. For other `WISSEN` utterances, if preview is off, fallback is enabled, and the original does not look like a control request, the integration sends a separate short-answer request. It sends no device vocabulary or prior conversation messages.
7. Only the fallback's final answer can stream through `chat_log.async_add_delta_content_stream`. Native response deltas are held and replayed after the native call; multi-command output is combined after the sequential calls finish.

The LLM is not given Home Assistant tools. Home Assistant remains responsible for intent recognition and every device action.

## Component map

| File | Responsibility |
| --- | --- |
| `__init__.py` | Config-entry platform setup and unload. |
| `config_flow.py` | Initial endpoint/model/key setup, options, and paged in-memory history view. |
| `conversation.py` | Conversation entity, rewrite request, native-agent dispatch, preview, fallback, trace collection, and timeouts. |
| `rewrite.py` | Rewrite/answer prompts, request payload, and rewrite response validation. |
| `commands.py` | Conservative plain-text split, batch checks, fallback blocking for incomplete device-setting phrases, and live-query detection. |
| `vocabulary.py` | Assist exposure filter, entity and area names/aliases, satellite-area lookup. |
| `streaming.py` | SSE/JSON response parsing, fallback text gates, and timing/token metrics. |
| `warmup.py` | Cancellable one-shot prompt-cache warmup and retry. |
| `trace.py` | 25-entry process-memory history, visual request separators, and separate prompt/response blocks with available token, cache, and speed metrics. |

## Feature audit against the requested project description

| Requested behavior | 0.6.0 code status |
| --- | --- |
| Native conversation entity and UI setup | Implemented in `conversation.py` and `config_flow.py`; no live HA compatibility test yet. |
| OpenAI-compatible Chat Completions and llama.cpp | Implemented. Request payload includes llama.cpp-oriented fields; compatibility with other servers is not established. |
| Editable rewrite and answer prompts; separate temperatures | Implemented in options. |
| Configurable token limits | Rewrite (default 64) and fallback answer (default 96) each have independent 16–512 limits. Missing legacy rewrite limit defaults to 64. |
| Assist-exposed entity names and automatic room/area aliases | Implemented for state/entity names, entity aliases, area names, and area aliases. Device names are not separately added. |
| Satellite room context and original request context | Implemented using satellite entity/device area lookup and `replace` on original user input. |
| Multiple related commands | Implemented with semicolon plans, conservative checks, up to five commands, sequential native calls, stop-on-failure, and partial-result reporting. Real HA behavior is unverified. |
| Preview | Implemented. It prevents this entity from calling native Assist and also suppresses fallback. It cannot prevent actions made earlier by another stage of the voice pipeline. |
| Optional general-knowledge fallback | Implemented only for `WISSEN`, with preview off and control/live-query safety gates. |
| Streaming final LLM answer | Implemented via Home Assistant ChatLog delta interface when enabled and a listener exists. Piper path is not verified. |
| Prompt warmup | Implemented as a cancellable one-shot after startup/options changes; no manual action or periodic refresh. |
| Last 25 requests and full sent prompts | Implemented in process memory, behind the diagnostic option. Contains potentially sensitive user data. |
| Runtimes, token/cache stats, processing steps, errors, native calls | Mostly implemented in trace rows. Data depends on what the backend returns; no metric is guaranteed for every backend. |
| Configuration preservation | Endpoint/model/key remain in entry data. Reconfiguration updates the server address/model and optionally key without replacing unrelated data. Saving options writes supported schema fields and does not preserve unknown/removed legacy option keys. |
| English and German UI | German is the only advertised conversation language. Both translation files exist; English labels were mixed-language before repository preparation. |
| IoT class | The baseline declares `local_polling`, although requests are event-driven and there is no periodic poll. The current manifest accepts this value, but its semantic fit needs owner/reviewer confirmation. |

## Archive and history findings

The remote `https://github.com/JLIspace/Assist-Rewrite.git` cloned successfully but had no commits or branches. The 0.6.0 GitHub ZIP is therefore the source baseline, not a checked-out Git commit. Its `custom_components` tree was moved to the repository root and committed locally as `Import GitHub 0.6.0 baseline`.

The GitHub ZIP differs from the separately supplied `Assist-Rewrite-0.6.0.zip` in `config_flow.py` and `conversation.py`. It also adds `.gitignore`, `hacs.json`, `.github/workflows/tests.yml`, and `RELEASE.md`, and has a different README. The GitHub archive's `config_flow.py` is 41 bytes shorter and its `conversation.py` 436 bytes shorter. All other code/test files compared byte-for-byte equal. The local archive series 0.2.0 through 0.6.0 is a collection of snapshots, not a Git history; it shows trace added around 0.4, streaming and smoke checks around 0.5.0, warmup around 0.5.2, and command planning/room tests by 0.6.0.

## Prioritized technical debt

### P0 — safety and lifecycle

- Exercise preview, negation, ambiguous requests, and partial batch failures against a real Home Assistant test instance before changing the native dispatch path.
- Audit native agent response types and current `ConversationEntity`/ChatLog APIs against the supported Home Assistant release. Current tests substitute these interfaces.
- Run the new reconfigure flow against the supported Home Assistant release and verify the update listener receives the changed endpoint/model/key. The flow uses `async_update_and_abort` to update data without reloading the entry.
- Validate the direct `chat_log.delta_listener` access used to buffer/replay native responses against the supported Core release. Current Core source contains the attribute, but the public conversation-entity guide documents `async_add_delta_content_stream` rather than the listener field, so this code remains source-coupled.
- Test cancellation, timeout, malformed SSE, and simultaneous satellites against real Home Assistant lifecycle behavior. Current timeout values are 12 seconds for rewrite, 100 seconds total and 25 seconds per read for fallback, and 30 seconds for warmup.

### P1 — feature gaps and correctness

- Decide whether device names should be part of the automatic vocabulary. The current prompt only collects entity names and aliases plus area names and aliases.
- Test Piper-TTS and voice satellite streaming end to end; document latency behavior for native-agent and multi-command responses.
- Expand realistic config-flow, options-update, unload/reload, and concurrent-request tests.
- Review backend-specific payload fields and provide a safe capability/configuration strategy before claiming support beyond tested llama.cpp.

### P2 — repository and product work

- Add release automation only after versioning, license, CI, and test policy are settled.
- Add more languages, reduce prompt size, improve unclear-language and multi-command handling, and add manual warmup/streaming diagnostics.
- Add a second knowledge model/backend only if it avoids unwanted background calls and preserves the single rewrite-before-action invariant.
- Submit for the regular HACS catalog only after all HACS, Hassfest, security, and release requirements pass.

## Validation status

The system Python initially lacked `aiohttp`; the dependency was installed in an ignored project-local `.venv`. `tests/check.py` passed its 14 simulated paths, `tests/rooms.py` passed, the six new `unittest` cases passed, and `compileall`, JSON checks, translation-key parity, manifest ordering, and the repository text privacy scan passed. HACS Action and Hassfest were not run locally; the empty upstream and local-only commits mean their GitHub workflow results are still pending. Simulated tests are not integration tests. No supported Home Assistant version is claimed in this audit.

## Official guidance checked

- [Home Assistant conversation entity](https://developers.home-assistant.io/docs/creating_component_index/conversation/) documents `_async_handle_message`, supported languages, and ChatLog streaming.
- The [current Home Assistant ChatLog source](https://github.com/home-assistant/core/blob/dev/homeassistant/components/conversation/chat_log.py) currently defines `delta_listener`; this confirms the field exists in the inspected source, not that it is a stable public contract.
- [Home Assistant options flow](https://developers.home-assistant.io/docs/creating_component_index/config_entries_options_flow/) documents accessing `self.config_entry`, using options for extra settings, and reconfiguration for required connection values.
- [Home Assistant manifest](https://developers.home-assistant.io/docs/creating_component_index/manifest/) documents manifest keys and the meaning of `iot_class`.
- [HACS integration requirements](https://hacs.xyz/docs/publish/integration/) require one integration at the repository root, manifest metadata, and brand assets. [HACS Action](https://hacs.xyz/docs/publish/action/) validates the repository.
- The [Home Assistant Hassfest action](https://github.com/home-assistant/actions#hassfest) is included in CI.

These documents were reviewed on 2026-12-27. They do not replace execution of Hassfest or live integration tests.
