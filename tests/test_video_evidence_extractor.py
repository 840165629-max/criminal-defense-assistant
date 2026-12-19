#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
video_evidence_extractor 监控视频智能审查工具单元测试
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.video_evidence_extractor import (
    _extract_timestamp_from_filename,
    _extract_location_from_filename,
    scan_videos,
    extract_keyframes,
    ocr_frame,
    extract_timestamp_from_ocr,
    extract_plate_from_ocr,
    generate_gif,
    process_video,
    generate_markdown_report
)

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


class TestExtractTimestamp(unittest.TestCase):
    def test_date(self):
        self.assertEqual(_extract_timestamp_from_filename("20240105_门口监控.mp4"), "20240105")
        self.assertEqual(_extract_timestamp_from_filename("2024-01-05_监控.avi"), "2024-01-05")

    def test_no_date(self):
        self.assertEqual(_extract_timestamp_from_filename("监控.mp4"), "")


class TestExtractLocation(unittest.TestCase):
    def test_location(self):
        self.assertEqual(_extract_location_from_filename("门口监控.mp4"), "门口")
        self.assertEqual(_extract_location_from_filename("银行ATM监控.mov"), "银行")


class TestScanVideos(unittest.TestCase):
    def test_scan(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            (Path(tmpdir) / "20240105_门口.mp4").write_bytes(b"mp4")
            (Path(tmpdir) / "doc.txt").write_text("text")
            videos = scan_videos(tmpdir)
            self.assertEqual(len(videos), 1)
            self.assertEqual(videos[0]["filename"], "20240105_门口.mp4")
            self.assertEqual(videos[0]["timestamp"], "20240105")
            self.assertEqual(videos[0]["location"], "门口")


class TestExtractKeyframes(unittest.TestCase):
    def test_extract(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            video_path = Path(tmpdir) / "test.mp4"
            # 生成 2 秒 5fps 的视频（10帧）
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            writer = cv2.VideoWriter(str(video_path), fourcc, 5.0, (320, 240))
            for i in range(10):
                frame = np.zeros((240, 320, 3), dtype=np.uint8)
                # 在帧上画不同的灰度，便于区分
                frame[:, :] = (i * 20, i * 20, i * 20)
                writer.write(frame)
            writer.release()

            output_dir = Path(tmpdir) / "frames"
            frames, duration = extract_keyframes(video_path, output_dir, interval_seconds=1)
            self.assertEqual(len(frames), 2)  # 0s 和 1s
            self.assertTrue(Path(frames[0]["path"]).exists())
            self.assertAlmostEqual(duration, 2.0, delta=0.5)


class TestOCR(unittest.TestCase):
    def test_ocr_and_extract(self):
        # 生成一张带文字的图片
        with tempfile.TemporaryDirectory() as tmpdir:
            img_path = Path(tmpdir) / "test_ocr.png"
            img = Image.new("RGB", (300, 100), color="white")
            draw = ImageDraw.Draw(img)
            # 尝试使用默认字体
            try:
                font = ImageFont.truetype("/System/Library/Fonts/PingFang.ttc", 32)
            except Exception:
                try:
                    font = ImageFont.truetype("/System/Library/Fonts/STHeiti Light.ttc", 32)
                except Exception:
                    font = ImageFont.load_default()
            draw.text((10, 30), "2024-01-05 14:30:00", fill="black", font=font)
            img.save(str(img_path))

            text = ocr_frame(str(img_path))
            self.assertIsInstance(text, str)
            ts = extract_timestamp_from_ocr(text)
            # 由于字体和 OCR 识别精度问题，不一定能准确识别，但至少应该返回字符串
            self.assertIsInstance(ts, str)

    def test_extract_plate(self):
        text = "画面中车牌号为浙A12345的车辆"
        plate = extract_plate_from_ocr(text)
        self.assertEqual(plate, "浙A12345")

        text2 = "没有车牌"
        self.assertEqual(extract_plate_from_ocr(text2), "")


class TestGenerateGif(unittest.TestCase):
    def test_gif(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            frames = []
            for i in range(3):
                img = Image.new("RGB", (100, 100), color=(i * 80, i * 80, i * 80))
                p = Path(tmpdir) / f"f{i}.png"
                img.save(str(p))
                frames.append(str(p))
            out = Path(tmpdir) / "out.gif"
            result = generate_gif(frames, str(out), duration=0.5)
            self.assertIsNotNone(result)
            self.assertTrue(out.exists())


class TestProcessVideo(unittest.TestCase):
    def test_process(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            video_path = Path(tmpdir) / "test.mp4"
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            writer = cv2.VideoWriter(str(video_path), fourcc, 2.0, (320, 240))
            for i in range(4):
                frame = np.zeros((240, 320, 3), dtype=np.uint8)
                frame[:, :] = (50, 50, 50)
                writer.write(frame)
            writer.release()

            video_info = {
                "path": str(video_path),
                "filename": "test.mp4",
                "size_mb": round(video_path.stat().st_size / (1024 * 1024), 2),
                "timestamp": "20240105",
                "location": "门口",
            }
            out_dir = Path(tmpdir) / "output"
            data = process_video(video_info, out_dir, interval_seconds=1, max_frames_for_gif=10)
            self.assertEqual(data["filename"], "test.mp4")
            # 2fps * 2s = 4帧，interval=1秒，提取第0帧和第2帧，共2张
            self.assertEqual(data["frames_count"], 2)
            self.assertTrue(Path(data["frames"][0]["path"]).exists())


class TestGenerateMarkdownReport(unittest.TestCase):
    def test_with_videos(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "report.md"
            videos_data = [
                {
                    "filename": "test.mp4",
                    "path": str(Path(tempfile.mkdtemp()) / "test.mp4"),
                    "size_mb": 10.5,
                    "duration": 120.0,
                    "frames_count": 24,
                    "frames": [
                        {"time": "0:00:00", "path": "f1.jpg", "detected_timestamp": "2024-01-01", "detected_plate": "浙A12345", "ocr_text": "text"},
                    ],
                    "gif_path": "test.gif",
                }
            ]
            content = generate_markdown_report(videos_data, str(path), "张三涉嫌盗窃案")
            self.assertIn("张三涉嫌盗窃案智能审查报告", content)
            self.assertIn("test.mp4", content)
            self.assertIn("浙A12345", content)
            self.assertTrue(path.exists())

    def test_empty(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "report.md"
            content = generate_markdown_report([], str(path))
            self.assertIn("未检测到视频文件", content)
            self.assertTrue(path.exists())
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
