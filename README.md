# 刑事辩护助手（criminal-defense-assistant）

面向中国大陆执业律师的刑事辩护全流程 Agent Skill（适用于 Kimi Code 及兼容 `SKILL.md` 目录规范的 AI Agent 工具）。覆盖接案建档、会见、取保候审与羁押必要性审查、阅卷、证据审查与非法证据排除、审查起诉、庭前会议、庭审发问与质证、辩护词与量刑辩护、上诉再审、执行与归档各阶段；内置罪名×阶段结构化办案路由、本地双法规库与类案知识库、三段论判决预测，坚持检索前置、双向假设检验，以及带自动质检的公文格式 Word 文书生成。尤其适合经济犯罪、职务犯罪及证据密集型案件。仅供律师办案辅助，不替代承办律师专业判断。

> **合规声明**：本工具产出内容均为供执业律师审核修改的工作参考稿，不构成正式法律意见，未经承办律师审核不得直接提交司法机关或对外出具。AI 辅助生成未审阅稿件请保留免责声明。

---

## 核心能力

- **全流程模块工作流（M00–M29）**：立项建档、案情梳理、辩护策略、会见与阅卷、取保候审、羁押必要性审查、不起诉意见、非法证据排除、庭前会议、庭审发问与质证、辩护词、量刑辩护、上诉再审、执行与结案归档。
- **结构化办案路由**：`scripts/route.py` 根据罪名、诉讼阶段、跨专业证据特征（审计/法医/精神病）和任务关键词返回路由卡，减少漏读规则文件。路由配置集中在 `config/routing_table.json`。
- **本地离线双法规库**：
  - `laws/`：约 1516 部法规及结构化 SQLite 索引（`laws/db.sqlite3`），并含部分地方法规 DLC；
  - `laws-lawtext/content/`：约 2466 部法规与司法解释全文 Markdown（含效力状态字段，检索时需筛选时效性）。
- **类案与方法论知识库**：
  - 《刑事审判参考》指导案例分类汇编与总索引（`references/70_*.md` 至 `72_*.md`）；
  - `case-library/`：按罪名分类的裁判规则摘要 JSON（案号已以 `XXX` 隐去，无当事人个人信息）；
  - 高发罪名辩护要点、贪贿案件新规要点、法官裁判思维与质证发问方法、跨专业知识库（司法会计与财务、法医学、司法精神病与心理学）。
- **公文格式 Word 自动生成（`word_generator.py`）**：
  - 默认执行政府公文格式（GB/T 9704 精神）：标题宋体二号（22pt）加粗居中、正文仿宋三号（16pt）、一级标题黑体三号、二级标题楷体三号、三级标题仿宋三号加粗、固定值 29 磅行距、A4 纸、上下 2.54 cm 左右 3.17 cm 页边距；
  - 保留模板页眉（律所 Logo 位置）、**默认无页脚无页码**；支持 Markdown 表格、`[^N]` 脚注转 Word 脚注、版本防覆盖与案件总览更新；
  - 内置自动质检（`scripts/document_validator.py`）：未指定收信方（`致：…` 或 `此致 + 机关全称`）、占位符未替换、可疑法条、未来日期、逻辑冲突等问题会阻断正式文书生成；非正式报告可用 `--skip-validation` 跳过。
- **安全与反泄漏设计**：
  - 生成器读取模板时清空正文全部非 `sectPr` 内容并移除正文图片/OLE/超链接关系，避免模板中残留的批注、附件图片或个案内容混入新文书；
  - `scripts/security_utils.py` 提供本地 Fernet 加密与身份证号、手机号、银行卡号、邮箱、执业证号自动脱敏（本人号码可通过 `LAWYER_MOBILE` / `LAWYER_LICENSE` 环境变量指定，默认空）；
  - 所有脚本子进程调用统一以 UTF-8 捕获输出，兼容 Windows 中文环境。
- **检索与 OCR 双通道**：
  - 本地离线法规检索 `query_laws.py`（无需 API）；
  - 线上检索 `scripts/chineselaw_search.py`（`open.chineselaw.com` 向量检索）与元典 open API（`scripts/prc_legal_research/yuandian_api.py`）；
  - OCR：本地 `pytesseract`（清晰扫描件）与云端 PaddleOCR-VL 版面分析（`scripts/paddleocr_vl.py`，适合多栏、表格、印章、手写等复杂版面）。

> **接口状态说明**：旧版元典接口地址 `http://aiapi.ailaw.cn:8319` 已被服务方下线（返回 `code: 410`）。`scripts/yd_search.py` 遇到业务错误码会以非零退出码报错；`scripts/pre_generation_research.py` 默认跳过该旧源（可用 `--with-yd` 强制尝试），线上检索请使用 `open.chineselaw.com` 新平台对应接口和本地法规库。

---

## 目录结构

