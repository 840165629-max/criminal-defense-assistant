#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
legal_search_client 法律检索客户端单元测试
"""

import os
import sys
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.legal_search_client import get_skill_path, LegalSearchClient


class TestLegalSearchClient(unittest.TestCase):
    def test_get_skill_path(self):
        path = get_skill_path()
        self.assertTrue(path.exists())
        self.assertTrue((path / "SKILL.md").exists())

    def test_client_init(self):
        client = LegalSearchClient()
        self.assertIsNotNone(client)
        self.assertIsInstance(client.PROVIDERS, dict)
        self.assertIn("local", client.PROVIDERS)


if __name__ == '__main__':
    unittest.main()
