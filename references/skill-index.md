# 刑事辩护助手 - 详细规则与脚本索引

本文档包含 SKILL.md 瘦身时移除的详细规则引用、完整脚本说明和核心知识库索引。

## 脚本工具链完整说明

### 计算类脚本

#### 1. 办案期限计算器 `deadline_calculator.py`
```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/deadline_calculator.py" --stage detention --date 2026-04-01 --type major
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/deadline_calculator.py" --stage arrest --date 2026-04-01 --ext1 --ext2
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/deadline_calculator.py" --stage review --date 2026-04-01 --supplementary 2 --extended
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/deadline_calculator.py" --stage appeal --date 2026-04-10
```

#### 2. 量刑估算器 `sentencing_calculator.py`
```bash
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/sentencing_calculator.py" --crime 诈骗罪 --amount 150000 --factors 自首 退赃 认罪认罚
"$HOME/.agents/skills/criminal-defense-assistant/.venv/Scripts/python.exe" "$HOME/.agents/skills/criminal-defense-assistant/scripts/sentencing_calculator.py" --crime 故意伤害罪 --level 轻伤二级 --factors 赔偿谅解 坦白
```

### 批量与文件管理类脚本

| 脚本 | 功能 | 归属模块 |
|------|------|---------|
| `batch_generate_docs.py` | 根据JSON配置批量生成多份Word文书 | M03/全局 |
| `init_case_workspace.py` | 初始化标准案件文件夹结构 | M00 |
| `save_draft.py` | 保存Markdown分析草稿到 `01_分析草稿/` | 全局 |
| `save_formal_doc.py` | 一键保存正式文书、处理版本号、更新总览 | 全局 |
| `merge_court_documents.py` | 合并 `06_庭审材料/` 为庭审备忘录 | M07 |
| `update_case_index.py` | 更新 `00_案件总览` 索引文件 | 全局 |
| `archive_case.py` | 结案归档并打包ZIP | M29 |
| `generate_beta_package.py` | 生成去敏化的内测版分发包 | 全局 |
| `get_unique_filename.py` | 生成带版本号的唯一文件名 | 全局 |
| `compare_versions.py` | 对比两版Word文书差异 | M28 |
| `compliance_guard.py` | 合规性防火墙（二次确认+免责声明注入） | 全局强制 |

### 检索与证据类脚本

| 脚本 | 功能 | 归属模块 |
|------|------|---------|
| `pre_generation_research.py` | 文书生成前强制检索（元典+中国法律资源库） | 全局强制 |
| `legal_search_client.py` | 法律法规检索客户端（本地库+元典+中国法律资源库） | M15/M16 |
| `yd_search.py` | 元典法条与案例检索客户端 | M15/M16 |
| `chineselaw_search.py` | 中国法律资源库向量检索 | M15/M16 |
| `chineselaw_company_search.py` | 中国法律资源库企业涉诉检索 | M16 |
| `case_report_generator.py` | 案例检索报告生成器 | M17 |
| `ocr_evidence_extractor.py` | OCR提取证据扫描件文字 | M13-A |
| `case_summary_generator.py` | 智能生成案件摘要 | M01 |
| `law_update_monitor.py` | 监控最新法律法规与司法解释更新 | M15 |
| `digital_evidence_validator.py` | 电子证据合法性、完整性校验 | M13-B |
| `video_evidence_extractor.py` | 从视频证据中提取关键帧与时间戳 | M13-B |
| `expert_opinion_analyzer.py` | 鉴定意见分析与质证要点提取 | M13-B/M14 |

### 格式与可视化类脚本

| 脚本 | 功能 | 归属模块 |
|------|------|---------|
| `apply_header_footer.py` | 注入页眉页脚页码模板 | 全局（已内置于word_generator） |
| `generate_chart.py` | 生成案件时间轴/人物关系图 | M23 |
| `visualization_generator.py` | 生成时间轴/法律关系网络图/量刑雷达图 | M23 |
| `case_relationship_graph.py` | 生成案件人物关系网络图（升级版） | M23 |
| `litigation_timeline_generator.py` | 生成A4打印版诉讼时间轴图谱HTML | M01-A |
| `legal_proposal_generator.py` | 生成诉讼服务方案/法律咨询报告等5类文档 | M25 |
| `case_document_converter.py` | 案卷PDF自动OCR转换为Markdown，支持加密PDF密码处理 | M13-A |
| `case_intake_interviewer.py` | 生成结构化案情补全问卷 | M24 |
| `trial_presentation_generator.py` | 生成庭审示证PPT/展示材料 | M07 |

### 专项分析类脚本

