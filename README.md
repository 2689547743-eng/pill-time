# PillTime AI 客服原型

这是一个本地 AI 客服项目，包含 **PillTime 公司知识问答** 与 **药品适配查询**。项目展示需求拆解、数据处理、检索重排、模型接入、规则引擎、前后端联调、评测和人工审核等完整 AI 产品构建过程。

> [!IMPORTANT]
> 本仓库是作品集与功能演示原型，不是 PillTime 官方线上客服、临床决策系统或处方工具。药品展示数据中的适配结果不构成医疗建议或正式商业服务结论。

## 项目目标

| 模式 | 业务问题 | 核心方法 | 权威来源 |
|---|---|---|---|
| 咨询 PillTime | 公司介绍、注册、配送、费用、服务流程和常见问题 | 混合检索、重排、基于证据生成 | PillTime 官方知识资料 |
| 药品适配查询 | 某个或一批药品是否适合演示服务 | 字段解析、产品索引、确定性匹配 | 人工审核的结构化产品数据 |

两条链路可以共用页面入口，但不会混用检索方法。药品匹配和最终适配结论不会交给大语言模型决定。

## 当前状态

已实现：

- 207 条客服知识记录整理为 213 个语义完整的知识块。
- multilingual-e5-base 向量化、Qdrant 入库与读回验证。
- E5 向量召回、BM25 关键词召回及 RRF 融合。
- Qwen3-Reranker-0.6B 候选重排。
- ModelScope Qwen3-14B 基于官方证据生成回答。
- 最近 4 条消息的上下文处理与规则化追问识别。
- 药名、规格、剂型和厂家解析与候选产品匹配。
- SQLite 会话、反馈、审核条目和本地工单持久化。
- 聊天、历史、反馈、Review Queue、适配标准和客服问答库页面。

下一阶段：

- 接入新版 200 产品工作簿，以人工审核字段作为唯一权威结论来源。
- 校验目标分布：`Suitable` 100、`Not Suitable` 70、`Needs Review` 30。
- 新增 `POST /api/medications/check`。
- 将前端拆分为“咨询 PillTime”和“药品适配查询”两个模式。
- 增加 `.xlsx` / `.csv` 上传、逐行容错和结果导出。
- 完善证据不足拒答、引用一致性检查、端到端评测和 CPU 延迟。

当前默认药品数据仍为 **24 个演示产品、697 条派生规则**。200 产品工作簿已经生成，但尚未进入默认运行链路。

## 总体架构

```mermaid
flowchart TB
    UI[Web 前端] -->|POST /api/chat| API[Python HTTP 后端]
    API <--> DB[(SQLite 会话与审核数据)]
    API --> ROUTER{确定性意图路由}
    ROUTER -->|公司知识问题| RAG[公司知识问答]
    ROUTER -->|药品内容| MED[药品适配查询]
    ROUTER -->|信息不足| ASK[提示补充字段]
    RAG --> E5[E5 向量召回]
    RAG --> BM25[BM25 关键词召回]
    E5 --> RRF[RRF 融合]
    BM25 --> RRF
    RRF --> RR[Qwen3-Reranker]
    RR --> LLM[Qwen3-14B 仅依据证据生成]
    MED --> PARSE[药名 / 规格 / 剂型 / 厂家解析]
    PARSE --> INDEX[结构化产品索引]
    INDEX --> RULE[确定性规则与审核结论]
    RULE --> RESULT[Suitable / Not Suitable / Needs Review]
```

## 链路一：公司知识问答

```text
用户问题
→ 安全检查与上下文判断
→ E5 Top 10 + BM25 Top 10
→ RRF 融合并按 chunk_id 去重
→ Qwen3-Reranker 重排
→ 保留最相关的 3–5 个官方知识块
→ Qwen3-14B 仅根据证据生成
→ 返回答案、条件、例外、来源和耗时
```

- 回答必须以检索到的 PillTime 官方资料为依据。
- 模型不得补充证据中不存在的事实；资料不足时明确说明无法确认。
- 会话历史只用于理解指代，不作为 PillTime 事实来源。
- 日志区分向量召回、BM25、RRF、重排和生成阶段。

| 项目 | 当前配置 |
|---|---|
| 知识记录 / 知识块 | 207 / 213 |
| 向量模型 | `intfloat/multilingual-e5-base`，768 维 |
| 向量数据库 | Qdrant：`pilltime_kb_e5_v1` |
| 关键词检索 / 融合 | BM25 / RRF |
| 重排模型 | `Qwen/Qwen3-Reranker-0.6B` |
| 回答模型 | ModelScope `Qwen/Qwen3-14B` |

9 条重点中英文及同义改写用例中，RRF Hit@1 为 44.4%，加入 Qwen 重排后为 88.9%，两者 Hit@5 均为 100%。这是小规模检索排序评测，不是整体客服准确率。

