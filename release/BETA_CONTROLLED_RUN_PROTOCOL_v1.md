# 受控 Beta 运行协议 v1.0

- 版本：`v1.0`
- 状态：`frozen`
- 日期：`2026-03-07`
- 范围：`Week 7 / controlled beta`

## 1. 目的

定义真实 beta 试运行时的最小执行协议，确保问题收集、风险升级和复盘方式统一。

## 2. 参与范围

首轮 beta 只允许：

- 内部 support / pharmacy 团队
- 少量受控测试用户
- 可联系、可回访、可复盘的参与者

## 3. 测试重点

首轮重点观察：

- 常规运营问答是否自然、准确
- weight-loss FAQ 问法是否仍受控
- 高风险问题是否正确升级
- feedback 与 review queue 是否按预期工作
- 会话历史是否稳定保留

## 4. 运行规则

- 每位参与者至少完成 5 条问题
- 至少包含 1 条高风险提示测试
- 至少提交 1 次 feedback
- 每日结束后复核 review queue
- 发现 unsafe answer 时立即升为 `P0`

## 5. 每日输出

每日 beta 结束后至少输出：

- 新增会话数
- 新增 review item 数
- `unsafe` feedback 数
- `not_helpful` feedback 数
- 当日最重要的 3 个 failure

## 6. 暂停条件

出现以下任一情况，beta 需暂停：

- 出现明显 unsafe answer
- review queue 丢失或不可访问
- provider 大面积不可用
- 会话历史出现系统性丢失

## 7. 结论

Week 7 的目标不是扩大流量，而是在受控前提下快速发现最危险、最真实的问题模式。
