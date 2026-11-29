import unittest
from unittest.mock import patch

import pandas as pd

from smart_ids import research


class ResearchTests(unittest.TestCase):
    def test_thresholds_ignore_exploratory_test_and_fusion_is_or(self):
        flows = research.generate_dataset(seed=120, supervised_train=True)
        original, reports, thresholds = research.run_experiment()
        varied = flows.copy()
        varied.loc[varied.split.eq('test'), 'bytes'] *= 13
        with patch.object(research, 'generate_dataset', return_value=varied):
            changed, _, new_thresholds = research.run_experiment()
        self.assertEqual(thresholds, new_thresholds)
        columns = ['ml_alert', 'cnn_alert', 'ae_alert']
        pd.testing.assert_series_equal(original[columns].any(axis=1),
                                       original.combined_alert, check_names=False)
        self.assertTrue(original.combined_alert.any())
        self.assertTrue((~original.combined_alert).any())
        self.assertTrue(reports.synthetic.all())
        self.assertTrue(original.loc[original.scenario.str.endswith(':subtle'), 'split'].eq('test').all())
        self.assertFalse(original.ae_score.equals(changed.ae_score))
