import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from test_azure_flow_logs import sample

ROOT = Path(__file__).resolve().parents[1]


class AzureDashboardTests(unittest.TestCase):
    def test_upload_rules_and_optional_model_scoring(self):
        app = AppTest.from_file(str(ROOT / 'app.py')).run(timeout=30)
        app.radio[0].set_value('Import Azure manuel').run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(len(app.metric), 0)
        app.text_area[0].set_value('10.0.0.6/32')
        app.text_input[0].set_value('02:00:00:00:00:06')
        upload = SimpleNamespace(name='synthetic_azure.json', getvalue=sample)
        with patch('streamlit.file_uploader', return_value=[upload]):
            app.run(timeout=30)
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(len(app.error), 0)
            self.assertTrue(any('Volume sortant' in frame.value.to_string() for frame in app.dataframe))
            app.checkbox[0].check().run(timeout=30)
            self.assertEqual(len(app.exception), 0)
            self.assertTrue(any('combined_alert' in frame.value for frame in app.dataframe))
            self.assertFalse(any('recall' in frame.value for frame in app.dataframe))

    def test_research_source_and_selection(self):
        app = AppTest.from_file(str(ROOT / 'app.py')).run(timeout=30)
        app.radio[0].set_value('Expérience synthétique du papier').run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any('f1' in frame.value for frame in app.dataframe))
        app.multiselect[0].set_value(['ae']).run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any('ae_score' in frame.value for frame in app.dataframe))
        self.assertFalse(any('cnn_score' in frame.value for frame in app.dataframe))
