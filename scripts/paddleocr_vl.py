#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PaddleOCR-VL 云端OCR识别脚本
调用 AI Studio 托管的 PaddleOCR-VL 大模型 API，对案卷扫描件（PDF/图片，本地文件或文件URL）
进行版面分析级OCR识别，输出 Markdown 文本（按页拆分 + 全文合并）及版面图片。

适用场景：扫描质量差、复杂版面（多栏/表格/印章）、手写体等本地 pytesseract 识别效果不佳的
阅卷材料。本地轻量OCR请使用 ocr_evidence_extractor.py。

用法:
  python3 scripts/paddleocr_vl.py <本地文件路径或文件URL> [-o 输出目录] [选项]

示例:
  python3 scripts/paddleocr_vl.py ~/Desktop/case/卷宗扫描件.pdf -o ~/Desktop/case/ocr结果
  python3 scripts/paddleocr_vl.py "https://example.com/scan.pdf" --doc-unwarping

Token 读取优先级: 环境变量 PADDLEOCR_VL_TOKEN > 命令行 --token > config/search_config.json 的
paddleocr_vl_token 字段。
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

try:
    import requests
except ImportError:
    print("缺少依赖: requests。请执行: pip3 install requests")
    sys.exit(1)

JOB_URL = "https://paddleocr.aistudio-app.com/api/v2/ocr/jobs"
DEFAULT_MODEL = "PaddleOCR-VL-1.6"
ENV_TOKEN_NAME = "PADDLEOCR_VL_TOKEN"
CONFIG_TOKEN_KEY = "paddleocr_vl_token"


def get_skill_path():
    """返回 skill 根目录（以脚本实际所在位置为准）"""
    return Path(__file__).resolve().parent.parent


def resolve_token(cli_token=None):
    """按优先级解析 API Token: 环境变量 > 命令行 > 配置文件"""
    token = os.environ.get(ENV_TOKEN_NAME) or cli_token
    if token:
        return token
    config_path = get_skill_path() / "config" / "search_config.json"
    if config_path.exists():
        try:
            cfg = json.loads(config_path.read_text(encoding="utf-8"))
            token = cfg.get(CONFIG_TOKEN_KEY)
            if token:
                return token
        except (json.JSONDecodeError, OSError):
            pass
    print(f"错误: 未找到 PaddleOCR-VL Token。请通过环境变量 {ENV_TOKEN_NAME}、"
          f"命令行 --token，或在 {config_path} 中配置 {CONFIG_TOKEN_KEY} 后使用。")
    sys.exit(1)


def submit_job(file_path, model, optional_payload, token):
    """提交OCR任务，返回 jobId"""
    headers = {"Authorization": f"bearer {token}"}
    print(f"正在提交识别任务: {file_path}")

    if file_path.startswith("http"):
        headers["Content-Type"] = "application/json"
        payload = {
            "fileUrl": file_path,
            "model": model,
            "optionalPayload": optional_payload,
        }
        resp = requests.post(JOB_URL, json=payload, headers=headers, timeout=60)
    else:
        if not os.path.exists(file_path):
            print(f"错误: 文件不存在: {file_path}")
            sys.exit(1)
        data = {
            "model": model,
            "optionalPayload": json.dumps(optional_payload),
        }
        with open(file_path, "rb") as f:
            resp = requests.post(JOB_URL, headers=headers, data=data,
                                 files={"file": f}, timeout=300)

    if resp.status_code != 200:
        print(f"错误: 任务提交失败，HTTP {resp.status_code}: {resp.text}")
        sys.exit(1)

    job_id = resp.json()["data"]["jobId"]
    print(f"任务提交成功，job id: {job_id}")
    return job_id


def poll_job(job_id, token, poll_interval, timeout):
    """轮询任务直至完成，返回结果 jsonl 的 URL"""
    headers = {"Authorization": f"bearer {token}"}
    deadline = time.time() + timeout
    print("开始轮询识别结果...")

    while True:
        if time.time() > deadline:
            print(f"错误: 等待超时（{timeout} 秒），任务仍未完成，请稍后重试")
            sys.exit(1)

        resp = requests.get(f"{JOB_URL}/{job_id}", headers=headers, timeout=60)
        if resp.status_code != 200:
            print(f"错误: 查询任务状态失败，HTTP {resp.status_code}: {resp.text}")
            sys.exit(1)

        data = resp.json()["data"]
        state = data.get("state")

        if state == "pending":
            print("任务状态: pending（排队中）")
        elif state == "running":
            progress = data.get("extractProgress") or {}
            total = progress.get("totalPages")
            done = progress.get("extractedPages")
            if total is not None:
                print(f"任务状态: running，页码进度 {done}/{total}")
            else:
                print("任务状态: running（识别中）")
        elif state == "done":
            progress = data.get("extractProgress") or {}
            print(f"识别完成，共提取 {progress.get('extractedPages', '?')} 页，"
                  f"开始时间 {progress.get('startTime')}，结束时间 {progress.get('endTime')}")
            return data["resultUrl"]["jsonUrl"]
        elif state == "failed":
            print(f"错误: 任务失败，原因: {data.get('errorMsg', '未知原因')}")
            sys.exit(1)
        else:
            print(f"警告: 未知任务状态: {state}，继续等待")

        time.sleep(poll_interval)


