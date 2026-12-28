from dataclasses import replace
import logging
from time import monotonic

import aiohttp
from homeassistant.components import conversation
from homeassistant.helpers import intent
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .rewrite import PROMPT, ANSWER, extract, classify, payload
from .streaming import generate
from .trace import start_trace, recent
from .vocabulary import vocabulary, speaker_room, area_names, entity_aliases
from .commands import RULES, plan, plan_is_control, requires_live_data
from .warmup import Warmup

_LOGGER = logging.getLogger(__name__)
TARGET = conversation.HOME_ASSISTANT_AGENT


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([RewriteAgent(entry)])


class RewriteAgent(conversation.ConversationEntity):
    _attr_supports_streaming = True
    _attr_name = "Nabu"
    _attr_should_poll = False
    _attr_supported_features = conversation.ConversationEntityFeature.CONTROL

    def __init__(self, entry):
        self._entry = entry
        self.warmup = Warmup(self)
        self._attr_unique_id = entry.entry_id

    async def async_added_to_hass(self):
        from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
        from homeassistant.core import callback

        await super().async_added_to_hass()
        self.async_on_remove(self.warmup.close)
        self.async_on_remove(self._entry.add_update_listener(self.warmup.updated))
        if self.hass.is_running:
            self.warmup.started()
        else:
            @callback
            def started(event):
                self.warmup.started()

            self.async_on_remove(self.hass.bus.async_listen_once(
                EVENT_HOMEASSISTANT_STARTED, started
            ))

    def request_body(self, text, options, *, fallback=False, room=None):
        data = self._entry.data
        context = f"\nStandort des Sprachgeräts: {room}" if room else ""
        if fallback:
            body = payload(data, "", text)
            # No HA metadata, tool definitions or previous messages in this request.
            body["messages"] = [
                {"role": "system", "content": options.get("answer_prompt") or ANSWER},
                {"role": "user", "content": text},
            ]
            body["messages"][0]["content"] += (
                "\nBestätige keine Aktionen. Bei Haussteuerung oder fehlenden Live-Daten nur UNKLAR."
                + context
            )
            body["temperature"] = float(options.get("answer_temp", 0))
            body["max_tokens"] = int(options.get("answer_tokens", 96))
            return body, 0
        names, count = vocabulary(self.hass)
        extra = (options.get("words") or "").strip()
        words = names + ("\nZusätzliche Hinweise:\n" + extra if extra else "")
        body = payload(data, words, text)
        body["max_tokens"] = int(options.get("rewrite_tokens", 64))
        body["messages"][0]["content"] = (options.get("rewrite_prompt") or PROMPT).strip() + "\n" + words + RULES + context
        body["temperature"] = float(options.get("rewrite_temp", 0))
        return body, count

    @property
    def supported_languages(self):
        return ["de"]

    @property
    def supports_streaming(self):
        return self._entry.options.get("streaming", True)

    async def _async_handle_message(self, user_input, chat_log):
        row = start_trace(user_input)
        began = monotonic()
        self.warmup.enter()
        try:
            return await self._process_request(user_input, row, chat_log, began)
        except BaseException as exc:
            row.update(Quelle="Abbruch", Fehler=type(exc).__name__)
            raise
        finally:
            self.warmup.leave()
            row["Gesamt ms"] = round((monotonic()-began)*1000)
            if self._entry.options.get("trace_enabled", True):
                recent.appendleft(row)
    async def _process_request(self, user_input, row, chat_log, began):
        row["Stream aktiviert"] = self.supports_streaming
        row["HA-Listener"] = bool(getattr(chat_log, "delta_listener", None))
        row["Chat-ID"] = user_input.conversation_id
        row["Modellalias"] = self._entry.data["model"]
        def reply(text):
            row["Ausgabe"] = text
            response = intent.IntentResponse(language=user_input.language)
            response.async_set_speech(text)
            return conversation.ConversationResult(response=response,
                conversation_id=user_input.conversation_id, continue_conversation=False)

        data = self._entry.data
        options = self._entry.options
        preview = options.get("preview", True)
        room = speaker_room(self.hass, user_input)
        row["Sprecherraum"] = room or "nicht zugeordnet"
        body, count = self.request_body(user_input.text, options, room=room)
        row["Freigaben"] = count
        row["Rewrite Tokenlimit"] = body["max_tokens"]
        if options.get("trace_enabled", True):
            row["_rewrite_messages"] = tuple(
                (m["role"], m["content"]) for m in body["messages"]
            )
        start = monotonic()
        try:
            async with async_get_clientsession(self.hass).post(
                data["url"].rstrip("/") + "/chat/completions",
                headers={"Authorization": "Bearer " + data["key"].strip()},
                json=body,
                timeout=aiohttp.ClientTimeout(total=12), allow_redirects=False,
            ) as resp:
                if resp.status != 200:
                    _LOGGER.warning("Rewrite HTTP %s", resp.status)
                    return reply("Der lokale Sprachdienst meldet einen Fehler.")
                result = await resp.json()
                raw_sentence = extract(result)
                row["Rewrite roh"] = result["choices"][0]["message"].get("content")
                category, sentence = classify(raw_sentence)
                row["Rewrite-Kategorie"] = category
                if category == "UNKLAR":
                    row["Geändert"] = "verworfen"
                elif category == "WISSEN":
                    row["Geändert"] = "ja"
                else:
                    row["Geändert"] = "ja" if sentence.strip() != user_input.text.strip() else "nein"
        except (aiohttp.ClientError, TimeoutError, ValueError, KeyError, TypeError, IndexError, AttributeError) as err:
            _LOGGER.warning("Rewrite failed (%s)", type(err).__name__)
            return reply("Die Sprachkorrektur ist gerade nicht verfügbar.")
        finally:
            row["Rewrite ms"] = round((monotonic()-start)*1000)
        usage = result.get("usage") or {}
        cached = usage.get("prompt_tokens_details") or {}
        timings = result.get("timings") or {}
        prompt_tokens = usage.get("prompt_tokens")
        if prompt_tokens is None:
            prompt_tokens = timings.get("prompt_n")
        cached_tokens = cached.get("cached_tokens")
        if cached_tokens is None:
            cached_tokens = timings.get("cache_n")
        response_tokens = usage.get("completion_tokens")
        if response_tokens is None:
            response_tokens = timings.get("predicted_n")
        server_rate = timings.get("predicted_per_second")
        elapsed_rate = None
        if isinstance(response_tokens, (int, float)) and row["Rewrite ms"]:
            elapsed_rate = round(response_tokens * 1000 / row["Rewrite ms"], 2)
        row["_rewrite_stats"] = {
            "prompt_tokens": prompt_tokens,
            "cached_tokens": cached_tokens,
            "response_tokens": response_tokens,
            "server_tokens_per_second": server_rate,
            "end_to_end_tokens_per_second": elapsed_rate,
        }
        _LOGGER.debug("Rewrite ms=%s exposed=%s", row["Rewrite ms"], count)
        if category == "UNKLAR":
            return reply("Bitte formuliere die Anfrage noch einmal.")
        if category in ("STEUERUNG", "ABFRAGE"):
            row["Prüfung"] = "Home-Assistant-Abfrage" if category == "ABFRAGE" else "Home-Assistant-Steuerung"
            commands = plan(user_input.text, sentence, area_names(self.hass), entity_aliases(self.hass))
            if not commands:
                row["Prüfung"] = "Aufteilung oder Verneinung unsicher"
                return reply("Bitte formuliere die Befehle einzeln und eindeutig.")
            if preview:
                row["Quelle"] = "Vorschau"
                return reply("Vorschau. " + ". ".join(commands))
            native = conversation.async_get_agent(self.hass, TARGET)
            if native is None or native is self:
                return reply("Der Home-Assistant-Agent ist nicht verfügbar.")
            row["HA-Eingabe"] = sentence
            row["Quelle"] = "Home Assistant"
            row["Aktionen"] = steps = []
            listener = getattr(chat_log, "delta_listener", None)
            held = []
            if listener is not None:
                chat_log.delta_listener = lambda log, delta: held.append((log, delta))
            start = monotonic()
            failed = None

            try:
                for command in commands:
                    tick = monotonic()
                    try:
                        result = await native.async_process(replace(user_input, text=command, agent_id=TARGET))
                        response = result.response.as_dict()
                    except Exception as err:
                        _LOGGER.warning("Assist request failed (%s)", type(err).__name__)
                        result = None
                        response = {"response_type":"error", "data":{"code":type(err).__name__}}
                    details = response.get("data") or {}
                    kind = response.get("response_type")
                    code = details.get("code")
                    speech = ((response.get("speech") or {}).get("plain") or {}).get("speech")
                    bad = kind == "error" or bool(details.get("failed")) or bool(code)
                    if len(commands)>1 and (kind != "action_done" or getattr(result,"continue_conversation",False)):
                        bad = True
                    answer = speech or ("Ausführung nicht bestätigt." if bad else "Erledigt.")
                    steps.append(dict(Befehl=command, ms=round((monotonic()-tick)*1000),
                                      Typ=kind, Code=code or "–", Antwort=answer,
                                      Erfolg=not bad, Ziele=details.get("success",[]),
                                      Fehler=details.get("failed",[])))
                    if bad:
                        failed = result
                        break

            finally:
                if listener is not None:
                    chat_log.delta_listener = listener
                row["HA ms"] = round((monotonic()-start)*1000)
            row["HA-Typ"] = "error" if bad else kind
            row["HA-Code"] = code or "–"
            row["HA-Antwort"] = " ".join(step["Antwort"] for step in steps)
            row["Ausgabe"] = row["HA-Antwort"]
            if len(commands)==1 and result is not None:
                for log, delta in held:
                    listener(log, delta)
                return result
            parts = [f'{step["Befehl"]}: {step["Antwort"]}' for step in steps]
            if len(steps)<len(commands):
                row["Übersprungen"] = commands[len(steps):]
                parts.append("Weitere Befehle wurden nicht ausgeführt.")
            output = " ".join(parts)
            row["Ausgabe"] = output
            if failed is not None and kind=="error":
                failed.response.async_set_speech(output)
                return failed
            combined = reply(output)
            if bad:
                combined.response.async_set_error(intent.IntentResponseErrorCode.FAILED_TO_HANDLE, output)

            return combined

        if plan_is_control(user_input.text):
            row["Prüfung"] = "Keine Wissensantwort auf Schaltbefehl"
            return reply("Bitte formuliere den Befehl noch einmal.")
        if requires_live_data(user_input.text):
            row["Prüfung"] = "Live-Daten nur über den nativen Home-Assistant-Agenten"
            if preview:
                row["Quelle"] = "Vorschau"
                return reply("Vorschau. Live-Abfrage an Home Assistant: " + user_input.text)
            native = conversation.async_get_agent(self.hass, TARGET)
            if native is None or native is self:
                row["HA-Typ"] = "nicht verfügbar"
                return reply("Der Home-Assistant-Agent ist nicht verfügbar.")
            row["Quelle"] = "Home Assistant"
            row["HA-Eingabe"] = user_input.text
            listener = getattr(chat_log, "delta_listener", None)
            held = []
            if listener is not None:
                chat_log.delta_listener = lambda log, delta: held.append((log, delta))
            start = monotonic()
            try:
                result = await native.async_process(replace(user_input, agent_id=TARGET))
                response = result.response.as_dict()
                details = response.get("data") or {}
                row["HA-Typ"] = response.get("response_type")
                row["HA-Code"] = details.get("code") or "–"
                row["HA-Antwort"] = (((response.get("speech") or {}).get("plain") or {}).get("speech")
                                      or "Home Assistant hat keine Antwort geliefert.")
                row["Ausgabe"] = row["HA-Antwort"]
            except Exception as err:
                _LOGGER.warning("Live data request failed (%s)", type(err).__name__)
                row["HA-Typ"] = "error"
                row["HA-Code"] = type(err).__name__
                return reply("Die Live-Abfrage an Home Assistant ist fehlgeschlagen.")
            finally:
                if listener is not None:
                    chat_log.delta_listener = listener
                row["HA ms"] = round((monotonic()-start)*1000)
            if listener is not None:
                for log, delta in held:
                    listener(log, delta)
            return result
        result = reply("Bitte formuliere die Anfrage noch einmal.")
        if preview or not options.get("fallback", False):
            row["Fallback"] = "Vorschau oder deaktiviert"
            return result
        row["Fallback"] = "aufgerufen wegen WISSEN"
        row["Fallback-Eingabe"] = user_input.text
        body, _ = self.request_body(user_input.text, options, fallback=True, room=room)
        if options.get("trace_enabled", True):
            row["_fallback_messages"] = tuple((m["role"],m["content"]) for m in body["messages"])
        live = self.supports_streaming
        body["stream"] = live
        if live:
            body["stream_options"] = {"include_usage": True}
        row["Tokenlimit"] = body["max_tokens"]
        start = monotonic()
        try:
            async with async_get_clientsession(self.hass).post(
                data["url"].rstrip("/") + "/chat/completions",
                headers={"Authorization": "Bearer " + data["key"].strip()},
                json=body, timeout=aiohttp.ClientTimeout(total=100, sock_read=25),
                allow_redirects=False,
            ) as resp:
                if resp.status != 200:
                    row["Fallback-Fehler"] = resp.status
                    return result
                stream = generate(resp, row, start, began, live)
                if live:
                    async for _ in chat_log.async_add_delta_content_stream(self.entity_id, stream):
                        pass
                else:
                    async for _ in stream:
                        pass
        except (aiohttp.ClientError, TimeoutError) as err:
            row["Fallback-Fehler"] = type(err).__name__
            if row.get("Textblöcke an HA") and row.get("Fallback roh"):
                row.update(Quelle="LLM-Fallback", Ausgabe=row["Fallback roh"])
        finally:
            row["Fallback ms"] = round((monotonic()-start)*1000)
        if row["Quelle"] != "LLM-Fallback":
            return result
        answer = row["Ausgabe"]
        speech = intent.IntentResponse(language=user_input.language)
        speech.response_type = intent.IntentResponseType.QUERY_ANSWER
        speech.async_set_speech(answer)
        return conversation.ConversationResult(response=speech,
            conversation_id=chat_log.conversation_id, continue_conversation=False)
