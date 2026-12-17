"""Run from the repository root with python -m unittest deploy.test_tracing."""
import unittest
from unittest.mock import patch

from atguigu.tool import tracing


class TracingTests(unittest.TestCase):
    def test_disabled(self):
        with patch.object(tracing.cfg, "enabled", False), patch.object(tracing, "_client") as client:
            self.assertIsNone(tracing.trace_config("kb-query"))
            client.assert_not_called()

    def test_initialization_error(self):
        with patch.object(tracing.cfg, "enabled", True), patch.object(
            tracing, "_client", side_effect=RuntimeError
        ):
            self.assertIsNone(tracing.trace_config("kb-import"))

    def test_callbacks_are_request_scoped(self):
        with patch.object(tracing.cfg, "enabled", True), patch.object(
            tracing, "_client"
        ), patch("langfuse.langchain.CallbackHandler", side_effect=[object(), object()]):
            first = tracing.trace_config("kb-query")
            second = tracing.trace_config("kb-import")
            self.assertEqual(first["run_name"], "kb-query")
            self.assertEqual(second["run_name"], "kb-import")
            self.assertIsNot(first["callbacks"][0], second["callbacks"][0])

    def test_mask(self):
        self.assertEqual(tracing._mask(data={"text": "private", "vector": [1]}), "[redacted]")
