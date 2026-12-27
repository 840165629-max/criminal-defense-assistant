# 类案检索与三段论判决预测指南

本文件详述刑事案件的系统分析方法和预测输出规范。

## 一、触发条件

用户输入包含以下关键词时触发：
- "预测判决"、"会怎么判"、"刑期大概多久"
- "类似案例"、"查找类案"、"参考判例"
- "案情分析"、"法律分析"、"罪名认定"
- "这个案子能不能无罪"、"能不能缓刑"

## 二、工作流程

### 步骤1：案情要素提取

从用户提供的案情中提取关键信息：
- 犯罪嫌疑人基本情况（年龄、身份、精神状态）
- 涉嫌罪名及犯罪行为描述
- 犯罪数额/后果/情节
- 从轻、减轻情节（自首、立功、认罪认罚、退赃退赔等）
- 从重情节（累犯、主犯、社会影响恶劣等）

### 步骤2：法律法规检索（必须执行）

**优先使用元典 open API 与中国法律资源库进行检索**：

```bash
# 核心法条精确查询（本地双库，无需密钥）
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/query_laws.py" content "刑法第XXX条"

# 关联法条语义检索（元典）
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/yd_search.py" --mode fatiao --keyword "罪名 构成要件"

# 法条语义检索（中国法律资源库）
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/legal_search_client.py" \
  --query "罪名 量刑标准" --source chineselaw --limit 5
```

**本地双库作为补充**（当外部检索结果不足时）：
```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/query_laws.py" search "罪名" 刑法
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/query_laws.py" search "罪名" 司法解释
```

**强制要求**：
- 必须在生成分析内容前完成前置双源检索
- 分析中的法条引用必须以前置检索返回的原文为准
- 检索结果保存到案件工作区 `04_references/`

### 步骤3：三段论式案件分析

按照司法三段论的结构生成案件分析：

```markdown
# 案件三段论分析

## 一、大前提：法律依据
（引用检索到的刑法条文、量刑指导意见、司法解释，注明检索来源）

## 二、小前提：犯罪构成要件分析
### （一）犯罪主体
- 年龄、刑事责任能力、特殊身份认定

### （二）犯罪客体
- 所侵害的社会关系及客体归属分析

### （三）犯罪主观要件
- 故意/过失、犯罪目的、认识错误分析

### （四）犯罪客观要件
- 行为方式、危害结果、因果关系分析

## 三、结论：辩护意见与判决预测
### （一）罪名认定分析
- 指控罪名是否成立
- 是否存在罪名变更或降格认定的空间

### （二）量刑情节分析
- 法定从轻/减轻情节
- 酌定从轻情节
- 从重情节

### （三）判决预测
- 预估刑期范围
- 缓刑可能性评估
- 罚金数额预估

### （四）辩护策略建议
- 主攻方向（无罪/罪轻/量刑）
- 关键辩点
```

### 步骤4：类案检索（与法规检索并列的强制要求）

**重要前提**：类案检索必须与法律法规检索同时执行，二者缺一不可。任何只检索法条不检索案例的分析均属不完整分析。

**必须调用元典案例检索或检索本地类案库**：

```bash
# 司法案例检索（元典）
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/yd_search.py" --mode case-semantic --keyword "罪名 量刑情节"

# 本地案例库补充检索
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/case_report_generator.py" \
  --crime "罪名" --output "$HOME/Desktop/案例检索报告.docx"
```

类案检索报告应包含：
- 类案基本案情摘要
- 法院判决结果
- 与本案的相似点和差异点
- 对本案判决的参考价值

**注意**：案例检索不再是"可选"步骤，而是判决预测和量刑辩护的**强制前置环节**。无案例支撑的量刑预测视为不符合规范。

### 步骤5：输出文档

将三段论分析保存为 Word 文档：
- 文件名：`YYYYMMDD_嫌疑人姓名_涉嫌具体罪名_案件分析报告.docx`
- 保存位置：`~/Desktop/嫌疑人姓名涉嫌具体罪名案材料/`

生成文档前必须先调用：
1. `pre_generation_research.py`（前置强制双源检索）
2. `document_validator.py`（质检）

## 三、输出规范

1. **法律依据必须具体**：写明刑法第X条、司法解释名称及条款，并优先引用经检索验证的原文
2. **事实分析必须客观**：区分已查明事实和待证事实
3. **判决预测必须留有余地**：使用"可能判处"、"预估在...范围内"等表述
4. **必须给出辩护建议**：分析不是终点，必须指向 actionable 的辩护策略
5. **案例引用必须真实**：引用的类案必须来自元典/中国法律资源库检索或本地案例库，严禁编造案例
