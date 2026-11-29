import json
import unittest

import pandas as pd

from smart_ids.azure_flow_logs import import_files
from smart_ids.pipeline import detect

OUT = '1767225900000,10.0.0.6,203.0.113.1,48000,443,6,O,E,NX,10,50000000,3,90'
IN = '1767225899,2001:db8::1,fd00::6,49000,80,6,I,C,NX,1,12,2,13'
MAC = '02:00:00:00:00:06'
CIDRS = ['10.0.0.6/32', 'fd00::6/128']


def sample(tuples=(OUT,), version=4, mac='020000000006'):
    return json.dumps({'records': [{
        'flowLogVersion': version, 'category': 'FlowLogFlowEvent', 'macAddress': mac,
        'flowRecords': {'flows': [{'flowGroups': [{'rule': 'Exemple synthétique',
                                                   'flowTuples': tuples}]}]},
    }]}).encode()


class AzureFlowLogTests(unittest.TestCase):
    def test_counters_directions_dedup_and_exclusions(self):
        missing = OUT.replace(',50000000,', ',,')
        denied = OUT.replace(',O,E,', ',O,D,')
        begin = OUT.replace(',O,E,', ',O,B,')
        wrong = OUT.replace(',O,E,', ',I,E,')
        result = import_files([
            ('synthetic_a.json', sample((OUT, IN, missing, denied, begin, wrong))),
            ('synthetic_b.json', sample((OUT,))),
            ('synthetic_c.json', sample(mac='020000000007')),
        ], CIDRS, MAC)
        self.assertEqual(result.diagnostics.status.value_counts().to_dict(),
                         {'exclu': 5, 'retenu': 2, 'invalide': 1})
        self.assertEqual(result.flows.direction.tolist(), ['outbound', 'inbound'])
        self.assertEqual(result.flows.return_bytes.tolist(), [90, 13])
        alerts = detect(result.flows)
        self.assertEqual(alerts.value.tolist(), [50_000_000])
        self.assertEqual(alerts.window.iloc[0], pd.Timestamp('2026-01-01 00:05Z'))

    def test_v5_and_no_alert(self):
        light = OUT.replace(',50000000,', ',10,')
        result = import_files([
            ('synthetic_v5.json', sample((light + ',,,', light + ',link,192.0.2.1,80'), version=5)),
            ('synthetic_invalid.json', b'{}'),
        ], CIDRS, MAC)
        self.assertEqual(result.diagnostics.status.tolist(), ['retenu', 'exclu', 'invalide'])
        self.assertTrue(detect(result.flows).empty)

    def test_scope_required(self):
        for cidrs, mac in [([], MAC), (['0.0.0.0/0'], MAC), (CIDRS, '')]:
            with self.subTest(cidrs=cidrs, mac=mac), self.assertRaises(ValueError):
                import_files([], cidrs, mac)
