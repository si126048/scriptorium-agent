"""Single-request Responses acceptance, synthetic material only. Offline by default."""

import argparse
import json
import os
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from apps.host import domain, providers


def exercise(args):
    p = domain.new_project(
        {"title": "Synthetic text comparison", "question": "Which numeral differs?"}
    )
    refs = []
    for name, body in (
        ("A", "Witness A records three marks."),
        ("B", "Witness B records two marks."),
    ):
        source = domain.source(name, name, body, domain.digest(body))
        domain.attach(p, [source])
        refs.append(domain.evidence(p, source, 0, len(body))["id"])
    providers.configure(
        p,
        {
            "role": args.role,
            "provider": "GPT",
            "model": args.model,
            "budget": args.reserve_micros,
            "currency": "USD",
        },
    )
    brief = "Compare the two synthetic examples in one sentence. Include both complete double-bracket evidence IDs."
    preview = providers.prompt(p, args.role, refs, brief=brief)

    def fake(request):
        body = json.loads(request.content)
        assert request.url.path == "/v1/responses" and body["stream"] and not body["store"]
        assert body["input"] == preview
        events = [
            {
                "type": "response.output_text.delta",
                "delta": "Three vs two. " + " ".join("[[" + x + "]]" for x in refs),
            },
            {
                "type": "response.completed",
                "response": {
                    "status": "completed",
                    "usage": {"input_tokens": 50, "output_tokens": 20},
                },
            },
        ]
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content="".join("data: " + json.dumps(e) + "\n\n" for e in events).encode(),
        )

    with ExitStack() as ctx:
        if not args.confirm_paid:
            factory = httpx.Client
            ctx.enter_context(patch.dict(os.environ, {"OPENAI_API_KEY": "synthetic-only"}))
            ctx.enter_context(
                patch.object(
                    httpx, "Client", lambda **kw: factory(transport=httpx.MockTransport(fake), **kw)
                )
            )
        call, prompt = providers.reserve(
            p,
            {
                "consent": True,
                "role": args.role,
                "provider": "GPT",
                "limit": args.reserve_micros,
                "refs": refs,
                "brief": brief,
                "preview": preview,
            },
        )
        started = time.monotonic()
        try:
            reply = providers.invoke(call, prompt)
        except ValueError:
            reply = {"text": ""}
        elapsed = round((time.monotonic() - started) * 1000)
    kept = sum("[[" + x + "]]" in reply["text"] for x in refs)
    return {
        "mode": "live" if args.confirm_paid else "offline-mock",
        "synthetic": True,
        "academicReview": False,
        "elapsedMs": elapsed,
        "retryCount": 0,
        "citationCount": kept,
        "passed": bool(
            call.get("streamed")
            and call.get("usageKnown")
            and kept == 2
            and call["state"] == "returned"
        ),
        **{
            k: call.get(k)
            for k in (
                "role",
                "model",
                "input",
                "output",
                "cost",
                "errorKind",
                "completion",
                "requestId",
            )
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-paid", action="store_true")
    parser.add_argument("--role", choices=["主研", "审稿"], default="主研")
    parser.add_argument("--model")
    parser.add_argument(
        "--reserve-micros", type=int, help="Local USD reservation, not a provider-side cost cap"
    )
    args = parser.parse_args()
    if args.confirm_paid and not (
        os.getenv("OPENAI_API_KEY") and args.model and (args.reserve_micros or 0) > 0
    ):
        parser.error("Live mode needs OPENAI_API_KEY, an explicit model and a positive reservation")
    if not args.confirm_paid:
        args.model = "mock-responses"
        args.reserve_micros = 100000
    result = exercise(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