def save_results(jsonl_url, output_dir):
    """下载识别结果并按页保存 Markdown 与图片，同时输出全文合并文件"""
    resp = requests.get(jsonl_url, timeout=300)
    resp.raise_for_status()

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    lines = resp.text.strip().split("\n")
    page_num = 0
    full_text_parts = []

    for line in lines:
        line = line.strip()
        if not line:
            continue
        result = json.loads(line)["result"]
        for res in result.get("layoutParsingResults", []):
            md_text = res["markdown"]["text"]
            md_filename = output_dir / f"doc_{page_num}.md"
            md_filename.write_text(md_text, encoding="utf-8")
            print(f"Markdown 已保存: {md_filename}")
            full_text_parts.append(md_text)

            for img_path, img_url in res["markdown"].get("images", {}).items():
                full_img_path = output_dir / img_path
                full_img_path.parent.mkdir(parents=True, exist_ok=True)
                img_resp = requests.get(img_url, timeout=120)
                img_resp.raise_for_status()
                full_img_path.write_bytes(img_resp.content)
                print(f"图片已保存: {full_img_path}")

            for img_name, img_url in res.get("outputImages", {}).items():
                img_resp = requests.get(img_url, timeout=120)
                if img_resp.status_code == 200:
                    img_file = output_dir / f"{img_name}_{page_num}.jpg"
                    img_file.write_bytes(img_resp.content)
                    print(f"图片已保存: {img_file}")
                else:
                    print(f"图片下载失败（HTTP {img_resp.status_code}）: {img_url}")
            page_num += 1

    if full_text_parts:
        full_file = output_dir / "全文.md"
        full_file.write_text("\n\n".join(full_text_parts), encoding="utf-8")
        print(f"全文合并文档已保存: {full_file}")

    print(f"\n识别完成，共 {page_num} 页，输出目录: {output_dir.resolve()}")


def main():
    parser = argparse.ArgumentParser(description="PaddleOCR-VL 云端OCR识别（案卷扫描件版面分析）")
    parser.add_argument("file", help="本地文件路径或文件URL（PDF/JPG/PNG等）")
    parser.add_argument("-o", "--output-dir", default="paddleocr_output",
                        help="输出目录（默认: paddleocr_output）")
    parser.add_argument("--token", default=None, help="API Token（默认读取环境变量或配置文件）")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"模型名称（默认: {DEFAULT_MODEL}）")
    parser.add_argument("--doc-orientation-classify", action="store_true",
                        help="启用文档方向分类（默认关闭）")
    parser.add_argument("--doc-unwarping", action="store_true",
                        help="启用文档去扭曲矫正（拍摄倾斜/曲面文档建议开启）")
    parser.add_argument("--chart-recognition", action="store_true",
                        help="启用图表识别（默认关闭）")
    parser.add_argument("--poll-interval", type=int, default=5, help="轮询间隔秒数（默认: 5）")
    parser.add_argument("--timeout", type=int, default=1800, help="任务超时秒数（默认: 1800）")
    args = parser.parse_args()

    token = resolve_token(args.token)

    optional_payload = {
        "useDocOrientationClassify": args.doc_orientation_classify,
        "useDocUnwarping": args.doc_unwarping,
        "useChartRecognition": args.chart_recognition,
    }

    job_id = submit_job(args.file, args.model, optional_payload, token)
    jsonl_url = poll_job(job_id, token, args.poll_interval, args.timeout)
    save_results(jsonl_url, args.output_dir)


if __name__ == "__main__":
    try:
        main()
    except requests.RequestException as e:
        print(f"错误: 网络请求失败: {e}")
        sys.exit(1)
    except (KeyError, json.JSONDecodeError) as e:
        print(f"错误: 服务返回格式异常: {e}")
        sys.exit(1)
