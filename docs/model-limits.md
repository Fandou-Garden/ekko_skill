# 模型输入和输出预算

整理日期为 2026 年 12 月 14 日。下表逐项抄录使用者提供的 14 个已测试配置。数字是该配置中的 `maxInputTokens` 和 `maxOutputTokens`，单位均为 Token。不同客户端、模型版本、路由和账户可能有不同限制。本表未通过压测重新确定服务端的硬上限。

| 模型 | 配置 ID | 调用协议 | 最大输入 | 最大输出 |
|---|---|---|---:|---:|
| Claude 4.5 Sonnet | `claude-4.5-sonnet` | Chat Completions | 136,000 | 64,000 |
| Claude 4.6 Sonnet | `claude-4.6-sonnet` | Chat Completions | 936,000 | 64,000 |
| DeepSeek V4.1 Flash | `deepseek-v4.1-flash` | Chat Completions | 606,784 | 393,216 |
| Gemini 3.0 Pro | `gemini-3.0-pro` | Chat Completions | 983,040 | 65,536 |
| GLM 5.1 | `glm-5.1` | Chat Completions | 72,000 | 128,000 |
| GLM 5.2 | `glm-5.2` | Chat Completions | 920,576 | 128,000 |
| GLM 5.3 | `glm-5.3` | Chat Completions | 868,928 | 131,072 |
| GLM 5.3 FlashX | `glm-5.3-flashx` | Chat Completions | 872,000 | 128,000 |
| Kimi K3 | `kimi-k3` | Chat Completions | 917,504 | 131,072 |
| Nano Banana Pro | `nano-banana-pro` | Chat Completions | 65,536 | 8,192 |
| Qwen3 Max | `qwen3-max` | Chat Completions | 229,376 | 32,768 |
| GPT-5.2 | `gpt-5.2` | Responses | 272,000 | 128,000 |
| GPT-5.6 Luna | `gpt-5.6-luna` | Responses | 922,000 | 128,000 |
| Claude Sonnet 5 | `claude-sonnet-5` | Messages | 936,000 | 64,000 |

## 如何看待这些数字

- Gemini 的两项配置加起来是 1,048,576 Token。实际输入还包括系统指令、工具定义、历史和本轮输入。能否同时用满两个方向的预算应以当前接入端为准。
- 本表保留用户原配置中的协议。实际桥接可以对同一模型做协议转换，例如经 Responses 接入 DeepSeek 或 Kimi。客户端可配置的模型与已连接的模型应单独确认。
- Claude Fable 5.2 未包含在这 14 项配置中，暂不填写其上限。Nano Banana Pro 只作配置记录，不用于代码生成。
- 单次返回正文只能证明该次请求有输出。长文本取回测试需要在开头、中间、结尾放入随机标记，检查三处值、顺序和完成状态。成功记录给出实测下界。限流、超时、拒绝、截断或空返回均不足以确定输入上限。
- 若对七个模型各做一轮 128,000 Token 的输入测试，仅输入就约 896,000 Token。先查现有配置和历史样本，确实需要补测时使用合成数据、单并发和明确的总预算。更换执行测试的客户端不会改变目标网关收到的输入量。

公开版只收录模型名称、调用协议和数值。站点、请求头、组织信息、凭据和会话内容均省略。
