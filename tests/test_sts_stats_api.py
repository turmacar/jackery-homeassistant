"""Unit tests for the STS REST stat and battery-pack API methods."""

from __future__ import annotations

import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

REPO_ROOT = Path(__file__).resolve().parent.parent


def _install_stubs() -> None:
    if "Cryptodome" not in sys.modules:
        for name, attrs in (
            ("Cryptodome", {}),
            ("Cryptodome.Cipher", {"AES": MagicMock(), "PKCS1_v1_5": MagicMock()}),
            ("Cryptodome.PublicKey", {"RSA": MagicMock()}),
            ("Cryptodome.Util", {}),
            ("Cryptodome.Util.Padding", {"pad": lambda x, y: x}),
        ):
            m = types.ModuleType(name)
            for k, v in attrs.items():
                setattr(m, k, v)
            sys.modules[name] = m
    if "requests" not in sys.modules:
        m = types.ModuleType("requests")
        m.RequestException = Exception
        m.get = MagicMock()
        m.post = MagicMock()
        sys.modules["requests"] = m


_install_stubs()

_spec = importlib.util.spec_from_file_location(
    "jackery_api_standalone",
    REPO_ROOT / "custom_components" / "jackery" / "api.py",
)
assert _spec and _spec.loader
_api_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_api_mod)
JackeryAPI = _api_mod.JackeryAPI


class TestSTSStatEndpoints(unittest.TestCase):
    def setUp(self) -> None:
        self.client = JackeryAPI("user@example.com", "pw")

    def test_stat_methods(self) -> None:
        with patch.object(
            self.client, "_get_request", return_value={"code": 0, "data": {}}
        ) as mock_get:
            self.client.get_device_stat_today("SN1")
            mock_get.assert_called_with(
                "/v1/device/stat/today", params={"deviceSn": "SN1"}
            )

            self.client.get_device_stat_carbon("SN1")
            mock_get.assert_called_with(
                "/v1/device/stat/carbon", params={"deviceSn": "SN1"}
            )

            self.client.get_device_stat("SN1", "ls4", "2026-12-19", "2026-12-19", "day")
            mock_get.assert_called_with(
                "/v1/device/stat",
                params={
                    "beginDate": "2026-12-19",
                    "dateType": "day",
                    "deviceSn": "SN1",
                    "endDate": "2026-12-19",
                    "key": "ls4",
                },
            )

            self.client.get_device_stat_symmetry(
                "SN1", "2026-12-19", "2026-12-19", "day"
            )
            mock_get.assert_called_with(
                "/v1/device/stat/symmetry",
                params={
                    "beginDate": "2026-12-19",
                    "dateType": "day",
                    "deviceSn": "SN1",
                    "endDate": "2026-12-19",
                    "negative": "bds",
                    "positive": "bcs",
                },
            )

            self.client.get_device_stat_cutoff("SN1", "2026-12-19", "2026-12-19")
            mock_get.assert_called_with(
                "/v1/device/stat/cutoff",
                params={
                    "beginDate": "2026-12-19",
                    "deviceSn": "SN1",
                    "endDate": "2026-12-19",
                },
            )

            self.client.get_battery_pack_list("SN1")
            mock_get.assert_called_with(
                "/v1/device/battery/pack/list", params={"deviceSn": "SN1"}
            )


if __name__ == "__main__":
    unittest.main()
