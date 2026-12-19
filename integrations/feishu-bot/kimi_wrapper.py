#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Kimi CLI 调用封装（异步版本）
非交互式调用 kimi，触发刑事辩护助手 skill 处理案情
"""

import asyncio
import os
import sys
from pathlib import Path

from config import get_settings

SETTINGS = get_settings()
KIMI_BIN = os.environ.get("KIMI_BIN", "kimi")


async def analyze(prompt: str) -> str:
    """
    调用 kimi CLI 分析案情，返回分析结果文本

    Args:
        prompt: 用户输入的案情文本

    Returns:
        分析结果字符串（已截断）
    """
    if not prompt or not prompt.strip():
        return "❌ 案情内容为空，请输入具体案情。"

    # 在 prompt 前附加触发词，确保刑事辩护助手 skill 被激活
    enhanced_prompt = (
        f"【刑事辩护助手】请对以下刑事案件进行专业分析：\n\n{prompt.strip()}\n\n"
        f"请提供：罪名分析、量刑评估、辩护策略建议。"
    )

    cmd = [
        KIMI_BIN,
        "--prompt", enhanced_prompt,
        "--yolo",
        "--quiet",
        "--max-steps-per-turn", str(SETTINGS.kimi_max_steps),
    ]

    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=str(Path.home()),
        )

        stdout, stderr = await asyncio.wait_for(
            proc.communicate(),
            timeout=SETTINGS.kimi_timeout,
        )

        output = stdout.decode("utf-8", errors="replace")
        stderr_text = stderr.decode("utf-8", errors="replace")

        # 合并 stderr（通常包含进度或调试信息）
        if stderr_text and "To resume this session" not in stderr_text:
            output += "\n" + stderr_text

        # 移除 resume session 提示
        lines = output.split("\n")
        cleaned = []
        for line in lines:
            if "To resume this session" in line:
                continue
            cleaned.append(line)
        output = "\n".join(cleaned).strip()

        if not output:
            return "⚠️ 分析返回为空，请检查 kimi CLI 是否正常工作。"

        return truncate_output(output)

    except asyncio.TimeoutError:
        # 超时后尝试 kill 进程
        try:
            proc.kill()
            await proc.wait()
        except Exception:
            pass
        return (
            "⏱️ 案情分析超时（超过 {} 秒）。\n"
            "案情较复杂，Kimi 仍在后台处理，相关材料可能已生成到桌面。\n"
            "建议：查看桌面最新生成的文件，或稍后重新发送案情获取分析结果。"
        ).format(SETTINGS.kimi_timeout)

    except FileNotFoundError:
        return f"❌ 找不到 kimi 命令：{KIMI_BIN}。请确认 Kimi Code CLI 已正确安装。"

    except Exception as e:
        return f"❌ 调用 Kimi CLI 时发生错误：{type(e).__name__}: {str(e)}"


def truncate_output(text: str, max_length: int = 7900) -> str:
    """
    截断输出文本，避免超过飞书单条消息上限（约8000字）

    Args:
        text: 原始输出文本
        max_length: 最大字符数

    Returns:
        截断后的文本
    """
    if len(text) <= max_length:
        return text

    truncated = text[:max_length]
    # 避免截断在 Markdown 代码块中间
    code_block_count = truncated.count("```")
    if code_block_count % 2 == 1:
        truncated = truncated[: truncated.rfind("```")]

    return truncated + "\n\n...(内容过长已截断，如需完整分析请简化案情或分阶段提问)"


if __name__ == "__main__":
    # 本地测试
    test = asyncio.run(analyze("测试：张三涉嫌诈骗罪，金额10万元，已退赃"))
    print(test)
