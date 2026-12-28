"""Simulated config-flow checks that do not require Home Assistant Core."""

import importlib.util
import pathlib
import sys
import types
import unittest
from collections import deque
from types import SimpleNamespace


class Marker:
    def __init__(self, key, default=None, optional=False):
        self.key = key
        self.default = default
        self.optional = optional

    def __hash__(self):
        return hash((self.key, self.optional))


class Vol:
    @staticmethod
    def Required(key, **kwargs):
        return Marker(key, kwargs.get("default"))

    @staticmethod
    def Optional(key, **kwargs):
        return Marker(key, kwargs.get("default"), optional=True)

    @staticmethod
    def Schema(value):
        return value

    @staticmethod
    def All(*args):
        return args

    @staticmethod
    def Coerce(value):
        return value

    @staticmethod
    def Range(**kwargs):
        return kwargs

    @staticmethod
    def In(value):
        return value


class SelectorConfig:
    def __init__(self, **kwargs):
        self.options = kwargs


class Selector:
    def __init__(self, config=None):
        self.config = config


class ConfigFlow:
    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__()


class OptionsFlow:
    pass


def load_config_flow():
    fake_vol = types.ModuleType("voluptuous")
    for name in ("Required", "Optional", "Schema", "All", "Coerce", "Range", "In"):
        setattr(fake_vol, name, getattr(Vol, name))
    sys.modules["voluptuous"] = fake_vol

    ha = types.ModuleType("homeassistant")
    entries = types.ModuleType("homeassistant.config_entries")
    entries.ConfigFlow = ConfigFlow
    entries.OptionsFlow = OptionsFlow
    core = types.ModuleType("homeassistant.core")
    core.callback = lambda function: function
    helpers = types.ModuleType("homeassistant.helpers")
    selector = types.SimpleNamespace(
        TextSelector=Selector,
        TextSelectorConfig=SelectorConfig,
        TextSelectorType=types.SimpleNamespace(PASSWORD="password"),
        NumberSelector=Selector,
        NumberSelectorConfig=SelectorConfig,
    )
    helpers.selector = selector
    ha.config_entries = entries
    sys.modules.update({
        "homeassistant": ha,
        "homeassistant.config_entries": entries,
        "homeassistant.core": core,
        "homeassistant.helpers": helpers,
    })

    package = types.ModuleType("assist_rewrite_config_test")
    package.__path__ = []
    package.DOMAIN = "assist_rewrite"
    rewrite = types.ModuleType("assist_rewrite_config_test.rewrite")
    rewrite.ANSWER = "Answer prompt"
    rewrite.PROMPT = "Rewrite prompt"
    trace = types.ModuleType("assist_rewrite_config_test.trace")
    trace.display = lambda page=0: ""
    trace.recent = deque(maxlen=25)
    sys.modules.update({
        package.__name__: package,
        rewrite.__name__: rewrite,
        trace.__name__: trace,
    })
    source = pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "assist_rewrite" / "config_flow.py"
    spec = importlib.util.spec_from_file_location(f"{package.__name__}.config_flow", source)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


CONFIG_FLOW = load_config_flow()


class ConfigFlowTests(unittest.IsolatedAsyncioTestCase):
    def test_both_token_limits_have_independent_defaults(self):
        fields = {marker.key: marker for marker in CONFIG_FLOW.settings({})}
        self.assertEqual(fields["rewrite_tokens"].default, 64)
        self.assertEqual(fields["answer_tokens"].default, 96)

    def test_prompt_refresh_controls_are_options_only(self):
        initial = {marker.key for marker in CONFIG_FLOW.settings({})}
        options = {marker.key: marker for marker in CONFIG_FLOW.settings(
            {}, update_template_controls=True
        )}
        self.assertNotIn("update_rewrite_prompt", initial)
        self.assertFalse(options["update_rewrite_prompt"].default)
        self.assertFalse(options["update_answer_prompt"].default)

    async def test_settings_can_refresh_saved_prompt_templates(self):
        flow = object.__new__(CONFIG_FLOW.Options)
        flow.config_entry = SimpleNamespace(options={})
        recorded = {}
        flow.async_create_entry = lambda title, data: recorded.update(title=title, data=data)

        await flow.async_step_settings({
            "rewrite_prompt": "Old rewrite prompt",
            "answer_prompt": "Old answer prompt",
            "words": "  extra hints  ",
            "update_rewrite_prompt": True,
            "update_answer_prompt": False,
        })

        self.assertEqual(recorded["data"]["rewrite_prompt"], "Rewrite prompt")
        self.assertEqual(recorded["data"]["answer_prompt"], "Old answer prompt")
        self.assertEqual(recorded["data"]["words"], "extra hints")
        self.assertNotIn("update_rewrite_prompt", recorded["data"])

        await flow.async_step_settings({
            "rewrite_prompt": "Old rewrite prompt",
            "answer_prompt": "Old answer prompt",
            "update_rewrite_prompt": False,
            "update_answer_prompt": True,
        })
        self.assertEqual(recorded["data"]["rewrite_prompt"], "Old rewrite prompt")
        self.assertEqual(recorded["data"]["answer_prompt"], "Answer prompt")

    async def test_reconfigure_updates_address_and_keeps_key_when_blank(self):
        entry = SimpleNamespace(data={
            "url": "http://old.example.invalid:8080/v1",
            "model": "old-model",
            "key": "stored-key",
        })
        flow = object.__new__(CONFIG_FLOW.Flow)
        flow._get_reconfigure_entry = lambda: entry
        recorded = {}
        flow.async_update_and_abort = lambda target, **kwargs: recorded.update(
            target=target, **kwargs
        )

        await flow.async_step_reconfigure({
            "url": " https://new.example.invalid:8443/v1 ",
            "model": " new-model ",
            "key": " ",
        })

        self.assertIs(recorded["target"], entry)
        self.assertEqual(recorded["data_updates"], {
            "url": "https://new.example.invalid:8443/v1",
            "model": "new-model",
        })
        self.assertEqual(entry.data["key"], "stored-key")

    async def test_reconfigure_can_replace_key(self):
        entry = SimpleNamespace(data={"key": "old-key"})
        flow = object.__new__(CONFIG_FLOW.Flow)
        flow._get_reconfigure_entry = lambda: entry
        recorded = {}
        flow.async_update_and_abort = lambda target, **kwargs: recorded.update(**kwargs)

        await flow.async_step_reconfigure({
            "url": "http://llm.example.invalid:8080/v1",
            "model": "assist-model",
            "key": "new-key",
        })

        self.assertEqual(recorded["data_updates"]["key"], "new-key")


if __name__ == "__main__":
    unittest.main()
