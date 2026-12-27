# Roadmap

Items are planned, not promises. Safety and verification work precedes new model features.

## Next: compatibility and safety

- Run the integration in a supported Home Assistant test instance and record the exact Core and llama.cpp versions.
- Verify preview, negation, ambiguous language, native response errors, partial batch failure, unload/reload, cancellation, and simultaneous satellites.
- Add endpoint/model/key reconfiguration while preserving existing config entries.
- Decide whether and how to add device names to the deterministic Assist vocabulary.
- Add a configurable rewrite token cap with a migration-safe default.
- Validate streaming timing and Piper TTS against an actual voice pipeline.

## Planned feature work

- Optional separate knowledge model (for example a larger Qwen3.5 model) while keeping a smaller rewrite model.
- Improve multi-command planning and reporting without giving tools to the LLM.
- Better warmup diagnostics and an explicit manual warmup action.
- Better streaming latency diagnostics.
- More languages and clearer handling of uncertain speech.
- Support additional OpenAI-compatible backends after payload compatibility is tested.
- Reduce prompt size while keeping sorted names and areas stable for caching.

## Repository and release

- Automate release creation after versioning and release policy are agreed.
- Pass HACS and Hassfest without ignored checks; complete owner-controlled GitHub settings and choose a license.
- Consider the regular HACS repository only after public releases and all catalog requirements are met.
