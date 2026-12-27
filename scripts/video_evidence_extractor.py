#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
监控视频智能审查工具
读取案件目录中的监控视频，自动：
- 提取关键帧（按时间间隔）
- OCR 识别画面中的时间戳、车牌号
- 生成关键片段 GIF 动图
- 输出带截图的 Word 审查报告
"""

import argparse
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import cv2
import imageio.v3 as iio
import pytesseract
from PIL import Image

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from common import setup_imports
setup_imports()
from word_exporter import save_word_report

try:
    from imageio_ffmpeg import get_ffmpeg_exe
    ffmpeg_exe = get_ffmpeg_exe()
    os.environ["IMAGEIO_FFMPEG_EXE"] = ffmpeg_exe
except Exception:
    ffmpeg_exe = "ffmpeg"

# 支持的视频格式
VIDEO_EXTS = {".mp4", ".avi", ".mov", ".mkv", ".flv", ".wmv", ".m4v", ".3gp"}

# tesseract 路径（如用户通过 homebrew 或其他方式安装在不同位置，可环境变量覆盖）
TESSERACT_CMD = os.environ.get(
    "TESSERACT_CMD", "/Users/hushupeng/.tesseract-local/bin/tesseract"
)
if Path(TESSERACT_CMD).exists():
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD


def _extract_timestamp_from_filename(filename):
    """从文件名中提取可能的时间戳"""
    patterns = [
        r"(\d{4}[-_]?\d{2}[-_]?\d{2})",
        r"(\d{4}\d{2}\d{2})",
        r"(\d{2}[-_]?\d{2}[-_]?\d{2})",
    ]
    for pattern in patterns:
        m = re.search(pattern, filename)
        if m:
            return m.group(1)
    return ""


def _extract_location_from_filename(filename):
    """从文件名中提取可能的地点关键词"""
    location_keywords = [
        "门口", "大厅", "电梯", "楼道", "停车场", "路口", "超市",
        "银行", "ATM", "收银台", "仓库", "办公室", "会议室",
        "前台", "后门", "侧门", "通道", "走廊",
    ]
    for kw in location_keywords:
        if kw in filename:
            return kw
    return ""


def scan_videos(input_dir):
    """扫描目录中的视频文件"""
    input_dir = Path(input_dir).expanduser()
    videos = []
    for f in sorted(input_dir.rglob("*")):
        if f.suffix.lower() in VIDEO_EXTS:
            videos.append({
                "path": str(f),
                "filename": f.name,
                "size_mb": round(f.stat().st_size / (1024 * 1024), 2),
                "timestamp": _extract_timestamp_from_filename(f.name),
                "location": _extract_location_from_filename(f.name),
            })
    return videos


# =============================================================================
# 关键帧提取
# =============================================================================


def extract_keyframes(video_path, output_dir, interval_seconds=5):
    """
    从视频中按固定间隔提取关键帧。
    返回: list of dict [{"time": str, "path": str}]
    """
    video_path = Path(video_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return []

    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration = total_frames / fps if fps > 0 else 0

    frame_interval = max(1, int(fps * interval_seconds))
    results = []
    frame_idx = 0
    success = True

    while success:
        success, frame = cap.read()
        if not success:
            break
        if frame_idx % frame_interval == 0:
            seconds = frame_idx / fps
            time_str = str(timedelta(seconds=int(seconds)))
            out_name = f"{video_path.stem}_frame_{time_str.replace(':', '-')}.jpg"
            out_path = output_dir / out_name
            cv2.imwrite(str(out_path), frame)
            results.append({"time": time_str, "path": str(out_path)})
        frame_idx += 1

    cap.release()
    return results, duration


# =============================================================================
# OCR 识别
# =============================================================================


def ocr_frame(frame_path):
    """对单帧图片进行 OCR，返回识别到的完整文本"""
    try:
        text = pytesseract.image_to_string(str(frame_path), lang="chi_sim+eng")
        return text
    except Exception:
        return ""


def extract_timestamp_from_ocr(text):
    """从 OCR 文本中提取时间戳（日期+时间）"""
    patterns = [
        r"(\d{4}[-/]\d{2}[-/]\d{2}\s+\d{2}:\d{2}:\d{2})",
        r"(\d{4}年\d{2}月\d{2}日\s+\d{2}时\d{2}分\d{2}秒)",
        r"(\d{4}[-/]\d{2}[-/]\d{2}\s+\d{2}:\d{2})",
        r"(\d{2}:\d{2}:\d{2})",
        r"(\d{2}:\d{2})",
    ]
    for pattern in patterns:
        m = re.search(pattern, text)
        if m:
            return m.group(1)
    return ""


def extract_plate_from_ocr(text):
    """从 OCR 文本中提取车牌号（中国大陆蓝牌/绿牌/黄牌等）"""
    # 省份简称 + 字母/数字组合
    provinces = "京津沪渝冀豫云辽黑湘皖鲁新苏浙赣鄂桂甘晋蒙陕吉闽贵粤青藏川宁琼"
    pattern = f"[{provinces}][A-Z][A-HJ-NP-Z0-9]{{4,5}}[A-HJ-NP-Z0-9]"
    m = re.search(pattern, text)
    if m:
        return m.group(0)
    return ""


# =============================================================================
# GIF 生成
# =============================================================================


def generate_gif(frame_paths, output_path, duration=0.5):
    """将关键帧合成为 GIF 动图"""
    if not frame_paths:
        return None
    images = []
    for p in frame_paths:
        try:
            img = Image.open(p)
            # 限制尺寸，避免 GIF 过大
            img.thumbnail((640, 480))
            images.append(img)
        except Exception:
            continue
    if not images:
        return None
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    images[0].save(
        str(output_path),
        save_all=True,
        append_images=images[1:],
        duration=int(duration * 1000),
        loop=0,
    )
    return str(output_path)


# =============================================================================
# 视频处理主逻辑
# =============================================================================


def process_video(video_info, output_base_dir, interval_seconds=5, max_frames_for_gif=20):
    """
    处理单个视频：提取关键帧、OCR、生成 GIF。
    返回 dict 包含所有处理结果。
    """
    video_path = Path(video_info["path"])
    output_dir = Path(output_base_dir) / video_path.stem
    output_dir.mkdir(parents=True, exist_ok=True)

    frames, duration = extract_keyframes(video_path, output_dir, interval_seconds)

    # OCR 每一帧
    ocr_results = []
    for f in frames:
        text = ocr_frame(f["path"])
        ts = extract_timestamp_from_ocr(text)
        plate = extract_plate_from_ocr(text)
        ocr_results.append({
            "time": f["time"],
            "path": f["path"],
            "ocr_text": text.strip().replace("\n", " ")[:200],
            "detected_timestamp": ts,
            "detected_plate": plate,
        })

    # 生成 GIF（限制帧数，避免文件过大）
    gif_path = None
    if len(frames) > 1:
        gif_frames = [f["path"] for f in frames[:max_frames_for_gif]]
        gif_path = output_dir / f"{video_path.stem}_preview.gif"
        generate_gif(gif_frames, str(gif_path), duration=0.5)

    return {
        "filename": video_info["filename"],
        "path": str(video_path),
        "size_mb": video_info["size_mb"],
        "duration": round(duration, 2),
        "frames_count": len(frames),
        "frames": ocr_results,
        "gif_path": str(gif_path) if gif_path and gif_path.exists() else None,
    }


# =============================================================================
# 报告生成
# =============================================================================


def generate_markdown_report(videos_data, output_path, case_title=""):
    """生成监控视频智能审查报告（Markdown）"""
    lines = [
        f"# {case_title or '监控视频证据'}智能审查报告",
        "",
        f"**生成时间**：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"**视频文件数量**：{len(videos_data)} 个",
        "",
        "---",
        "",
    ]

    if not videos_data:
        lines.append("## 未检测到视频文件")
        lines.append("")
        lines.append("> 输入目录中未找到 `.mp4` `.avi` `.mov` `.mkv` 等常见格式的视频文件。")
        lines.append("")
    else:
        lines.append("## 一、视频文件汇总")
        lines.append("")
        lines.append("| 序号 | 文件名 | 时长(s) | 大小(MB) | 关键帧 | GIF |")
        lines.append("|------|--------|---------|----------|--------|-----|")
        for idx, v in enumerate(videos_data, 1):
            gif_flag = "✅" if v.get("gif_path") else "❌"
            lines.append(
                f"| {idx} | {v['filename']} | {v.get('duration', '-')} | "
                f"{v['size_mb']} | {v['frames_count']} | {gif_flag} |"
            )
        lines.append("")

        for idx, v in enumerate(videos_data, 1):
            lines.append(f"## 二.{idx} {v['filename']}")
            lines.append(f"- **文件路径**：`{v['path']}`")
            lines.append(f"- **时长**：{v.get('duration', '-')} 秒")
            lines.append(f"- **大小**：{v['size_mb']} MB")
            lines.append(f"- **提取关键帧数**：{v['frames_count']} 张")
            lines.append("")

            if v.get("gif_path"):
                gif_name = Path(v["gif_path"]).name
                lines.append(f"**预览动图**：")
                lines.append(f"![{v['filename']} 预览]({gif_name})")
                lines.append("")

            lines.append("**关键帧及 OCR 识别结果**：")
            lines.append("")
            lines.append("| 时间点 | 截图 | OCR识别时间戳 | 识别车牌 | OCR原文 |")
            lines.append("|--------|------|---------------|----------|---------|")
            for f in v.get("frames", []):
                frame_name = Path(f["path"]).name
                ts = f.get("detected_timestamp") or "未识别"
                plate = f.get("detected_plate") or "未识别"
                ocr_text = (f.get("ocr_text") or "")[:30].replace("|", "｜")
                lines.append(
                    f"| {f['time']} | ![frame]({frame_name}) | {ts} | {plate} | {ocr_text} |"
                )
            lines.append("")

            lines.append("**审查要点勾选**：")
            lines.append("- [ ] 视频时间戳是否与案发时间吻合")
            lines.append("- [ ] 画面是否完整、连续，有无剪辑、黑屏、跳帧")
            lines.append("- [ ] 视频中当事人身份是否可辨认")
            lines.append("- [ ] 监控角度是否存在盲区或遮挡")
            lines.append("- [ ] 视频原始载体是否封存完整")
            lines.append("- [ ] 提取程序是否有见证人签字、扣押清单")
            lines.append("- [ ] 视频格式转换是否影响画质或时间轴")
            lines.append("")
            lines.append("**质证意见草稿**：")
            lines.append("> （在此处填写针对该段视频的质证意见）")
            lines.append("")
            lines.append("---")
            lines.append("")

    lines.extend([
        "## 三、通用审查要点提示",
        "",
        "1. **原始载体**：要求公诉方出示监控设备的原始存储介质或提取日志。",
        "2. **时间校准**：监控设备的时间可能与北京时间存在偏差，需核对设备校准记录。",
        "3. **画面完整性**：注意视频是否有被删节、覆盖、转码导致的帧丢失。",
        "4. **OCR 识别局限性**：画面中的时间戳/车牌号 OCR 结果仅供参考，务必人工复核。",
        "5. **合法性**：监控的安装位置、拍摄范围是否合法，取证过程是否有合法手续。",
        "",
        "---",
        "> **说明**：本报告由AI自动生成，关键帧提取、OCR识别结果仅供参考，请以人工核对为准。",
    ])

    content = "\n".join(lines)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text(content, encoding="utf-8")
    print(f"✅ 监控视频智能审查报告已保存: {output_path}")
    return content


def _copy_media_to_output(videos_data, output_dir):
    """将所有生成的图片/GIF复制到输出目录同级，确保 Word 能嵌入"""
    output_dir = Path(output_dir)
    copied = []
    for v in videos_data:
        for f in v.get("frames", []):
            src = Path(f["path"])
            dest = output_dir / src.name
            if src.exists() and (not dest.exists() or dest.stat().st_size != src.stat().st_size):
                shutil.copy2(src, dest)
            copied.append(str(dest))
        if v.get("gif_path"):
            src = Path(v["gif_path"])
            dest = output_dir / src.name
            if src.exists() and (not dest.exists() or dest.stat().st_size != src.stat().st_size):
                shutil.copy2(src, dest)
            copied.append(str(dest))
    return copied


def main():
    parser = argparse.ArgumentParser(description="监控视频智能审查工具")
    parser.add_argument("input", help="输入案件目录（包含监控视频）")
    parser.add_argument("-o", "--output", help="输出 Word 报告路径")
    parser.add_argument("--title", help="案件标题")
    parser.add_argument(
        "--interval", type=int, default=5,
        help="关键帧提取间隔（秒，默认5）"
    )
    parser.add_argument(
        "--max-gif-frames", type=int, default=20,
        help="GIF最大帧数（默认20）"
    )
    args = parser.parse_args()

    input_dir = Path(args.input).expanduser()
    output_path = Path(args.output) if args.output else input_dir / "监控视频智能审查报告.docx"
    case_title = args.title or ""

    # 临时工作目录（提取关键帧和 GIF）
    temp_dir = Path(tempfile.gettempdir()) / "video_evidence" / datetime.now().strftime("%Y%m%d%H%M%S")
    temp_dir.mkdir(parents=True, exist_ok=True)

    print("正在扫描视频文件...")
    videos = scan_videos(input_dir)
    print(f"发现 {len(videos)} 个视频文件")

    videos_data = []
    for v in videos:
        print(f"处理中: {v['filename']} ...")
        data = process_video(v, temp_dir, args.interval, args.max_gif_frames)
        videos_data.append(data)
        print(f"  -> 提取 {data['frames_count']} 帧, 时长 {data.get('duration', '-')}s")

    # 复制媒体文件到输出目录
    _copy_media_to_output(videos_data, output_path.parent)

    md_output = output_path.with_suffix(".md")
    md_content = generate_markdown_report(videos_data, str(md_output), case_title)
    word_output = save_word_report(md_content, str(output_path))

    print(f"\n审查报告生成完成：")
    print(f"  Markdown：{md_output}")
    print(f"  Word：{word_output}")
    print(f"  视频文件：{len(videos_data)} 个")
    total_frames = sum(v["frames_count"] for v in videos_data)
    print(f"  提取关键帧：{total_frames} 张")


if __name__ == "__main__":
    main()