| 脚本 | 功能 | 归属模块 |
|------|------|---------|
| `bank_statement_analyzer.py` | 银行流水资金流向分析与异常识别 | M13-B |
| `chat_record_analyzer.py` | 微信/聊天记录整理、时间线提取与质证要点 | M13-B |
| `interrogation_analyzer.py` | 讯问笔录分析、非法取证线索识别 | M04/M14 |
| `invoice_analyzer.py` | 发票链分析、虚开/逃税类案件专用 | M13-B |
| `case_outcome_predictor.py` | 基于案情要素与类案的判决结果预测 | M02/M17 |
| `case_timeline_analyzer.py` | 全案时间轴重构与矛盾标红分析 | M01/M13-B |
| `judge_profile_builder.py` | 审判长/承办法官风格画像与裁判倾向分析 | M07-A |
| `personal_rag_knowledge_base.py` | 个人知识库RAG管理，积累个案经验 | 全局 |
| `evidence_objection_generator.py` | 阅卷异议点自动生成标准化质证段落 | M14 |

### 客户与案件管理类脚本

| 脚本 | 功能 | 归属模块 |
|------|------|---------|
| `client_progress_report.py` | 生成客户/家属案件进度汇报文档 | M27 |
| `case_memory.py` | 案件记忆管理（SQLite数据库，跨对话续办） | M28 |

### 质检类脚本

| 脚本 | 功能 |
|------|------|
| `document_validator.py` | 法律文书自动质检（法条引用、格式、逻辑一致性等） |
| `sentencing_calculator.py` | 量刑计算辅助工具 |
| `deadline_calculator.py` | 程序期限自动计算与提醒 |

> **Word 生成详细规范、脚本调用方法、开庭材料合并要求**：详见 [word-generation-guide.md](word-generation-guide.md)

---

## 工作模块详细规则

| 文件 | 内容 |
|------|------|
| `references/00_案件立项建档规则.md` | M00详细规则 |
| `references/01_案情梳理与初步法律分析规则.md` | M01详细规则 |
| `references/02_辩护策略与方案制定规则.md` | M02详细规则 |
| `references/04_会见与调查取证规则.md` | M04详细规则（含M04-A接待与会见） |
| `references/05_侦查阶段法律意见书规则.md` | M05详细规则（含M05-C变更强制措施） |
| `references/06_审查起诉阶段律师意见书规则.md` | M06详细规则（含M06-B不起诉意见） |
| `references/07_庭前准备与庭审提纲规则.md` | M07详细规则（含M07-A庭审发问、M07-B程序性申请） |
| `references/08_辩护词写作规则.md` | M08详细规则 |
| `references/09_上诉状与二审辩护规则.md` | M09详细规则 |
| `references/10_再审申诉材料制作规则.md` | M10详细规则 |
| `references/11_认罪认罚从宽制度运用规则.md` | M11详细规则 |
| `references/12_执行阶段法律服务规则.md` | M12详细规则 |
| `references/13_证据目录与举证索引制作规则.md` | M13详细规则（含M13-A案卷OCR、M13-B电子数据分析） |
| `references/14_质证意见制作规则.md` | M14详细规则 |
| `references/16_法律检索流程规则.md` | M15详细规则 |
| `references/17_文书模板格式规范与应用指南.md` | 文书格式规范 |
| `references/18_文书定稿输出与PDF归档规则.md` | 定稿与归档规则 |
| `references/19_阅卷笔录制作规则.md` | M18详细规则 |
| `references/43_羁押必要性审查申请专项规则.md` | M19详细规则 |
| `references/25_量刑辩护专项规则.md` | M20详细规则 |
| `references/26_非法证据排除申请专项规则.md` | M21详细规则 |
| `references/27_庭前会议专项规则.md` | M22详细规则 |
| `references/41_可视化图表制作与应用指南.md` | M23详细规则 |
| `references/42_案情信息收集与补全规则.md` | M24详细规则 |
| `references/44_刑事和解与赔偿谅解专项规则.md` | M26详细规则 |
| `references/15_结案归档与复盘总结规则.md` | M29详细规则 |
| `references/45_客户沟通与进度报告规则.md` | M27详细规则 |
| `references/46_案件记忆与版本管理规则.md` | M28详细规则 |

---

## 核心知识库

