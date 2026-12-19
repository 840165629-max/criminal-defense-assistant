#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
case_outcome_predictor 案件结果预测报告生成器单元测试
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.case_outcome_predictor import (
    calculate_probation_probability,
    calculate_sentence_range,
    calculate_outcome_distribution,
    predict_outcome,
    generate_markdown_report
)


class TestProbationProbability(unittest.TestCase):
    def test_zero_over_three_years(self):
        prob = calculate_probation_probability(40, [])
        self.assertEqual(prob, 0.0)

    def test_recidivist(self):
        prob = calculate_probation_probability(24, [("累犯", 0.25)])
        self.assertEqual(prob, 0.0)

    def test_high_probation(self):
        prob = calculate_probation_probability(12, [
            ("自首", -0.30), ("从犯", -0.35),
            ("赔偿谅解", -0.30), ("认罪认罚（investigation）", -0.25)
        ])
        self.assertGreaterEqual(prob, 0.9)


class TestSentenceRange(unittest.TestCase):
    def test_basic(self):
        lower, upper = calculate_sentence_range(24, [])
        self.assertAlmostEqual(lower, 19.2, places=1)
        self.assertAlmostEqual(upper, 28.8, places=1)

    def test_many_good_factors(self):
        lower, upper = calculate_sentence_range(24, [
            ("自首", -0.30), ("从犯", -0.35), ("退赃", -0.20)
        ])
        self.assertAlmostEqual(lower, 15.6, places=1)


class TestOutcomeDistribution(unittest.TestCase):
    def test_distribution(self):
        dist = calculate_outcome_distribution(24, [("自首", -0.30)], 0.5)
        self.assertAlmostEqual(sum(dist.values()), 1.0, places=2)
        self.assertEqual(dist["缓刑"], 0.5)


class TestPredictOutcome(unittest.TestCase):
    def test_theft(self):
        result, err = predict_outcome(
            crime="盗窃罪", amount=50000, bac=0,
            injury_level="轻伤二级", victims=1, times=1,
            deaths=0, serious_injuries=0, profit=0, bet_amount=0, players=0,
            tax_amount=0, responsibility="main", has_aggravating=False,
            accomplice=False, surrender=True, confess=False,
            plead_guilty_in_court=False, meritorious=False,
            return_proceeds=False, compensation=False, reconciliation=False,
            recidivist=False, criminal_record=False, minor=False,
            first_offense=False, plea_guilty=False, plea_stage="trial",
        )
        self.assertIsNotNone(result)
        self.assertEqual(result["crime"], "盗窃罪")
        self.assertGreater(result["final_months"], 0)
        self.assertGreater(result["probation_prob"], 0)

    def test_below_threshold(self):
        result, err = predict_outcome(
            crime="盗窃罪", amount=1000, bac=0,
            injury_level="轻伤二级", victims=1, times=1,
            deaths=0, serious_injuries=0, profit=0, bet_amount=0, players=0,
            tax_amount=0, responsibility="main", has_aggravating=False,
            accomplice=False, surrender=False, confess=False,
            plead_guilty_in_court=False, meritorious=False,
            return_proceeds=False, compensation=False, reconciliation=False,
            recidivist=False, criminal_record=False, minor=False,
            first_offense=False, plea_guilty=False, plea_stage="trial",
        )
        self.assertIsNone(result)
        self.assertIn("未达追诉标准", err)


class TestGenerateMarkdownReport(unittest.TestCase):
    def test_report(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "report.md"
            content = generate_markdown_report(
                crime="诈骗罪", amount=100000,
                base_months=42, final_months=30,
                adjustments=[("自首", -0.20)],
                probation_prob=0.6,
                sentence_range=(24, 36),
                distribution={"缓刑": 0.6, "轻判": 0.2, "中判": 0.1, "重判": 0.1},
                similar_cases=[],
                output_path=str(path),
            )
            self.assertIn("案件结果预测报告", content)
            self.assertIn("60%", content)
            self.assertTrue(path.exists())
class TestWordReport(unittest.TestCase):
    def test_save_word_report(self):
        import tempfile
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
        from word_exporter import save_word_report
        md = "# 测试报告\n\n这是正文内容。\n"
        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir) / "test.docx"
            result = save_word_report(md, str(out))
            self.assertTrue(Path(result).exists())
            self.assertEqual(Path(result).suffix, ".docx")