```text
criminal-defense-assistant/
├── SKILL.md                         # 技能主文件（触发条件、方法论、不可变更规则）
├── README.md                        # 本说明
├── SECURITY.md                      # 安全与隐私保护策略
├── requirements.txt                 # Python 依赖
├── install.sh                       # 虚拟环境安装脚本（支持 Git Bash / Linux / macOS）
├── word_generator.py                # Word 文书生成器（公文格式 + 自动质检 + 页眉注入）
├── query_laws.py                    # 本地双库法规检索入口
├── config/
│   ├── routing_table.json           # 结构化办案路由表
│   ├── search_config.json.example   # 检索 API 配置模板（密钥为空，纳入版本跟踪）
│   └── search_config.json           # 本地配置文件（已被 .gitignore 忽略，勿提交密钥）
├── scripts/                         # 办案工具脚本（检索、质检、期限、量刑、OCR、归档等）
│   └── prc_legal_research/          # 元典 open API 与可选联网检索封装
├── references/                      # 50+ 份规则文件与公开知识汇编、跨专业知识库
├── templates/                       # 通用占位 Word 模板（正文已清空个案内容）与官方空白参考格式
├── assets/                          # 页眉页脚页码模板.docx（内置中性占位页眉横幅）
├── laws/                            # 本地法规库一（SQLite + Markdown）
├── laws-lawtext/content/            # 本地法规库二（Markdown 全文与配图）
├── case-library/                    # 案号隐去的类案摘要 JSON
├── examples/                        # 虚构格式示例与使用说明
├── integrations/feishu-bot/         # 可选飞书机器人集成（需自行配置 .env）
└── tests/                           # pytest 单元与集成测试
```

---

## 安装方法

### 1. 获取仓库

```bash
git clone https://github.com/<your-github-username>/criminal-defense-assistant.git
```

也可以直接下载 GitHub 仓库的 ZIP 包并解压。

### 2. 放入技能目录

Kimi Code 官方支持的用户级技能扫描目录包括 `$KIMI_CODE_HOME/skills/`（默认 `~/.kimi-code/skills/`）和 `~/.agents/skills/`。建议目录名为 `criminal-defense-assistant`，且 `SKILL.md` 位于该目录根部：

**Windows（PowerShell）**

```powershell
# 将 <本仓库路径> 替换为实际路径
Copy-Item -Recurse -Force "<本仓库路径>" "$env:USERPROFILE\.agents\skills\criminal-defense-assistant"
```

**macOS / Linux**

```bash
mkdir -p ~/.agents/skills
cp -R ./criminal-defense-assistant ~/.agents/skills/criminal-defense-assistant
```

放入后 Kimi Code 通常会自动重载技能目录；也可使用 `/skill:criminal-defense-assistant` 手动调用，或直接用自然语言描述刑事辩护任务触发。

---

## Python 环境安装

要求 **Python 3.10+**（推荐 3.12）。建议在技能目录下建立独立虚拟环境：

**Windows（PowerShell 或 Git Bash）**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -U pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**macOS / Linux（或运行 `install.sh`）**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -U pip
.venv/bin/python -m pip install -r requirements.txt
# 或直接执行 bash install.sh
```

如需使用飞书机器人集成，额外安装：

```bash
pip install -r integrations/feishu-bot/requirements.txt
```

> 若直接以激活虚拟环境后的 `python3` 运行 `SKILL.md` 中的命令，请确保运行时已激活对应 `.venv`，或将命令中的 `python3` 替换为虚拟环境解释器路径（Windows 为 `.venv\Scripts\python.exe`，macOS/Linux 为 `.venv/bin/python`）。

---

## API 密钥配置（全部为可选项，本地法规库不依赖 API）

本仓库**不包含任何真实 API Key**。`config/search_config.json` 和 `scripts/prc_legal_research/config.py` 已在 `.gitignore` 中被忽略，请从 `.example` 模板复制后本地填写，或优先使用环境变量：

**Windows PowerShell**

```powershell
Copy-Item config\search_config.json.example config\search_config.json
Copy-Item scripts\prc_legal_research\config.py.example scripts\prc_legal_research\config.py
```

**macOS / Linux**

```bash
cp config/search_config.json.example config/search_config.json
cp scripts/prc_legal_research/config.py.example scripts/prc_legal_research/config.py
```

可配置项与对应环境变量：

| 用途 | `config/search_config.json` 字段 | 环境变量 |
|------|----------------------------------|----------|
| 中国法律资源库向量检索（法条/案例） | `chineselaw_api_key` | `CHINESELAW_API_KEY` |
| 元典 open 新平台检索 | `yuandian_api_key`（同时建议在 `scripts/prc_legal_research/config.py` 的 `API_KEY` 填入同一密钥） | `YUANDIAN_API_KEY` |
| 云端 PaddleOCR-VL 文档版面识别 | `paddleocr_vl_token` | `PADDLEOCR_VL_TOKEN` |
| 北大法宝 / Alpha（预留可选字段，默认空） | `pkulaw_api_key` / `alpha_api_key` | `PKULAW_API_KEY` / `ALPHA_API_KEY` |

- 端点地址保留在 `search_config.json` 非敏感字段中（如 `https://open.chineselaw.com/open/law_vector_search`）。
- 未配置 API Key 时：本地法规库检索（`query_laws.py`）、路由查询、文书排版生成与自动质检仍可离线使用；线上检索脚本会提示缺少密钥。

