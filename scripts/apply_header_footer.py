#!/usr/bin/env python3
"""
页眉页脚页码注入脚本
将模板文档的页眉、页脚、页码格式复制到目标文档中。
"""

import argparse
import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

# 命名空间
NSMAP = {
    'ct': 'http://schemas.openxmlformats.org/package/2006/content-types',
    'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
    'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
    'rel': 'http://schemas.openxmlformats.org/package/2006/relationships',
}

for prefix, uri in NSMAP.items():
    ET.register_namespace(prefix, uri)


def extract_docx(docx_path, extract_dir):
    with zipfile.ZipFile(docx_path, 'r') as z:
        z.extractall(extract_dir)


def repack_docx(extract_dir, output_path):
    with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(extract_dir):
            for file in files:
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, extract_dir)
                z.write(file_path, arcname)


def copy_header_footer_media(template_dir, target_dir):
    """复制模板中的 header1.xml, footer1.xml 和媒体文件到目标文档"""
    
    # 确保目标目录存在
    target_word = os.path.join(target_dir, 'word')
    target_media = os.path.join(target_word, 'media')
    target_rels = os.path.join(target_word, '_rels')
    os.makedirs(target_media, exist_ok=True)
    os.makedirs(target_rels, exist_ok=True)
    
    # 复制 header1.xml 和 footer1.xml
    for fname in ['header1.xml', 'footer1.xml']:
        src = os.path.join(template_dir, 'word', fname)
        dst = os.path.join(target_word, fname)
        if os.path.exists(src):
            shutil.copy2(src, dst)
    
    # 复制 header/footer 的关系文件
    template_rels = os.path.join(template_dir, 'word', '_rels')
    for fname in os.listdir(template_rels):
        if fname.startswith('header') or fname.startswith('footer'):
            src = os.path.join(template_rels, fname)
            dst = os.path.join(target_rels, fname)
            shutil.copy2(src, dst)
    
    # 复制媒体文件（避免覆盖已有文件，重命名冲突）
    template_media = os.path.join(template_dir, 'word', 'media')
    if os.path.exists(template_media):
        existing_files = set(os.listdir(target_media))
        for fname in os.listdir(template_media):
            dst_name = fname
            # 如果目标中已存在同名文件，先检查内容是否相同
            if fname in existing_files:
                src_path = os.path.join(template_media, fname)
                dst_path = os.path.join(target_media, fname)
                with open(src_path, 'rb') as f1, open(dst_path, 'rb') as f2:
                    if f1.read() == f2.read():
                        continue  # 内容相同，无需复制
                # 内容不同，重命名
                base, ext = os.path.splitext(fname)
                counter = 1
                while dst_name in existing_files:
                    dst_name = f"{base}_{counter}{ext}"
                    counter += 1
            shutil.copy2(os.path.join(template_media, fname), os.path.join(target_media, dst_name))


def update_content_types(target_dir):
    """更新 [Content_Types].xml，确保 header、footer 及媒体文件的 Override 存在"""
    ct_path = os.path.join(target_dir, '[Content_Types].xml')
    tree = ET.parse(ct_path)
    root = tree.getroot()
    
    ct_ns = 'http://schemas.openxmlformats.org/package/2006/content-types'

    # 仅当对应部件实际存在时才注册 Override（支持仅页眉、无页脚的模板）
    needed = []
    if os.path.exists(os.path.join(target_dir, 'word', 'header1.xml')):
        needed.append(('/word/header1.xml', 'application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml'))
    if os.path.exists(os.path.join(target_dir, 'word', 'footer1.xml')):
        needed.append(('/word/footer1.xml', 'application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml'))
    
    existing_parts = set()
    for override in root.findall(f'{{{ct_ns}}}Override'):
        existing_parts.add(override.get('PartName'))
    
    for part_name, content_type in needed:
        if part_name not in existing_parts:
            override = ET.SubElement(root, f'{{{ct_ns}}}Override')
            override.set('PartName', part_name)
            override.set('ContentType', content_type)
    
    # 添加媒体文件的 content type
    media_dir = os.path.join(target_dir, 'word', 'media')
    if os.path.exists(media_dir):
        ext_to_ct = {
            '.png': 'image/png',
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.gif': 'image/gif',
            '.bmp': 'image/bmp',
            '.tiff': 'image/tiff',
            '.emf': 'image/x-emf',
            '.wmf': 'image/x-wmf',
            '.svg': 'image/svg+xml',
        }
        for fname in os.listdir(media_dir):
            ext = os.path.splitext(fname)[1].lower()
            ct = ext_to_ct.get(ext)
            if ct:
                part_name = f'/word/media/{fname}'
                if part_name not in existing_parts:
                    override = ET.SubElement(root, f'{{{ct_ns}}}Override')
                    override.set('PartName', part_name)
                    override.set('ContentType', ct)
    
    tree.write(ct_path, xml_declaration=True, encoding='UTF-8')


