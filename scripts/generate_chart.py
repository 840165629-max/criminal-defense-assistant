#!/usr/bin/env python3
"""
案件可视化图表生成脚本
根据案件数据生成美观的时间轴图和人物关系树状图，输出为 PNG 图片。
"""

import argparse
import json
import os
from pathlib import Path


def _set_chinese_font():
    import matplotlib.pyplot as plt
    plt.rcParams['font.sans-serif'] = ['Arial Unicode MS', 'PingFang HK', 'Heiti TC', 'STHeiti', 'SimHei', 'DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False


def generate_timeline(events, output_path, title="案件事实时间轴"):
    """
    生成水平时间轴图
    events: list of dict, each with keys: date, event, people, source
    """
    import matplotlib.pyplot as plt
    import matplotlib.patches as mpatches
    _set_chinese_font()

    fig, ax = plt.subplots(figsize=(14, max(4, len(events) * 1.2)))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, len(events) + 1)
    ax.axis('off')

    # 绘制标题
    ax.text(5, len(events) + 0.5, title, fontsize=16, fontweight='bold',
            ha='center', va='center', fontfamily='sans-serif')

    # 绘制中央时间线
    ax.plot([1, 1], [0.5, len(events) + 0.2], color='#2E86AB', linewidth=3, zorder=1)

    for idx, evt in enumerate(events):
        y = len(events) - idx
        date = evt.get('date', '')
        event = evt.get('event', '')
        people = evt.get('people', '')
        source = evt.get('source', '')

        # 时间节点圆点
        ax.scatter(1, y, s=120, color='#2E86AB', zorder=2, edgecolors='white', linewidths=2)

        # 日期（左侧或右侧均可，这里放在右侧）
        ax.text(1.3, y + 0.15, date, fontsize=11, fontweight='bold',
                color='#1B4965', ha='left', va='center', fontfamily='sans-serif')

        # 事件内容
        ax.text(1.3, y - 0.15, event, fontsize=10,
                color='#333333', ha='left', va='center', fontfamily='sans-serif')

        # 涉及人员和证据出处（小字）
        detail = []
        if people:
            detail.append(f"人员：{people}")
        if source:
            detail.append(f"证据：{source}")
        if detail:
            ax.text(1.3, y - 0.4, "  |  ".join(detail), fontsize=8,
                    color='#666666', ha='left', va='center', fontfamily='sans-serif')

    plt.tight_layout()
    plt.savefig(output_path, dpi=200, bbox_inches='tight', facecolor='white')
    plt.close()
    return output_path


def generate_relationship_tree(center, relationships, output_path, title="人物关系图"):
    """
    生成人物关系树状图
    center: dict with keys: name, role
    relationships: list of dict with keys: name, role, relation_to_center, relation_to_case
    """
    import matplotlib.pyplot as plt
    import networkx as nx
    _set_chinese_font()

    G = nx.DiGraph()
    center_name = center.get('name', '当事人')
    center_role = center.get('role', '')
    center_label = f"{center_name}\n({center_role})"

    G.add_node(center_name, label=center_label, layer=0)

    # 按 relation_to_center 分组
    groups = {}
    for rel in relationships:
        group = rel.get('relation_to_center', '其他关系')
        groups.setdefault(group, []).append(rel)

    # 为每个关系添加节点和边
    pos = {center_name: (0, 0)}
    y_offset = 1.5
    x_step = 2.5

    all_leafs = []
    for group_idx, (group_name, members) in enumerate(groups.items()):
        # 关系标签节点（虚拟节点，用于显示关系名称）
        # 实际不添加为正式节点，而是作为边标签
        x_base = (group_idx - (len(groups) - 1) / 2) * x_step * max(1, len(members) * 0.6)
        for mem_idx, rel in enumerate(members):
            name = rel.get('name', '')
            role = rel.get('role', '')
            relation_to_case = rel.get('relation_to_case', '')
            label = f"{name}\n({role})"
            if relation_to_case:
                label += f"\n[{relation_to_case}]"

            G.add_node(name, label=label, layer=1)
            G.add_edge(center_name, name, label=group_name)

            x = x_base + mem_idx * (x_step * 0.5)
            y = -y_offset
            pos[name] = (x, y)
            all_leafs.append(name)

    # 增大画布以容纳更大字体和更多文字
    fig, ax = plt.subplots(figsize=(max(16, len(all_leafs) * 3.5), max(11, len(all_leafs) * 1.5)))

    # 手动调整中心节点位置
    pos[center_name] = (0, 1.0)

    # 绘制节点
    node_colors = ['#E8F4F8'] * len(G.nodes())
    center_idx = list(G.nodes()).index(center_name)
    node_colors[center_idx] = '#2E86AB'

    nx.draw_networkx_nodes(G, pos, ax=ax, node_color=node_colors, node_size=5000,
                           edgecolors='#1B4965', linewidths=2)

    # 绘制边
    nx.draw_networkx_edges(G, pos, ax=ax, arrowstyle='->', arrowsize=20,
                           edge_color='#5FA8D3', node_size=5000, width=2)

    # 绘制标签（叶子节点）
    labels = {n: G.nodes[n]['label'] for n in G.nodes()}
    # 先画所有节点标签
    nx.draw_networkx_labels(G, pos, labels, ax=ax, font_size=11,
                            font_family='sans-serif', font_color='#333333')
    # 中心节点字体更大更醒目
    label_pos = {k: v for k, v in pos.items()}
    nx.draw_networkx_labels(G, label_pos, {center_name: labels[center_name]},
                            ax=ax, font_size=13, font_family='sans-serif',
                            font_color='white', font_weight='bold')

    # 边标签
    edge_labels = {(u, v): d['label'] for u, v, d in G.edges(data=True)}
    nx.draw_networkx_edge_labels(G, pos, edge_labels, ax=ax, font_size=10,
                                 font_family='sans-serif', label_pos=0.5,
                                 bbox=dict(boxstyle='round,pad=0.3',
                                           facecolor='white', edgecolor='none', alpha=0.9))

    ax.set_title(title, fontsize=18, fontweight='bold', pad=25)
    ax.axis('off')
    plt.tight_layout()
    plt.savefig(output_path, dpi=200, bbox_inches='tight', facecolor='white')
    plt.close()
    return output_path


def main():
    parser = argparse.ArgumentParser(description="生成案件可视化图表")
    parser.add_argument("--type", "-t", required=True,
                        choices=["timeline", "relationship"],
                        help="图表类型：timeline（时间轴）或 relationship（人物关系树）")
    parser.add_argument("--data", "-d", required=True,
                        help="JSON 格式数据文件路径（或直接传入 JSON 字符串）")
    parser.add_argument("--output", "-o", required=True, help="输出 PNG 文件路径")
    parser.add_argument("--title", "-T", default=None, help="图表标题")
    args = parser.parse_args()

    data_path = Path(args.data)
    if data_path.exists():
        data = json.loads(data_path.read_text(encoding="utf-8"))
    else:
        data = json.loads(args.data)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if args.type == "timeline":
        title = args.title or "案件事实时间轴"
        generate_timeline(data, str(output_path), title)
    else:
        title = args.title or "人物关系图"
        generate_relationship_tree(data.get("center"), data.get("relationships", []),
                                   str(output_path), title)

    print(f"✅ 图表已生成：{output_path}")


if __name__ == "__main__":
    main()
