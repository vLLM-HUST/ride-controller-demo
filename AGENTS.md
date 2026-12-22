# RIDE project execution rules

Read https://github.com/vLLM-HUST/ride/blob/main/docs/reference/DEPLOYMENT_POLICY.md before deployment or acceptance.
Reuse an existing RayCluster; deliver installation and deployment commands/scripts.
Do not create Coder templates/workspaces, RayClusters, gateways or PVCs as a side effect of app acceptance.
A platform resource change requires explicit authorization for that concrete change.
RIDE manages only its recorded Controller/model Jobs. Do not clean up the reused cluster.
CPU UT/Mock/integration checks are prerequisites, not complete end-to-end acceptance.
End-to-end acceptance requires real NPU vLLM requests, actual Controller action, output/state/log checks and stop/restore.
Web UI is optional, never a prerequisite to delivering CLI deployment.
Preserve historical evidence but label obsolete infrastructure procedures as historical.

Mandatory procedure: https://github.com/vLLM-HUST/ride/blob/main/docs/reference/ACCEPTANCE_PROCEDURE.md .
Freeze plan/expected outcomes before execution; record each action and raw evidence. Existing Demo scripts do not cover every gate automatically. Missing negative/adoption evidence must remain NOT_RUN.

开发和审查按 [RIDE Controller 统一开发与验收规范](https://github.com/vLLM-HUST/ride/blob/7c5325093a2be5fd43cae23d3f7fd85c214a2cdf/docs/reference/CONTROLLER_STANDARD.md) 执行。按[本例验收表](ACCEPTANCE.md)核对测试范围，未运行项不得写为通过。
