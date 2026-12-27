# 刑事辩护AI助手使用说明手册

> **版本**：v2.0  
> **适用对象**：刑事辩护律师及助理  
> **最后更新**：2026年4月

---

## 一、前言

本手册面向执业刑事辩护律师，系统介绍基于AI的刑事辩护智能助手（以下简称"本系统"）的安装配置、核心功能、操作流程及注意事项。本系统以**"直接生成可提交的Word文书"**为最终目标，覆盖从接案委托、阅卷分析、策略制定到出庭材料生成的刑事辩护全流程。

### 1.1 系统核心特点

- **文书生成即战力**：所有法律文书直接输出 `.docx` 格式，统一套用标准页眉页脚模板。生成前可自主选择是否添加封面和目录，无需二次排版
- **智能阅卷系统**：支持OCR批量识别卷宗，自动分析银行流水、发票、讯问笔录、鉴定意见，并生成结构化审查报告
- **证据矛盾自动标红**：构建全案时间轴，自动检测时空冲突、程序倒置、疲劳审讯等违法点
- **质证意见一键生成**：将阅卷发现的程序瑕疵和事实矛盾，自动映射为标准化的质证意见段落
- **本地数据安全**：卷宗信息支持本地AES加密存储，非正式文书支持敏感信息自动脱敏

---

## 二、安装与环境配置

### 2.1 系统要求

- **操作系统**：macOS / Linux / Windows（WSL2）
- **Python**：3.10 或以上
- **必备工具**：Tesseract OCR（用于卷宗图片识别）

### 2.2 快速安装

进入技能目录，执行一键安装脚本：

```bash
cd $HOME/.agents/skills/criminal-defense-assistant
chmod +x install.sh
./install.sh
```

或手动安装依赖：

```bash
pip3 install -r requirements.txt
```

### 2.3 安装 Tesseract OCR

**macOS**：
```bash
brew install tesseract tesseract-lang  # 需安装中文语言包
```

**Ubuntu/Debian**：
```bash
sudo apt-get install tesseract-ocr tesseract-ocr-chi-sim
```

### 2.4 目录结构说明

```
criminal-defense-assistant/
├── assets/               # 页眉页脚页码模板
├── laws/                 # 法律法规库（本地检索）
├── laws-lawtext/         # 法律条文原文库
├── references/           # 参考资料与使用手册
├── scripts/              # 核心功能脚本
├── templates/            # Word文书模板
├── tests/                # 单元测试
├── requirements.txt      # Python依赖
└── install.sh            # 安装脚本
```

---

## 三、核心工作流

### 3.1 标准办案流程图

```
接案 → 委托手续生成 → 案件工作区初始化 → 阅卷/OCR → 证据分析
  → 时间轴/关系图谱生成 → 辩护策略制定 → 法律文书生成
  → 自动质检 → 输出正式Word文档 → 归档
```

### 3.2 两条主路径

本系统所有功能可归为两条主路径：

| 路径 | 功能定位 | 典型输出 |
|------|----------|----------|
| **文书生成路径** | 基于案情直接生成各类法律文书 | `.docx` Word文档 |
| **智能阅卷路径** | 基于卷宗材料进行结构化分析和矛盾挖掘 | ``.docx` Word 分析报告 + `.png` 可视化图表 |

---

## 四、文书生成系统（M系列模块）

### 4.1 文书格式唯一标准

**强制规则**：所有刑事案件文书（含阅卷分析报告），无论侦查阶段、审查起诉阶段还是审判阶段，均统一使用**「审查起诉阶段法律意见书」的字体字号、行距缩进格式 + 「页眉页脚页码模板」的页眉页脚格式**。封面和目录为可选项，生成前会询问用户是否需要添加。

| 元素 | 格式标准 |
|------|----------|
| 案件标题 | 华文楷体，15pt，加粗，居中 |
| 文书标题 | 黑体，24pt，加粗，居中 |
| 抬头/称呼 | 黑体，15pt，加粗，两端对齐，首行缩进1.06cm |
| 正文/一级标题 | 宋体，15pt，首行缩进1.06cm，行距固定值28磅 |
| 落款/日期 | 宋体，15pt，右对齐 |
| 封面（可选） | 律师事务所名称（黑体22pt居中）+ 案件标题（华文楷体18pt居中）+ 文书标题（黑体26pt居中） |
| 目录（可选） | 插入Word自动目录域（`TOC \o "1-3" \h \z \u`），打开后按 F9 更新 |
| 页边距 | 上2.54cm / 下2.54cm / 左3.17cm / 右3.17cm |
| 页眉页脚 | 统一套用 `assets/页眉页脚页码模板.docx` |

### 4.2 封面与目录选项

生成 Word 文档前，系统会询问是否需要添加封面和目录：

- **封面**：包含律师事务所名称、案件标题、文书标题
- **目录**：自动插入 Word 目录域，打开文档后按 `F9` 即可更新页码

**命令行显式指定**（跳过交互询问）：
```bash
# 添加封面和目录
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/word_generator.py" input.md -t "辩护词" -n "张三" -c "诈骗罪" --include-cover-toc

