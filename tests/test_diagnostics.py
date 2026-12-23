"""Tests that the diagnostics download doesn't leak private details."""

from __future__ import annotations

import ast
import unittest
from pathlib import Path
from typing import Any

SOURCE = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "jackery"
    / "diagnostics.py"
)


def _load_redact():
    """Load redact() without needing Home Assistant installed."""
    tree = ast.parse(SOURCE.read_text())
    tree.body = [
        node
        for node in tree.body
        if isinstance(node, (ast.Assign, ast.FunctionDef))
    ]
    namespace = {"Any": Any}
    exec(compile(tree, str(SOURCE), "exec", dont_inherit=True), namespace)
    return namespace["redact"]


class RedactTests(unittest.TestCase):
    def test_private_values_are_masked_at_any_depth(self) -> None:
        source = {
            "devSn": "PRIVATE",
            "devName": "PRIVATE",
            "bluetoothKey": "PRIVATE",
            "wname": "PRIVATE",
            "ac1_pack_1_sn": "PRIVATE",
            "ac1": {"sn": "PRIVATE", "bp": [{"sn": "PRIVATE", "rb": 7}]},
            "_circuits": [{"nm": "PRIVATE", "pc": 12}],
        }
        result = _load_redact()(source)
        self.assertNotIn("PRIVATE", str(result))
        self.assertEqual(result["ac1"]["bp"][0]["rb"], 7)
        self.assertEqual(result["_circuits"][0]["pc"], 12)
        self.assertEqual(source["devSn"], "PRIVATE")

    def test_readings_are_kept(self) -> None:
        readings = {"modelCode": 26, "rb": 100, "pss": 1, "ip": 0}
        self.assertEqual(_load_redact()(readings), readings)


if __name__ == "__main__":
    unittest.main()
