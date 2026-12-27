# Word 文档生成与案件文件管理指南

本文件详述刑事辩护文书的 Word 生成规范、脚本调用方法、格式强制要求以及案件工作区管理规范。

## 一、文书生成与文件管理总流程

```
识别案件与文书类型
    ↓
检查/初始化案件工作区（init_case_workspace.py）
    ↓
【强制】调用 pre_generation_research.py 进行元典+中国法律资源库双源检索
    ↓
生成Markdown内容草稿（引用检索结果中的法条与案例）
    ↓
保存草稿到 01_分析草稿/（save_draft.py）
    保存检索报告到 04_references/
    ↓
用户确认内容
    ↓
调用 word_generator.py 生成 Word（使用唯一文件名）
    ↓
调用 apply_header_footer.py 注入页眉页脚页码
    ↓
保存到 02_正式文书/
    ↓
调用 update_case_index.py 更新案件总览
    ↓
如需合并庭审材料，调用 merge_court_documents.py 合并为庭审备忘录
    ↓
告知用户文件位置
```

## 二、严禁行为（一经发现立即纠正）

1. **严禁**不查看模板直接按照规则中的"输出格式标准"生成文书
2. **严禁**只输出Markdown格式而不生成Word文档
3. **严禁**修改模板的页眉、页脚、页码、页边距、字体、字号、行距、字符间距等格式设置
4. **严禁**自创标题层级或改变模板的结构布局
5. **严禁**使用与模板不一致的排版格式（如不同的行距、缩进、对齐方式等）
6. **严禁**生成Word后遗漏 `apply_header_footer.py` 步骤
7. **严禁**在未调用 `pre_generation_research.py` 进行前置检索的情况下直接生成法律文书

## 三、案件工作区自动初始化

任何案件在首次交互时，必须自动创建标准案件文件夹：

```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/init_case_workspace.py" \
  --name "嫌疑人姓名" \
  --crime "罪名"
```

**生成的文件夹结构**：
```
~/Desktop/{姓名}涉嫌{罪名}案材料/
├── 00_案件总览/
│   ├── 00_案件总览.md      ← 案件索引、已生成文书清单、待办事项
│   └── 归档清单.md          ← 结案时生成
├── 01_分析草稿/             ← 案情分析、策略方案、检索报告、判决预测
├── 02_正式文书/             ← 所有 Word 文书
├── 03_证据材料/             ← 证据目录、扫描件
├── 04_references/             ← 法条、类案、司法解释
├── 05_工作记录/
│   └── 办案日志.md          ← 每次操作的自动记录
└── 06_庭审材料/             ← 开庭材料合并文档
```

## 四、文书生成前强制检索（元典+中国法律资源库）

在撰写任何法律文书的 Markdown 草稿之前，**必须**先调用 `pre_generation_research.py` 进行双源检索。检索报告自动保存到 `04_references/` 目录，并作为文书内容的法规与案例依据。

### 调用命令

```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/pre_generation_research.py" \
  --name "张三" \
  --crime "帮助信息网络犯罪活动罪" \
  --queries "缓刑,明知认定" \
  --case-dir "$HOME/Desktop/张三涉嫌帮助信息网络犯罪活动罪案材料" \
  --limit 3
```

### 检索结果的使用要求

1. **法条引用**：辩护词、法律意见书、阅卷笔录中的法条原文必须来自前置检索结果（元典/中国法律资源库/本地双库）
2. **案例引用**：量刑辩护、取保候审申请等文书中引用的类案应优先来自元典案例检索或本地类案库
3. **不利信息处理**：若检索到对当事人不利的相反案例或从严司法解释，必须在文书中主动回应

## 五、中间产物自动落盘

分析类输出（M01、M02、M16、M18 等）必须保存为 Markdown 草稿：

```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/save_draft.py" \
  --name "嫌疑人姓名" \
  --crime "罪名" \
  --type "案情梳理与初步法律分析" \
  --file "/tmp/分析内容.md"
```

**必须落盘的文档类型**：
| 模块 | 保存文件名示例 |
|------|---------------|
| M01 案情梳理 | `YYYYMMDD_案情梳理与初步法律分析.md` |
| M02 辩护策略 | `YYYYMMDD_辩护策略方案.md` |
| M16 法律检索 | `YYYYMMDD_法律法规检索报告.md` |
| M18 判决预测 | `YYYYMMDD_案件分析报告.md` |
| 任何 Word 文书的 Markdown 草稿 | `YYYYMMDD_文书名称_草稿.md` |

## 五、Word 文档生成完整流程

### 步骤1：生成Markdown格式草稿
- 根据案情撰写完整的法律文书内容
- 使用标准Markdown格式（#标题、##一级标题等）
- 展示给用户确认内容

### 步骤2：保存草稿
```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/save_draft.py" \
  --name "张三" --crime "诈骗罪" \
  --type "取保候审申请书_草稿" \
  --file "/tmp/草稿.md"
```