# 不添加封面和目录
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/word_generator.py" input.md -t "辩护词" -n "张三" -c "诈骗罪" --no-include-cover-toc
```

阅卷分析类报告（如银行流水分析、笔录审查等）默认**不添加**封面和目录，若需要，可在生成后手动调用 `word_generator.py` 重新转换。

### 4.2 常用文书生成命令

所有文书均通过自然语言交互触发（由AI自动调用底层脚本），也可手动执行：

```bash
# 通用文档生成（命令行模式）
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/word_generator.py" input.md \
  -t "审查起诉阶段法律意见书" \
  -n "张三" -c "诈骗罪" \
  -o ~/Desktop/输出.docx
```

#### 4.2.1 委托手续（M03）

确认代理后，AI自动生成5份核心委托文件：
- 介绍信
- 律师事务所函
- 刑事辩护委托合同
- 授权委托书
- 律师会见在押犯罪嫌疑人/被告人专用介绍信（提单）

#### 4.2.2 侦查阶段文书（M05）

- 取保候审申请书
- 不予批准逮捕法律意见书
- 侦查阶段法律意见书

#### 4.2.3 审查起诉阶段文书（M06-M08）

- 审查起诉阶段法律意见书
- 阅卷笔录（支持"待补充内容"标记）
- 变更/补充起诉申请书
- 羁押必要性审查申请书

#### 4.2.4 审判阶段文书（M09-M11）

- 辩护词（一审/二审）
- 质证意见书
- 发问提纲
- 证据目录
- 刑事上诉状 / 再审申诉书
- 庭前会议申请书
- 证人/鉴定人出庭申请书

> **注意**：审判阶段文书与非审判阶段文书**格式完全一致**，不存在"开庭材料可用仿宋"等例外。

#### 4.2.5 程序性工具（M01-A, M12）

- **期限计算**：自动计算拘留、逮捕、审查起诉、一审、二审的关键节点和超期预警
- **会见提纲/笔录**：根据罪名自动生成针对性会见提纲
- **类案检索报告**：强制同时检索法律法规和类案，输出Word报告

---

## 五、智能阅卷系统

智能阅卷系统是本系统的核心竞争力，支持对扫描卷宗（PDF/图片）进行**批量OCR识别 → 证据类型自动分类 → 专项分析器自动审查 → 子报告生成**的全自动处理。

### 5.1 批量OCR与自动路由

将卷宗材料图片或扫描PDF放入同一目录，执行：

```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/ocr_evidence_extractor.py" \
  --input /path/to/案卷材料 \
  --output /path/to/分析结果
```

系统会自动识别以下证据类型，并调用对应分析器：

| 证据类型 | 识别依据 | 自动调用的分析器 |
|----------|----------|------------------|
| 银行流水 | "交易明细"、"卡号"、"收入/支出"等 | `bank_statement_analyzer.py` |
| 发票 | "发票代码"、"价税合计"、"购买方"等 | `invoice_analyzer.py` |
| 讯问/询问笔录 | "讯问笔录"、"被讯问人"、"侦查员"等 | `interrogation_analyzer.py` |
| 鉴定意见 | "司法鉴定"、"鉴定意见"、"检材"等 | `expert_opinion_analyzer.py` |
| 其他书证 | 未匹配上述类型 | 仅输出OCR文本 |

### 5.2 银行流水分析器

**输出内容**：
- 交易统计汇总（总收入、总支出、净流量）
- 按月收支柱状图（PNG）
- 交易对手方Top10及关系网络图（PNG）
- 大额交易筛选清单（默认阈值：10万元，可自定义）
- 余额异常波动标记

**使用示例**：
```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/bank_statement_analyzer.py" \
  /path/to/流水.csv \
  --output ./流水分析报告.md \
  --threshold 50000
```

### 5.3 发票分析器

**输出内容**：
- 发票字段结构化提取（代码、号码、金额、购销方）
- 重复发票检测
- 连号发票串号检测
- 零金额/负金额异常标记

**使用示例**：
```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/invoice_analyzer.py" \
  /path/to/发票目录/ \
  --output ./发票分析报告.md
```

### 5.4 讯问笔录时空一致性分析器

**核心审查点**：

1. **侦查人员时间冲突**：同一侦查员在同一时段出现在两份不同笔录中
2. **被讯问人时间冲突**：同一人在同一时段接受两次讯问/询问
3. **讯问地点合法性**：自动标记宾馆、车里、茶楼等非羁押场所的讯问
4. **单次讯问时长**：>12小时标黄（疲劳审讯风险），>24小时标红（重大程序违法）

**输出**：Markdown格式的《讯问/询问笔录时空一致性审查报告》

```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/interrogation_analyzer.py" \
  /path/to/笔录目录/ \
  --output ./笔录审查报告.md
