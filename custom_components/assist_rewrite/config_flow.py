import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from . import DOMAIN
from .rewrite import ANSWER, PROMPT
from .trace import display, recent

def settings(opts, *, update_template_controls=False):
    fields = {
        vol.Required("warmup", default=opts.get("warmup", False)): bool,
        vol.Required("streaming", default=opts.get("streaming", True)): bool,
        vol.Required("trace_enabled", default=opts.get("trace_enabled", True)): bool,
        vol.Required("rewrite_prompt", default=opts.get("rewrite_prompt", PROMPT)):
            selector.TextSelector(selector.TextSelectorConfig(multiline=True)),
        **{vol.Required(key, default=opts.get(key, 0)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=0, max=1, step=0.05))
           for key in ("rewrite_temp", "answer_temp")},
        vol.Required("rewrite_tokens", default=opts.get("rewrite_tokens", 64)):
            vol.All(vol.Coerce(int), vol.Range(min=16, max=512)),
        vol.Required("fallback", default=opts.get("fallback", False)): bool,
        vol.Required("answer_prompt", default=opts.get("answer_prompt", ANSWER)):
            selector.TextSelector(selector.TextSelectorConfig(multiline=True)),
        vol.Required("answer_tokens", default=opts.get("answer_tokens", 96)):
            vol.All(vol.Coerce(int), vol.Range(min=16, max=512)),
        vol.Optional("words", description={"suggested_value": opts.get("words", "")}):
            selector.TextSelector(selector.TextSelectorConfig(multiline=True)),
        vol.Required("preview", default=opts.get("preview", True)): bool,
    }
    if update_template_controls:
        fields.update({
            vol.Optional("update_rewrite_prompt", default=False): bool,
            vol.Optional("update_answer_prompt", default=False): bool,
        })
    return fields


class Flow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is not None:
            options = {"preview": user_input.pop("preview"), "words": (user_input.pop("words", "") or "").strip()}
            for k in ("warmup", "streaming", "fallback", "answer_prompt", "answer_tokens", "rewrite_tokens", "trace_enabled", "rewrite_prompt", "rewrite_temp", "answer_temp"):
                options[k] = user_input.pop(k)
            data = {key: (user_input[key] or "").strip() for key in ("url", "model", "key")}
            return self.async_create_entry(title="Assist Rewrite", data=data, options=options)
        return self.async_show_form(step_id="user", data_schema=vol.Schema({
            vol.Required("url"): str,
            vol.Required("model", default="home-llama"): str,
            vol.Required("key"): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)),
            **settings({}),
        }))

    async def async_step_reconfigure(self, user_input=None):
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            updates = {"url": user_input["url"].strip(), "model": user_input["model"].strip()}
            if key := (user_input.get("key") or "").strip():
                updates["key"] = key
            return self.async_update_and_abort(entry, data_updates=updates)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema({
                vol.Required("url", default=entry.data.get("url", "")): str,
                vol.Required("model", default=entry.data.get("model", "home-llama")): str,
                vol.Optional("key"): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)),
            }),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return Options()


class Options(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        return self.async_show_menu(step_id="init", menu_options=["history", "settings"])

    async def async_step_history(self, user_input=None):
        if user_input is not None and user_input.get("page") == "back":
            return await self.async_step_init()
        page = int((user_input or {}).get("page", "0"))
        if page*5 >= len(recent):
            page = 0
        pages = {str(n): f"{n*5+1} – {min(n*5+5,len(recent))}"
                 for n in range((len(recent)+4)//5)}
        pages["back"] = "Zurück"
        return self.async_show_form(
            step_id="history",
            data_schema=vol.Schema({vol.Required("page", default="back"): vol.In(pages)}),
            description_placeholders={"trace": display(page), "count": str(len(recent)),
                                      "page_num": str(page+1)})

    async def async_step_settings(self, user_input=None):
        if user_input is not None:
            if not user_input.get("trace_enabled", True):
                recent.clear()
            options = dict(user_input)
            if options.pop("update_rewrite_prompt", False):
                options["rewrite_prompt"] = PROMPT
            if options.pop("update_answer_prompt", False):
                options["answer_prompt"] = ANSWER
            options["words"] = (options.get("words") or "").strip()
            return self.async_create_entry(title="", data=options)
        return self.async_show_form(
            step_id="settings",
            data_schema=vol.Schema(settings(
                self.config_entry.options, update_template_controls=True
            )),
        )