### 步骤3：生成Word文档
```bash
# 获取唯一文件名（防止覆盖）
UNIQUE_PATH=$("$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/get_unique_filename.py" \
  --dir "$HOME/Desktop/张三涉嫌诈骗案材料/02_正式文书" \
  --filename "20260414_张三_涉嫌诈骗罪_取保候审申请书.docx")

# 生成 Word
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/word_generator.py" \
  /tmp/草稿.md \
  -t "取保候审申请书" \
  -n "张三" \
  -c "诈骗罪" \
  -o "$UNIQUE_PATH"
```

### 步骤4：应用页眉页脚页码（强制）
```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/apply_header_footer.py" \
  --input "$UNIQUE_PATH" \
  --template "$HOME/.agents/skills/criminal-defense-assistant/assets/页眉页脚页码模板.docx"
```

### 步骤5：更新案件总览
```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/update_case_index.py" \
  --case-dir "$HOME/Desktop/张三涉嫌诈骗案材料" \
  --file "20260414_张三_涉嫌诈骗罪_取保候审申请书.docx" \
  --type "取保候审申请书"
```

### 步骤6：告知用户结果
> "取保候审申请书已生成，保存路径：~/Desktop/张三涉嫌诈骗案材料/02_正式文书/20260414_张三_涉嫌诈骗罪_取保候审申请书.docx"

## 六、支持的文书类型（-t 参数）

| 阶段 | 支持的文书类型 |
|------|---------------|
| 侦查阶段 | 取保候审申请书、不提请批准逮捕律师意见书、羁押必要性审查申请书、侦查阶段法律意见书、管辖异议申请书、回避申请书、会见笔录提纲 |
| 审查起诉阶段 | 律师意见书、调查取证申请书、非法证据排除申请书 |
| 审判阶段 | 辩护词、二审辩护词、质证意见书、证据目录、发问提纲、庭前会议申请书、通知证人出庭申请书、通知鉴定人出庭申请书、延期审理申请书、刑事上诉状、刑事再审申诉书 |

## 七、格式规范

⚠️ **所有刑事辩护助手生成的Word文档，必须严格按照以下格式设置，不得有任何偏差。**

| 检查项 | 标准要求 | 强制要求 |
|--------|----------|----------|
| **页眉** | **北京天驰君泰律师事务所Logo**（图片形式，位于页眉居中位置） | ✅ 必须一致 |
| **页脚** | **第一行**：北京 • 上海 • 杭州 • 深圳 • 天津 • 长春 • 南京 • 郑州 • 成都 • 福州 • 苏州 • 合肥 • 武汉 • 太原 • 重庆 • 广州 • 珠海 • 宁波 • 济南 • 银川 • 海口 • 昆明 • 沈阳 • 南昌 • 呼和浩特 • 无锡 • 西安 • 泉州<br>**第二行**：杭州办公室：杭州市滨江区科技馆街888号中海发展大厦T3六层（310051）&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;电话：+86-571-8668 1860 | ✅ 必须一致 |
| **页码** | 页脚右侧显示阿拉伯数字页码（如"1"、"2"） | ✅ 必须一致 |
| **纸张** | A4 (21.00cm × 29.70cm) | ✅ 必须一致 |
| **页边距** | 上2.54cm / 下2.54cm / 左3.17cm / 右3.17cm | ✅ 必须一致 |
| **脚注格式** | **页面底端**，编号格式、字体字号、行距等必须与模板完全一致 | ✅ 必须一致 |
| **案件标题** | 宋体，2号（22pt），加粗，居中 | ✅ 必须一致 |
| **文书标题** | 宋体，2号（22pt），加粗，居中 | ✅ 必须一致 |
| **抬头（检察院/法院）** | 仿宋，3号（16pt），加粗，顶格左对齐 | ✅ 必须一致 |
| **称呼** | 仿宋，3号（16pt），加粗，两端对齐 | ✅ 必须一致 |
| **一级标题**（"一、……"） | 黑体，3号（16pt），首行缩进两字符（1.13cm） | ✅ 必须一致 |
| **二级标题**（"（一）……"） | 楷体，3号（16pt），首行缩进两字符（1.13cm） | ✅ 必须一致 |
| **三级标题**（"1.……"） | 仿宋，3号（16pt），加粗，首行缩进两字符（1.13cm） | ✅ 必须一致 |
| **正文** | 仿宋，3号（16pt），不加粗，两端对齐，首行缩进两字符（1.13cm） | ✅ 必须一致 |
| **行距** | 固定值29磅（公文每页约22行） | ✅ 必须一致 |
| **字符间距** | 保持与模板相同的字符间距设置（标准间距） | ✅ 必须一致 |
| **段间距** | 段前0、段后0 | ✅ 必须一致 |
| **落款** | 仿宋，3号（16pt），右对齐 | ✅ 必须一致 |
| **日期** | 仿宋，3号（16pt），右对齐 | ✅ 必须一致 |
| **此致后的收信方** | 仿宋，3号（16pt），不加粗，两端对齐 | ✅ 必须一致 |

