"""One-shot prefix warmup. No HA intent, speech or history."""
import asyncio
import logging
from time import monotonic

import aiohttp
from homeassistant.helpers.aiohttp_client import async_get_clientsession

_LOGGER = logging.getLogger(__name__)
DELAY = 30
RETRY = 60


class Warmup:
    def __init__(self, agent):
        self.agent = agent
        self.task = None
        self.active = 0
        self.pending = False
        self.ready = False
        self.retry = False

    def cancel(self):
        if self.task is not None:
            self.task.cancel()
            self.task = None

    def close(self):
        self.ready = self.pending = False
        self.cancel()

    def started(self, event=None):
        self.ready = True
        self.configure()

    async def updated(self, hass, entry):
        self.agent._entry = entry
        self.configure()

    def configure(self):
        self.cancel()
        self.pending = self.agent._entry.options.get("warmup", False)
        self.retry = False
        self.schedule()

    def enter(self):
        self.active += 1
        self.cancel()

    def leave(self):
        self.active -= 1
        self.schedule()

    def schedule(self):
        if self.ready and self.pending and not self.active and self.task is None:
            self.task = self.agent.hass.async_create_background_task(
                self.run(), "Assist Rewrite prompt warmup"
            )

    async def run(self):
        try:
            await asyncio.sleep(RETRY if self.retry else DELAY)
            await self.send()
            self.pending = False
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            self.pending = not self.retry
            self.retry = True
            _LOGGER.warning("Warmup failed (%s), retry=%s", type(err).__name__, self.pending)
        except Exception:
            self.pending = False
            _LOGGER.exception("Unexpected prompt warmup error")
        finally:
            if self.task is asyncio.current_task():
                self.task = None
                self.schedule()

    async def send(self):
        agent = self.agent
        data = agent._entry.data
        options = agent._entry.options
        # Leave the most frequently used rewrite in the active slot.
        modes = ["rewrite"]
        if options.get("fallback", False) and not options.get("preview", True):
            modes.insert(0, "fallback")
        for mode in modes:
            body, _ = agent.request_body(".", options, fallback=mode == "fallback")
            body.update(max_tokens=1, stream=False, cache_prompt=True)
            before = monotonic()
            async with async_get_clientsession(agent.hass).post(
                data["url"].rstrip("/") + "/chat/completions",
                headers={"Authorization": "Bearer " + data["key"].strip()},
                json=body, timeout=aiohttp.ClientTimeout(total=30), allow_redirects=False,
            ) as resp:
                if resp.status != 200:
                    raise ValueError(f"HTTP {resp.status}")
                result = await resp.json()
                if not isinstance(result, dict) or not result.get("choices"):
                    raise ValueError("Invalid response")
                _LOGGER.debug("Warmup %s %.0f ms, prompt tokens=%s", mode,
                              (monotonic()-before)*1000, (result.get("usage") or {}).get("prompt_tokens"))
