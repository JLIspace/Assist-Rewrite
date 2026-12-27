# Agent guidance

This file records the project's durable constraints for future coding sessions. The repository's current functional baseline is 0.6.0; documentation and validation scaffolding are being prepared in a separate commit. Keep behavior changes out of repository-preparation work unless the user asks for them.

## Architecture that must be preserved

- The LLM only reconstructs language and answers explicitly gated general-knowledge questions. It receives no Home Assistant tools, tool schemas, or direct service access.
- Device control goes through Home Assistant's native conversation agent. Preserve the original Home Assistant request context when calling it.
- Complete the rewrite request before any native agent call. Do not start a device action while the rewrite is still running.
- Do not add a separate LLM classification request, fixed phonetic substitution tables, or broad per-installation rules.
- Keep prompts short and stable. Sort exposed names, aliases, and areas deterministically. Keep changing satellite area context near the end of the system prompt and user input in the final message.
- Do not put prior conversation history, current time, or live device states in the rewrite prompt.
- Use `WISSEN` and `UNKLAR` as compact internal signals. `WISSEN` must not cause device actions. Never allow a fallback answer to claim a device action succeeded.
- Keep multiple requested commands as plain text separated by semicolons. Validate the whole batch before the first action, execute through native Assist sequentially, stop after the first failure, and report partial completion without claiming rollback.
- Preview must not call the native agent. Explain that it only protects requests that actually reach this conversation agent.
- Only the final fallback answer is intended to stream while generated. Do not stream rewrite output into a device action. Preserve native Home Assistant response semantics.
- Avoid inventing targets, values, colors, or successful outcomes. Handle negation, ambiguity, and conditional commands conservatively.
- Keep background requests limited to the explicit one-shot cache warmup. Real requests cancel warmup.
- Keep diagnostics in process memory, capped at 25 requests, and never include API keys in logs, errors, traces, or tests.
- Preserve existing config entries and defaults where possible. Add migrations for future data-shape changes and test setup, options update, unload, and reload paths.
- Do not hardcode a user's private device, room, address, host, or key. Use clearly fictitious examples.
- Do not select or add a project license without the repository owner's decision.

## Current implementation facts

- The prompt vocabulary contains exposed entity state names, entity aliases, area names, and area aliases. Device names are not separately included yet; do not document them as implemented until code and tests support that.
- Rewrite and fallback answer token limits are separate 16–512 settings; defaults are 64 and 96.
- The config-entry reconfigure flow changes the endpoint or model and optionally the API key. A blank key keeps the stored key. The endpoint is not connectivity-validated.
- The integration uses Home Assistant's ChatLog delta interface for the final fallback. Piper and a live voice satellite have not been integration-tested.
- `tests/check.py` and `tests/rooms.py` use simulated Home Assistant interfaces; they are not native Home Assistant integration tests.

## Development workflow

- Keep the integration at `custom_components/assist_rewrite` and do not put ZIP archives in this repository.
- Run the offline checks described in `CONTRIBUTING.md` after relevant changes. Clearly label simulated checks and do not claim Home Assistant compatibility that was not exercised.
- Add tests for safety-sensitive batch, preview, fallback, streaming, registry, and config behavior when changing those paths.
- Update the English and German README, architecture audit, changelog, and translations when behavior or configuration changes.
- Do not publish, push, create a release, or choose a license as part of local work unless the user explicitly asks.
