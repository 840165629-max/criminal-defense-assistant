#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
批量文书生成脚本
根据JSON配置文件，一次性生成多份Word文书
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from datetime import datetime

SKILL_PATH = Path(__file__).resolve().parent.parent
APPLY_HEADER_FOOTER = SKILL_PATH / 'scripts' / 'apply_header_footer.py'
TEMPLATE_DOC = SKILL_PATH / 'assets' / '页眉页脚页码模板.docx'


def get_unique_filename(directory, filename):
    """获取唯一文件名"""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent))
    from get_unique_filename import get_unique_filename as _get_unique
    return _get_unique(directory, filename)


def generate_single_document(content_file, doc_type, suspect_name, crime_name, output_path, case_dir=None):
    """生成单份Word文档"""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent))
    from word_exporter import save_word_report
    from update_case_index import update_index

    try:
        md_content = Path(content_file).read_text(encoding='utf-8')
        save_word_report(
            md_content, str(output_path), doc_title=doc_type,
            suspect_name=suspect_name, crime_name=crime_name,
            skip_validation=True
        )
    except Exception as e:
        print(f"生成文书失败 [{doc_type}]: {e}")
        return False

    # 更新案件总览
    if case_dir and Path(case_dir).exists():
        update_index(str(case_dir), Path(output_path).name, doc_type)

    return True


def main():
    parser = argparse.ArgumentParser(description='批量生成刑事辩护文书')
    parser.add_argument('--config', '-c', required=True, help='JSON配置文件路径')
    parser.add_argument('--name', '-n', required=True, help='嫌疑人姓名')
    parser.add_argument('--crime', '-r', required=True, help='罪名')
    parser.add_argument('--case-dir', help='案件目录路径（可选，用于更新案件总览）')
    args = parser.parse_args()
    
    config_path = Path(args.config).expanduser()
    if not config_path.exists():
        print(f"配置文件不存在: {config_path}")
        sys.exit(1)
    
    with open(config_path, 'r', encoding='utf-8') as f:
        config = json.load(f)
    
    suspect_name = args.name
    crime_name = args.crime
    date_str = datetime.now().strftime('%Y%m%d')
    
    # 确定案件目录
    if args.case_dir:
        case_dir = Path(args.case_dir).expanduser()
    else:
        case_dir = Path.home() / 'Desktop' / f'{suspect_name}涉嫌{crime_name}案材料'
    
    formal_dir = case_dir / '02_正式文书'
    formal_dir.mkdir(parents=True, exist_ok=True)
    
    generated_files = []
    
    for item in config.get('documents', []):
        doc_type = item.get('type')
        content_file = Path(item.get('content_file')).expanduser()
        custom_name = item.get('output_name')
        
        if not content_file.exists():
            print(f"内容文件不存在，跳过: {content_file}")
            continue
        
        if custom_name:
            filename = custom_name
        else:
            filename = f"{date_str}_{suspect_name}_涉嫌{crime_name}_{doc_type}.docx"
        
        # 获取唯一文件名
        unique_filename = get_unique_filename(formal_dir, filename)
        output_path = formal_dir / unique_filename
        
        print(f"正在生成: {doc_type} -> {output_path.name}")
        success = generate_single_document(content_file, doc_type, suspect_name, crime_name, output_path, case_dir)
        
        if success:
            generated_files.append(str(output_path))
            print(f"  ✓ 生成成功: {output_path}")
        else:
            print(f"  ✗ 生成失败: {doc_type}")
    
    print(f"\n批量生成完成，共生成 {len(generated_files)} 份文书:")
    for fp in generated_files:
        print(f"  - {fp}")


if __name__ == '__main__':
    main()
