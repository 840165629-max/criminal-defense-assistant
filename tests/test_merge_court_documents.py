#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
审判阶段材料合并工具单元测试
"""

import unittest
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from word_generator import LegalDocumentGenerator


class TestMergeCourtDocuments(unittest.TestCase):
    def test_merge_with_cover_toc(self):
        gen = LegalDocumentGenerator()
        # 生成两份简单文档用于合并
        with tempfile.TemporaryDirectory() as tmpdir:
            doc1 = Path(tmpdir) / "doc1.docx"
            doc2 = Path(tmpdir) / "doc2.docx"
            out = Path(tmpdir) / "merged.docx"

            gen.generate_document(
                content="# 关于张三涉嫌诈骗罪一案的发问提纲\n\n正文1",
                doc_type="发问提纲",
                output_path=str(doc1),
                suspect_name="张三",
                crime_name="诈骗罪",
                skip_validation=True,
                include_cover_toc=False
            )
            gen.generate_document(
                content="# 关于张三涉嫌诈骗罪一案的质证意见\n\n正文2",
                doc_type="质证意见书",
                output_path=str(doc2),
                suspect_name="张三",
                crime_name="诈骗罪",
                skip_validation=True,
                include_cover_toc=False
            )

            result = gen.merge_trial_documents(
                doc_paths=[str(doc1), str(doc2)],
                output_path=str(out),
                suspect_name="张三",
                crime_name="诈骗罪",
                include_cover_toc=True
            )
            self.assertTrue(Path(result).exists())


if __name__ == "__main__":
    unittest.main()