```

### 5.5 鉴定意见专项审查器

**核心审查点**：

1. **机构/鉴定人资质**：内置黑名单检测（如"咨询公司""信息公司"等），缺失执业证号时预警
2. **鉴定方法有效性**：检测已废止标准/旧方法
3. **检材保管链**：自动计算提取→送检→出具意见的时间空白期（>72小时预警）
4. **时序倒置**：送检时间早于提取时间、鉴定意见出具时间早于送检时间
5. **逻辑跳跃**：结论使用强定性表述但过程缺乏数据/计算依据

**输出**：《鉴定意见专项审查报告》

```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/expert_opinion_analyzer.py" \
  /path/to/鉴定材料/ \
  --output ./鉴定审查报告.md
```

### 5.6 全案时间轴与矛盾标红

整合讯问笔录、强制措施文书、鉴定意见、银行流水、视听资料的时间信息，构建统一时间轴，并自动标红矛盾点。

**检测的矛盾类型**：
- **空间冲突**：同一主体在同一时段出现在不同地点
- **时序倒置**：逮捕日期早于拘留日期
- **程序冲突**：首次讯问时间早于拘留/传唤时间（先讯后拘/传）

**输出**：《全案证据时间轴与矛盾审查报告》

```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/case_timeline_analyzer.py" \
  /path/to/案卷材料/ \
  --output ./时间轴报告.md
```

### 5.7 全案人物关系图谱

自动提取卷宗中的所有涉案人员（当事人、证人、同案犯、侦查人员、交易对手），构建关系网络。

**输出**：
- `人物关系图谱报告.md`：含人员清单和关系明细表
- PNG 网络图 `人物关系图谱报告.png`：可视化网络图（当事人居中，其他节点环绕）

```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/case_relationship_graph.py" \
  /path/to/案卷材料/ \
  --output ./关系图谱.md
```

---

## 六、从阅卷到质证：质证意见自动生成

将前述各分析器发现的程序问题和事实矛盾，自动映射为可直接写入《质证意见书》的标准化段落。

### 6.1 支持的异议模板

系统内置 15+ 种质证意见模板，覆盖四大质证维度：

| 维度 | 示例异议类型 |
|------|--------------|
| **合法性** | 讯问地点非法、疲劳审讯、连续讯问超24h、时序倒置、首次讯问程序存疑、鉴定机构无资质、鉴定方法已废止 |
| **真实性** | 被讯问人时间冲突、同一主体空间冲突、检材保管链断裂、鉴定逻辑跳跃、与客观证据矛盾 |
| **关联性** | 关联性不足 |
| **证明力** | 孤证 |

### 6.2 生成方式

**方式一：从讯问笔录审查结果直接映射**

```python
from evidence_objection_generator import convert_from_interrogation_issues, EvidenceObjectionGenerator

evidence_items = convert_from_interrogation_issues(records, issues)
gen = EvidenceObjectionGenerator()
markdown = gen.generate_full_document(evidence_items)
```

**方式二：从时间轴审查结果映射**

```python
from evidence_objection_generator import convert_from_timeline_issues

evidence_items = convert_from_timeline_issues(events, issues)
```

**方式三：手动指定异议JSON**

```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/evidence_objection_generator.py" \
  --input-json issues.json \
  -o ./质证意见.md
```

JSON 格式示例：
```json
[
  {
    "evidence_type": "讯问笔录",
    "evidence_name": "张三第一次讯问笔录",
    "subject": "张三",
    "issues": [
      {"type": "讯问地点非法", "detail": "某宾馆302房间"},
      {"type": "疲劳审讯", "detail": "14.0小时"}
    ]
  }
]
```

---

## 七、版本比对与文书质检

### 7.1 文书版本比对

用于对比两份辩护词/法律意见书的修改差异：

```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/compare_versions.py" \
  --old draft_v1.docx \
  --new draft_v2.docx \
  --output ./diff_report
```

输出：
- `diff_report.md`：Markdown 差异报告
- `diff_report.docx`：Word 高亮差异文档

### 7.2 自动质检（Document Validator）

每份文书在生成Word前都会经过自动质检，以下问题会**阻断生成**：

- 缺少法律法规检索标识（如未见"元典"/"中国法律资源库"/"前置检索报告"）
- 引用了失效/废止的法律法规
- 收信方（抬头）缺失或使用占位符
- 当事人姓名在正文中缺失
- 存在 inline 脚注引用（如"证据卷P217"未用脚注形式标注）
- 逻辑冲突（如"无罪辩护"与"认罪认罚"同时出现）
- 日期异常（未来日期）

质检未通过时，系统会抛出错误并给出具体修改建议，必须修正后才能生成正式文档。

---

## 八、数据安全与敏感信息保护

### 8.1 本地加密

对卷宗OCR提取的文本或SQLite案例记忆库进行本地AES加密：

```bash
# 加密文件
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/security_utils.py" encrypt secret.docx \
  -o secret.enc -p "YourStrongPassword"

