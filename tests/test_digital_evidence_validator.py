#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
电子数据完整性校验器单元测试
"""

import unittest
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from digital_evidence_validator import (
    extract_hashes_from_text,
    _detect_algorithm,
    _calculate_hash,
    validate_hashes,
)


class TestExtractHashes(unittest.TestCase):
    def test_basic_md5(self):
        text = "文件名称：监控录像01.mp4\nMD5：d41d8cd98f00b204e9800998ecf8427e"
        results = extract_hashes_from_text(text)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["filename"], "监控录像01.mp4")
        self.assertEqual(results[0]["hash"], "d41d8cd98f00b204e9800998ecf8427e")
        self.assertEqual(results[0]["algorithm"], "MD5")

    def test_sha256_same_line(self):
        text = "文件名：截图.jpg，SHA256：e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        results = extract_hashes_from_text(text)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["algorithm"], "SHA256")

    def test_multiple_hashes(self):
        text = """文件名称：a.jpg
MD5：d41d8cd98f00b204e9800998ecf8427e
文件名称：b.png
SHA1：da39a3ee5e6b4b0d3255bfef95601890afd80709"""
        results = extract_hashes_from_text(text)
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["algorithm"], "MD5")
        self.assertEqual(results[1]["algorithm"], "SHA1")

    def test_no_hash(self):
        text = "这是一份普通的笔录，没有哈希值。"
        results = extract_hashes_from_text(text)
        self.assertEqual(len(results), 0)


class TestAlgorithmDetection(unittest.TestCase):
    def test_md5(self):
        self.assertEqual(_detect_algorithm("d41d8cd98f00b204e9800998ecf8427e"), "MD5")

    def test_sha1(self):
        self.assertEqual(_detect_algorithm("da39a3ee5e6b4b0d3255bfef95601890afd80709"), "SHA1")

    def test_sha256(self):
        self.assertEqual(_detect_algorithm("e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"), "SHA256")

    def test_unknown(self):
        self.assertEqual(_detect_algorithm("abcd"), "未知")


class TestCalculateHash(unittest.TestCase):
    def test_md5_empty_file(self):
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt') as f:
            f.write("")
            path = f.name
        result = _calculate_hash(path, "md5")
        self.assertEqual(result, "d41d8cd98f00b204e9800998ecf8427e")
        Path(path).unlink()

    def test_sha256_empty_file(self):
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt') as f:
            f.write("")
            path = f.name
        result = _calculate_hash(path, "sha256")
        self.assertEqual(result, "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")
        Path(path).unlink()


class TestValidateHashes(unittest.TestCase):
    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp())
        # 创建一个空文件，其md5已知
        self.test_file = self.tmpdir / "empty.txt"
        self.test_file.write_text("")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_match(self):
        records = [{"filename": "empty.txt", "hash": "d41d8cd98f00b204e9800998ecf8427e", "algorithm": "MD5", "source": "test"}]
        results = validate_hashes(records, self.tmpdir)
        self.assertEqual(results[0]["status"], "一致")
        self.assertTrue(results[0]["match"])

    def test_mismatch(self):
        records = [{"filename": "empty.txt", "hash": "00000000000000000000000000000000", "algorithm": "MD5", "source": "test"}]
        results = validate_hashes(records, self.tmpdir)
        self.assertEqual(results[0]["status"], "不一致")
        self.assertFalse(results[0]["match"])

    def test_missing(self):
        records = [{"filename": "nonexistent.jpg", "hash": "d41d8cd98f00b204e9800998ecf8427e", "algorithm": "MD5", "source": "test"}]
        results = validate_hashes(records, self.tmpdir)
        self.assertEqual(results[0]["status"], "文件缺失")
        self.assertFalse(results[0]["match"])

    def test_nested_file(self):
        nested_dir = self.tmpdir / "sub"
        nested_dir.mkdir()
        nested_file = nested_dir / "nested.txt"
        nested_file.write_text("")
        records = [{"filename": "nested.txt", "hash": "d41d8cd98f00b204e9800998ecf8427e", "algorithm": "MD5", "source": "test"}]
        results = validate_hashes(records, self.tmpdir)
        self.assertEqual(results[0]["status"], "一致")
        self.assertEqual(results[0]["found_path"].replace("\\", "/"), "sub/nested.txt")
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
