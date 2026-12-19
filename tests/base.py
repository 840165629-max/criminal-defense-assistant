#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
刑事辩护助手 — 共享测试基础设施
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

# 统一将项目根目录和 scripts 目录加入 sys.path
PROJECT_ROOT = Path(__file__).parent.parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
for p in (str(PROJECT_ROOT), str(SCRIPTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)


class BaseTestCase(unittest.TestCase):
    """提供临时目录和常用断言的基类"""

    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp())

    def tearDown(self):
        import shutil
        if self.tmpdir.exists():
            shutil.rmtree(self.tmpdir)

    def assertFileExists(self, path):
        self.assertTrue(Path(path).exists(), f"文件不存在: {path}")

    def assertFileContains(self, path, text):
        self.assertFileExists(path)
        content = Path(path).read_text(encoding="utf-8")
        self.assertIn(text, content)
