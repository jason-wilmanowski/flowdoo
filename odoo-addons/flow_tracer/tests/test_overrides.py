from odoo.tests import tagged

from ..tracing import describe_overrides
from .common import TraceCase


@tagged("post_install", "-at_install")
class TestOverrides(TraceCase):
    """The hook view: every implementation of a method along the MRO."""

    def test_lists_every_implementation_most_derived_first(self):
        result = describe_overrides(self.env, "res.partner", "write")

        layers = result["implementations"]
        self.assertEqual([layer["position"] for layer in layers], list(range(len(layers))))
        self.assertIn("base", [layer["module"] for layer in layers])
        core = layers[-1]
        self.assertIsNone(core["module"])  # BaseModel.write, Odoo core
        self.assertEqual(core["calls_super"], False)
        for layer in layers:
            self.assertFalse(layer["file"].startswith("/"), layer["file"])
            self.assertGreater(layer["line"], 0)
        addon_layer = next(layer for layer in layers if layer["module"] == "base")
        self.assertTrue(addon_layer["file"].startswith("base/"), addon_layer["file"])
        self.assertTrue(addon_layer["calls_super"])

    def test_positions_match_the_trace(self):
        contact = self.admin_env["res.partner"].create({"name": "Ada"})
        payload = self.trace("res.partner", "write", contact.ids, kwargs={"vals": {"name": "B"}})

        layers = describe_overrides(self.env, "res.partner", "write")["implementations"]
        steps = [
            s for s in payload["steps"] if s["model"] == "res.partner" and s["method"] == "write"
        ]
        self.assertTrue(steps)
        for step in steps:
            self.assertEqual(layers[step["mro_position"]]["module"], step["module"])

    def test_private_methods_are_included(self):
        result = describe_overrides(self.env, "res.partner", "_compute_display_name")

        self.assertTrue(result["implementations"])

    def test_unknown_model_or_method(self):
        with self.assertRaises(AttributeError):
            describe_overrides(self.env, "res.partner", "no_such_method")
        with self.assertRaises(KeyError):
            describe_overrides(self.env, "no.such.model", "write")
