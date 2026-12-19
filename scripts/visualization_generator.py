#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
可视化图表生成工具

为刑事案件生成三种核心可视化图表：
1. 案件时间轴图
2. 法律关系图
3. 量刑对比雷达图

用法示例:
  # 时间轴图
  python3 visualization_generator.py \
    --type timeline \
    --input events.json \
    --output ~/Desktop/案件时间轴.png

  # 法律关系图
  python3 visualization_generator.py \
    --type network \
    --input relations.json \
    --output ~/Desktop/法律关系图.png

  # 量刑对比雷达图
  python3 visualization_generator.py \
    --type radar \
    --input sentencing.json \
    --output ~/Desktop/量刑对比雷达图.png
"""

import argparse
import json
import math
import os
import sys
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager

# 尝试加载中文字体
CHINESE_FONT_PROP = None
CHINESE_FONT_CANDIDATES = [
    'Arial Unicode MS',
    'Heiti TC',
    'STHeiti',
    'PingFang SC',
    'SimHei',
    'WenQuanYi Micro Hei',
]

for font_name in CHINESE_FONT_CANDIDATES:
    try:
        path = font_manager.findfont(font_name)
        if 'DejaVu' not in path:
            CHINESE_FONT_PROP = font_manager.FontProperties(fname=path)
            plt.rcParams['font.family'] = CHINESE_FONT_PROP.get_name()
            break
    except Exception:
        continue

plt.rcParams['axes.unicode_minus'] = False


def get_skill_path():
    return Path(__file__).resolve().parent.parent


def parse_date(date_str):
    """解析多种日期格式"""
    formats = ['%Y-%m-%d', '%Y/%m/%d', '%Y年%m月%d日', '%Y-%m']
    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue
    return None


def generate_timeline(data, output_path, title='案件时间轴'):
    """生成案件时间轴图"""
    events = data.get('events', [])
    if not events:
        print("错误：时间轴事件列表为空")
        return False
    
    # 解析日期并排序
    parsed_events = []
    for e in events:
        dt = parse_date(e.get('date', ''))
        if dt:
            parsed_events.append((dt, e.get('title', ''), e.get('description', '')))
    
    parsed_events.sort(key=lambda x: x[0])
    
    fig, ax = plt.subplots(figsize=(14, max(6, len(parsed_events) * 1.2)))
    
    # 绘制时间轴主线
    y_positions = list(range(len(parsed_events)))
    min_date = min(e[0] for e in parsed_events)
    max_date = max(e[0] for e in parsed_events)
    date_range = (max_date - min_date).days
    if date_range == 0:
        date_range = 1
    
    colors = ['#2E86AB', '#A23B72', '#F18F01', '#C73E1D', '#3B1F2B']
    
    for i, (dt, event_title, desc) in enumerate(parsed_events):
        x = (dt - min_date).days
        color = colors[i % len(colors)]
        
        # 绘制事件点和连线
        ax.scatter(x, i, s=200, c=color, zorder=5, edgecolors='white', linewidths=2)
        ax.plot([x, x], [i, i - 0.3], color=color, linewidth=2, zorder=4)
        
        # 添加事件文本
        date_str = dt.strftime('%Y-%m-%d')
        text = f"{date_str}\n{event_title}"
        if desc:
            text += f"\n({desc})"
        
        ax.text(x + date_range * 0.02, i, text, va='center', fontsize=11,
                bbox=dict(boxstyle='round,pad=0.5', facecolor='#f8f9fa', edgecolor=color, alpha=0.9))
    
    # 设置坐标轴
    ax.set_yticks([])
    ax.set_xlim(-date_range * 0.05, date_range * 1.4)
    ax.set_ylim(-0.8, len(parsed_events) - 0.2)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_visible(False)
    ax.set_xlabel('日期', fontsize=12)
    ax.set_title(title, fontsize=16, fontweight='bold', pad=20)
    
    # 添加时间跨度标注
    if len(parsed_events) >= 2:
        span_days = (max_date - min_date).days
        span_text = f"时间跨度：{span_days}天"
        if span_days >= 30:
            span_text += f"（约{span_days // 30}个月）"
        fig.text(0.5, 0.02, span_text, ha='center', fontsize=10, style='italic')
    
    plt.tight_layout()
    plt.subplots_adjust(bottom=0.1)
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"✅ 时间轴图已保存: {output_path}")
    return True


def generate_network(data, output_path, title='法律关系图'):
    """生成法律关系网络图"""
    nodes = data.get('nodes', [])
    edges = data.get('edges', [])
    
    if not nodes:
        print("错误：节点列表为空")
        return False
    
    fig, ax = plt.subplots(figsize=(12, 10))
    
    # 为节点分配位置（简单的圆形布局）
    node_positions = {}
    center_nodes = [n for n in nodes if n.get('type') == 'center']
    other_nodes = [n for n in nodes if n.get('type') != 'center']
    
    if center_nodes:
        # 中心节点在中心
        node_positions[center_nodes[0]['id']] = (0.5, 0.5)
        radius = 0.35
        angle_step = 2 * math.pi / max(len(other_nodes), 1)
        for i, node in enumerate(other_nodes):
            angle = i * angle_step
            x = 0.5 + radius * math.cos(angle)
            y = 0.5 + radius * math.sin(angle)
            node_positions[node['id']] = (x, y)
    else:
        # 没有中心节点时，均匀分布
        radius = 0.4
        angle_step = 2 * math.pi / max(len(nodes), 1)
        for i, node in enumerate(nodes):
            angle = i * angle_step
            x = 0.5 + radius * math.cos(angle)
            y = 0.5 + radius * math.sin(angle)
            node_positions[node['id']] = (x, y)
    
    # 绘制连线
    edge_colors = {
        '委托': '#2E86AB',
        '侵害': '#C73E1D',
        '合作': '#F18F01',
        '对抗': '#A23B72',
        '亲属': '#3B1F2B',
        '默认': '#6c757d'
    }
    
    for edge in edges:
        source = edge.get('source')
        target = edge.get('target')
        if source in node_positions and target in node_positions:
            x1, y1 = node_positions[source]
            x2, y2 = node_positions[target]
            edge_type = edge.get('type', '默认')
            color = edge_colors.get(edge_type, edge_colors['默认'])
            
            ax.plot([x1, x2], [y1, y2], color=color, linewidth=2, alpha=0.7, zorder=1)
            
            # 添加关系标签
            label = edge.get('label', '')
            if label:
                mid_x, mid_y = (x1 + x2) / 2, (y1 + y2) / 2
                ax.text(mid_x, mid_y, label, fontsize=9, ha='center', va='center',
                        bbox=dict(boxstyle='round,pad=0.3', facecolor='white', edgecolor=color, alpha=0.9),
                        zorder=3)
    
    # 绘制节点
    node_colors = {
        'person': '#2E86AB',
        'company': '#F18F01',
        'court': '#6c757d',
        'center': '#C73E1D',
        'default': '#495057'
    }
    
    for node in nodes:
        node_id = node['id']
        if node_id not in node_positions:
            continue
        x, y = node_positions[node_id]
        node_type = node.get('type', 'default')
        color = node_colors.get(node_type, node_colors['default'])
        size = 3000 if node_type == 'center' else 2000
        
        ax.scatter(x, y, s=size, c=color, zorder=4, edgecolors='white', linewidths=3)
        
        label = node.get('label', node_id)
        ax.text(x, y, label, fontsize=11, ha='center', va='center',
                color='white', fontweight='bold', zorder=5)
        
        # 添加角色说明
        role = node.get('role', '')
        if role:
            ax.text(x, y - 0.06, role, fontsize=9, ha='center', va='top',
                    color='#495057', style='italic', zorder=5)
    
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis('off')
    ax.set_title(title, fontsize=16, fontweight='bold', pad=20)
    
    # 添加图例
    legend_elements = []
    for etype, color in edge_colors.items():
        if any(e.get('type', '默认') == etype for e in edges):
            legend_elements.append(plt.Line2D([0], [0], color=color, lw=2, label=etype))
    if legend_elements:
        ax.legend(handles=legend_elements, loc='upper right', fontsize=9, framealpha=0.9)
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"✅ 法律关系图已保存: {output_path}")
    return True


def generate_radar(data, output_path, title='量刑对比雷达图'):
    """生成量刑对比雷达图"""
    scenarios = data.get('scenarios', [])
    dimensions = data.get('dimensions', [])
    
    if not scenarios or not dimensions:
        print("错误：情景或维度列表为空")
        return False
    
    fig, ax = plt.subplots(figsize=(10, 10), subplot_kw=dict(projection='polar'))
    
    num_dims = len(dimensions)
    angles = [n / float(num_dims) * 2 * math.pi for n in range(num_dims)]
    angles += angles[:1]  # 闭合
    
    colors = ['#2E86AB', '#A23B72', '#F18F01', '#C73E1D']
    
    for i, scenario in enumerate(scenarios):
        values = scenario.get('values', [])
        if len(values) != num_dims:
            print(f"警告：情景 '{scenario.get('name')}' 的维度数量不匹配")
            continue
        
        values_closed = values + values[:1]
        color = colors[i % len(colors)]
        
        ax.plot(angles, values_closed, 'o-', linewidth=2, label=scenario.get('name', f'情景{i+1}'), color=color)
        ax.fill(angles, values_closed, alpha=0.15, color=color)
    
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(dimensions, fontsize=11)
    ax.set_ylim(0, data.get('max_value', 10))
    ax.set_title(title, fontsize=16, fontweight='bold', pad=30)
    ax.legend(loc='upper right', bbox_to_anchor=(1.3, 1.1), fontsize=10)
    ax.grid(True, linestyle='--', alpha=0.6)
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"✅ 量刑对比雷达图已保存: {output_path}")
    return True


def main():
    parser = argparse.ArgumentParser(description='刑事案件可视化图表生成工具')
    parser.add_argument('--type', '-t', required=True,
                        choices=['timeline', 'network', 'radar'],
                        help='图表类型')
    parser.add_argument('--input', '-i', required=True,
                        help='输入数据文件路径（JSON格式）')
    parser.add_argument('--output', '-o', required=True,
                        help='输出图片路径（PNG格式）')
    parser.add_argument('--title', default=None, help='图表标题')
    
    args = parser.parse_args()
    
    if not os.path.exists(args.input):
        print(f"错误：输入文件不存在 {args.input}")
        sys.exit(1)
    
    with open(args.input, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    title = args.title or {
        'timeline': '案件时间轴',
        'network': '法律关系图',
        'radar': '量刑对比雷达图'
    }.get(args.type)
    
    success = False
    if args.type == 'timeline':
        success = generate_timeline(data, args.output, title)
    elif args.type == 'network':
        success = generate_network(data, args.output, title)
    elif args.type == 'radar':
        success = generate_radar(data, args.output, title)
    
    if not success:
        sys.exit(1)


if __name__ == '__main__':
    main()
