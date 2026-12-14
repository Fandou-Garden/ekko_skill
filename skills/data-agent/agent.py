import os
import re
import sys
import uuid

from alibabacloud_dataworks_public20240518 import models as m
from alibabacloud_dataworks_public20240518.client import Client
from alibabacloud_tea_openapi.models import Config
from darabonba.runtime import RuntimeOptions


def main():
    e = os.environ
    region = e["DATAWORKS_REGION"]
    project = e["DATAWORKS_PROJECT_ID"]

    if not re.fullmatch(r"[a-z]+(?:-[a-z0-9]+)+", region) or not re.fullmatch(
        "[0-9]+", project
    ):
        sys.exit("Invalid DataWorks region or project ID")
    c = Client(
        Config(
            access_key_id=e["ALIBABA_CLOUD_ACCESS_KEY_ID"],
            access_key_secret=e["ALIBABA_CLOUD_ACCESS_KEY_SECRET"],
            security_token=e.get("ALIBABA_CLOUD_SECURITY_TOKEN"),
            region_id=region,
            endpoint=f"dataworks.{region}.aliyuncs.com",
            user_agent="dsh-data-agent/1",
            read_timeout=120000,
        )
    )
    kw = {"jsonrpc": "2.0", "id": str(uuid.uuid4())}
    name = "dataworks_data_agent"
    if sys.argv[1] == "check":
        r = c.list_agent_sessions(
            m.ListAgentSessionsRequest(
                **kw,
                params=m.ListAgentSessionsRequestParams(agent_name=name, max_results=1),
            )
        )
        check(r.body.json_rpc_response)
        print("ListAgentSessions OK", region)
        return
    action = sys.argv[1]
    if action == "ask":
        text = sys.stdin.read().strip()
        if not text:
            raise ValueError("empty prompt")
        if len(sys.argv) == 2:
            meta = m.CreateAgentSessionRequestParamsMeta(
                agent=m.CreateAgentSessionRequestParamsMetaAgent(agent_name=name),
                initial_config_options=m.CreateAgentSessionRequestParamsMetaInitialConfigOptions(
                    project_id=project
                ),
            )
            res = c.create_agent_session(
                m.CreateAgentSessionRequest(
                    **kw, params=m.CreateAgentSessionRequestParams(meta=meta)
                )
            ).body.json_rpc_response
            sid = check(res).session_id
            kw["id"] = str(uuid.uuid4())
        else:
            sid = sys.argv[2]
        print("SessionId", sid, flush=True)
        prompt = m.PromptAgentSessionRequestParamsPrompt(
            type="text",
            text=f"限定 {region} 工作空间 {project}。只读，禁止修改、发布、重跑或执行写入。"
            + text,
        )
        req = m.PromptAgentSessionRequest(
            **kw,
            params=m.PromptAgentSessionRequestParams(session_id=sid, prompt=[prompt]),
        )
        events = c.prompt_agent_session_with_sse(req, RuntimeOptions())
    elif action == "load":
        req = m.LoadAgentSessionRequest(
            **kw, params=m.LoadAgentSessionRequestParams(session_id=sys.argv[2])
        )
        events = c.load_agent_session_with_sse(req, RuntimeOptions())
    else:
        sys.exit("check | ask [SessionId] < prompt | load SessionId")
    received = done = False
    for event in events:
        b = event.body.to_map()
        if b.get("Error"):
            sys.exit("Data Agent RPC error " + str(b["Error"].get("Code")))
        u = (b.get("Params") or {}).get("update") or {}
        if u.get("sessionUpdate") == "agent_message_chunk":
            chunk = (u.get("content") or {}).get("text")
            if chunk:
                print(chunk, end="", flush=True)
                received = True
            usage = (u.get("_meta") or {}).get("usage") or {}
            if "totalTokens" in usage:
                print("totalTokens", usage["totalTokens"], file=sys.stderr)
        if "Result" in b:
            reason = (b["Result"] or {}).get("stopReason")
            if reason and reason not in ("end_turn", "stop"):
                sys.exit("stopReason: " + str(reason))
            done = True
    print()
    if not done or not received:
        sys.exit("Incomplete or empty reply. Load this SessionId before retrying.")


def check(r):
    if r.error or r.result is None:
        sys.exit("RPC error " + str(getattr(r.error, "code", None)))
    return r.result


if len(sys.argv) < 2:
    sys.exit("check | ask [SessionId] < prompt | load SessionId")
if not all(
    os.getenv("ALIBABA_CLOUD_" + k) for k in ("ACCESS_KEY_ID", "ACCESS_KEY_SECRET")
):
    sys.exit("Missing Alibaba Cloud identity in DSH environment")
try:
    main()
except KeyError as key:
    sys.exit("Missing configuration: " + str(key))
except Exception as ex:  # noqa: BLE001 - suppress sensitive SDK response bodies
    print(
        type(ex).__name__,
        getattr(ex, "code", None),
        getattr(ex, "request_id", None),
        file=sys.stderr,
    )
    sys.exit(1)
