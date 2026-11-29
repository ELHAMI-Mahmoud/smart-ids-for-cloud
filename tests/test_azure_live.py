from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from smart_ids.azure_collect import blob_name, download_snapshot, main
from test_azure_flow_logs import sample

ROOT = Path(__file__).resolve().parents[1]


class AzureLiveTests(unittest.TestCase):
    def test_complete_snapshot_only(self):
        now = datetime(2026, 11, 20, 14, tzinfo=timezone.utc)
        self.assertEqual(blob_name('flowLogResourceID=/example', '020000000006', now),
                         'flowLogResourceID=/example/y=2026/m=11/d=20/h=14/m=00/'
                         'macAddress=020000000006/PT1H.json')

        def cli_download(command, **kwargs):
            self.assertIn('login', command)
            Path(command[command.index('--file') + 1]).write_bytes(payload)

        with TemporaryDirectory() as folder, patch('subprocess.run', side_effect=cli_download):
            target = Path(folder) / 'synthetic.json'
            payload = sample()
            download_snapshot('syntheticstorage', 'synthetic-blob', target)
            payload = b'{}'
            with self.assertRaises(ValueError):
                download_snapshot('syntheticstorage', 'synthetic-blob', target)
            self.assertEqual(target.read_bytes(), sample())

    def test_watch_retries_after_unsuccessful_copy_until_interrupted(self):
        args = ['collect', '--account', 'syntheticstorage', '--prefix', 'flowLogResourceID=/synthetique',
                '--mac', '020000000006', '--watch']
        with TemporaryDirectory() as folder, patch('smart_ids.azure_collect.ROOT', Path(folder)), \
                patch('sys.argv', args), patch('shutil.which', return_value='/synthetique/az'), \
                patch('smart_ids.azure_collect.collect_once', side_effect=[1, 0]) as collect, \
                patch('time.sleep', side_effect=[None, KeyboardInterrupt]) as pause:
            self.assertEqual(main(), 0)
            self.assertEqual(collect.call_count, 2)
            self.assertTrue(all(59 < call.args[0] <= 60 for call in pause.call_args_list))

    def test_live_scope_and_alert_from_snapshot(self):
        with TemporaryDirectory() as folder:
            inbox = Path(folder)
            (inbox / 'synthetic.json').write_bytes(sample())
            (inbox / 'unfinished.part').write_bytes(b'{}')
            with patch('smart_ids.azure_live.INBOX', inbox):
                app = AppTest.from_file(str(ROOT / 'app.py')).run(timeout=30)
                app.radio[0].set_value('Suivi Azure en direct').run(timeout=30)
                app.text_area[0].set_value('10.0.0.6/32')
                app.text_input[0].set_value('02:00:00:00:00:06')
                app.button[0].click().run(timeout=30)
                self.assertFalse(app.exception)
                self.assertTrue(any('Volume sortant' in table.value.to_string()
                                    for table in app.dataframe))
