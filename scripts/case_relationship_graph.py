#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
全案人物关系图谱分析器
从讯问笔录、银行流水、文书材料中提取涉案人员，
构建人物关系网络，生成可视化关系图与Markdown报告。
"""

import argparse
import csv
import math
import re
import sys
from collections import defaultdict
from pathlib import Path
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from common import setup_imports
setup_imports()
from word_exporter import save_word_report

try:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False


def _set_chinese_font():
    if not HAS_MATPLOTLIB:
        return
    candidates = ['Arial Unicode MS', 'Heiti TC', 'STHeiti', 'PingFang SC', 'SimHei']
    for font_name in candidates:
        try:
            path = font_manager.findfont(font_name)
            if 'DejaVu' not in path:
                prop = font_manager.FontProperties(fname=path)
                plt.rcParams['font.family'] = prop.get_name()
                break
        except Exception:
            continue
    plt.rcParams['axes.unicode_minus'] = False


# 常见姓氏（用于辅助人名识别）
COMMON_SURNAMES = set(
    "王李张刘陈杨黄赵周吴徐孙马朱胡郭何林罗高郑梁谢宋唐许韩冯邓曹彭曾肖田董潘袁蔡蒋余于杜叶程苏魏吕丁任沈姚卢姜崔钟谭陆汪范金石廖贾夏付方白邹孟熊秦邱江尹薛闫段雷侯龙史黎贺顾毛郝龚邵万钱严覃武戴莫孔向汤"
)


def extract_labeled_names(text):
    """从法律文书的标准标签后提取人名"""
    names = {}
    
    patterns = [
        (r"(?:被讯问人|被询问人|犯罪嫌疑人|被告人|嫌疑人)[:：\s]*([^\r\n]{2,30})", "当事人"),
        (r"(?:证人|被害人)[:：\s]*([^\r\n]{2,30})", "证人/被害人"),
        (r"(?:同案犯|共同犯罪嫌疑人)[:：\s]*([^\r\n]{2,30})", "同案关系人"),
        (r"(?:鉴定人|鉴定工程师)[:：\s]*([^\r\n]{2,30})", "鉴定人"),
        # 注意：讯问人/询问人 必须排除 "被讯问人/被询问人" 的误匹配
        (r"(?:侦查人员|侦查员|(?:^|[^被])讯问人|(?:^|[^被])询问人|办案人)[:：\s]*([^\r\n]{2,30})", "侦查人员"),
        (r"(?:记录人)[:：\s]*([^\r\n]{2,30})", "记录人"),
    ]
    
    for pattern, role in patterns:
        for m in re.finditer(pattern, text):
            names_str = m.group(1).strip()
            # 先用常见终止符截断，防止一行多句时串扰
            names_str = re.split(r"[。：:;；]", names_str)[0]
            # 分割多个姓名
            for name in re.split(r"[,，、/\\\s]+", names_str):
                name = name.strip()
                # 过滤掉常见干扰词
                if any(k in name for k in ["性别", "年龄", "出生", "民族", "住址", "文化", "职业"]):
                    continue
                # 清理后缀
                name = re.split(r"[男|女]", name)[0].strip()
                if len(name) >= 2:
                    names[name] = role
    
    return names


def extract_names_from_bank_csv(csv_path):
    """从银行流水CSV中提取交易对手名称"""
    names = {}
    try:
        with open(csv_path, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for row in reader:
                for k, v in row.items():
                    kl = k.strip().lower()
                    if any(x in kl for x in ["对方", "对手", "户名", "counterparty", "name", "交易名称"]):
                        v = str(v).strip()
                        if v and v not in ["None", "null", "-", "/", ""]:
                            # 简单判断是个人还是机构
                            if len(v) <= 4 and v[0] in COMMON_SURNAMES:
                                names[v] = "交易对手（个人）"
                            else:
                                names[v] = "交易对手（机构/不明）"
    except Exception:
        pass
    return names


def extract_names_from_interrogation_records(records):
    """从讯问笔录记录中提取人名"""
    names = {}
    for rec in records:
        subj = rec.get("subject", "").strip()
        if subj:
            names[subj] = "当事人"
        for inv in rec.get("investigators", []):
            names[inv.strip()] = "侦查人员"
        rec_name = rec.get("recorder", "").strip()
        if rec_name:
            names[rec_name] = "记录人"
    return names


def build_relationship_network(text_files=None, interrogation_records=None, bank_csvs=None):
    """
    构建全案人物关系网络
    Returns:
        dict: {
            "nodes": {name: {"role": str, "sources": [str]}},
            "edges": [(name1, name2, {"type": str, "source": str})],
        }
    """
    nodes = defaultdict(lambda: {"role": "未知", "sources": set()})
    edges = []
    
    # 1. 从文本文件提取
    doc_names = {}  # source -> {name: role}
    if text_files:
        for src, text in text_files.items():
            labeled = extract_labeled_names(text)
            doc_names[src] = labeled
            for name, role in labeled.items():
                nodes[name]["sources"].add(src)
                # 角色优先级：当事人 > 同案关系人 > 证人 > 其他
                priority = {"当事人": 5, "同案关系人": 4, "证人/被害人": 3, "侦查人员": 2, "鉴定人": 2, "记录人": 1}
                current_priority = priority.get(nodes[name]["role"], 0)
                new_priority = priority.get(role, 0)
                if new_priority > current_priority:
                    nodes[name]["role"] = role
    
    # 2. 从讯问笔录记录提取
    if interrogation_records:
        for rec in interrogation_records:
            src = rec.get("source", "未知")
            subj = rec.get("subject", "").strip()
            investigators = rec.get("investigators", [])
            if subj:
                nodes[subj]["role"] = "当事人"
                nodes[subj]["sources"].add(src)
                # 建立讯问关系边
                for inv in investigators:
                    edges.append((inv, subj, {"type": "讯问/询问", "source": src}))
            for inv in investigators:
                nodes[inv]["role"] = "侦查人员"
                nodes[inv]["sources"].add(src)
    
    # 3. 从银行流水提取
    if bank_csvs:
        for csv_path in bank_csvs:
            bank_names = extract_names_from_bank_csv(csv_path)
            src = Path(csv_path).name
            for name, role in bank_names.items():
                nodes[name]["sources"].add(src)
                if "交易对手" in role:
                    # 与所有当事人建立交易关系
                    parties = [n for n, d in nodes.items() if d["role"] == "当事人"]
                    for party in parties:
                        edges.append((party, name, {"type": "资金往来", "source": src}))
    
    # 4. 共现关系：同一份文书中出现的非当事人之间建立关联
    for src, name_dict in doc_names.items():
        name_list = list(name_dict.keys())
        for i in range(len(name_list)):
            for j in range(i + 1, len(name_list)):
                n1, n2 = name_list[i], name_list[j]
                # 避免重复建立完全相同的边（相同类型+来源）
                edges.append((n1, n2, {"type": "同现", "source": src}))
    
    # 转换为可序列化的结构
    nodes_serializable = {}
    for name, data in nodes.items():
        nodes_serializable[name] = {"role": data["role"], "sources": sorted(data["sources"])}
    
    return {"nodes": nodes_serializable, "edges": edges}


def generate_network_graph(network_data, output_path):
    """生成matplotlib人物关系网络图"""
    if not HAS_MATPLOTLIB:
        return None
    
    _set_chinese_font()
    nodes = network_data["nodes"]
    edges = network_data["edges"]
    
    if not nodes:
        return None
    
    fig, ax = plt.subplots(figsize=(12, 10))
    ax.set_aspect('equal')
    ax.axis('off')
    
    # 节点颜色映射
    role_colors = {
        "当事人": "#e74c3c",       # 红
        "同案关系人": "#f39c12",   # 橙
        "证人/被害人": "#3498db",  # 蓝
        "侦查人员": "#2ecc71",     # 绿
        "鉴定人": "#9b59b6",       # 紫
        "记录人": "#95a5a6",       # 灰
        "交易对手（个人）": "#1abc9c",  # 青
        "交易对手（机构/不明）": "#34495e",  # 深灰
        "未知": "#bdc3c7",
    }
    
    # 边颜色映射
    edge_colors = {
        "讯问/询问": "#e67e22",
        "资金往来": "#c0392b",
        "同现": "#7f8c8d",
    }
    
    # 计算节点位置（力导向简化版：环形布局 + 当事人居中）
    node_list = list(nodes.keys())
    positions = {}
    
    # 找当事人作为中心
    center_node = None
    for n, d in nodes.items():
        if d["role"] == "当事人":
            center_node = n
            break
    
    if center_node:
        positions[center_node] = (0, 0)
        others = [n for n in node_list if n != center_node]
        angle_step = 2 * math.pi / max(len(others), 1)
        radius = 4
        for idx, node in enumerate(others):
            angle = idx * angle_step
            positions[node] = (radius * math.cos(angle), radius * math.sin(angle))
    else:
        angle_step = 2 * math.pi / max(len(node_list), 1)
        radius = 4
        for idx, node in enumerate(node_list):
            angle = idx * angle_step
            positions[node] = (radius * math.cos(angle), radius * math.sin(angle))
    
    # 绘制边
    drawn_edges = set()
    for n1, n2, meta in edges:
        if n1 not in positions or n2 not in positions:
            continue
        key = tuple(sorted([n1, n2]) + [meta["type"]])
        if key in drawn_edges:
            continue
        drawn_edges.add(key)
        x1, y1 = positions[n1]
        x2, y2 = positions[n2]
        color = edge_colors.get(meta["type"], "#7f8c8d")
        ax.plot([x1, x2], [y1, y2], color=color, alpha=0.5, linewidth=1.2, zorder=1)
    
    # 绘制节点
    for node, (x, y) in positions.items():
        role = nodes[node]["role"]
        color = role_colors.get(role, "#bdc3c7")
        size = 1200 if role == "当事人" else 600
        ax.scatter(x, y, s=size, c=color, edgecolors="white", linewidths=2, zorder=2)
        ax.text(x, y, node, ha="center", va="center", fontsize=10 if role == "当事人" else 8, color="white", weight="bold", zorder=3)
    
    # 图例
    legend_elements = [
        plt.Line2D([0], [0], marker='o', color='w', markerfacecolor=role_colors.get(r, '#bdc3c7'), markersize=10, label=r)
        for r in sorted(set(nodes[n]["role"] for n in nodes))
    ]
    ax.legend(handles=legend_elements, loc='upper right', fontsize=9)
    
    plt.tight_layout()
    plt.savefig(str(output_path), dpi=150, bbox_inches='tight')
    plt.close()
    return str(output_path)


def generate_markdown_report(network_data, output_path, graph_path=None):
    """生成Markdown报告"""
    nodes = network_data["nodes"]
    edges = network_data["edges"]
    
    lines = []
    lines.append("# 全案人物关系图谱报告\n")
    lines.append(f"**涉案人员总数**：{len(nodes)} 人\n")
    lines.append(f"**关系连线总数**：{len(edges)} 条\n")
    
    if graph_path:
        lines.append(f"![人物关系图]({Path(graph_path).name})\n")
    
    # 按角色分组
    role_groups = defaultdict(list)
    for name, data in nodes.items():
        role_groups[data["role"]].append((name, data))
    
    lines.append("## 一、人员清单\n")
    for role in ["当事人", "同案关系人", "证人/被害人", "侦查人员", "鉴定人", "记录人", "交易对手（个人）", "交易对手（机构/不明）", "未知"]:
        if role not in role_groups:
            continue
        lines.append(f"### {role}（{len(role_groups[role])}人）\n")
        for name, data in sorted(role_groups[role]):
            sources = "、".join(data["sources"])
            lines.append(f"- **{name}**（出现在：{sources}）")
        lines.append("")
    
    # 关系明细
    lines.append("## 二、关系明细\n")
    edge_groups = defaultdict(list)
    for n1, n2, meta in edges:
        edge_groups[meta["type"]].append((n1, n2, meta["source"]))
    
    for etype in ["讯问/询问", "资金往来", "同现"]:
        if etype not in edge_groups:
            continue
        lines.append(f"### {etype}\n")
        for n1, n2, src in sorted(edge_groups[etype]):
            lines.append(f"- {n1} — {n2}（来源：{src}）")
        lines.append("")
    
    content = "\n".join(lines)
    Path(output_path).write_text(content, encoding="utf-8")
    return output_path


def process_directory(input_dir, output_path=None):
    """批量处理目录，生成关系图谱"""
    input_dir = Path(input_dir)
    if output_path is None:
        output_path = input_dir / "人物关系图谱报告.md"
    graph_path = output_path.with_suffix(".png")
    
    text_files = {}
    interrogation_records = []
    bank_csvs = []
    
    # 收集文本文件
    for f in sorted(input_dir.rglob("*.txt")) + sorted(input_dir.rglob("*.md")):
        text = f.read_text(encoding="utf-8")
        rel = str(f.relative_to(input_dir))
        text_files[rel] = text
        # 如果像讯问笔录，也加入interrogation_records
        if any(k in text[:1000] for k in ["讯问", "询问", "笔录", "侦查员"]):
            from interrogation_analyzer import extract_record_info
            rec = extract_record_info(text, filename=f.name, source=rel)
            interrogation_records.append(rec)
    
    # 收集银行流水CSV
    for csv_file in sorted(input_dir.rglob("*.csv")):
        bank_csvs.append(str(csv_file))
    
    network = build_relationship_network(
        text_files=text_files,
        interrogation_records=interrogation_records,
        bank_csvs=bank_csvs
    )
    
    generate_network_graph(network, graph_path)
    md_output = Path(output_path).with_suffix(".md")
    md_content = generate_markdown_report(network, str(md_output), graph_path=graph_path)
    save_word_report(md_content, output_path)
    return str(md_output), network


def main():
    parser = argparse.ArgumentParser(description="全案人物关系图谱分析器")
    parser.add_argument("input", help="输入案件材料目录")
    parser.add_argument("-o", "--output", help="输出Markdown报告路径")
    args = parser.parse_args()
    
    output_path, network = process_directory(args.input, args.output)
    print(f"人物关系图谱报告已生成：{Path(output_path).with_suffix('.docx')}")
    print(f"共识别 {len(network['nodes'])} 个人物，{len(network['edges'])} 条关系")


if __name__ == "__main__":
    main()
