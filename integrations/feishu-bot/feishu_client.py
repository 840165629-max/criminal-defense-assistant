#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
飞书 OpenAPI 封装
- 获取 tenant_access_token（带缓存和自动刷新）
- 发送单聊文本消息
"""

import json
import time
from typing import Optional

import aiohttp

from config import get_settings

SETTINGS = get_settings()

# 内存缓存
cache: dict = {
    "token": "",
    "expire_at": 0.0,
}


async def get_tenant_access_token(force_refresh: bool = False) -> str:
    """
    获取飞书 tenant_access_token
    缓存 7000 秒（token 有效期 7200 秒，提前 200 秒刷新）
    """
    global cache

    if not force_refresh and cache["token"] and time.time() < cache["expire_at"]:
        return cache["token"]

    timeout = aiohttp.ClientTimeout(total=10)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(
            SETTINGS.feishu_token_url,
            json={
                "app_id": SETTINGS.feishu_app_id,
                "app_secret": SETTINGS.feishu_app_secret,
            },
        ) as resp:
            data = await resp.json()

    if data.get("code") != 0:
        raise RuntimeError(f"获取飞书 token 失败: {data}")

    token = data["tenant_access_token"]
    expire = data.get("expire", 7200)

    cache["token"] = token
    cache["expire_at"] = time.time() + min(expire, 7000)
    return token


async def send_text(
    receive_id: str,
    text: str,
    retry: int = 2,
) -> dict:
    """
    向指定用户发送单聊文本消息

    Args:
        receive_id: 用户的 open_id
        text: 消息文本内容
        retry: 失败重试次数

    Returns:
        飞书 API 返回的 JSON
    """
    token = await get_tenant_access_token()
    url = f"{SETTINGS.feishu_api_base}/im/v1/messages?receive_id_type=open_id"

    payload = {
        "receive_id": receive_id,
        "msg_type": "text",
        "content": json.dumps({"text": text}),
    }

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8",
    }

    last_error = None
    timeout = aiohttp.ClientTimeout(total=30)
    for attempt in range(retry + 1):
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(url, json=payload, headers=headers) as resp:
                data = await resp.json()

        code = data.get("code", -1)

        # token 过期，刷新后重试
        if code == 99991663 or code == 99991661:
            token = await get_tenant_access_token(force_refresh=True)
            headers["Authorization"] = f"Bearer {token}"
            continue

        # 成功
        if code == 0:
            return data

        last_error = data

    raise RuntimeError(f"发送飞书消息失败（重试 {retry} 次）: {last_error}")


async def send_processing_notice(receive_id: str) -> None:
    """发送"正在处理中"的提示消息"""
    await send_text(
        receive_id,
        "📩 收到案情，正在调用刑事辩护助手分析中，请稍候...\n\n"
        "⏱️ 复杂案情可能需要 30-60 秒，请勿重复发送。",
    )