# 解密文件
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/security_utils.py" decrypt secret.enc \
  -o secret.docx -p "YourStrongPassword"
```

### 8.2 敏感信息脱敏

生成团队内部讨论稿时，可一键脱敏：

```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/security_utils.py" mask secret.md \
  -o secret_masked.md \
  --names "张三,李四,王五"
```

**自动脱敏项**：
- 身份证号（18位/15位）→ `110101********1234`
- 手机号 → `138****8000`
- 银行卡号 → `6222************0123`
- 邮箱 → `zh***@example.com`
- 自定义姓名 → `张*`

---

## 九、检索规则与知识库

### 9.1 强制双检索规则

**在生成任何法律文书前，必须同时进行法律法规检索和案例检索，缺一不可。**

系统会自动调用：
- `pre_generation_research.py`：查询 Pkulaw（MCP）、ChineseLaw API、YD API
- 检索结果保存为 `04_references/` 下的 Markdown/Word 报告
- `document_validator.py` 会检查文书是否带有检索来源标识，缺失则阻断生成

### 9.2 类案检索规则

案例检索必须同时满足：
1. **同罪名**（罪名一致）
2. **情节相似**（金额、作用地位、危害后果相近）
3. **同区域优先**（同一省份/地级市，增强参考性）
4. **结果导向**（关注缓刑、从轻、改判等目标结果）

### 9.3 法规时效性规则

- 检索法律时必须附加 `--sxx 现行有效`
- `document_validator` 会自动扫描文书，发现引用已废止/失效法规时**阻断生成**
- 常见失效标记：`已废止`、`失效`、`被修订`、`已修改`

---

## 十、常用命令速查表

| 任务 | 命令 |
|------|------|
| 安装依赖 | `pip3 install -r requirements.txt` |
| 运行全部测试 | `"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" -m unittest discover tests -v` |
| 批量OCR合并分析 | `"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/ocr_evidence_extractor.py" --input <dir> --output <dir>/OCR结果.md` |
| 银行流水分析 | `"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/bank_statement_analyzer.py" <csv> -o <docx>` |
| 发票分析 | `"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/invoice_analyzer.py" <dir> -o <docx>` |
| 笔录审查 | `"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/interrogation_analyzer.py" <dir> -o <docx>` |
| 鉴定审查 | `"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/expert_opinion_analyzer.py" <dir> -o <docx>` |
| 时间轴 | `"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/case_timeline_analyzer.py" <dir> -o <docx>` |
| 关系图谱 | `"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/case_relationship_graph.py" <dir> -o <docx>` |
| 生成质证意见 | `"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/evidence_objection_generator.py" --input-json <json> -o <docx>` |
| 文书比对 | `"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/compare_versions.py" --old <docx> --new <docx>` |
| 文件加密 | `"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/security_utils.py" encrypt <file> -o <enc> -p <pwd>` |
| 文件脱敏 | `"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/security_utils.py" mask <file> -o <masked> --names "A,B"` |
| 应用页眉页脚 | `"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/apply_header_footer.py" --input <docx> --template <docx>` |

---

## 十一、注意事项与限制

1. **AI不能替代律师独立判断**：本系统生成的文书、分析结论仅供参考，正式对外提交前必须由执业律师审阅签字。
2. **抬头必须由用户指定**：所有文书收信方（检察院/法院/公安机关）必须严格使用用户提供的办案单位全称，AI禁止自行推断或扩充。
3. **OCR识别准确率依赖图片质量**：扫描件分辨率过低、倾斜、印章遮挡严重时，建议先进行扫描件预处理（纠偏、去噪、增强对比度）。
4. **API依赖限制**：法律法规和案例检索依赖外部API（Pkulaw、ChineseLaw、YD），在无网络或API密钥缺失时，系统会回退到本地法律法规库，但检索深度会下降。
5. **加密密钥安全**：本地加密文件的密码由用户自行保管，系统不存储、不恢复密码，遗失密码将无法解密。

---

## 十二、技术支持与反馈

如在使用过程中发现Bug或有功能优化建议，请通过以下方式反馈：
- 在代码修改前，优先检查 `tests/` 目录下是否有覆盖该功能的单元测试
- 新增功能建议同步补充单元测试，保持测试覆盖率

---

**本手册由刑事辩护AI助手自动生成，并根据系统版本持续更新。**
