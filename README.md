# RIDE Controller Demo · 观察并发与排队

按 [RIDE Controller 统一开发与验收规范](https://github.com/vLLM-HUST/ride/blob/4edc019a6f993c9d2463fceea62c32d305b60908/docs/reference/CONTROLLER_STANDARD.md)提交。请先看[本例验收表](ACCEPTANCE.md)，区分本机结果与实机证据。

两个请求同时到达，并发上限为 1。第一个还在等待后端时，第二个在哪里？这个插件把等待、执行和完成分别记入 `/status`，便于对照控制动作和实际结果。

| 目标 | 从这里开始 |
|---|---|
| 新建自己的控制器 | [Template](https://github.com/vLLM-HUST/ride-controller-template/tree/263502ee07f49e5b183ba531370593acee321212) 的 policy.py |
| 查看 RIDE SDK | [公开 API](https://github.com/vLLM-HUST/ride/tree/e691386bb18f61354161a216326fc4448b8c6b57/src/ride/sdk) 随 ride-control-plane 0.3.4 安装，导入名为 ride.sdk |
| 将两种策略串起来 | [管理进程、并发控制、路由、双后端](https://github.com/vLLM-HUST/ride/blob/e691386bb18f61354161a216326fc4448b8c6b57/docs/guides/FIRST_CONTROLLER.md) |

## 在本机制造一次排队

Linux 或 WSL，Python 3.10+ 和 Git。在本仓库根目录执行。

```bash
python3 -m venv .venv
source .venv/bin/activate
export NO_PROXY="127.0.0.1,localhost,${no_proxy:-${NO_PROXY:-}}"
export no_proxy="$NO_PROXY"
python -m pip install -r requirements.txt .
python -c 'import ride.sdk as s; print(s.__file__, s.PROTOCOL_VERSION)'
python -m unittest discover -s tests -v
```

[测试](tests/test_demo.py) 在本机启动独立 Controller 和可暂停的 HTTP 后端，检查配置摘要与实例绑定。它让第一条请求停在后端，等到 `active=1, waiting=1` 再释放。结束时应看到 `peak_active=1, queued_total=1, completed=2, failed=0`。随后测试模拟 503 并核对下一条请求能成功，恢复后的计数见 after_recovery。另一个用例覆盖旧启动方式。

## 从代码到部署

- [adapter.py](src/ride_controller_demo/adapter.py) 继承 PythonControllerAdapter，复用 SDK 生成命令和核验进程身份。在新配置中指定 backend 和 max_concurrency。
- [进程入口](src/ride_controller_demo/__main__.py) 加载冻结配置，信号量决定请求立即执行还是等待。只接受非流式请求。转发不设业务超时，不重试，后端长时间不返回会占住并发名额。
- [部署与配置](DEVELOPMENT.md) 说明将实例交给 RIDE 托管的方式。连接已有 Ray 集群前先检查管理端和执行端的插件版本、配置路径、监听地址与端口。管理服务不转发模型请求。

## 历史脚本与实机记录

以下使用旧的平铺参数，记录对应当时的提交。0.2.0 新增的 SDK 配置路径需单独做实际硬件验证。

在已经运行 RIDE 的隔离云端环境中：

```sh
python scripts/acceptance.py --endpoint http://CONTROLLER_HOST:9012 \
  --address http://127.0.0.1:19100 --output demo-acceptance.json
```

此脚本会创建 demo-main、停止并恢复它，不能在同名生产实例上运行。
脚本不启动或停止 Ray 集群；运行完成后 demo-main 保持运行供检查。
验收证据必须先保存，再用 `ride stop controller demo-main` 清理。

2026-10-10，9450 临时 CPU Pod 的生命周期集成测试 PASS：真实 Ray/RIDE/独立 Demo，
Ready、实际身份、重复启动、日志、停止和恢复均通过。RIDE 回归测试 14 项通过。
Pod 已删除，未申请 GPU/NPU。原始日志见 `results/cloud.log`，机器可读结果见
`results/acceptance.json`。这不证明模型请求处理或调度性能。

## NPU 端到端验收

2026-10-11 云端单张 Ascend 910B、真实 vLLM 0.23.0 / Qwen3-0.6B：
4 个并发请求成功，峰值后端并发 1、排队 3、失败 0；停止隔离、恢复及再次推理通过。
见 [结果](results/npu-20261011/summary.json)。
复用 `scripts/npu_acceptance.py`，显式传入 --backend、--endpoint、--model、
--model-service 和 --output。脚本操作 npu-demo 实例，仅在隔离环境运行。
Demo 默认并发上限 1，可用 JSON config 的 max_concurrency 修改，不支持流式请求。
CPU 测试仅作前置检查，不能代替 NPU 验收。