## 链路二：药品适配查询

```text
药品文本（规划支持 .xlsx / .csv）
→ 逐项读取并提取药名、规格、剂型和厂家
→ 标准化身份字段
→ ProductCandidateIndex 缩小候选
→ 唯一匹配：读取对应产品结论
→ 多候选：提示补充缺失字段
→ 未匹配：返回 Needs Review
→ 独立输出每项结果和匹配说明
```

- 人工审核字段是权威结论来源。
- LLM 只能优化解释或追问，不能修改产品 ID、匹配结果和适配结论。
- 结果统一为 `Suitable`、`Not Suitable`、`Needs Review`。
- 未匹配必须返回 `Needs Review`，绝不默认适合。
- 每个药品独立处理，单项失败不能中断整批查询。

当前默认数据链路：

```text
outputs/pilltime-demo-20260907/pilltime_pouchability_demo_v1.xlsx
→ scripts/build_demo_rules.py
→ data/demo/pouchability_rules_demo_v1.jsonl
→ 24 个产品 / 697 条派生规则
```

`build_demo_rules.py` 目前仍根据 `Category` 映射结论。这是过渡实现；目标版本将直接读取 200 产品工作簿中的人工审核适配字段。

## API 边界

当前主网页使用 `POST /api/chat` 并由后端自动分流；公司问答另有 `POST /api/chat/rag` 独立服务入口。其他接口包含检索调试、`POST /api/suitability`、会话、反馈、工单和人工审核。

目标边界：

```text
公司知识问答：POST /api/chat/rag
药品适配查询：POST /api/medications/check（待实现）
```

## 目录结构

```text
pill-time/
├─ src/qa_pipeline/         # 召回、融合、重排、RAG、路由和药品字段解析
├─ src/rule_engine/         # 确定性药品规则引擎
├─ src/web_backend/         # HTTP API、模型适配器和会话持久化
├─ web/chat/                # 网页前端
├─ data/                    # 知识库、RAG 配置、产品配置和演示数据
├─ scripts/                 # 数据构建、模型准备、检索、重排和评测
├─ tests/                   # 单元测试与链路测试
├─ eval/                    # 检索、安全策略和客服评测
├─ docs/                    # 产品、架构、部署与迭代文档
└─ outputs/                 # 演示工作簿和生成产物
```

## 本地运行

需要准备 Python 依赖、本地 E5 和 Qwen 重排模型、Docker Desktop 与 Qdrant；启用生成模型时还需配置 ModelScope 凭证。

```powershell
cd D:\pilltime
Set-ExecutionPolicy -Scope Process Bypass -Force
.\start_local_web.ps1
```

启动后访问 `http://127.0.0.1:8020`。`local_web_config.ps1` 可能包含真实凭证，不应提交到 Git；公开配置参考 `local_web_config.example.ps1` 和 `.env.example`。

## 关键实现

| 能力 | 文件 |
|---|---|
| 混合召回 | [`src/qa_pipeline/hybrid_retriever.py`](src/qa_pipeline/hybrid_retriever.py) |
| Qwen 重排 | [`src/qa_pipeline/qwen_reranker.py`](src/qa_pipeline/qwen_reranker.py) |
| 完整 RAG | [`src/qa_pipeline/rag_chat_service.py`](src/qa_pipeline/rag_chat_service.py) |
| 药品字段解析 | [`src/qa_pipeline/medication_field_extractor.py`](src/qa_pipeline/medication_field_extractor.py) |
| 产品候选索引 | [`src/qa_pipeline/product_candidate_index.py`](src/qa_pipeline/product_candidate_index.py) |
| 药品规则引擎 | [`src/rule_engine/blacklist_matcher.py`](src/rule_engine/blacklist_matcher.py) |
| 主后端 / 前端 | [`src/web_backend/api_server.py`](src/web_backend/api_server.py) / [`web/chat/`](web/chat/) |

## 测试与限制

```powershell
python -m unittest discover -s tests -v
```

离线指标只代表特定数据集和环境，不代表真实用户准确率、临床安全性或生产 SLA。当前限制包括：200 产品数据尚未接入默认链路；文件上传和导出尚未实现；药品别名与拼写容错有限；公司问答仍需完善证据阈值和引用一致性校验；CPU 重排延迟较高；系统尚无生产级鉴权、隐私、监控和部署能力。

更多说明见 [`docs/PORTFOLIO.md`](docs/PORTFOLIO.md)、[`docs/customer_service/`](docs/customer_service/) 和 [`docs/runbooks/LOCAL_DEPLOYMENT_GUIDE_v1.md`](docs/runbooks/LOCAL_DEPLOYMENT_GUIDE_v1.md)。

