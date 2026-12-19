#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
飞书自建应用 × Kimi Code CLI × 刑事辩护助手
FastAPI 主服务

运行方式：
    python server.py
或：
    uvicorn server:app --host 0.0.0.0 --port 8000 --reload
"""

import asyncio
import json
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse

from config import get_settings
from feishu_client import send_text, send_processing_notice
from kimi_wrapper import analyze

SETTINGS = get_settings()

# 用户级别的串行锁，防止同一用户并发触发多个 kimi 实例
user_locks: dict[str, asyncio.Lock] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    print("=" * 50)
    print("🚀 飞书 × Kimi 刑事辩护助手服务已启动")
    print(f"   Webhook 地址: {SETTINGS.webhook_url}")
    print(f"   Kimi 最大步数: {SETTINGS.kimi_max_steps}")
    print(f"   Kimi 超时: {SETTINGS.kimi_timeout}s")
    print("=" * 50)
    yield
    print("\n👋 服务已关闭")


app = FastAPI(title="Feishu-Kimi-CriminalDefense", lifespan=lifespan)


@app.post("/webhook")
async def webhook(request: Request):
    """
    接收飞书事件推送

    飞书事件订阅配置地址: {NGROK_URL}/webhook
    """
    body = await request.body()
    data: dict = json.loads(body)

    # 1. 处理首次配置时的 challenge 验证
    if data.get("type") == "url_verification":
        challenge = data.get("challenge", "")
        print(f"🔐 收到飞书 challenge 验证: {challenge[:20]}...")
        return JSONResponse(content={"challenge": challenge})

    # 2. 只处理消息接收事件
    event_type = data.get("header", {}).get("event_type", "")
    if event_type != "im.message.receive_v1":
        return JSONResponse(content={"status": "ignored"})

    event = data.get("event", {})
    message = event.get("message", {})

    # 提取消息类型和发送者
    msg_type = message.get("message_type", "")
    sender = event.get("sender", {}).get("sender_id", {}).get("open_id", "")
    chat_type = event.get("message", {}).get("chat_type", "")

    # 只处理单聊文本消息
    if chat_type != "p2p":
        print(f"📝 忽略非单聊消息 (chat_type={chat_type})")
        return JSONResponse(content={"status": "ignored"})

    if msg_type != "text":
        print(f"📝 忽略非文本消息 (msg_type={msg_type})")
        await send_text(sender, "⚠️ 目前仅支持文本案情输入，请发送文字消息。")
        return JSONResponse(content={"status": "ignored"})

    # 提取文本内容
    content_json = message.get("content", "{}")
    try:
        content = json.loads(content_json)
        text = content.get("text", "").strip()
    except json.JSONDecodeError:
        text = ""

    if not text:
        await send_text(sender, "⚠️ 收到空消息，请发送具体的案情描述。")
        return JSONResponse(content={"status": "ok"})

    print(f"📨 收到来自 {sender[:16]}... 的消息: {text[:80]}...")

    # 3. 立即返回 200，避免飞书超时；后续处理放入后台任务
    asyncio.create_task(process_message(sender, text))
    return JSONResponse(content={"status": "ok"})


async def process_message(open_id: str, text: str):
    """
    异步处理用户消息
    使用锁确保同一用户串行处理
    """
    lock = user_locks.setdefault(open_id, asyncio.Lock())

    async with lock:
        try:
            # 发送"处理中"提示
            await send_processing_notice(open_id)

            # 调用 kimi CLI 分析
            print(f"🤖 正在调用 Kimi 分析案情: {text[:60]}...")
            result = await analyze(text)
            print(f"✅ 分析完成，返回长度: {len(result)} 字符")

            # 发送结果
            await send_text(open_id, result)

        except Exception as e:
            print(f"❌ 处理消息时出错: {type(e).__name__}: {e}")
            await send_text(
                open_id,
                f"❌ 处理案情时发生错误，请稍后重试。\n错误信息：{type(e).__name__}",
            )


@app.get("/health")
async def health():
    """健康检查接口"""
    return {"status": "ok", "service": "feishu-kimi-criminal-defense"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "server:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
    )
