#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据安全工具单元测试
"""

import unittest
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from security_utils import (
    encrypt_text, decrypt_text,
    encrypt_file, decrypt_file,
    mask_sensitive_info,
)


class TestEncryptDecrypt(unittest.TestCase):
    def setUp(self):
        self.pwd = "TestPassword123!"
    
    def test_text_roundtrip(self):
        original = "这是一份需要加密的刑事卷宗内容。"
        cipher = encrypt_text(original, self.pwd)
        self.assertNotEqual(cipher, original)
        plain = decrypt_text(cipher, self.pwd)
        self.assertEqual(plain, original)
    
    def test_file_roundtrip(self):
        original = b"\x00\x01\x02 secret binary data"
        with tempfile.NamedTemporaryFile(delete=False) as f_in:
            f_in.write(original)
            in_path = f_in.name
        with tempfile.NamedTemporaryFile(delete=False) as f_out:
            out_path = f_out.name
        
        encrypt_file(in_path, out_path, self.pwd)
        encrypted = Path(out_path).read_bytes()
        self.assertNotEqual(encrypted, original)
        
        with tempfile.NamedTemporaryFile(delete=False) as f_dec:
            dec_path = f_dec.name
        decrypt_file(out_path, dec_path, self.pwd)
        decrypted = Path(dec_path).read_bytes()
        self.assertEqual(decrypted, original)
        
        Path(in_path).unlink()
        Path(out_path).unlink()
        Path(dec_path).unlink()


class TestMaskSensitiveInfo(unittest.TestCase):
    def test_id_card_18(self):
        text = "身份证号：110101199001011234"
        result = mask_sensitive_info(text)
        self.assertIn("110101********1234", result)
        self.assertNotIn("19900101", result)
    
    def test_phone(self):
        text = "联系电话：13800138000"
        result = mask_sensitive_info(text)
        self.assertIn("138****8000", result)
    
    def test_bank_card(self):
        text = "银行卡号：6222021234567890123"
        result = mask_sensitive_info(text)
        self.assertIn("6222***********0123", result)
    
    def test_email(self):
        text = "邮箱：zhangsan@example.com"
        result = mask_sensitive_info(text)
        self.assertIn("zh***@example.com", result)
    
    def test_custom_names(self):
        text = "犯罪嫌疑人张三在案发当日与李四见面。"
        result = mask_sensitive_info(text, custom_names=["张三", "李四"])
        self.assertIn("张*", result)
        self.assertIn("李*", result)
        self.assertNotIn("张三", result)


if __name__ == "__main__":
    unittest.main()
