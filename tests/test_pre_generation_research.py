#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pre_generation_research 前置检索单元测试
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.pre_generation_research import (
    run_legal_search, load_config, get_skill_path, validate_law_effectiveness
)


class TestPreGenerationResearch(unittest.TestCase):
    def test_get_skill_path(self):
        path = get_skill_path()
        self.assertTrue(path.exists())
        self.assertTrue((path / "SKILL.md").exists())

    def test_load_config(self):
        config = load_config()
        self.assertIsInstance(config, dict)

    @patch("scripts.pre_generation_research.subprocess.run")
    def test_run_legal_search_success(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0, stdout='[{"title":"test"}]', stderr="")
        result = run_legal_search("诈骗罪", "chineselaw", 5)
        self.assertEqual(result, [{"title": "test"}])
        mock_run.assert_called_once()

    @patch("scripts.pre_generation_research.subprocess.run")
    def test_run_legal_search_failure(self, mock_run):
        mock_run.return_value = MagicMock(returncode=1, stdout="", stderr="error")
        result = run_legal_search("诈骗罪", "chineselaw", 5)
        self.assertEqual(result, [])

    def test_validate_law_effectiveness_filters_expired(self):
        results = [
            {"title": "有效法规", "snippet": "本法现行有效"},
            {"title": "失效法规", "snippet": "本办法已废止"},
            {"title": "待核法规", "snippet": "本办法规定如下"},
        ]
        valid, warnings = validate_law_effectiveness(results)
        titles = [r["title"] for r in valid]
        self.assertIn("有效法规", titles)
        self.assertIn("待核法规", titles)
        self.assertNotIn("失效法规", titles)
        self.assertTrue(any("失效法规" in w for w in warnings))
        self.assertTrue(any("待核法规" in w for w in warnings))


if __name__ == '__main__':
    unittest.main()