def remove_footer(target_dir):
    """模板不含页脚时，移除目标文档的页脚部件、引用及仅被页脚引用的媒体"""
    import glob
    rel_ns = 'http://schemas.openxmlformats.org/package/2006/relationships'

    # 1. 从 document.xml.rels 移除 footer 关系，收集其引用的媒体
    rels_path = os.path.join(target_dir, 'word', '_rels', 'document.xml.rels')
    footer_media = []
    if os.path.exists(rels_path):
        tree = ET.parse(rels_path)
        root = tree.getroot()
        for rel in list(root.findall(f'{{{rel_ns}}}Relationship')):
            if 'footer' in (rel.get('Type') or ''):
                tgt = rel.get('Target') or ''
                if 'media/' in tgt:
                    footer_media.append(tgt.split('media/')[-1])
                root.remove(rel)
        tree.write(rels_path, xml_declaration=True, encoding='UTF-8')

    # 2. 删除 footer 部件及其 rels
    for f in ['word/footer1.xml', 'word/_rels/footer1.xml.rels']:
        p = os.path.join(target_dir, f)
        if os.path.exists(p):
            os.remove(p)

    # 3. Content_Types 移除 footer Override
    ct_path = os.path.join(target_dir, '[Content_Types].xml')
    if os.path.exists(ct_path):
        tree = ET.parse(ct_path)
        root = tree.getroot()
        for ov in list(root):
            if ov.tag.endswith('}Override') and ov.get('PartName') == '/word/footer1.xml':
                root.remove(ov)
        tree.write(ct_path, xml_declaration=True, encoding='UTF-8')

    # 4. 删除仅被 footer 引用的媒体（header 引用的保留）
    media_dir = os.path.join(target_dir, 'word', 'media')
    if os.path.exists(media_dir):
        remaining_rels = ''
        for rf in glob.glob(os.path.join(target_dir, 'word', '_rels', '*.rels')):
            with open(rf, encoding='utf-8') as fh:
                remaining_rels += fh.read()
        for fname in footer_media:
            if ('media/' + fname) not in remaining_rels:
                p = os.path.join(media_dir, fname)
                if os.path.exists(p):
                    os.remove(p)


def update_document_rels(template_dir, target_dir):
    """更新 word/_rels/document.xml.rels，添加对 header/footer 的引用"""
    rels_path = os.path.join(target_dir, 'word', '_rels', 'document.xml.rels')
    tree = ET.parse(rels_path)
    root = tree.getroot()
    
    rel_ns = 'http://schemas.openxmlformats.org/package/2006/relationships'
    
    # 读取模板的关系文件以确定正确的 Target 和 Type
    template_rels_path = os.path.join(template_dir, 'word', '_rels', 'document.xml.rels')
    template_tree = ET.parse(template_rels_path)
    template_root = template_tree.getroot()
    
    # 收集目标中已有的 relationship id
    existing_ids = set()
    existing_targets = set()
    for rel in root.findall(f'{{{rel_ns}}}Relationship'):
        existing_ids.add(rel.get('Id'))
        existing_targets.add(rel.get('Target'))
    
    # 从模板中复制 header/footer 关系到目标
    for rel in template_root.findall(f'{{{rel_ns}}}Relationship'):
        rel_type = rel.get('Type')
        if 'header' in rel_type or 'footer' in rel_type:
            target = rel.get('Target')
            rid = rel.get('Id')
            
            # 检查是否已存在相同 Target 的关系
            if target in existing_targets:
                continue
            
            # 确保 Id 不冲突
            while rid in existing_ids:
                rid = rid + '_copy'
            existing_ids.add(rid)
            existing_targets.add(target)
            
            new_rel = ET.SubElement(root, f'{{{rel_ns}}}Relationship')
            new_rel.set('Id', rid)
            new_rel.set('Type', rel_type)
            new_rel.set('Target', target)
    
    tree.write(rels_path, xml_declaration=True, encoding='UTF-8')


