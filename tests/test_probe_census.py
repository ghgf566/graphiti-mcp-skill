"""Regression tests for evidence boundaries in the read-only MCP probe."""
import contextlib
import io
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import probe_census as probe


class ProbeTests(unittest.TestCase):
    def test_sse_skips_notifications_and_joins_multiline_data(self):
        stream = io.BytesIO(b'data: {"method":"notifications/progress"}\r\n\r\n'
                            b'data: {"id":7,\n'
                            b'data: "result":{}}\n\n')
        self.assertEqual(probe.McpClient.sse_reply(stream, 7), {"id": 7, "result": {}})

    def test_text_and_structured_empty_lists_are_valid(self):
        client = probe.McpClient("http://localhost", "")
        for response in ({"structuredContent": {"result": {"facts": []}}},
                         {"content": [{"type": "text", "text": '{"facts":[]}'}]}):
            with patch.object(client, "request", return_value=response):
                self.assertEqual(client.rows("search_memory_facts", {}, "facts"), [])

    def test_missing_fields_and_errors_never_count_as_empty(self):
        client = probe.McpClient("http://localhost", "")
        for response in ({"isError": True}, {"structuredContent": {"result": {"error": "failed"}}},
                         {"structuredContent": {"message": "unknown"}}, {"content": []}):
            with patch.object(client, "request", return_value=response):
                with self.assertRaises(ValueError):
                    client.rows("search_memory_facts", {}, "facts")

    def test_missing_endpoints_and_unknown_sources(self):
        client = Mock()
        client.tools.return_value = []
        client.rows.side_effect = [[{"uuid": "a", "episodes": []}, {"uuid": "b"}], []]
        output = io.StringIO()
        with patch.object(sys, "argv", ["probe", "g"]), patch.object(probe, "DEFAULT_QUERIES", "one"), \
             patch.object(probe, "load_config", return_value=("http://localhost", "")), \
             patch.object(probe, "McpClient", return_value=client), patch.object(probe, "capability_probes"), \
             contextlib.redirect_stdout(output):
            probe.main()
        self.assertIn("episodes 空陣列／可判讀／樣本: 1 1 2", output.getvalue())
        self.assertIn("self loops (src==tgt)        : 0", output.getvalue())
        self.assertIn("exact dup (src,tgt,name,text): 0", output.getvalue())


if __name__ == "__main__":
    unittest.main()
