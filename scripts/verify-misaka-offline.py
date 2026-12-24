"""Run the pinned upstream synthetic stream against Scriptorium's quote verifier."""

import asyncio
import json
import os
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path

REVISION = "37977c8db81b22e116be221cd981eb59db1c8859"


async def smoke(root, tmp):
    # Reuse upstream's fake stream. The production adapter must use the gateway.
    sys.path.insert(0, str(root))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from misaka.agent.agent import Agent
    from misaka.agent.types import AgentTool, AgentToolResult
    from misaka.ai.types import TextContent

    from scriptorium.plugin.core import ResearchTools

    fixtures = runpy.run_path(str(root / "tests/test_agent_loop.py"))
    tools = ResearchTools(tmp)
    try:
        doc = tools.import_source("---\ntitle: synthetic title\n---\nsynthetic evidence")
        observed = []

        async def execute(call_id, args, *_):
            result = tools.verify_quote(doc["source_id"], args["quote"])
            observed.append((call_id, result["verified"]))
            return AgentToolResult(
                content=[TextContent(text=json.dumps(result))],
                details={"verified": result["verified"]},
            )

        verify = AgentTool(
            name="verify_quote",
            label="Verify",
            description="Check one synthetic document",
            parameters={
                "type": "object",
                "properties": {"quote": {"type": "string"}},
                "required": ["quote"],
                "additionalProperties": False,
            },
            execute=execute,
        )
        stream, count = fixtures["toolThenDone"](
            [
                fixtures["toolCall"](key, "verify_quote", {"quote": quote})
                for key, quote in [("body", "synthetic evidence"), ("title", "synthetic title")]
            ]
        )
        agent = Agent(
            streamFn=stream,
            initialState={"model": fixtures["createModel"](), "tools": [verify]},
        )
        await asyncio.wait_for(agent.prompt("synthetic verification"), timeout=10)
        if sorted(observed) != [("body", True), ("title", False)] or count != [2]:
            raise RuntimeError("unexpected tool calls or model turns")
        print(json.dumps({"synthetic": True, "mock_turns": count[0], "checks": observed}))
    finally:
        tools.close()


if __name__ == "__main__":
    checkout = Path(sys.argv[1]).resolve(strict=True)

    def git(*args):
        return subprocess.check_output(["git", "-C", str(checkout), *args], text=True).strip()

    if git("rev-parse", "HEAD") != REVISION or git("status", "--porcelain"):
        raise SystemExit("expected clean pinned Misaka checkout")
    with tempfile.TemporaryDirectory() as home:
        os.environ.update(MISAKA_HOME=home, MISAKA_OFFLINE="1")
        asyncio.run(smoke(checkout, home))