| 文件 | 内容 |
|------|------|
| `references/20_罪名要件库.md` | 常见罪名构成要件及辩护要点 |
| `references/21_规范知识库.md` | 核心法条、司法解释、量刑规则 |
| `references/22_刑事辩护核心速查表.md` | 办案期限、权利保障、量刑情节速查 |
| `references/24_高发罪名辩护精要.md` | 12个高发罪名深度辩护指引 |
| `references/28_刑事辩护进阶实务精要.md` | 会见、阅卷、调查取证、庭前准备、庭审发问、举证质证、法庭辩论七大环节进阶指引 |
| `references/29_高发罪名辩护词段落库.md` | 12个高发罪名辩护词标准化段落，支持智能组装 |
| `references/30_证据规则精要.md` | 证据规则体系、非法证据排除、证明标准 |
| `references/31_阅卷笔录制作精要.md` | 阅卷方法、笔录制作、120个阅卷要点 |
| `references/34_高发罪名证据审查清单.md` | 12个高发罪名专项证据审查清单 |
| `references/35_浙江省量刑计算规则.md` | 浙江省量刑指导意见实施细则 |
| `references/36_庭审发问问题库.md` | 12个高发罪名庭审发问问题库 |
| `references/37_职务犯罪辩护入门指引.md` | 贪污、受贿、挪用公款、滥用职权等辩护要点 |
| `references/38_毒品犯罪辩护入门指引.md` | 走私/贩卖/运输/制造毒品、非法持有毒品、容留吸毒辩护要点 |
| `references/39_数据网络犯罪辩护入门指引.md` | 非法获取计算机数据、侵犯公民个人信息、非法利用信息网络辩护要点 |
| `references/40_刑事案件诉讼流程及期限规定.md` | 完整诉讼流程、各阶段期限、期间计算规则 |
| `references/50_田文昌辩护词写作十要素.md` | 辩护词写作经典方法论 |
| `references/60_最新刑法刑事诉讼法司法解释汇编.md` | 最新司法解释汇编 |
| `references/61_证据辩护精要_徐昕.md` | 徐昕《证据辩护》核心要点：证据规则、质证技巧、非法证据排除、各类证据审查 |
| `references/62_公诉人出庭指南精要_对抗视角.md` | 《国家公诉人出庭指南》对抗视角：举证套路破解、庭审发问应对、网络犯罪抗辩 |
| `references/63_刑行交叉视野下的网络犯罪辩护_徐宗新陈沛文.md` | 徐宗新、陈沛文：刑行交叉网络犯罪辩护，行政规范出罪路径、四类典型案例 |
| `references/80_法官职前培训刑事审判教程_上册.md` | 最高法法官培训教材（上册）精要：宽严相济与刑法解释、程序攻防、证据审查、排非、总论认定——预判法官思维的权威素材 |
| `references/81_法官职前培训刑事审判教程_下册.md` | 同上（下册）精要：12类罪名司法认定标准，揭示控方证明路径与裁判思维，分论辩点尽在其中 |
| `references/82_金陵律师优秀辩护词精选_辩护词技法.md` | 62篇获奖辩护词实战技法：分罪名辩点、分阶段策略、通用辩点武器库（程序/数额/主观/证据/从犯/刑民交叉/政策七大类）、写作策略启示 |
| `references/83_刑事申诉立案审查要点_法官视角.md` | 上海三中院刑庭庭长叶琦：申诉立案审查五维度（主体/材料/期限层级/事由/管辖）法官视角精要；附刑事申诉材料提交清单（实务版，份数要求）与刑事申诉书标准格式模板（刑诉法第253条十项事由逐项对照）——过初审导向的申诉代理操作指引 |
| `references/84_刑事审判词典_上册.md` | 《刑事审判词典（上册）》胡云腾主编、人民法院出版社2025年版（PaddleOCR-VL逐页识别+逐页学习整理）：刑法论/犯罪论/刑罚论/分则十章/国际刑法/刑诉法（至附带民事诉讼）全词条精要——入罪出罪边界、数额档次标准、量刑情节、此罪彼罪界限、程序权利规则速查 |
| `references/85_四重视角穿透式案卷审查法.md` | 整合自SkillHub上海法律实务工作台（陈祺）：侦查员→公诉人→纪检监察→辩护人四道眼光穿透式阅卷法——每道眼光的核心问题与产出清单、交叉比对矩阵、重合度定级规则（≥3核心突破）、《卷宗概览/四重视角发现汇总/交叉比对矩阵/行动清单》四件套输出、常见误判提醒；与双向假设检验配套 |
| `references/87_类案检索六阶效力工作流.md` | 整合自SkillHub上海法律实务工作台（陈祺）并改写为浙沪双地域版：六阶效力层级（指导性案例→案例库→典型案例→刑事审判参考→本省高院参考性案例→上级及本院裁判）、六步检索流程（要素提炼/检索式构造/逐级检索/相似性比对/检索报告/写入文书）、标准援引句式、反向排除式检索与不利案例区分强制纪律 |
| `references/88_程序期限速查与期限核对表.md` | 整合自SkillHub上海法律实务工作台（陈祺）：刑事/民事/行政程序法定期限速查表（侦查羁押/审查起诉/审判/监察留置全节点＋期间计算规则）、《期限核对表》建立要求——期限体检前置，永远排在阅卷之前 |
| `references/89_上海地方司法实务要点.md` | 整合自SkillHub上海法律实务工作台（陈祺）原文保留：上海法院体系与专门法院管辖、刑事办案实务（会见/阅卷/量刑/认罪认罚/羁押必要性）、民商事与仲裁、上海本地类案检索顺序、执业风险与核验入口；办理上海案件时加载 |
| `references/90_浙江地方司法实务要点.md` | 新建（默认办案地域）：浙江法院体系（11中院/杭州互联网法院/杭州知识产权法庭/宁波海事法院）、杭州地区管辖、会见预约实务、浙高法审〔2022〕1号量刑细则对接、醉驾纪要（2017/2019/2023两高两部意见衔接）、认罪认罚、少捕慎诉慎押、浙江本地类案检索顺序（浙江→长三角→全国）、执业风险与常用核验入口 |
| `references/91_四重职业隐性经验库.md` | 整合自SkillHub上海法律实务工作台（陈祺）：公安/检察/纪检监察/律师四重职业隐性经验——笔录生成逻辑与辩解衰减曲线、《情况说明》高风险核查、先供后证时间轴、辨认三问题、录音录像"技术问题"、退查提纲读心、起诉书措辞分析、职务犯罪主体身份与财物轨迹、辩点投入产出比；使用纪律：经验判断不得冒充法律依据 |
| `references/86_故意伤害罪_最新司法解释与辩护速查.md` | 故意伤害罪现行有效司法解释清单（文号/施行日期/效力状态）、高检发办字〔2022〕167号轻伤害指导意见要点、量刑档次表、10条辩护要点详解、鉴定意见八步审查 |
| `references/86_强奸罪_最新司法解释与辩护速查.md` | 强奸罪现行有效文件清单（法释〔2023〕3号、高检发〔2023〕4号等，含已废止法发〔2013〕12号特别提示）、量刑档次表、8条辩护要点详解、证据审查要点（法条指引式表述） |
| `references/86_交通肇事罪_最新司法解释与辩护速查.md` | 交通肇事罪法释〔2000〕33号逐条要点、2026年第48批指导性案例（269号事故认定书抗辩）、立案量刑档次表、9条辩护要点详解、8组证据审查要点 |
| `references/86_开设赌场罪_最新司法解释与辩护速查.md` | 开设赌场罪司法解释体系（法释〔2005〕3号、公通字〔2010〕40号、〔2014〕17号、〔2020〕14号）、立案追诉与量刑档次表、9条辩护要点详解、电子数据证据审查 |
| `references/86_非法经营罪_最新司法解释与辩护速查.md` | 非法经营罪11件现行有效文件清单（法释〔2019〕1号、法发〔2019〕24号等）、九类行为追诉标准表、10条辩护要点详解（兜底条款限缩/层级抗辩/数额扣减） |
| `references/86_抢劫罪_最新司法解释与辩护速查.md` | 抢劫罪现行有效司法解释清单（2016年指导意见、2005年两抢意见等，含已废止文件说明）、量刑档次表、辩护要点详解、证据审查要点 |
| `references/20_互联网金融司法案例研究刑事辩护要点索引.md` | P2P/众筹/理财领域刑民交叉、非法集资、诈骗传销案例裁判规则索引 |
| `case-library/` | 本地案例库（浙江省经典判例、不起诉决定书、改判案例） |
| `laws/` | 法律法规库主库（1516部，其中1431部现行有效） |
| `laws-lawtext/` | 法律法规库补充库（2466部，含已废止文档） |
| `methodology-fuzimingcha/` | 夫子明察方法论：司法三段论推理框架 |
| `methodology-excellent-judgments/` | 优秀裁判文书方法论：五理说理、三要素理论、六维评判标准 |

---

## Skill References

| 文件 | 内容 |
|------|------|
| `references/methodology-core.md` | 司法三段论、五理说理、三要素理论、法官思维预判 |
| `references/word-generation-guide.md` | Word生成规范、脚本调用、开庭材料合并要求 |
| `references/law-retrieval-guide.md` | 双库法规检索方法、query_laws.py使用指南 |
| `references/case-analysis-guide.md` | 三段论判决预测、类案检索工作流程 |
| `references/document-quality-checklist.md` | 六维质量自检、沟通输出规范 |
| `references/sentencing-guide.md` | 浙江省常见罪名立案标准、量刑起点、量刑情节调节幅度 |
| `references/evidence-review-checklist.md` | 常见罪名证据链审查要点、非法证据排除指引 |
| `references/2024-2025-legal-updates.md` | 2024-2025年最新司法解释、刑事政策更新 |