## 八、可视化图表生成规范（强制）

在制作阅卷笔录、案情梳理等需要可视化分析的文档时，**严禁**再使用 ASCII 字符画或纯文本表格作为人物关系图和时间轴。必须调用 `generate_chart.py` 生成美观的 PNG 图片，并通过 Markdown 图片语法嵌入，由 `word_generator.py` 自动插入 Word。

### 1. 人物关系树状图

```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/generate_chart.py" \
  -t relationship \
  -d '{
    "center": {"name": "张三", "role": "犯罪嫌疑人"},
    "relationships": [
      {"name": "李四", "role": "被害人", "relation_to_center": "同事", "relation_to_case": "被指控为被害人"},
      {"name": "王五", "role": "证人", "relation_to_center": "同事", "relation_to_case": "目击事发经过"}
    ]
  }' \
  -o "$HOME/Desktop/张三涉嫌故意伤害案材料/03_证据材料/人物关系图.png" \
  -T "人物关系图"
```

Markdown 嵌入：
```markdown
![人物关系图](~/Desktop/张三涉嫌故意伤害案材料/03_证据材料/人物关系图.png)
```

### 2. 案件事实时间轴

```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/generate_chart.py" \
  -t timeline \
  -d '[
    {"date":"2024.1.5","event":"张三与李四发生争执","people":"张三、李四、王五","source":"张三供述【卷二】"},
    {"date":"2024.1.5","event":"张三拨打110报警","people":"张三","source":"接处警记录【卷一】"}
  ]' \
  -o "$HOME/Desktop/张三涉嫌故意伤害案材料/03_证据材料/案件事实时间轴.png" \
  -T "案件事实时间轴"
```

Markdown 嵌入：
```markdown
![案件事实时间轴](~/Desktop/张三涉嫌故意伤害案材料/03_证据材料/案件事实时间轴.png)
```

> **注意**：图片默认保存在 `03_证据材料/` 目录下，生成后务必在 Markdown 草稿中使用 `![描述](路径)` 语法引用，word_generator.py 会在生成 Word 时自动居中插入，宽度限制为 15cm。

## 八、审判阶段庭审材料合并要求（强制）

当 `06_庭审材料/` 目录下存在两份及以上Word文档时，**必须**将其按文件名排序合并为一份完整的庭审备忘录：

1. **合并文件命名**：`{YYYYMMDD}_{嫌疑人姓名}_涉嫌{具体罪名}_庭审备忘录.docx`
2. **分隔方式**：各部分之间插入**分页符**
3. **保存位置**：`06_庭审材料/`
4. **执行时机**：用户确认各独立文书内容无误并生成Word后，**立即自动执行合并**

**合并脚本调用**：
```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/merge_court_documents.py" \
  --case-dir "$HOME/Desktop/张三涉嫌诈骗案材料"
```

> 注：合并前，应先将发问提纲、质证意见书、辩护词等相关文档复制或保存到 `06_庭审材料/` 目录。

## 九、版本防覆盖机制

同一天生成同一份文书时，必须自动追加版本号：

```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/get_unique_filename.py" \
  --dir "$HOME/Desktop/张三涉嫌诈骗案材料/02_正式文书" \
  --filename "20260414_张三_涉嫌诈骗罪_辩护词.docx"
```

**输出示例**：
- 首次生成：`20260414_张三_涉嫌诈骗罪_辩护词.docx`
- 第二次生成：`20260414_张三_涉嫌诈骗罪_辩护词_v2.docx`
- 第三次生成：`20260414_张三_涉嫌诈骗罪_辩护词_v3.docx`

**快捷方式**：如文档已生成，可直接调用 `save_formal_doc.py` 一键保存并自动处理版本号：
```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/save_formal_doc.py" \
  --source "/path/to/辩护词.docx" \
  --name "张三" --crime "诈骗罪" \
  --type "辩护词"
```

## 十、结案归档（M15）

案件终结后，执行归档脚本：

```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/archive_case.py" \
  --case-dir "$HOME/Desktop/张三涉嫌诈骗案材料" \
  --copy
```

**脚本功能**：
1. 清理 `01_分析草稿/` 中的临时文件
2. 核对 `02_正式文书/` 中的文件命名是否规范
3. 生成 `00_案件总览/归档清单.md`
4. **生成 ZIP 压缩包**：`[日期]_[姓名]_[罪名]_归档.zip`
5. 如带 `--copy` 参数，额外生成归档副本文件夹（删除草稿文件夹，方便提交档案室）

## 十一、备用方案

如果脚本执行失败，则：
1. 将Markdown内容输出给用户
2. 告知用户："已生成文书内容，请复制到Word模板中"
3. 提供格式检查清单供用户核对

**模板库位置：** `templates/`
