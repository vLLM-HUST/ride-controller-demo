# 并发 Demo 的验收表

按 [README](README.md) 在干净环境运行[测试](tests/test_demo.py)，保存完整输出、命令、版本和退出码。下面是预期值，每轮都要另记实测值。

| 阶段 | 控制动作 | 核对证据 |
|---|---|---|
| 启动 | 配置绑定 demo 类型、实例和后端 | 错误 SHA、实例或地址被拒绝，正确配置的进程回读相同摘要 |
| 请求重叠 | 并发上限 1，首个请求在模拟后端暂停 | /status 同时出现 active=1、waiting=1。哪个请求先到由实际调度决定 |
| 恢复 | 解除后端暂停 | 两个响应各自匹配输入，peak_active=1、queued_total=1、completed=2、failed=0 |
| 故障后再发 | 后端对 fail 返回 503，再发 next | 先等 active 和 waiting 归零。后端仅收到一次 fail，随后 next 成功。after_recovery 中 completed=3、failed=1 |

active 和 waiting 是当前进程瞬时请求数，其他字段是进程启动以来的累计数或峰值。它们不表示引擎资源占用。测试结束时停止自建进程。卡住时先对照后端接收顺序和 active，再核对等待数与错误回执。

本仓测试由适配器启动进程。要验证 RIDE local 管理进程，按[双插件指南](https://github.com/vLLM-HUST/ride/blob/main/docs/guides/FIRST_CONTROLLER.md)在主仓虚拟环境安装本次待测目录，再跑 walkthrough，核对重启前后 Job 身份和第 5 条回执。只跑主仓固定版本不能覆盖自己的修改。

按 README 所链接的统一交付表逐项报告。管理端接管、Ray 部署、实机、算法移植和性能默认 NOT_RUN。历史脚本和当前 SDK 版本分开归档。

## 指导会练习

按[统一研究指南](https://github.com/vLLM-HUST/ride/blob/7c5325093a2be5fd43cae23d3f7fd85c214a2cdf/docs/guides/CONTROLLER_RESEARCH.md)先写预测，再执行。下面是填写示例，实际观察由你复跑后补充。

- **问题**　后端暂停时，第二条请求在哪儿等？后端报错会永久占住名额吗？
- **预测与对照**　上限为 1 时，预计一条执行、一条等待。先画出释放前后 active、waiting、failed 的变化，再核对 test_sdk_and_queue 的中间断言、最终输出与后端接收顺序。
- **证据**　保存用例日志，画出暂停、放行、503 和下一条成功请求的时间线。注明哪些是测试检查的中间状态，哪些是结束时读到的累计值。写明实际结果和未验证项。
- **现场追问**　如果上限改为 2，原测试等待一条排队的条件还成立吗？另写临时对照用例，在释放前核对两条同时执行，保持原回归不变。请同学独立复跑，记录提交和差异。
