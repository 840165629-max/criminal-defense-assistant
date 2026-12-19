#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据安全工具箱
提供本地 AES 对称加密/解密（Fernet）与敏感信息自动脱敏功能。
用于刑事卷宗数据的本地保护和生成脱敏版讨论稿。
"""

import argparse
import base64
import hashlib
import os
import re
import sys
from pathlib import Path

try:
    from cryptography.fernet import Fernet, InvalidToken
    HAS_CRYPTO = True
except ImportError:
    HAS_CRYPTO = False
    print("警告: cryptography 库未安装，加密功能不可用。请执行: pip3 install cryptography")


# =============================================================================
# 密钥派生
# =============================================================================

def derive_key(password: str, salt: bytes = None) -> tuple:
    """
    使用 PBKDF2-HMAC-SHA256 从密码派生 Fernet 密钥。
    返回 (key_base64, salt)。
    """
    if not HAS_CRYPTO:
        raise RuntimeError("cryptography 库未安装")
    if salt is None:
        salt = os.urandom(16)
    # Fernet 需要 32 字节密钥，base64 编码后 44 字节
    key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 480000, dklen=32)
    key_b64 = base64.urlsafe_b64encode(key)
    return key_b64, salt


def _build_fernet(password: str, salt: bytes):
    key, _ = derive_key(password, salt)
    return Fernet(key)


# =============================================================================
# 文本/文件加密解密
# =============================================================================

def encrypt_text(plain_text: str, password: str) -> str:
    """加密文本，返回 base64 字符串（前24字节为 salt）"""
    if not HAS_CRYPTO:
        raise RuntimeError("cryptography 库未安装")
    salt = os.urandom(16)
    f = _build_fernet(password, salt)
    token = f.encrypt(plain_text.encode("utf-8"))
    # 格式：salt(16字节) + token
    combined = salt + token
    return base64.urlsafe_b64encode(combined).decode("ascii")


def decrypt_text(cipher_text: str, password: str) -> str:
    """解密文本"""
    if not HAS_CRYPTO:
        raise RuntimeError("cryptography 库未安装")
    combined = base64.urlsafe_b64decode(cipher_text.encode("ascii"))
    salt = combined[:16]
    token = combined[16:]
    f = _build_fernet(password, salt)
    return f.decrypt(token).decode("utf-8")


def encrypt_file(input_path, output_path, password: str):
    """加密文件"""
    if not HAS_CRYPTO:
        raise RuntimeError("cryptography 库未安装")
    data = Path(input_path).read_bytes()
    salt = os.urandom(16)
    f = _build_fernet(password, salt)
    token = f.encrypt(data)
    combined = salt + token
    Path(output_path).write_bytes(combined)


def decrypt_file(input_path, output_path, password: str):
    """解密文件"""
    if not HAS_CRYPTO:
        raise RuntimeError("cryptography 库未安装")
    combined = Path(input_path).read_bytes()
    salt = combined[:16]
    token = combined[16:]
    f = _build_fernet(password, salt)
    plain = f.decrypt(token)
    Path(output_path).write_bytes(plain)


# =============================================================================
# 敏感信息脱敏
# =============================================================================

def _mask_id_card(match):
    s = match.group(0)
    if len(s) == 15:
        return s[:3] + "*********" + s[12:]
    return s[:6] + "********" + s[14:]


def _mask_phone(match):
    s = match.group(0)
    return s[:3] + "****" + s[7:]


def _mask_bank_card(match):
    s = match.group(0)
    if len(s) <= 8:
        return s
    return s[:4] + "*" * (len(s) - 8) + s[-4:]


# 执业律师敏感信息（常量，用于默认脱敏）
LAWYER_MOBILE = os.environ.get("LAWYER_MOBILE", "")
LAWYER_LICENSE = os.environ.get("LAWYER_LICENSE", "")


def mask_sensitive_info(text: str, custom_names: list = None) -> str:
    """
    自动脱敏常见敏感信息：身份证号、手机号、银行卡号、邮箱、执业证号。
    可选传入 custom_names 列表，对指定姓名进行脱敏。
    """
    # 身份证号（18位或15位）
    text = re.sub(r"(?<![0-9])\d{17}[\dXx](?![0-9])", _mask_id_card, text)
    text = re.sub(r"(?<![0-9])\d{15}(?![0-9])", _mask_id_card, text)
    
    # 手机号（含律师本人手机号）
    text = re.sub(r"(?<![0-9])1[3-9]\d{9}(?![0-9])", _mask_phone, text)
    
    # 律师执业证号
    if LAWYER_LICENSE:
        text = text.replace(LAWYER_LICENSE, LAWYER_LICENSE[:4] + "****" + LAWYER_LICENSE[-4:])
    if LAWYER_MOBILE:
        text = text.replace(LAWYER_MOBILE, _mask_phone(LAWYER_MOBILE))
    
    # 银行卡号（16-19位连续数字）
    text = re.sub(r"(?<![0-9])\d{16,19}(?![0-9])", _mask_bank_card, text)
    
    # 邮箱
    def _mask_email(m):
        local = m.group(1)
        domain = m.group(2)
        if len(local) <= 2:
            return local[0] + "***@" + domain
        return local[:2] + "***@" + domain
    text = re.sub(r"([a-zA-Z0-9._%+-]+)@([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})", _mask_email, text)
    
    # 自定义姓名脱敏
    if custom_names:
        for name in sorted(custom_names, key=len, reverse=True):
            if not name or len(name) < 2:
                continue
            # 显式指定姓名脱敏：要求前面不是字母/数字/下划线（避免英文子串误替换）
            pattern = r"(?<![a-zA-Z0-9_])" + re.escape(name)
            masked = name[0] + "*" * (len(name) - 1)
            # 从后往前替换，避免索引偏移
            for m in list(re.finditer(pattern, text))[::-1]:
                start, end = m.span()
                text = text[:start] + masked + text[end:]
    
    return text


def mask_names_in_text(text: str, names: list) -> str:
    """显式指定姓名列表进行脱敏"""
    return mask_sensitive_info(text, custom_names=names)


# =============================================================================
# CLI
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="数据安全工具箱")
    sub = parser.add_subparsers(dest="cmd")
    
    enc = sub.add_parser("encrypt", help="加密文件")
    enc.add_argument("input", help="输入文件路径")
    enc.add_argument("-o", "--output", required=True, help="输出加密文件路径")
    enc.add_argument("-p", "--password", required=True, help="加密密码")
    
    dec = sub.add_parser("decrypt", help="解密文件")
    dec.add_argument("input", help="输入加密文件路径")
    dec.add_argument("-o", "--output", required=True, help="输出解密文件路径")
    dec.add_argument("-p", "--password", required=True, help="解密密码")
    
    mask = sub.add_parser("mask", help="脱敏文本文件")
    mask.add_argument("input", help="输入文本文件路径")
    mask.add_argument("-o", "--output", required=True, help="输出脱敏文件路径")
    mask.add_argument("--names", help="需要脱敏的姓名列表，逗号分隔")
    
    args = parser.parse_args()
    
    if args.cmd == "encrypt":
        encrypt_file(args.input, args.output, args.password)
        print(f"加密完成：{args.output}")
    elif args.cmd == "decrypt":
        decrypt_file(args.input, args.output, args.password)
        print(f"解密完成：{args.output}")
    elif args.cmd == "mask":
        text = Path(args.input).read_text(encoding="utf-8")
        names = [n.strip() for n in args.names.split(",")] if args.names else None
        masked = mask_sensitive_info(text, custom_names=names)
        Path(args.output).write_text(masked, encoding="utf-8")
        print(f"脱敏完成：{args.output}")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
