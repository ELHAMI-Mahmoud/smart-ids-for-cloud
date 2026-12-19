"""Vérifications hors réseau sur données synthétiques."""
import io
import json
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock

import pandas as pd
from streamlit.testing.v1 import AppTest

from smart_ids.anomaly import aggregate
from smart_ids.azure_baseline import (load_profile, publish, score_windows, scope,
                                      train_baseline, utc)
from smart_ids.azure_identity import sync
from smart_ids.azure_monitor import analyse
from smart_ids.pipeline import ROOT
from smart_ids.public_research import encoded, metric
from test_azure_flow_logs import sample, MAC, OUT

HOST = ["10.0.0.6/32"]


def normal():
    return pd.DataFrame([dict(timestamp=stamp, src_ip="10.0.0.6", dst_ip="203.0.113.1",
                              dst_port=443, bytes=1000 + i % 7, direction="outbound")
                         for i, stamp in enumerate(pd.date_range("2026-01-01", periods=51,
                                                                 freq="5min", tz="UTC"))])


class AzureIntegrationTests(unittest.TestCase):
    def test_profile_binding_and_future_only(self):
        rows = normal()
        profile = train_baseline(rows[:50], HOST, MAC)
        self.assertEqual((profile["train_windows"], profile["calibration_windows"]), (40, 10))
        self.assertEqual(len(profile["normal"][0]), 5)
        self.assertNotIn("host", profile["features"])
        with TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            publish(path, json.dumps(profile).encode())
            loaded = load_profile(path)
        windows = aggregate(rows)
        result = score_windows(windows, loaded, HOST, MAC)
        self.assertEqual(len(result), 1)
        self.assertIn("médiane", result["écarts descriptifs"].iloc[0])
        self.assertEqual(result.window.iloc[0], rows.timestamp.iloc[-1])
        self.assertTrue(score_windows(windows[:-1], profile, HOST, MAC).empty)
        with self.assertRaises(ValueError):
            score_windows(windows, profile, HOST, "020000000007")
        with self.assertRaises(ValueError):
            score_windows(windows, profile, ["10.0.0.7/32"], MAC)
        profile["threshold"] = .01
        self.assertTrue(score_windows(windows, profile, HOST, MAC).alerte_IA.all())
        profile["threshold"] = 1.
        self.assertFalse(score_windows(windows, profile, HOST, MAC).alerte_IA.any())

    def test_reject_short_uniform_suspicious_and_invalid_scope(self):
        rows = normal()
        for data in (rows[:49], rows.assign(bytes=1000), rows.assign(bytes=60_000_000)):
            with self.assertRaises(ValueError):
                train_baseline(data, HOST, MAC)
        with self.assertRaises(ValueError):
            scope(["10.0.0.0/24"], MAC)
        with self.assertRaises(ValueError):
            utc("2026-01-01T04:56Z")

    def test_blob_scope_etag_and_corruption(self):
        now = datetime(2026, 1, 1, 5, tzinfo=timezone.utc)
        path = ("flowLogResourceID=/SUBSCRIPTIONS/example/FLOWLOGS/LAB/"
                "y=2026/m=01/d=01/h=05/m=00/macAddress=020000000006/PT1H.json")
        blob = SimpleNamespace(name=path, etag="v1", size=len(sample()))
        client = Mock()
        client.list_blobs.return_value = [blob, SimpleNamespace(name=path.replace("LAB", "else")),
                                          SimpleNamespace(name=path.replace("h=05", "h=01")),
                                          SimpleNamespace(name=path.replace("000006", "000007"))]
        response = client.download_blob.return_value
        response.readall.return_value = sample()
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            for _ in range(2):
                self.assertEqual(sync(client, "lab", MAC, folder, now, 2), 0)
            self.assertEqual(client.download_blob.call_count, 1)
            blob.etag = "v2"
            response.readall.return_value = b"{}"
            with self.assertRaises(ValueError):
                sync(client, "lab", MAC, folder, now, 2)
            self.assertEqual(next(folder.glob("*.json")).read_bytes(), sample())
            self.assertEqual(next(folder.glob("*.etag")).read_text(), "v1")
            with self.assertRaises(ValueError):
                sync(client, "unknown", MAC, folder, now, 2)

    def test_compact_network_watcher_blob_path(self):
        now = datetime(2026, 1, 1, 5, tzinfo=timezone.utc)
        name = ("flowLogResourceID=/00000000-0000-0000-0000-000000000001_RG-LAB/"
                "NETWORKWATCHER_SWEDENCENTRAL_FL_LAB/y=2026/m=01/d=01/h=05/"
                "m=00/macAddress=020000000006/PT1H.json")
        client = Mock()
        client.list_blobs.return_value = [SimpleNamespace(name=name, etag="v1", size=len(sample()))]
        client.download_blob.return_value.readall.return_value = sample()
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            with self.assertRaises(ValueError):
                sync(client, "lab", MAC, folder, now, 2)
            self.assertEqual(sync(client, "fl_lab", MAC, folder, now, 2), 0)
            self.assertEqual(client.download_blob.call_args.kwargs["offset"], 0)
            self.assertEqual(next(folder.glob("*.json")).read_bytes(), sample())

    def test_monitor_no_identifiers_on_stdout_and_no_double_count(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "sample.json"
            path.write_bytes(sample())
            log = io.StringIO()
            with redirect_stdout(log):
                result = analyse([path, path], HOST[0], MAC)
            self.assertNotIn("10.0.0.6", log.getvalue())
            self.assertEqual(len(result["alerts"]), 1)
            self.assertEqual(result["observations"], 1)
            path.write_bytes(sample([OUT.replace("50000000", "120")]))
            self.assertFalse(analyse([path], HOST[0], MAC)["alerts"])


class BenchmarkTests(unittest.TestCase):
    def test_no_target_leak_and_unknown_category(self):
        train = pd.DataFrame([[i] * 42 for i in range(3)])
        other = pd.DataFrame([[3] * 42])
        a, b = encoded(train, other)
        other[41] = 0
        self.assertTrue((encoded(train, other)[1] == b).all())
        self.assertEqual(a.shape[1], 38 + 3 * 3)
        result = metric([0, 0, 1], [0, 1, 1], ["normal", "attaque"])
        self.assertEqual(result["matrix"], [[1, 1], [0, 1]])

    def test_reports_and_dashboard(self):
        for name in ("nsl", "kdd", "cic"):
            data = json.loads((ROOT / "docs/benchmarks" / f"{name}.json").read_bytes())
            if name == "cic":
                self.assertEqual(len(set(data["selected"])), 27)
                self.assertEqual(data["train"] + data["fusion"] + data["test"]["n"], 56661)
                self.assertEqual(data["main_model"]["n"], data["test"]["n"])
            m = data["test"]
            self.assertEqual(sum(map(sum, m["matrix"])), m["n"])
        app = AppTest.from_file(str(ROOT / "app.py")).run(timeout=60)
        app.radio[0].set_value("Étude sur jeux publics").run(timeout=30)
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, "11333")
        app.selectbox[0].set_value("NSL-KDD").run(timeout=30)
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, "21833")
