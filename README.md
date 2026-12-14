# ekko_skill

用于主 Codex 与 T3 普通 Codex 的工程技能集合。

## Beats 并行开发

在已有的本地 Responses 桥接上，让主 GPT 分解任务，默认由 Gemini 3.0 Pro 独立生成候选代码。所有文件修改、命令执行、测试和验收都由主 GPT 负责。

> 用 beats 并行，给订单模块增加金额校验，并补齐边界测试。

可以指定其他模型，例如「用 beats 并行，Gemini 写转换函数，Qwen3 Max 只生成对应的黑盒测试」。单说「并行」不会专门触发此技能。

### 安装

需要 Python 3.9 以上版本和已经配置好鉴权的本机桥接。将 [skills/beats-parallel](skills/beats-parallel) 整个目录复制到当前 Codex 的技能目录，默认是 `~/.codex/skills/`。如果目标目录已存在，先检查差异。主 Codex 和 T3 普通 Codex 使用相同的 Codex 主目录时只需安装一次。新会话中可以用 `$beats-parallel` 显式调用。自然语言识别取决于宿主加载的技能目录。

用环境变量 `BEATS_PARALLEL_BASE_URL` 或本机 `~/.config/beats-parallel/config.json` 指定桥接地址。只允许带端口的数字回环地址。示例中的端口需要替换为自己的端口。

```json
{"base_url":"http://127.0.0.1:8080/v1"}
```

桥接须接受 `POST /v1/responses` 非流式请求，并按模型转发。凭据由本地桥接管理。不要将授权信息放进技能、任务说明或仓库。工具不会给生成模型提供项目目录、文件访问或终端能力。请求中提供的文字会发到所选模型，使用前应确认内容适合共享。

### 验证

在仓库根目录运行离线检查。第一条只校验任务和模型选择，第二条运行自动化测试。两者都不调用真实模型。

```sh
printf '%s\n' '[{"id":"bounds","spec":"只返回一个整数区间校验函数"}]' | python3 skills/beats-parallel/scripts/generate.py --check
python3 -m unittest discover -s tests -v
```

正式执行时移除 `--check`。脚本默认并发数为 2，可用 `--parallel 1` 降为串行。每个条目单独返回状态。退出码 0 表示均收到候选，1 表示存在未交付项，2 表示输入或配置问题。候选仍需主 GPT 审核和测试。脚本直连本机桥接，T3 不会为每个请求创建子会话卡片。

- [执行流程与异常处理](skills/beats-parallel/SKILL.md)
- [模型分工和验收建议](skills/beats-parallel/references/models.md)
- [14 个模型的输入和输出配置](docs/model-limits.md)

## DSH 调用 DataWorks Data Agent

[Data Agent 技能](skills/data-agent/SKILL.md) 通过阿里云 Python SDK 创建、追问和回读云端会话。适用于已开通 Data Agent 且具有会话 API 权限的账号。以下命令在仓库根目录执行，建议使用 Python 3.12。

```sh
root="${DSH_HOME:-$HOME/.dsh}"
mkdir -p "$root/skills" "$root/venvs"
cp -R skills/data-agent "$root/skills/"
python3 -m venv "$root/venvs/data-agent"
"$root/venvs/data-agent/bin/python" -m pip install -r skills/data-agent/requirements.txt
```

在 DSH 启动环境设置 DATAWORKS_REGION 和 DATAWORKS_PROJECT_ID。使用受控环境注入 ALIBABA_CLOUD_ACCESS_KEY_ID、ALIBABA_CLOUD_ACCESS_KEY_SECRET 和临时凭证所需的 ALIBABA_CLOUD_SECURITY_TOKEN。不要把凭证写入仓库。示例采用标准公网区域端点。

```sh
"$root/skills/data-agent/run" check
printf '%s\n' '请只回复 OK，不访问业务数据' | "$root/skills/data-agent/run" ask
```

首次提问会创建云端会话并可能计费。使用输出中的 SessionId 继续 ask 或 load。同一会话沿用创建时的空间。只读指令无法强制隔离权限，请限制 RAM 和云端 Agent 的实际授权。技能仅传递标准输入中的文字，不自动上传工作区文件。
