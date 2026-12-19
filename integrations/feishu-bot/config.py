#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置管理模块
从 .env 文件加载所有敏感配置和环境变量
"""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 飞书自建应用凭证
    feishu_app_id: str = ""
    feishu_app_secret: str = ""
    feishu_verify_token: str = ""
    feishu_encrypt_key: str = ""

    # ngrok 公网地址
    ngrok_url: str = ""

    # Kimi CLI 参数
    kimi_max_steps: int = 20
    kimi_timeout: int = 900

    # 内部常量
    feishu_api_base: str = "https://open.feishu.cn/open-apis"
    feishu_token_url: str = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"

    @property
    def webhook_url(self) -> str:
        """飞书事件订阅配置的完整 webhook 地址"""
        base = self.ngrok_url.rstrip("/")
        return f"{base}/webhook"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
