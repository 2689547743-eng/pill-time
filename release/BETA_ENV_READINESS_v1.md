# Beta 环境就绪清单 v1.0

- 版本：`v1.0`
- 状态：`draft-ready`
- 日期：`2026-03-07`
- 范围：`Week 6 / beta readiness`

## 1. 必须完成

- [x] 聊天前端可运行
- [x] `/api/chat` 可运行
- [x] feedback 可写入
- [x] review queue 可读取
- [x] 会话历史可恢复
- [x] `.env.example` 已提供
- [x] 部署指南已提供
- [x] runbook 已提供
- [x] 监控规范已提供
- [x] Week 6 ops check 脚本已提供

## 2. 待基础设施完成

- [ ] 正式 beta 域名
- [ ] HTTPS
- [ ] 外网部署主机
- [ ] beta secrets 注入
- [ ] review 页面访问限制
- [ ] 备份计划落地

## 3. 发布前建议再跑一次

- 全量 `unittest`
- `run_week6_ops_check.py`
- 一次真实 Gemini `/api/chat` smoke check
- feedback 到 review queue 的端到端检查

## 4. 结论

当前仓库已经具备 beta 部署准备文件和自检脚本，但还没有真正的外网基础设施，因此本清单状态是：

`repo-ready / infra-pending`
