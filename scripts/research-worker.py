"""Trusted local, one-request Misaka worker. Only the quote verifier is exposed."""

import asyncio
import json
import os
import sys
from pathlib import Path

os.environ.update(MISAKA_HOME=os.getcwd(), MISAKA_OFFLINE="1")
sys.path[:0] = [str(Path(__file__).resolve().parents[1]), sys.argv[1]]


async def run(job):
    from misaka.agent.agent import Agent
    from misaka.agent.types import AgentTool, AgentToolResult
    from misaka.ai.types import AssistantMessage, DoneEvent, Model, TextContent
    from misaka.ai.utils.event_stream import createAssistantMessageEventStream

    from scriptorium.plugin.core import ResearchTools

    if job["version"] != 1 or job["mode"] != "offline" or not 1 <= len(job["calls"]) <= 16:
        raise ValueError("unsupported job")
    tools = ResearchTools(os.getcwd())
    try:
        doc = tools.import_source(job["body"], "local reading copy")
        checked = {}
        calls = {c["id"]: c for c in job["calls"]}

        async def execute(call_id, params, *_):
            if call_id in checked or calls[call_id]["arguments"] != params:
                raise ValueError("unexpected call")
            hit = tools.verify_quote(doc["source_id"], params["quote"], params["start"])
            if not hit["verified"]:
                raise ValueError("quote mismatch")
            checked[call_id] = {
                "start": hit["start"],
                "end": hit["end"],
                "sha256": hit["quote_sha256"],
            }
            return AgentToolResult(content=[TextContent(text="verified")], details=checked[call_id])

        verify = AgentTool(
            name="verify_quote",
            label="Verify",
            description="Verify exact Unicode span",
            parameters={
                "type": "object",
                "additionalProperties": False,
                "properties": {"quote": {"type": "string"}, "start": {"type": "integer"}},
                "required": ["quote", "start"],
            },
            execute=execute,
        )
        cost = dict.fromkeys(("input", "output", "cacheRead", "cacheWrite", "total"), 0)
        model = Model.model_validate(
            {
                "id": "offline",
                "provider": "openai",
                "api": "openai-responses",
                "baseUrl": "https://example.invalid",
                "name": "offline",
                "input": ["text"],
                "reasoning": False,
                "contextWindow": 8192,
                "maxTokens": 2048,
                "cost": {k: v for k, v in cost.items() if k != "total"},
            }
        )
        turns = 0

        def stream(*_):
            nonlocal turns
            turns += 1
            if turns > 2:
                raise ValueError("turn limit")
            reason = "toolUse" if turns == 1 else "stop"
            content = job["calls"] if turns == 1 else [{"type": "text", "text": "done"}]
            msg = AssistantMessage.model_validate(
                {
                    "content": content,
                    "api": model.api,
                    "provider": model.provider,
                    "model": model.id,
                    "stopReason": reason,
                    "timestamp": 0,
                    "usage": {
                        "input": 0,
                        "output": 0,
                        "cacheRead": 0,
                        "cacheWrite": 0,
                        "totalTokens": 0,
                        "cost": cost,
                    },
                }
            )
            result = createAssistantMessageEventStream()
            asyncio.get_running_loop().call_soon(result.push, DoneEvent(reason=reason, message=msg))
            return result

        agent = Agent(streamFn=stream, initialState={"model": model, "tools": [verify]})
        await asyncio.wait_for(agent.prompt(job["question"]), timeout=15)
        if turns != 2 or set(checked) != set(calls) or agent.state.errorMessage:
            raise RuntimeError("incomplete verification")
        return {"version": 1, "run": job["run"], "checked": checked}
    finally:
        tools.close()


if __name__ == "__main__":
    # Do not expose text, tool parameters or private paths in diagnostics.
    sys.excepthook = lambda kind, error, trace: print(kind.__name__, file=sys.stderr)
    print(json.dumps(asyncio.run(run(json.loads(sys.stdin.buffer.readline())))))
