# 飞书自建应用 × Kimi Code CLI × 刑事辩护助手

在飞书 App 中向自建应用发送私信案情，后端自动调用 `kimi` 触发刑事辩护助手 skill 进行分析，结果通过飞书私信回复。

## 快速开始

### 步骤 1：安装 Python 依赖

```bash
cd integrations/feishu-bot
pip3 install -r requirements.txt
```

### 步骤 2：创建飞书自建应用

1. 访问 [飞书开放平台](https://open.feishu.cn/app)
2. 点击「创建企业自建应用」
3. 填写应用名称（如"胡律师AI助手"）
4. 记录 **App ID** 和 **App Secret**（后面会用到）

### 步骤 3：开启机器人能力

- 左侧菜单 →「机器人」→ 打开「启用机器人」开关

### 步骤 4：申请权限

- 左侧菜单 →「权限管理」→ 搜索并勾选以下权限：
  - ✅ `im:message:send_as_bot` — 以机器人身份发送消息
  - ✅ `im:message.group_msg` — 接收群聊消息（如后续需要群聊支持）
- 点击「批量申请」→ 等待审核（企业自建应用通常自动通过）

### 步骤 5：发布应用

- 左侧菜单 →「版本管理与发布」→ 点击「创建版本」
- 填写版本号（如 1.0.0）和更新说明
- 点击「保存」→「申请发布」
- 管理员在飞书管理后台审批通过

### 步骤 6：安装 ngrok

```bash
# macOS (使用 Homebrew)
brew install ngrok

# 注册 ngrok 账号并配置 authtoken
ngrok config add-authtoken YOUR_NGROK_AUTHTOKEN
```

> ngrok 免费版每次重启会更换公网地址，如需固定地址可购买 ngrok Pro 或使用其他内网穿透工具。

### 步骤 7：启动 ngrok

```bash
ngrok http 8000
```

复制终端显示的 **https 地址**（如 `https://abc123.ngrok-free.app`），下一步会用到。

### 步骤 8：配置事件订阅

1. 左侧菜单 →「事件订阅」→ 打开「启用事件订阅」
2. **请求地址**：填写 `{上一步复制的 ngrok 地址}/webhook`
   - 示例：`https://abc123.ngrok-free.app/webhook`
3. 点击「保存」→ 如果显示「请求地址校验通过」则说明配置成功
4. 在「事件订阅」下方「添加事件」中，添加：
   - ✅ `im.message.receive_v1` — 接收消息

### 步骤 9：配置服务并启动

```bash
# 复制环境变量模板
cp .env.example .env

# 编辑 .env，填入你的飞书凭证和 ngrok 地址
# FEISHU_APP_ID=cli_xxxxxxxxxxxxxxxx
# FEISHU_APP_SECRET=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
# NGROK_URL=https://abc123.ngrok-free.app
```

启动服务：

```bash
python3 server.py
```

终端应显示：

```
==================================================
🚀 飞书 × Kimi 刑事辩护助手服务已启动
   Webhook 地址: https://abc123.ngrok-free.app/webhook
   Kimi 最大步数: 20
   Kimi 超时: 300s
==================================================
```

### 步骤 10：测试

1. 打开飞书 App（手机或电脑均可）
2. 在搜索栏搜索你的应用名称（如"胡律师AI助手"）
3. 进入私聊窗口，发送案情：
   ```
   张三涉嫌诈骗罪，涉案金额50万元，有自首情节，已全部退赃
   ```
4. 等待 10-60 秒，查看机器人回复

## 常见问题

### Q1：飞书显示"请求地址校验失败"

- 确保 ngrok 已正常启动且地址正确
- 确保 `.env` 中的 `NGROK_URL` 与事件订阅中填写的地址一致
- 确保 server.py 已启动（端口 8000）
- 确保 ngrok 地址使用了 `https` 而非 `http`

### Q2：机器人没有回复

- 检查 server.py 终端是否有收到消息的日志
- 检查飞书应用是否已发布并通过审批
- 检查飞书权限是否已申请并审批通过
- 检查 `FEISHU_APP_ID` 和 `FEISHU_APP_SECRET` 是否正确

### Q3：分析超时

- 简化案情描述，聚焦核心事实
- 或分阶段提问（如先问"涉嫌什么罪名"，再问"量刑多少"）
- 修改 `.env` 中的 `KIMI_TIMEOUT` 增大超时时间

### Q4：ngrok 地址每次重启都会变

- 免费版 ngrok 确实如此，每次重启后需要：
  1. 复制新的 ngrok 地址
  2. 更新 `.env` 中的 `NGROK_URL`
  3. 在飞书开放平台「事件订阅」中更新请求地址
- 长期稳定使用建议：部署到云服务器（有固定公网 IP）

### Q5：如何支持群聊@机器人

- 在步骤 4 中额外申请权限 `im:message.group_msg`
- 在步骤 8 的「事件订阅」中无需额外配置（`im.message.receive_v1` 已覆盖群聊）
- 代码中已做了 chat_type 过滤，当前仅处理单聊（p2p），如需群聊支持可修改 `server.py` 中的判断逻辑

## 目录结构

```
feishu-bot/
├── server.py           # FastAPI 主服务
├── config.py           # 配置管理（读取 .env）
├── feishu_client.py    # 飞书 API 封装
├── kimi_wrapper.py     # Kimi CLI 调用封装
├── requirements.txt    # Python 依赖
├── .env.example        # 环境变量模板
└── README.md           # 本文件
```

## 安全提醒

- `.env` 文件包含飞书应用密钥，**切勿提交到 Git 仓库**
- 已配置 `.gitignore` 自动忽略 `.env` 文件
- 如需分发此集成，请先清除 `.env` 中的真实密钥
