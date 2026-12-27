# Word文档生成示例

本目录包含使用 `word_generator.py` 生成Word文档的示例。

## 快速开始

### 1. 安装依赖

```bash
pip3 install python-docx
```

### 2. 生成Word文档

**示例：将示例Markdown文件转换为Word文档**

```bash
# 使用示例文件生成
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/word_generator.py" \
  $HOME/.agents/skills/criminal-defense-assistant/examples/示例_取保候审申请书.md \
  -t "取保候审申请书" \
  -n "张三" \
  -c "诈骗罪"
```

生成的文件将保存在：`~/Desktop/20260412_取保候审申请书_张三_诈骗罪.docx`

### 3. 从AI生成的内容直接创建

当AI生成Markdown格式文书后，可以直接调用脚本：

```bash
# 将AI生成的内容保存到文件，然后转换
echo "# 辩护词

尊敬的审判长、审判员：
..." > /tmp/草稿.md

"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/word_generator.py" \
  /tmp/草稿.md \
  -t "辩护词" \
  -n "李四" \
  -c "故意伤害罪"
```

## 支持的文书类型

脚本支持以下文书类型（使用 `-t` 参数指定）：

| 文书类型 | 说明 |
|----------|------|
| 取保候审申请书 | 侦查阶段申请取保候审 |
| 不提请批准逮捕律师意见书 | 侦查阶段提出不批捕意见 |
| 羁押必要性审查申请书 | 申请羁押必要性审查 |
| 侦查阶段法律意见书 | 侦查阶段提交法律意见 |
| 律师意见书 | 审查起诉阶段律师意见 |
| 调查取证申请书 | 申请调查取证 |
| 非法证据排除申请书 | 申请排除非法证据 |
| 辩护词 | 一审辩护词 |
| 二审辩护词 | 二审辩护词 |
| 质证意见书 | 质证意见 |
| 证据目录 | 辩方证据目录 |
| 发问提纲 | 庭审发问提纲 |
| 刑事上诉状 | 刑事上诉状 |
| 刑事再审申诉书 | 再审申诉书 |

## Markdown格式规范

脚本会自动识别以下Markdown格式：

```markdown
# 标题（黑体二号，居中）

## 一级标题（黑体三号）

### 二级标题（黑体四号）

普通段落（宋体小四，首行缩进2字符）

- 列表项
- 列表项

| 表格 | 表格 |
|------|------|
| 内容 | 内容 |
```

## 格式说明

生成的Word文档遵循以下格式规范：

| 项目 | 设置 |
|------|------|
| 纸张 | A4 |
| 页边距 | 上下2.54cm，左右3.17cm |
| 标题 | 黑体二号（22磅），居中 |
| 一级标题 | 黑体三号（16磅） |
| 二级标题 | 黑体四号（14磅） |
| 正文 | 宋体小四（12磅） |
| 行距 | 固定值28磅 |
| 首行缩进 | 2字符 |