### 飞书集成（可选）

参考 `integrations/feishu-bot/README.md`：复制 `integrations/feishu-bot/.env.example` 为同目录 `.env` 并填入你自己的飞书自建应用凭证（`.env` 已被 `.gitignore` 忽略）。可通过环境变量 `KIMI_BIN` 指定 `kimi` CLI 可执行文件路径（默认从 `PATH` 查找 `kimi`）。

---

## 使用前必做的自定义

1. **填写律师信息**：编辑 `SKILL.md` 的「律师信息（使用前请配置）」一节，填入你自己的姓名、执业机构、执业证号和联系方式。公开版代码中的默认承办律师署名已改为通用占位。
2. **替换律所页眉模板**：仓库中的 `assets/页眉页脚页码模板.docx` 和 `templates/` 下 `.docx` 模板，页眉均使用**中性占位横幅**（文字为“律师事务所抬头（请替换为本所模板）”），不含任何第三方律所名称、Logo 或页脚电话。请用你自己的律所页眉模板替换，或在 Word 中自行编辑该 `.docx` 的页眉图片。
3. **核对模板与正文格式**：`word_generator.py` 默认按内置公文格式写入正文，并通过模板注入页眉（模板无页脚时会移除页脚）。若你所在律所要求特殊页边距或字体，请同步核对 `word_generator.py` 中的 `FORMAT_SPEC`。
4. **外部 OCR / PDF 工具（可选）**：
   - 本地 `pytesseract` OCR 需自行安装 **Tesseract-OCR**（中文识别需安装 `chi_sim` 语言包），必要时通过 `TESSERACT_CMD` 环境变量指定 `tesseract` 可执行文件路径；
   - `pdf2image` 的部分转换流程依赖 **Poppler**（`pdftoppm`）；
   - 不安装上述本地程序也可使用云端 `scripts/paddleocr_vl.py`（需配置 Token）。

---

## 使用示例

在对话中提出需求，例如：

- “张三涉嫌帮信罪，目前审查起诉阶段，帮我查一下结构化路由卡并列出阅卷要点。”
- “帮我生成一份取保候审申请书，办案机关是某某市公安局某某分局。”（办案单位未提供时技能会主动询问，不会自行推断。）
- 运行本地法规检索：

```bash
python3 query_laws.py categories
python3 query_laws.py search 刑法 --source all
python3 query_laws.py content 非法占有目的 5 --source all
```

运行结构化路由：

```bash
python3 scripts/route.py case 诈骗罪 --stage 审查起诉
```

将示例 Markdown 转换为 Word：

```bash
python3 word_generator.py examples/示例_取保候审申请书.md -t "取保候审申请书" -n "张三" -c "诈骗罪"
```

---

## 运行测试

项目包含 pytest 测试套件（使用临时目录与模拟数据，不需要真实 API Key）：

```bash
pip install pytest
python -m pytest tests -q
```

---

## 公开版数据清理说明

为符合公开发布要求，本仓库已做如下处理：

- **清除全部密钥**：删除 `.env` 与真实密钥字段值，仅保留密钥为空的 `.example` 模板和本地空配置，并在 `.gitignore` 中拦截真实配置文件与 `.env`。
- **删除具体个案办案资料**：移除原目录中填充了真实案件的 `.doc` 文书；将所有 `.docx` 模板正文重建为不含个案事实、当事人姓名、银行账户、聊天截图和案件脚注的通用占位正文，并清理页脚、`customXml`、文档缩略图、批注、外部链接关系与作者/修改者元数据；模板中内嵌的真实聊天截图及孤儿媒体文件已全部移除，页眉替换为中性占位横幅。
- **个人信息与单位信息脱敏**：清除原律师姓名、手机号、座机、执业证号、律所名称、地址、Logo、个人昵称及本地用户路径等标识；测试与示例均使用虚构占位信息。
- **精简无关第三方目录**：未打包原目录中附带的第三方研究工程及含真实裁判文书银行卡号/手机号的数据集，也未打包第三方个人署名的独立子技能目录；相关方法论请见 `references/methodology-core.md` 等内置文档。
- **保留公共知识内容**：本地法规库（`laws/`、`laws-lawtext/content/`）、公开《刑事审判参考》汇编、公开出版物与裁判案例精要属于公开法律资料；其中的学术署名与来源引用予以保留。内置法规数据存在时效滞后，正式引用前必须核对国家法律法规数据库或权威发布渠道的现行有效文本。

---

## 版权与许可说明

本仓库未预设开源许可证（未附带 `LICENSE` 文件时，代码与文档默认保留作者（北京天驰君泰（杭州）律师事务所胡枢鹏律师）所有权利，使用者可在 GitHub 仓库中自行补充合适的开源许可证）。仓库内的公开法律法规文本、官方格式文书及公开司法案例资料的权利归原权利方所有，仅供学习与检索参考。
