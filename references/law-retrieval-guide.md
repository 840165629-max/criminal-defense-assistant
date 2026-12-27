# laws检索指南

本文件详述内置双库法规数据库的使用方法。

## 一、数据库概况

本skill内置**两套**法律法规数据库，互为补充：

### 库一：`laws`（Laws-main）
- **1516部**现行有效的法律法规
- 特点：结构化 SQLite 索引，查询速度快，文件命名规范
- 涵盖：刑法、刑事诉讼法、司法解释、行政法规、宪法相关法等

### 库二：`laws-lawtext`（lawtext/laws）
- **2466部**现行有效的法律法规及司法解释
- 特点：内容更新更全面，包含大量最新司法解释（如2024-2025年新发布）
- 涵盖：刑法修正案、袭警刑事案件解释、掩饰隐瞒犯罪所得解释、劳动争议解释等

### 双库互补说明
- ** Laws-main 库**：结构清晰，适合快速名称检索
- ** lawtext 库**：覆盖更广，司法解释更新更及时
- AI 检索时**默认同时查询两个库**，去重后呈现结果

## 二、触发条件

用户输入包含以下关键词时触发：
- "查法条"、"找法条"、"法律条文"、"法规查询"
- "司法解释"、"相关规定"、"法律规定"
- "刑法第X条"、"刑诉法"、"怎么规定的"
- "法律依据"、"法规依据"、"援引法条"

## 三、检索方法

### 方法一：调用查询脚本（推荐）

当用户询问具体法条或规定时，应调用内置查询脚本 `query_laws.py` 进行检索，**默认同时搜索两个库**：

```bash
# 按名称搜索法规（双库）
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/query_laws.py" search "关键词" [类别]

# 全文检索法规内容（双库）
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/query_laws.py" content "关键词" [数量]

# 读取 Laws-main 库指定法规全文（通过search获取ID后）
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/query_laws.py" read laws "法规ID"

# 读取 lawtext 库指定法规全文（通过search获取文件路径后）
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/query_laws.py" read laws-lawtext "文件路径"

# 列出所有类别
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/query_laws.py" categories
```

**示例：**
```bash
# 双库搜索诈骗罪相关法规
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/query_laws.py" search 诈骗罪

# 在 lawtext 库中搜索最新袭警司法解释
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/query_laws.py" search 袭警 司法解释 --source lawtext

# 全文检索非法证据排除相关规定（双库）
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/query_laws.py" content 非法证据排除 5
```

### 方法二：直接读取Markdown文件

当已知具体法规文件路径时，可直接读取Markdown原文：
```bash
# Laws-main 库
cat $HOME/.agents/skills/criminal-defense-assistant/laws/刑法/刑法.md

# lawtext 库（通过 search 获取路径后）
cat $HOME/.agents/skills/criminal-defense-assistant/laws-lawtext/content/法律/2c909fdd678bf17901678bf688fb046f.md
```

## 四、检索优先级

进行刑事辩护相关法律检索时，按以下优先级查询：
1. **刑法**（总则→分则具体罪名）
2. **刑事诉讼法**（程序规定、强制措施、证据规则）
3. **司法解释**（最高法、最高检针对具体问题的解释，优先查 lawtext 库获取最新版本）
4. **行政法规/宪法相关法**（国家赔偿、监察、反恐等）
5. **其他部门法**（民法典、经济法等关联法规）

## 五、时效性校验规则（强制）

在引用任何法律法规之前，**必须校验其时效性**。严禁引用已失效、被废止或被替代的法律法规。

### 校验标准

1. **优先引用标注"现行有效"的法规**。元典检索时须添加 `--sxx 现行有效` 参数；中国法律资源库检索结果须核对效力状态字段。
2. **识别失效标志**：若法规标题或正文中出现"已废止"、"已失效"、"已被修订"、"已被修改"、"不再适用"等字样，**立即排除**，不得在文书中引用。
3. **无明确效力标识时须人工复核**。AI 检索结果若未显示"现行有效"字样，应发出警告并由律师通过元典或中国法律资源库二次确认。
4. **司法解释特别注意**：2021 年《刑法修正案（十一）》及后续修正案生效后，部分旧司法解释已被新解释替代（如《掩饰隐瞒犯罪所得解释》2021 年新版替代 2015 年旧版），引用时必须使用最新有效版本。

### 失效法条处理流程

```
检索到疑似法规
    ↓
检查标题/正文是否含失效关键词
    ↓
是 → 直接过滤，标记为"已失效，禁止引用"
    ↓
否 → 检查是否含"现行有效"标识
    ↓
是 → 纳入引用范围
    ↓
否 → 保留但标记"待人工复核时效性"
```

## 六、输出规范

检索结果输出时应：
1. **标明法规名称及版本**（含修订日期）
2. **标注数据来源库**（`laws` 或 `laws-lawtext`）
3. **明确标注效力状态**（现行有效 / 待复核 / 已失效）
4. **引用完整条文原文**，不得随意删减
5. **说明条文适用条件**及与本案的关联性
6. **如有冲突规定**，说明新旧法适用或特别法优先原则
7. **若两库存在重复或不同版本**，优先引用较新的有效版本
