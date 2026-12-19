#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
法官画像系统（外接数据库版）
使用 SQLite 持久化法官及案件数据，支持批量导入裁判文书、
持续积累画像维度、生成《法官画像与庭审应对策略报告》。

用法示例：
  # 初始化数据库
  python scripts/judge_profile_builder.py init

  # 导入裁判文书（自动关联法官）
  python scripts/judge_profile_builder.py import --dir ~/裁判文书/张三/ --judge 张三 --court 杭州中院

  # 生成画像报告
  python scripts/judge_profile_builder.py report --judge 张三 -o ~/报告/张三法官画像.docx
"""

import argparse
import json
import re
import sqlite3
import sys
import zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from common import setup_imports
setup_imports()
from word_exporter import save_word_report

# 默认数据库路径
DEFAULT_DB_PATH = Path.home() / ".cache" / "criminal-defense-assistant" / "judge_profiles.db"


def _extract_text_from_docx(file_path):
    """从 .docx 提取纯文本"""
    texts = []
    try:
        with zipfile.ZipFile(file_path, "r") as zf:
            if "word/document.xml" not in zf.namelist():
                return ""
            xml = zf.read("word/document.xml")
            root = __import__("xml.etree.ElementTree", fromlist=["ET"]).ET.fromstring(xml)
            for t in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"):
                if t.text:
                    texts.append(t.text)
    except Exception:
        return ""
    return "".join(texts)


def _extract_text_from_file(file_path):
    """根据文件类型提取文本"""
    path = Path(file_path)
    suffix = path.suffix.lower()
    try:
        if suffix == ".docx":
            return _extract_text_from_docx(path)
        elif suffix in (".md", ".txt"):
            return path.read_text(encoding="utf-8")
        elif suffix == ".json":
            return json.dumps(json.loads(path.read_text(encoding="utf-8")), ensure_ascii=False)
    except Exception:
        return ""
    return ""


# =============================================================================
# 数据库操作
# =============================================================================


def get_db_path(args_path=None):
    return Path(args_path) if args_path else DEFAULT_DB_PATH


def ensure_db(db_path=None):
    """初始化数据库表结构"""
    db_path = get_db_path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS judges (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            court TEXT,
            title TEXT,
            notes TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS cases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            judge_id INTEGER NOT NULL,
            case_no TEXT,
            case_type TEXT,
            crime TEXT,
            outcome TEXT,
            sentence_info TEXT,
            defense_adoption TEXT,
            evidence_attitudes TEXT,
            trial_styles TEXT,
            text_snippet TEXT,
            file_path TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (judge_id) REFERENCES judges(id) ON DELETE CASCADE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS judge_profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            judge_id INTEGER NOT NULL,
            profile_json TEXT NOT NULL,
            generated_at TEXT NOT NULL,
            FOREIGN KEY (judge_id) REFERENCES judges(id) ON DELETE CASCADE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS case_closure_reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            judge_id INTEGER NOT NULL,
            case_no TEXT,
            actual_outcome TEXT,
            actual_sentence TEXT,
            prediction_accuracy TEXT,
            notes TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (judge_id) REFERENCES judges(id) ON DELETE CASCADE
        )
    """)

    # 索引
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_cases_judge_id ON cases(judge_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_cases_case_type ON cases(case_type)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_cases_outcome ON cases(outcome)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_judges_name ON judges(name)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_closure_reviews_judge_id ON case_closure_reviews(judge_id)")

    # 迁移：添加反馈字段（如果旧表不存在）
    for col in ["actual_outcome", "actual_sentence_info", "feedback_notes", "feedback_at"]:
        try:
            cursor.execute(f"ALTER TABLE cases ADD COLUMN {col} TEXT")
        except sqlite3.OperationalError:
            pass  # 已存在

    conn.commit()
    conn.close()
    print(f"✅ 数据库初始化完成: {db_path}")


def get_or_create_judge(conn, name, court=None, title=None):
    """获取或创建法官记录，返回 judge_id"""
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM judges WHERE name=? LIMIT 1", (name,))
    row = cursor.fetchone()
    if row:
        judge_id = row[0]
        if court or title:
            cursor.execute(
                "UPDATE judges SET court=COALESCE(?, court), title=COALESCE(?, title), updated_at=? WHERE id=?",
                (court, title, datetime.now().isoformat(), judge_id)
            )
            conn.commit()
        return judge_id

    now = datetime.now().isoformat()
    cursor.execute(
        "INSERT INTO judges (name, court, title, notes, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
        (name, court or "", title or "", "", now, now)
    )
    conn.commit()
    return cursor.lastrowid


def insert_case(conn, judge_id, case_data):
    """插入一条案件记录"""
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute("""
        INSERT INTO cases (
            judge_id, case_no, case_type, crime, outcome,
            sentence_info, defense_adoption, evidence_attitudes,
            trial_styles, text_snippet, file_path, created_at,
            actual_outcome, actual_sentence_info, feedback_notes, feedback_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        judge_id,
        case_data.get("case_no", ""),
        case_data.get("case_type", ""),
        case_data.get("crime", ""),
        case_data.get("outcome", ""),
        json.dumps(case_data.get("sentence_info", {}), ensure_ascii=False),
        case_data.get("defense_adoption", ""),
        json.dumps(case_data.get("evidence_attitudes", {}), ensure_ascii=False),
        json.dumps(case_data.get("trial_styles", {}), ensure_ascii=False),
        case_data.get("text_snippet", "")[:1000],
        case_data.get("file_path", ""),
        now,
        case_data.get("actual_outcome", ""),
        case_data.get("actual_sentence_info", ""),
        case_data.get("feedback_notes", ""),
        case_data.get("feedback_at", ""),
    ))
    conn.commit()
    return cursor.lastrowid


def update_case_feedback(conn, judge_id, case_no, actual_outcome, actual_sentence_info="", notes=""):
    """更新案件的实际判决结果（结案复盘）"""
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute("""
        UPDATE cases SET
            actual_outcome=?,
            actual_sentence_info=?,
            feedback_notes=?,
            feedback_at=?
        WHERE judge_id=? AND case_no=?
    """, (actual_outcome, actual_sentence_info, notes, now, judge_id, case_no))
    conn.commit()
    return cursor.rowcount


def list_judges(conn):
    """列出所有法官"""
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, court, title, updated_at FROM judges ORDER BY updated_at DESC")
    rows = cursor.fetchall()
    return [dict(zip(["id", "name", "court", "title", "updated_at"], r)) for r in rows]


def get_judge_by_name(conn, name):
    """按姓名查询法官"""
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, court, title FROM judges WHERE name=? LIMIT 1", (name,))
    row = cursor.fetchone()
    if not row:
        return None
    return dict(zip(["id", "name", "court", "title"], row))


def get_cases_by_judge(conn, judge_id):
    """获取某法官的全部案件"""
    cursor = conn.cursor()
    cursor.execute("""
        SELECT case_no, case_type, crime, outcome, sentence_info,
               defense_adoption, evidence_attitudes, trial_styles
        FROM cases WHERE judge_id=?
    """, (judge_id,))
    rows = cursor.fetchall()
    results = []
    for r in rows:
        data = dict(zip([
            "case_no", "case_type", "crime", "outcome", "sentence_info",
            "defense_adoption", "evidence_attitudes", "trial_styles"
        ], r))
        for key in ("sentence_info", "evidence_attitudes", "trial_styles"):
            try:
                data[key] = json.loads(data[key]) if data[key] else {}
            except Exception:
                data[key] = {}
        results.append(data)
    return results


# =============================================================================
# 文本解析（与旧版兼容）
# =============================================================================


def extract_judge_name_from_text(text):
    m = re.search(r"审判长[:：\s]*([^\n，,、\s]{2,4})", text)
    if m:
        return m.group(1).strip()
    return ""


def extract_case_no(text):
    m = re.search(r"（\d{4}）\S+\d+号", text)
    return m.group(0) if m else ""


def extract_court(text):
    courts = re.findall(r"([\u4e00-\u9fa5]{2,10}人民法院)", text)
    return courts[0] if courts else ""


def extract_case_type(text):
    if "刑事" in text[:500] or re.search(r"刑[初终再]", text[:500]):
        return "刑事"
    if "民事" in text[:500] or re.search(r"民初|民终", text[:500]):
        return "民事"
    if "行政" in text[:500] or re.search(r"行初|行终", text[:500]):
        return "行政"
    return "未知"


def extract_crime(text):
    crimes = []
    for m in re.finditer(r"涉嫌([^罪]{2,10}罪)", text):
        crimes.append(m.group(1).strip() + "罪")
    return ", ".join(list(dict.fromkeys(crimes)))


def extract_outcome(text):
    text_tail = text[-2000:]
    if "判处拘役" in text_tail or "判处有期徒刑" in text_tail or "判处死刑" in text_tail or "判处无期徒刑" in text_tail:
        return "有罪判决"
    if "无罪" in text_tail:
        return "无罪判决"
    if "驳回" in text_tail and "上诉" in text_tail:
        return "驳回上诉"
    if "驳回" in text_tail:
        return "驳回起诉/诉请"
    if "撤销" in text_tail and "改判" in text_tail:
        return "改判"
    if "维持" in text_tail:
        return "维持原判"
    if "撤诉" in text_tail or "准予撤回" in text_tail:
        return "撤诉"
    if "调解" in text_tail:
        return "调解"
    return "其他"


def extract_sentence_info(text):
    info = {}
    if "缓刑" in text:
        info["probation"] = True
        m = re.search(r"缓刑\s*(\d+)\s*年", text)
        if m:
            info["probation_years"] = int(m.group(1))
    m = re.search(r"判处有期徒刑\s*(\d+)\s*年(?:\s*(\d+)\s*个月)?", text)
    if m:
        years = int(m.group(1))
        months = int(m.group(2)) if m.group(2) else 0
        info["fixed_term_months"] = years * 12 + months
    m = re.search(r"判处拘役\s*(\d+)\s*个月", text)
    if m:
        info["detention_months"] = int(m.group(1))
    m = re.search(r"罚金\s*([\d,，]+)\s*元", text)
    if m:
        info["fine"] = int(m.group(1).replace(",", "").replace("，", ""))
    return info


def extract_defense_adoption(text):
    text_tail = text[-3000:]
    adoption_keywords = {
        "全部采纳": ["予以采纳", "全部采纳", "辩护意见成立"],
        "部分采纳": ["部分采纳", "予以部分采纳", "部分成立"],
        "不予采纳": ["不予采纳", "不能成立", "不予支持", "与事实不符", "于法无据"],
    }
    for level, kws in adoption_keywords.items():
        for kw in kws:
            if kw in text_tail:
                return level
    return "未明确"


def extract_evidence_attitudes(text):
    attitudes = Counter()
    evidence_keywords = {
        "重视鉴定意见": ["鉴定意见真实", "鉴定意见合法", "予以采信", "鉴定程序合法"],
        "严格排除非法证据": ["非法证据排除", "程序违法", "予以排除", "不得作为定案根据"],
        "注重实物证据": ["物证", "书证", "视听资料", "电子数据"],
        "重视口供": ["供述", "证人证言", "相互印证"],
        "主动调查": ["依职权调查", "补充调查", "核实", "调取"],
        "严格程序": ["程序合法", "依法进行", "符合法定程序"],
    }
    for attitude, kws in evidence_keywords.items():
        for kw in kws:
            if kw in text:
                attitudes[attitude] += 1
    return dict(attitudes)


def extract_trial_styles(text):
    styles = Counter()
    style_keywords = {
        "主动发问": ["本院认为", "经本院审查", "法庭调查", "当庭发问"],
        "重视调解": ["调解", "和解", "赔偿谅解"],
        "程序严谨": ["依法告知", "权利义务", "回避", "举证质证"],
        "说理充分": ["理由如下", "本院评判如下", "分析如下"],
        "简洁高效": ["当庭宣判", "速裁", "简易程序"],
    }
    for style, kws in style_keywords.items():
        for kw in kws:
            if kw in text:
                styles[style] += 1
    return dict(styles)


def parse_document(file_path):
    """解析单份裁判文书，返回结构化数据"""
    text = _extract_text_from_file(file_path)
    if not text or len(text) < 100:
        return None

    return {
        "judge_name": extract_judge_name_from_text(text),
        "case_no": extract_case_no(text),
        "court": extract_court(text),
        "case_type": extract_case_type(text),
        "crime": extract_crime(text),
        "outcome": extract_outcome(text),
        "sentence_info": extract_sentence_info(text),
        "defense_adoption": extract_defense_adoption(text),
        "evidence_attitudes": extract_evidence_attitudes(text),
        "trial_styles": extract_trial_styles(text),
        "text_snippet": text[:2000],
        "file_path": str(file_path),
    }


# =============================================================================
# 画像构建
# =============================================================================


def build_profile(cases, judge_info):
    """基于案件列表构建法官画像"""
    stats = {
        "total": len(cases),
        "case_types": Counter(),
        "crimes": Counter(),
        "outcomes": Counter(),
        "sentences": [],
        "defense_adoption": Counter(),
        "evidence_attitudes": Counter(),
        "trial_styles": Counter(),
        "judge_info": judge_info,
    }

    for c in cases:
        stats["case_types"][c["case_type"]] += 1
        if c["crime"]:
            for crime in c["crime"].split(", "):
                if crime:
                    stats["crimes"][crime] += 1
        stats["outcomes"][c["outcome"]] += 1
        if c["sentence_info"]:
            stats["sentences"].append(c["sentence_info"])
        stats["defense_adoption"][c["defense_adoption"]] += 1
        if c["evidence_attitudes"]:
            stats["evidence_attitudes"].update(c["evidence_attitudes"])
        if c["trial_styles"]:
            stats["trial_styles"].update(c["trial_styles"])

    return stats


def save_profile(conn, judge_id, profile):
    """保存画像到数据库"""
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute(
        "INSERT INTO judge_profiles (judge_id, profile_json, generated_at) VALUES (?, ?, ?)",
        (judge_id, json.dumps(profile, ensure_ascii=False, default=str), now)
    )
    conn.commit()


def get_judge_strategy_markdown(judge_name, conn):
    """
    根据法官画像生成庭审应对策略提示（Markdown），
    供开庭材料合并或其他文书生成时调用。
    """
    judge = get_judge_by_name(conn, judge_name)
    if not judge:
        return None

    cases = get_cases_by_judge(conn, judge["id"])
    if not cases:
        return None

    stats = build_profile(cases, judge)
    lines = [
        f"# 庭审应对策略提示（基于 {judge_name} 法官画像）",
        "",
        f"> 以下策略基于 {stats['total']} 份该法官裁判文书的统计分析，供庭审准备参考。",
        "",
    ]

    # 动态策略
    if stats["evidence_attitudes"].get("严格排除非法证据", 0) > 2:
        lines.append("- **程序辩护空间较大**：该法官对非法证据排除和程序违法较为敏感，若存在取证瑕疵，应重点准备非法证据排除申请。")
    else:
        lines.append("- **实体辩护为主**：该法官对程序问题敏感度一般，建议将主要精力放在事实认定和证据不足的实体辩护上。")

    if stats["defense_adoption"].get("不予采纳", 0) > stats["defense_adoption"].get("全部采纳", 0):
        lines.append("- **提高论证深度**：该法官对辩护意见采纳较为谨慎，观点必须有充分证据和法律依据支撑，避免空泛说理。")
    else:
        lines.append("- **积极提出辩护观点**：该法官对辩护意见相对开放，应尽可能全面提出有利于被告人的观点。")

    if stats["trial_styles"].get("说理充分", 0) > 2:
        lines.append("- **重视书面材料**：该法官偏好充分说理，辩护词、质证意见应逻辑严密、层次分明，多引用指导性案例和司法解释。")
    else:
        lines.append("- **言简意赅、突出重点**：该法官风格偏向简洁高效，庭审发言应避免冗长，直击要害。")

    if stats["evidence_attitudes"].get("重视鉴定意见", 0) > 2:
        lines.append("- **鉴定意见是重点**：该法官对鉴定意见采信度较高，若鉴定存在问题，务必申请鉴定人出庭或重新鉴定。")

    if stats["trial_styles"].get("主动发问", 0) > 2:
        lines.append("- **预判法庭调查方向**：该法官庭审中较为主动，提前预判法官可能关注的问题，在发问和举证环节主动回应。")

    lines.append("")
    return "\n".join(lines)


def add_closure_review(conn, judge_id, case_no, actual_outcome, actual_sentence="",
                         prediction_accuracy="", notes=""):
    """录入结案复盘数据到 case_closure_reviews 表"""
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute("""
        INSERT INTO case_closure_reviews
            (judge_id, case_no, actual_outcome, actual_sentence,
             prediction_accuracy, notes, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (judge_id, case_no, actual_outcome, actual_sentence,
          prediction_accuracy, notes, now))
    conn.commit()
    return cursor.lastrowid


def get_closure_reviews(conn, judge_id):
    """获取某法官的全部结案复盘记录"""
    cursor = conn.cursor()
    cursor.execute("""
        SELECT case_no, actual_outcome, actual_sentence,
               prediction_accuracy, notes, created_at
        FROM case_closure_reviews
        WHERE judge_id=?
        ORDER BY created_at DESC
    """, (judge_id,))
    rows = cursor.fetchall()
    return [dict(zip([
        "case_no", "actual_outcome", "actual_sentence",
        "prediction_accuracy", "notes", "created_at"
    ], r)) for r in rows]


def generate_closure_report(conn, judge_name, output_path):
    """生成结案复盘报告（基于 case_closure_reviews）"""
    judge = get_judge_by_name(conn, judge_name)
    if not judge:
        content = "# 结案复盘报告\n\n未找到该法官记录。"
        Path(output_path).write_text(content, encoding="utf-8")
        return content

    reviews = get_closure_reviews(conn, judge["id"])
    total = len(reviews)
    if total == 0:
        content = "# 结案复盘报告\n\n暂无已录入实际结果的案件。"
        Path(output_path).write_text(content, encoding="utf-8")
        return content

    accurate_count = sum(
        1 for r in reviews
        if r.get("prediction_accuracy") and r["prediction_accuracy"].startswith("准确")
    )
    accuracy = accurate_count / total if total > 0 else 0

    lines = [
        f"# {judge_name} 法官画像结案复盘报告",
        "",
        f"**生成时间**：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"**复盘案件数**：{total} 件",
        f"**结果预测准确率**：{accuracy*100:.0f}%（{accurate_count}/{total}）",
        "",
        "---",
        "",
        "## 逐案对比",
        "",
        "| 案号 | 实际结果 | 实际量刑 | 预测准确度 | 备注 |",
        "|------|----------|----------|------------|------|",
    ]
    for r in reviews:
        lines.append(
            f"| {r['case_no'] or '-'} | {r['actual_outcome'] or '-'} | "
            f"{r['actual_sentence'] or '-'} | {r['prediction_accuracy'] or '-'} | {r['notes'] or '-'} |"
        )
    lines.append("")

    lines.extend([
        "## 画像校准建议",
        "",
    ])
    if accuracy >= 0.8:
        lines.append("- 当前画像对裁判结果的预测较为准确，可继续作为庭审策略参考。")
    elif accuracy >= 0.5:
        lines.append("- 画像预测准确率一般，建议补充更多该法官的最新判例，或关注近期是否有岗位调整、审判领域变化。")
    else:
        lines.append("- 画像预测准确率偏低，可能原因：样本量不足、案件类型差异大、或法官审判风格发生显著变化。建议扩充样本并细分案件类型后再评估。")
    lines.append("- 建议定期将结案实际结果录入系统，持续反向校验和优化画像准确性。")
    lines.append("")

    content = "\n".join(lines)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text(content, encoding="utf-8")
    print(f"✅ 结案复盘报告已保存: {output_path}")
    return content


def get_profile_summary(conn, judge_name):
    """返回该法官画像中的核心策略摘要列表（供文书生成器调用）"""
    judge = get_judge_by_name(conn, judge_name)
    if not judge:
        return []
    cases = get_cases_by_judge(conn, judge["id"])
    if not cases:
        return []
    stats = build_profile(cases, judge)
    tips = []
    if stats.get("evidence_attitudes", {}).get("严格排除非法证据", 0) > 2:
        tips.append("程序辩护空间较大，重点准备非法证据排除申请。")
    if stats.get("defense_adoption", {}).get("不予采纳", 0) > stats.get("defense_adoption", {}).get("全部采纳", 0):
        tips.append("法官对辩护意见采纳较谨慎，论证需有充分证据支撑。")
    if stats.get("trial_styles", {}).get("说理充分", 0) > 2:
        tips.append("重视书面材料，辩护词应逻辑严密、多引用指导性案例。")
    if stats.get("evidence_attitudes", {}).get("重视鉴定意见", 0) > 2:
        tips.append("鉴定意见是重点，如有问题务必申请鉴定人出庭或重新鉴定。")
    if stats.get("trial_styles", {}).get("主动发问", 0) > 2:
        tips.append("预判法庭调查方向，在发问和举证环节主动回应。")
    return tips


def get_feedback_cases(conn, judge_id):
    """获取已录入实际结果的案件列表"""
    cursor = conn.cursor()
    cursor.execute("""
        SELECT case_no, outcome, sentence_info, actual_outcome, actual_sentence_info,
               feedback_notes, feedback_at
        FROM cases
        WHERE judge_id=? AND actual_outcome IS NOT NULL AND actual_outcome != ''
    """, (judge_id,))
    rows = cursor.fetchall()
    results = []
    for r in rows:
        results.append({
            "case_no": r[0],
            "predicted_outcome": r[1],
            "predicted_sentence": r[2],
            "actual_outcome": r[3],
            "actual_sentence": r[4],
            "notes": r[5],
            "feedback_at": r[6],
        })
    return results


def generate_accuracy_report(feedback_cases, judge_name, output_path):
    """生成结案复盘准确性报告"""
    total = len(feedback_cases)
    if total == 0:
        content = "# 结案复盘报告\n\n暂无已录入实际结果的案件。"
        Path(output_path).write_text(content, encoding="utf-8")
        return content

    correct_outcome = 0
    for c in feedback_cases:
        pred = c["predicted_outcome"] or ""
        actual = c["actual_outcome"] or ""
        # 简单匹配：如果预测结果包含在实际结果中，或反之
        if pred and actual and (pred in actual or actual in pred):
            correct_outcome += 1

    accuracy = correct_outcome / total if total > 0 else 0

    lines = [
        f"# {judge_name} 法官画像结案复盘报告",
        "",
        f"**生成时间**：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"**复盘案件数**：{total} 件",
        f"**结果预测准确率**：{accuracy*100:.0f}%（{correct_outcome}/{total}）",
        "",
        "---",
        "",
        "## 逐案对比",
        "",
        "| 案号 | 预测结果 | 实际结果 | 备注 |",
        "|------|----------|----------|------|",
    ]
    for c in feedback_cases:
        lines.append(
            f"| {c['case_no'] or '-'} | {c['predicted_outcome'] or '-'} | "
            f"{c['actual_outcome'] or '-'} | {c['notes'] or '-'} |"
        )
    lines.append("")

    lines.extend([
        "## 画像校准建议",
        "",
    ])
    if accuracy >= 0.8:
        lines.append("- 当前画像对裁判结果的预测较为准确，可继续作为庭审策略参考。")
    elif accuracy >= 0.5:
        lines.append("- 画像预测准确率一般，建议补充更多该法官的最新判例，或关注近期是否有岗位调整、审判领域变化。")
    else:
        lines.append("- 画像预测准确率偏低，可能原因：样本量不足、案件类型差异大、或法官审判风格发生显著变化。建议扩充样本并细分案件类型后再评估。")

    lines.append("- 建议定期将结案实际结果录入系统，持续反向校验和优化画像准确性。")
    lines.append("")

    content = "\n".join(lines)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text(content, encoding="utf-8")
    print(f"✅ 结案复盘报告已保存: {output_path}")
    return content


# =============================================================================
# 报告生成
# =============================================================================


def generate_markdown_report(stats, judge_name, output_path):
    """生成法官画像报告"""
    info = stats["judge_info"]
    court = info.get("court", "未知法院")
    chief = judge_name or info.get("name", "未知")

    lines = [
        f"# {chief} 法官画像与庭审应对策略报告",
        "",
        f"**生成时间**：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"**所属法院**：{court}",
        f"**分析样本数**：{stats['total']} 份裁判文书",
        "",
        "---",
        "",
        "## 一、基本信息",
        "",
        f"- **主审法官**：{chief}",
    ]
    if info.get("title"):
        lines.append(f"- **职务**：{info['title']}")
    lines.append("")

    lines.extend([
        "## 二、案件类型分布",
        "",
    ])
    if stats["case_types"]:
        lines.append("| 案件类型 | 数量 | 占比 |")
        lines.append("|----------|------|------|")
        total = stats["total"]
        case_types_sorted = sorted(stats["case_types"].items(), key=lambda x: -x[1])
        for ctype, count in case_types_sorted:
            pct = count / total * 100
            lines.append(f"| {ctype} | {count} | {pct:.1f}% |")
        lines.append("")
    else:
        lines.append("> 暂无法识别案件类型分布。")
        lines.append("")

    if stats["crimes"]:
        lines.append("### 刑事案件罪名分布（Top 10）")
        lines.append("")
        lines.append("| 罪名 | 数量 |")
        lines.append("|------|------|")
        crimes_sorted = sorted(stats["crimes"].items(), key=lambda x: -x[1])[:10]
        for crime, count in crimes_sorted:
            lines.append(f"| {crime} | {count} |")
        lines.append("")

    lines.extend([
        "## 三、裁判结果偏好",
        "",
        "| 结果类型 | 数量 | 占比 |",
        "|----------|------|------|",
    ])
    if stats["outcomes"]:
        total = stats["total"]
        for outcome, count in sorted(stats["outcomes"].items(), key=lambda x: -x[1]):
            pct = count / total * 100
            lines.append(f"| {outcome} | {count} | {pct:.1f}% |")
    else:
        lines.append("| - | - | - |")
    lines.append("")

    lines.extend([
        "## 四、量刑特点分析",
        "",
    ])
    sentences = stats["sentences"]
    if sentences:
        prob_count = sum(1 for s in sentences if s.get("probation"))
        fixed_terms = [s["fixed_term_months"] for s in sentences if s.get("fixed_term_months")]
        detentions = [s["detention_months"] for s in sentences if s.get("detention_months")]
        fines = [s["fine"] for s in sentences if s.get("fine")]

        lines.append(f"- **缓刑率**：{prob_count}/{len(sentences)}（{prob_count/len(sentences)*100:.1f}%）")
        if fixed_terms:
            avg = sum(fixed_terms) / len(fixed_terms)
            lines.append(f"- **有期徒刑平均刑期**：{avg:.1f} 个月")
        if detentions:
            avg_d = sum(detentions) / len(detentions)
            lines.append(f"- **拘役平均刑期**：{avg_d:.1f} 个月")
        if fines:
            avg_f = sum(fines) / len(fines)
            lines.append(f"- **罚金平均金额**：{avg_f:,.0f} 元")
    else:
        lines.append("> 样本中未提取到明确量刑数据。")
    lines.append("")

    lines.extend([
        "## 五、辩护意见采纳情况",
        "",
        "| 采纳程度 | 数量 | 占比 |",
        "|----------|------|------|",
    ])
    if stats["defense_adoption"]:
        total = sum(stats["defense_adoption"].values())
        for level, count in sorted(stats["defense_adoption"].items(), key=lambda x: -x[1]):
            pct = count / total * 100
            lines.append(f"| {level} | {count} | {pct:.1f}% |")
    else:
        lines.append("| - | - | - |")
    lines.append("")

    lines.extend([
        "## 六、证据与程序态度关键词",
        "",
    ])
    if stats["evidence_attitudes"]:
        lines.append("| 态度特征 | 出现频次 |")
        lines.append("|----------|----------|")
        for attitude, count in sorted(stats["evidence_attitudes"].items(), key=lambda x: -x[1])[:10]:
            lines.append(f"| {attitude} | {count} |")
    else:
        lines.append("> 暂未提取到明确的证据态度特征。")
    lines.append("")

    lines.extend([
        "## 七、庭审风格特征",
        "",
    ])
    if stats["trial_styles"]:
        lines.append("| 风格特征 | 出现频次 |")
        lines.append("|----------|----------|")
        for style, count in sorted(stats["trial_styles"].items(), key=lambda x: -x[1])[:10]:
            lines.append(f"| {style} | {count} |")
    else:
        lines.append("> 暂未提取到明确的庭审风格特征。")
    lines.append("")

    lines.extend([
        "## 八、庭审应对策略建议",
        "",
    ])

    if stats["evidence_attitudes"].get("严格排除非法证据", 0) > 2:
        lines.append("1. **程序辩护空间较大**：该法官对非法证据排除和程序违法较为敏感，若案件存在取证瑕疵，应重点准备非法证据排除申请和程序违法质证意见。")
    else:
        lines.append("1. **实体辩护为主**：该法官对程序问题的敏感度一般，建议将主要精力放在事实认定和证据不足的实体辩护上。")

    if stats["defense_adoption"].get("不予采纳", 0) > stats["defense_adoption"].get("全部采纳", 0):
        lines.append("2. **提高论证深度**：该法官对辩护意见采纳较为谨慎，辩护观点必须有充分的证据支撑和法律依据，避免空泛说理。")
    else:
        lines.append("2. **积极提出辩护观点**：该法官对辩护意见相对开放，应尽可能全面地提出有利于被告人的观点和证据。")

    if stats["trial_styles"].get("说理充分", 0) > 2:
        lines.append("3. **重视书面材料**：该法官偏好充分说理，辩护词、质证意见应逻辑严密、层次分明，多引用指导性案例和司法解释。")
    else:
        lines.append("3. **言简意赅、突出重点**：该法官风格偏向简洁高效，庭审发言应避免冗长，直击要害。")

    if stats["evidence_attitudes"].get("重视鉴定意见", 0) > 2:
        lines.append("4. **鉴定意见是重点**：该法官对鉴定意见采信度较高，若鉴定存在程序或实体问题，务必申请鉴定人出庭或重新鉴定。")

    if stats["trial_styles"].get("主动发问", 0) > 2:
        lines.append("5. **预判法庭调查方向**：该法官庭审中较为主动，提前预判法官可能关注的问题，在发问和举证环节主动回应。")

    lines.extend([
        "",
        "6. **动态调整策略**：法官的个人风格可能随时间、案件类型变化，建议在开庭前通过中国裁判文书网或庭审公开网补充该法官近期同类案件的最新判例。",
        "",
        "---",
        "> **免责声明**：本报告基于AI对裁判文书的自动文本分析生成，统计结果和画像特征仅供参考，不构成对任何法官的定性评价。实际庭审中请根据案件具体情况灵活调整辩护策略。",
    ])

    content = "\n".join(lines)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text(content, encoding="utf-8")
    print(f"✅ 法官画像报告已保存: {output_path}")
    return content


# =============================================================================
# CLI
# =============================================================================


def main():
    parser = argparse.ArgumentParser(description="法官画像系统（外接数据库版）")
    sub = parser.add_subparsers(dest="cmd")

    # init
    init_p = sub.add_parser("init", help="初始化数据库")
    init_p.add_argument("--db", help="数据库路径（默认使用 ~/.cache/...）")

    # import
    import_p = sub.add_parser("import", help="导入裁判文书到数据库")
    import_p.add_argument("--dir", "-d", required=True, help="裁判文书目录")
    import_p.add_argument("--judge", "-n", required=True, help="法官姓名")
    import_p.add_argument("--court", help="所属法院")
    import_p.add_argument("--title", help="职务")
    import_p.add_argument("--db", help="数据库路径")

    # list
    list_p = sub.add_parser("list", help="列出已入库的法官")
    list_p.add_argument("--db", help="数据库路径")

    # report
    report_p = sub.add_parser("report", help="生成法官画像报告")
    report_p.add_argument("--judge", "-n", required=True, help="法官姓名")
    report_p.add_argument("-o", "--output", help="输出 Word 报告路径")
    report_p.add_argument("--db", help="数据库路径")

    # build（显式重建画像）
    build_p = sub.add_parser("build", help="为指定法官重建画像缓存")
    build_p.add_argument("--judge", "-n", required=True, help="法官姓名")
    build_p.add_argument("--db", help="数据库路径")

    # feedback（结案复盘录入）
    feedback_p = sub.add_parser("feedback", help="录入案件实际判决结果")
    feedback_p.add_argument("--judge", "-n", required=True, help="法官姓名")
    feedback_p.add_argument("--case-no", required=True, help="案号")
    feedback_p.add_argument("--actual-outcome", required=True, help="实际裁判结果")
    feedback_p.add_argument("--actual-sentence", default="", help="实际量刑信息")
    feedback_p.add_argument("--notes", default="", help="备注")
    feedback_p.add_argument("--db", help="数据库路径")

    # accuracy（生成复盘报告）
    accuracy_p = sub.add_parser("accuracy", help="生成结案复盘准确性报告")
    accuracy_p.add_argument("--judge", "-n", required=True, help="法官姓名")
    accuracy_p.add_argument("-o", "--output", help="输出 Word 报告路径")
    accuracy_p.add_argument("--db", help="数据库路径")

    # add-closure（结案复盘录入）
    add_closure_p = sub.add_parser("add-closure", help="录入案件结案复盘数据")
    add_closure_p.add_argument("--judge", "-n", required=True, help="法官姓名")
    add_closure_p.add_argument("--case-no", required=True, help="案号")
    add_closure_p.add_argument("--actual-outcome", required=True, help="实际裁判结果")
    add_closure_p.add_argument("--actual-sentence", default="", help="实际量刑信息")
    add_closure_p.add_argument("--prediction-accuracy", default="", help="预测准确度（如：准确/基本准确/偏差较大）")
    add_closure_p.add_argument("--notes", default="", help="备注")
    add_closure_p.add_argument("--db", help="数据库路径")

    # closure-report（生成结案复盘报告）
    closure_report_p = sub.add_parser("closure-report", help="生成结案复盘报告")
    closure_report_p.add_argument("--judge", "-n", required=True, help="法官姓名")
    closure_report_p.add_argument("-o", "--output", help="输出报告路径")
    closure_report_p.add_argument("--db", help="数据库路径")

    args = parser.parse_args()

    if args.cmd == "init":
        ensure_db(args.db)
        return

    db_path = get_db_path(args.db)
    if not db_path.exists():
        print(f"数据库不存在: {db_path}，请先执行 init 命令初始化。")
        sys.exit(1)

    conn = sqlite3.connect(str(db_path))
    try:
        if args.cmd == "import":
            input_dir = Path(args.dir).expanduser()
            if not input_dir.exists():
                print(f"目录不存在: {input_dir}")
                sys.exit(1)

            judge_id = get_or_create_judge(conn, args.judge, args.court, args.title)
            files = list(input_dir.rglob("*.md")) + list(input_dir.rglob("*.txt")) + list(input_dir.rglob("*.docx"))
            imported = 0
            for f in files:
                data = parse_document(f)
                if not data:
                    continue
                insert_case(conn, judge_id, data)
                imported += 1
            print(f"✅ 导入完成：法官 '{args.judge}' 新增 {imported} 份案件记录")

        elif args.cmd == "list":
            judges = list_judges(conn)
            if not judges:
                print("数据库中暂无法官记录。")
            else:
                print(f"\n共 {len(judges)} 位法官：\n")
                for j in judges:
                    print(f"  {j['name']} | {j['court'] or '未知法院'} | 更新于 {j['updated_at'][:19]}")

        elif args.cmd == "build":
            judge = get_judge_by_name(conn, args.judge)
            if not judge:
                print(f"未找到法官: {args.judge}")
                sys.exit(1)
            cases = get_cases_by_judge(conn, judge["id"])
            profile = build_profile(cases, judge)
            save_profile(conn, judge["id"], profile)
            print(f"✅ 画像缓存已更新：{judge['name']}，基于 {len(cases)} 份案件")

        elif args.cmd == "report":
            judge = get_judge_by_name(conn, args.judge)
            if not judge:
                print(f"未找到法官: {args.judge}，请先执行 import 命令导入数据。")
                sys.exit(1)

            cases = get_cases_by_judge(conn, judge["id"])
            if not cases:
                print(f"法官 {args.judge} 暂无案件记录。")
                sys.exit(1)

            stats = build_profile(cases, judge)
            output_path = Path(args.output) if args.output else Path.cwd() / f"{judge['name']}法官画像报告.docx"
            md_output = output_path.with_suffix(".md")
            md_content = generate_markdown_report(stats, judge["name"], str(md_output))
            word_output = save_word_report(md_content, str(output_path))
            print(f"\n报告生成完成：\n  Markdown：{md_output}\n  Word：{word_output}")

        elif args.cmd == "feedback":
            judge = get_judge_by_name(conn, args.judge)
            if not judge:
                print(f"未找到法官: {args.judge}")
                sys.exit(1)
            updated = update_case_feedback(
                conn, judge["id"], args.case_no,
                args.actual_outcome, args.actual_sentence, args.notes
            )
            if updated == 0:
                print(f"警告：未找到案号 {args.case_no} 的案件记录，反馈未保存。请确认该案号已导入。")
            else:
                print(f"✅ 结案反馈已录入：{judge['name']} - {args.case_no}")

        elif args.cmd == "accuracy":
            judge = get_judge_by_name(conn, args.judge)
            if not judge:
                print(f"未找到法官: {args.judge}")
                sys.exit(1)
            feedback_cases = get_feedback_cases(conn, judge["id"])
            output_path = Path(args.output) if args.output else Path.cwd() / f"{judge['name']}结案复盘报告.docx"
            md_output = output_path.with_suffix(".md")
            md_content = generate_accuracy_report(feedback_cases, judge["name"], str(md_output))
            word_output = save_word_report(md_content, str(output_path), doc_title="结案复盘报告")
            print(f"\n复盘报告生成完成：\n  Markdown：{md_output}\n  Word：{word_output}")

        elif args.cmd == "add-closure":
            judge = get_judge_by_name(conn, args.judge)
            if not judge:
                # 自动创建法官记录，方便直接录入复盘
                judge_id = get_or_create_judge(conn, args.judge)
                judge = {"id": judge_id, "name": args.judge}
            review_id = add_closure_review(
                conn, judge["id"], args.case_no,
                args.actual_outcome, args.actual_sentence,
                args.prediction_accuracy, args.notes
            )
            print(f"✅ 结案复盘已录入：{judge['name']} - {args.case_no}（记录ID: {review_id}）")

        elif args.cmd == "closure-report":
            judge = get_judge_by_name(conn, args.judge)
            if not judge:
                print(f"未找到法官: {args.judge}")
                sys.exit(1)
            output_path = Path(args.output) if args.output else Path.cwd() / f"{judge['name']}结案复盘报告.docx"
            md_output = output_path.with_suffix(".md")
            md_content = generate_closure_report(conn, judge["name"], str(md_output))
            word_output = save_word_report(md_content, str(output_path), doc_title="结案复盘报告")
            print(f"\n复盘报告生成完成：\n  Markdown：{md_output}\n  Word：{word_output}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
