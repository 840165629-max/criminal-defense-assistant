# 安装说明（简版）

完整的安装、环境配置、API 密钥设置与模板自定义说明请参阅仓库根目录的 [README.md](README.md)。

快速步骤（Kimi Code 用户级技能目录）：

1. 将本仓库目录复制为：
   - Windows：`%USERPROFILE%\.agents\skills\criminal-defense-assistant`
   - macOS / Linux：`~/.agents/skills/criminal-defense-assistant`
   （也可放在 `~/.kimi-code/skills/criminal-defense-assistant`）
2. 安装 Python 3.10+ 依赖（建议在该目录下创建 `.venv` 虚拟环境）：
   - `pip install -r requirements.txt`
   - 如需使用飞书集成，再安装 `pip install -r integrations/feishu-bot/requirements.txt`
3. 配置与自定义：
   - 编辑 `SKILL.md` 中「律师信息（使用前请配置）」一节，填入自己的姓名、执业机构等信息。
   - 将 `assets/页眉页脚页码模板.docx` 及 `templates/` 下模板页眉替换为你所在律所的页眉模板（默认内置的是中性占位横幅，不含任何律所标识；默认无页脚无页码）。
   - 如需云端检索或云端 OCR：复制 `config/search_config.json.example` 为 `config/search_config.json` 并填入你自己的 API Key，或设置对应环境变量（该本地配置文件已被 `.gitignore` 忽略）。
4. 重启或刷新 Kimi Code（技能目录变化通常会自动重载，重启可确保 `PATH` 与环境变量同步生效）。
