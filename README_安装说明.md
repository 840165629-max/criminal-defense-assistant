# 刑事辩护全流程 AI Skill（安装说明）

## 这是什么

面向执业律师的刑事辩护工作辅助技能，覆盖案件全生命周期：会见、取保候审、阅卷分析、证据质证、庭前会议、庭审发问、辩护词、量刑辩护、上诉申诉、归档复盘。核心能力：

- **全生命周期模块**：M00-M29 模块化工作流，50+ 个编号规则文件
- **双法规数据库**：内置 1516+2466 部法律法规（本地 SQLite，离线可检索）
- **刑事审判参考案例库**：《刑事审判参考》第 1-147 辑 1118 个指导案例分类汇编
- **跨专业知识库**：司法会计与财务、法医学、司法精神病与心理学（用于质证与发问）
- **Word 文书自动化**：直接生成带律所页眉页脚的正式 .docx（正文政府公文格式：仿宋三号、黑体/楷体三级标题、29 磅行距），内置自动质检
- **检索增强**：元典/中国法律资源库双源检索、类案结构化对比、三段论判决预测

## 安装方法

### 1. 解压到技能目录

```bash
mkdir -p ~/.config/agents/skills/
unzip criminal-defense-assistant_*.zip -d ~/.config/agents/skills/
```

解压后路径应为 `$HOME/.agents/skills/criminal-defense-assistant/`（SKILL.md 在此目录根部）。

### 2.（可选）Kimi Code 用户建立软链接

```bash
mkdir -p ~/.kimi-code/skills/
ln -s $HOME/.agents/skills/criminal-defense-assistant ~/.kimi-code/skills/criminal-defense-assistant
```

### 3. 安装 Python 依赖

```bash
pip3 install python-docx Pillow matplotlib requests
```

### 4. 必须修改：使用者信息

打开 `SKILL.md`，把「律师信息」一节的姓名、执业机构、执业证号、地址、电话**全部替换为你自己的信息**；把 `assets/页眉页脚页码模板.docx` 替换为你所在律所的页眉页脚模板。文书的抬头署名、落款均来自这两处。

### 5. 验证安装

```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/word_generator.py" --help
```

## 目录结构

```
criminal-defense-assistant/
├── SKILL.md              # 技能主文件（触发条件、前提规则、模块路由）
├── word_generator.py     # Word 文书生成器（内置公文格式+自动质检+页眉页脚注入）
├── query_laws.py         # 双库法规检索入口
├── references/           # 50+ 个工作规则与知识库文件
│   └── cross-disciplinary/   # 跨专业知识库（质证/发问用）
├── scripts/              # 115 个工作脚本（检索/质检/案件记忆/图表等）
├── laws/ laws-lawtext/   # 双法规数据库（3982 部）
├── case-library/         # 高发罪名案例库
├── methodology-*/        # 方法论与优秀裁判文书库
├── templates/            # 各阶段文书模板
└── assets/               # 页眉页脚页码模板
```

## 使用示例

- "帮我写一份取保候审申请书"（自动：检索→草稿→确认→生成 Word）
- "使用阅卷分析处理 ~/Desktop/张三涉嫌诈骗罪案材料"
- "预测这个案子大概会怎么判"

## 合规与边界

本技能产出均为**供承办律师审核修改的工作母版**，未经律师审核不得直接提交司法机关；内置免责声明、检索核验、质检拦截机制。仅限中国大陆刑事诉讼业务使用。
