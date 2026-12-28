![Assist Rewrite logo](brand/logo.png)

# Assist Rewrite

[Deutsche Dokumentation](README.de.md) · [Issues](https://github.com/JLIspace/Assist-Rewrite/issues)

Assist Rewrite is an experimental Home Assistant conversation agent. A local language model reconstructs a German voice transcript; Home Assistant's native conversation agent interprets and executes device commands. An optional second request can answer general knowledge questions.

The repository starts from the supplied GitHub 0.6.0 archive. It is not a published release and has not yet been validated against a live Home Assistant installation. See [Architecture and audit notes](ARCHITECTURE.md) for what the code does and what remains unverified.

## What it does

- Provides a native Home Assistant conversation entity and UI setup, reconfiguration, and options flows.
- Sends requests to an OpenAI-compatible `/v1/chat/completions` endpoint, including llama.cpp.
- Rewrites one German utterance without passing prior conversation history or Home Assistant tools to the model.
- Builds a deterministic prompt vocabulary from entities exposed to Assist, their entity aliases, areas, and area aliases. The current code does not add device names as separate vocabulary entries.
- Resolves a satellite's area and appends it as context to the prompt.
- Sends the rewritten text to Home Assistant's native conversation agent with the original request context.
- Supports a preview mode, guarded multi-command splitting, an optional knowledge fallback, final-answer streaming through Home Assistant's ChatLog delta API, optional prompt warmup, and an in-memory trace of up to 25 requests.

The rewrite model gets no Home Assistant tools and cannot call device services. It selects `STEUERUNG` for device actions, `ABFRAGE` for current Home Assistant states and measurements, `WISSEN` for general questions, or `UNKLAR` when intent or available data is unclear. Only general knowledge goes to the knowledge fallback; the native Home Assistant agent handles controls and live queries. The rewrite model cannot see live states or answer Home Assistant queries itself.

## Request flow

```text
Voice satellite / chat
  -> Home Assistant speech recognition (if voice)
  -> Assist Rewrite: one local rewrite request
  -> Home Assistant native conversation agent (device requests only)
  -> Home Assistant response

General knowledge, when enabled and preview is off:
  Assist Rewrite -> one local answer request -> Home Assistant ChatLog deltas
```

Only the final LLM fallback answer can stream as it is generated. A single native-agent response is buffered and its deltas are forwarded after the native call returns. Multi-command results are combined after each sequential native call. Actual Piper TTS behavior has not been integration-tested.

## Installation

### HACS or Marketplace custom repository

The repository must be public and contain a release or a default branch before users can install it. Home Assistant 2026.11 and newer uses the built-in Marketplace in place of the separate HACS integration; Home Assistant 2026.10 and older uses HACS. Both use the same catalog and `hacs.json` format ([official transition notes](https://github.com/hacs/documentation/blob/main/source/docs/marketplace.md)). Follow the custom repository flow for your Home Assistant version.

1. Add `JLIspace/Assist-Rewrite` as a custom integration repository.
2. Select **Assist Rewrite** and install it.
3. Restart Home Assistant.
4. Open **Settings → Devices & services → Add integration** and search for **Assist Rewrite**.

The HACS repository validator and Hassfest workflows are included. HACS publication still needs repository-level settings, a license decision, and successful checks.

### Manual installation

1. Copy `custom_components/assist_rewrite` into `<config>/custom_components/assist_rewrite`.
2. Restart Home Assistant.
3. Add **Assist Rewrite** from **Settings → Devices & services**.

To update, back up the existing integration folder, replace it with the new folder, and restart Home Assistant. Open the integration entry menu and choose **Reconfigure** to change the server URL/IP, model alias, or API key. Leaving the key blank keeps the saved one. Enter a complete `http://` or `https://` URL with hostname/IP, port, and `/v1`. The integration does not test connectivity while saving. When options are saved, the form writes its known fields; removed or unknown legacy option keys are not migrated.

## Configure a local llama.cpp server

Run a current `llama-server` build with a chat template supported by the model. This example uses placeholders and binds to all interfaces so Home Assistant can reach a separate server. Restrict access with a firewall and use a trusted network or TLS termination; do not expose the port to the public internet.

```sh
export ASSIST_REWRITE_API_KEY='replace-with-a-long-random-secret'
llama-server \
  --model /models/example-instruct.gguf \
  --alias assist-model \
  --ctx-size 4096 \
  --threads 4 \
  --api-key "$ASSIST_REWRITE_API_KEY" \
  --host 0.0.0.0 \
  --port 8080
```

In Home Assistant, use a base URL such as `https://llm.example.invalid/v1` (replace it with your own reachable endpoint), model alias `assist-model`, and the same API key. The integration appends `/chat/completions` to the base URL. llama.cpp server options can change; consult its [server documentation](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md).

## Configuration options

The initial setup and **Reconfigure** forms store the server URL, model alias, and API key. The options form controls the remaining settings. The current implementation does not probe the endpoint while saving configuration.

| Option | Default | Meaning |
| --- | --- | --- |
| API base URL | Required | Full `http://` or `https://` URL with a hostname or IP address, port, and `/v1`. The integration adds `/chat/completions`. |
| Model alias | `home-llama` | Model name sent in the request's `model` field. |
| API key | Required | Sent as an HTTP Bearer token. |
| Preview only | On | Displays the proposed command and does not call the native agent. It also prevents the knowledge fallback from running. |
| Extra hints | Empty | Optional text appended to the automatically collected entity and area vocabulary. |
| Rewrite system prompt | Built-in German prompt | Prompt for reconstructing the utterance. Automatic vocabulary and fixed safety rules are appended after it. The one-shot template options replace either saved prompt with the latest built-in version when saved. |
| Rewrite temperature | `0` | Rewrite request temperature, from 0 to 1. |
| Knowledge fallback | Off | Allows a second model request for general questions when rewrite returns `WISSEN`. Detected weather and current measurement queries go to Home Assistant's native agent when preview is off, even if knowledge fallback is disabled. |
| Answer system prompt | Built-in German prompt | Prompt for short spoken knowledge answers. It receives no entity list or prior conversation. |
| Answer temperature | `0` | Fallback request temperature, from 0 to 1. |
| Rewrite token limit | `64` | Output limit for the correction request, from 16 to 512 tokens. Existing entries without this option use 64. |
| Answer token limit | `96` | Independent fallback output limit, from 16 to 512 tokens. |
| Stream answer | On | Enables ChatLog deltas for the final LLM fallback answer when Home Assistant provides a listener. |
| Warm prompt cache | Off | Sends a one-shot warmup after startup or option changes. A real request cancels warmup; there is no periodic refresh. |
| Store diagnostics | On | Keeps the last 25 request traces in process memory. Prompts and model replies appear in separate code blocks, with prompt/cache and output/speed metrics when the endpoint reports them. Requests are separated visually. Disabling diagnostics clears the current history. |

## Example utterances

Use preview first:

- “Turn on the light and the coffee machine.”
- “Turn off the light in the kitchen and living room.”
- “Turn the light off and switch on the coffee machine.”
- “How tall is the Eiffel Tower?”

The implementation is German-only today, so these English examples illustrate intent rather than supported recognition quality. Batch splitting is conservative, allows at most five commands, checks ambiguity and negation before the first call, and executes commands sequentially. If one command fails, later commands are skipped; earlier successful actions are not rolled back.

## Privacy and security

- The configured endpoint receives the user's utterance and, for rewrite requests, the vocabulary of Assist-exposed entity names, entity aliases, area names, and area aliases. Satellite area context is included when available.
- The optional answer request receives the utterance and satellite area context, but no entity vocabulary or conversation history.
- The API key is stored in the Home Assistant config entry and sent in the `Authorization` header. The integration's normal log messages use status codes or exception types, not the key. Review server and reverse-proxy logs separately.
- Plain HTTP exposes prompts and the key on the network. Use HTTPS or a trusted isolated network.
- Trace history can include private names, user text, model output, and full prompts. It remains in memory and is lost on restart or unload. Review it before sharing.
- Preview prevents actions initiated by this agent only. A Home Assistant voice pipeline may handle an utterance before it reaches this conversation agent.
- Disabling preview sends rewritten text to Home Assistant's native agent. A model can still rewrite incorrectly; test with harmless entities first.

## Known limitations

- Only German rewriting is implemented and only `de` is advertised by the conversation entity.
- Entity aliases and areas are included, but device names are not separately added to the prompt vocabulary.
- Endpoint, model, and API key can be changed through the config-entry **Reconfigure** flow, but configuration is not connectivity-validated. Unknown legacy option keys are not migrated when the options form is saved.
- Batch commands are sequential and can partially complete. There is no rollback or post-action state verification.
- Multiple simultaneous satellites share the server and in-memory trace deque. There is no integration-level request queue or concurrency limit.
- The fallback and warmup use llama.cpp-specific request fields (`cache_prompt`, `chat_template_kwargs`, and `stream_options`); compatibility with other OpenAI-compatible backends is not established.
- Current tests simulate Home Assistant interfaces and a local HTTP server. They do not prove compatibility with a specific Home Assistant release, Piper path, or real voice satellite.
- No license has been selected. Do not redistribute until the repository owner decides one.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Integration cannot reach the model | Confirm the base URL ends in `/v1`, the server is reachable from Home Assistant, the alias exists, and the API key matches. Check server logs without sharing credentials. |
| Rewrite says the local service is unavailable | Check the model server, firewall, TLS certificate, endpoint path, and the server's 12-second request response time. |
| No device action in preview | This is expected. Review the proposed command, then disable preview only when ready to test. |
| Knowledge answer does not run | Preview must be off, fallback enabled, and rewrite must return `WISSEN`. Control-like utterances are blocked from fallback. |
| Prompt or room name is unexpected | Inspect the trace and the Home Assistant entity/area registries and Assist exposure settings. Remove private data before sharing a trace. |
| Streaming stops or is delayed | Check the endpoint's SSE support, Home Assistant ChatLog listener, server timeouts, and trace timing. The offline tests do not cover Piper. |
| A batch partly ran | The integration stops on the first failure; previous successful actions remain. Check each trace step and the actual device state. |

## Development checks

```sh
python -m pip install -r requirements_test.txt
python tests/check.py
python tests/rooms.py
python -m unittest discover -s tests -p 'test_*.py'
```

These are simulated/offline checks, not Home Assistant integration tests. CI also runs the HACS repository validator and Hassfest. See [CONTRIBUTING.md](CONTRIBUTING.md), [ARCHITECTURE.md](ARCHITECTURE.md), and [ROADMAP.md](ROADMAP.md).
