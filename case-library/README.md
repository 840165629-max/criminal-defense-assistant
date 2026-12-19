# 本地案例库使用说明

## 目录结构

```
case-library/
├── 诈骗罪/
├── 盗窃罪/
├── 故意伤害罪/
├── 强奸罪/
├── 开设赌场罪/
├── 抢劫罪/
├── 交通肇事罪/
├── 非法经营罪/
├── 帮信罪/
├── 掩隐罪/
├── 危险驾驶罪/
└── 虚开增值税专用发票罪/
```

## 案例文件格式

每个案例为一个独立的 `.json` 文件，命名规则：
```
{案号中的年份}_{简要关键词}.json
```

示例：`2024_帮信罪明知认定.json`

## JSON 文件结构

```json
{
  "case_no": "（2024）浙01刑终XXX号",
  "court": "杭州市中级人民法院",
  "date": "2024-03-15",
  "crime": "帮助信息网络犯罪活动罪",
  "tags": ["明知认定", "支付结算金额", "从犯"],
  "gist": "裁判要旨摘要，200字以内",
  "full_text": "（可选）完整裁判文书或更详细的摘要",
  "reference_value": "对本案的参考价值说明",
  "outcome": "改判/维持/发回/不起诉"
}
```

## 快速检索

使用 `scripts/case_report_generator.py` 生成案例检索报告：

```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/case_report_generator.py" \
  --crime 帮信罪 \
  --tags 明知认定 \
  --output ~/Desktop/案例检索报告.docx
```

或基于配置文件批量生成：

```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/case_report_generator.py" \
  --config case-config.json \
  --output ~/Desktop/案例检索报告.docx
```

## 案例收集原则

1. **优先收集浙江省案例**，尤其是杭州、宁波、温州等地中院及基层法院案例
2. **优先收集近3年案例**（2022-2025年）
3. **重点收集以下类型**：
   - 无罪/改判案例
   - 相对不起诉决定书
   - 缓刑适用案例
   - 新司法解释出台后的首批适用案例
4. 每个罪名建议保持 **10-20个核心案例**
