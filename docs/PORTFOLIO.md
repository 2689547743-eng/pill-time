# PillTime 作品集说明

## 项目定位

**PillTime Support & Pouchability Web Prototype**

使用 AI 辅助开发的本地客服与药品分包规则检查网页原型，集成可选的大模型回答生成。作品集重点是需求拆解、结构化数据、规则优先级、前后端联调、持久化和验证。

这份说明描述仓库能力，不证明每一行代码均由作者手写。项目与 PillTime 的关系应按真实情况标注，不能仅凭项目名称声称是官方项目、雇佣经历或已部署产品。

## 可用于简历的项目描述

以下条目适用于你能够解释并确认参与过的工作；没有实际参与的部分不要写成个人贡献。

**PillTime Support & Pouchability Web Prototype｜AI 辅助开发项目**

- 使用 AI 辅助开发本地 Web 原型，整合客服标准问答、知识库检索、药品分包规则检查和反馈审核流程。
- 基于 Python、原生 JavaScript 和 SQLite 实现网页交互、API 调用与本地会话、工单及审核状态管理。
- 将结构化黑名单规则接入检查流程，按匹配精确度和文本特异性选择单项规则，并按风险等级汇总列表结果。
- 结合自动化测试验证规则冲突、风险路由和数据持久化；明确记录启发式识别、数据覆盖及本地原型的限制。

英文精简版：

> Developed a local support and pouchability web prototype with AI assistance, integrating knowledge retrieval, deterministic rules, and SQLite-based feedback and review workflows. Included optional LLM-based answer generation and automated tests for routing, rule precedence, and persistence.

## 面试介绍

我用 AI 辅助开发了一个面向 PillTime 服务场景的本地网页原型。核心功能包括客服问答、药品分包规则检查，以及反馈和审核记录。前端使用原生 JavaScript，后端使用 Python，本地数据保存在 SQLite。

我把规则判断和语言生成分开：药品列表按结构化规则处理，匹配到的标准客服问题直接返回标准回答，其他允许回答的问题可以基于检索证据调用模型。系统也支持不调用模型的 evidence-only 模式。

这个项目展示的是应用整合和验证能力。当前还存在未知药名默认未命中、启发式风险识别、长列表证据展示不完整等限制。完整运行快照没有放入公开仓库，因此可复现演示数据是下一步工作。

谈到个人贡献时，补充一个你亲自检查过的改动，说明原来的问题、AI 如何协助、你如何判断修改是否正确，以及验证结果。不要把代码库存在的全部能力直接等同于自己的独立贡献。

## 演示顺序

1. 展示标准客服问题及其来源，说明标准回答和检索回答的区别。
2. 从示例页选择药品列表，展示逐项规则结果和 provider 标记，解释“未命中”不等于正向确认适合。
3. 展示一个已验证的高风险测试输入，解释该测试场景的拒答或升级行为。
4. 提交演示反馈并查看本地审核队列，说明本地工单不会发送至真实客服团队。
5. 展示测试结果和已知限制，说明测试环境与日期。

录制前使用合成数据和专门的演示会话。当前尚未提供公开视频或自包含演示数据，不应在简历中写成已经上线。

## 可以引用的证据

- [规则引擎](../src/rule_engine/blacklist_matcher.py)与[规则测试](../tests/test_blacklist_matcher.py)。
- [聊天流程](../src/web_backend/api_server.py)与[API 测试](../tests/test_web_backend.py)。
- [SQLite 实现](../src/web_backend/session_store.py)与[持久化测试](../tests/test_session_store.py)。
- [历史评测](../eval/eval_report_v1.md)：整体通过率与动作正确率是不同指标。

2026-09-04 的本地检查中，61 项自动化测试通过。这是历史验证记录，不代表每次提交都自动通过，也不能证明所有高风险请求都能被拦截。