def update_document_xml(target_dir):
    """在 document.xml 的 sectPr 中添加 headerReference 和 footerReference"""
    doc_path = os.path.join(target_dir, 'word', 'document.xml')
    tree = ET.parse(doc_path)
    root = tree.getroot()
    
    w_ns = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    r_ns = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    
    # 读取 document.xml.rels 获取 header/footer 的 rId
    rels_path = os.path.join(target_dir, 'word', '_rels', 'document.xml.rels')
    rels_tree = ET.parse(rels_path)
    rels_root = rels_tree.getroot()
    rel_ns = 'http://schemas.openxmlformats.org/package/2006/relationships'
    
    header_rid = None
    footer_rid = None
    for rel in rels_root.findall(f'{{{rel_ns}}}Relationship'):
        rel_type = rel.get('Type')
        if 'header' in rel_type and not header_rid:
            header_rid = rel.get('Id')
        if 'footer' in rel_type and not footer_rid:
            footer_rid = rel.get('Id')
    
    if not header_rid and not footer_rid:
        print("警告：未找到页眉或页脚的关系引用")
        return
    
    # 找到所有 sectPr 元素（通常在 body 末尾）
    for sectPr in root.iter(f'{{{w_ns}}}sectPr'):
        # 移除已有的 headerReference 和 footerReference（避免重复）
        for child in list(sectPr):
            if child.tag in [f'{{{w_ns}}}headerReference', f'{{{w_ns}}}footerReference']:
                sectPr.remove(child)
        
        # 插入新的引用（放在 sectPr 的最前面）
        insert_idx = 0
        if header_rid:
            header_ref = ET.Element(f'{{{w_ns}}}headerReference')
            header_ref.set(f'{{{r_ns}}}id', header_rid)
            header_ref.set(f'{{{w_ns}}}type', 'default')
            sectPr.insert(insert_idx, header_ref)
            insert_idx += 1
        
        if footer_rid:
            footer_ref = ET.Element(f'{{{w_ns}}}footerReference')
            footer_ref.set(f'{{{r_ns}}}id', footer_rid)
            footer_ref.set(f'{{{w_ns}}}type', 'default')
            sectPr.insert(insert_idx, footer_ref)
            insert_idx += 1
    
    tree.write(doc_path, xml_declaration=True, encoding='UTF-8')


def main():
    parser = argparse.ArgumentParser(description='将页眉页脚页码模板应用到目标Word文档')
    parser.add_argument('--input', '-i', required=True, help='目标Word文档路径')
    parser.add_argument('--template', '-t', required=True, help='页眉页脚页码模板路径')
    parser.add_argument('--output', '-o', help='输出路径（默认覆盖输入文件）')
    args = parser.parse_args()
    
    input_path = os.path.expanduser(args.input)
    template_path = os.path.expanduser(args.template)
    output_path = os.path.expanduser(args.output) if args.output else input_path
    
    if not os.path.exists(input_path):
        print(f"错误：目标文件不存在：{input_path}")
        sys.exit(1)
    if not os.path.exists(template_path):
        print(f"错误：模板文件不存在：{template_path}")
        sys.exit(1)
    
    with tempfile.TemporaryDirectory() as tmpdir:
        target_dir = os.path.join(tmpdir, 'target')
        template_dir = os.path.join(tmpdir, 'template')
        
        extract_docx(input_path, target_dir)
        extract_docx(template_path, template_dir)
        
        copy_header_footer_media(template_dir, target_dir)

        # 模板不含页脚时，移除目标文档的页脚
        template_rels_path = os.path.join(template_dir, 'word', '_rels', 'document.xml.rels')
        template_has_footer = False
        if os.path.exists(template_rels_path):
            with open(template_rels_path, encoding='utf-8') as f:
                template_has_footer = 'footer' in f.read()
        if not template_has_footer:
            remove_footer(target_dir)

        update_content_types(target_dir)
        update_document_rels(template_dir, target_dir)
        update_document_xml(target_dir)
        
        repack_docx(target_dir, output_path)
    
    print(f"✅ 页眉页脚页码已应用：{output_path}")


if __name__ == '__main__':
    main()
