"""Opt-in live read-only academic connector verification (Crossref / OpenAlex / Zotero).

Requires `--confirm-network`. Uses ONLY isolated temporary directories and public
bibliographic metadata queries — NEVER sends project body text, attachments, or
credentials, and NEVER commits secrets.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from apps.host import academic_connectors as ac
from scriptorium.plugin.security import has_credentials


def find_cli_binary() -> Path:
    exe = "scriptorium-cli.exe" if os.name == "nt" else "scriptorium-cli"
    path = ROOT / "target" / "debug" / exe
    if not path.is_file():
        raise FileNotFoundError(
            f"Missing {path}. Build first with: cargo build --locked -p scriptorium-cli"
        )
    return path


def raw_post(url: str, body: dict, *, token: str, timeout: float = 45.0) -> tuple[int, bytes, dict]:
    parsed = urllib.request.urlparse(url)
    headers = {
        "Content-Type": "application/json",
        "X-Studio": token,
        "Origin": f"{parsed.scheme}://{parsed.netloc}",
    }
    req = urllib.request.Request(
        f"{url.rstrip('/')}/api",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read(), dict(resp.headers)
    except urllib.error.HTTPError as err:
        return err.code, err.read(), dict(err.headers)


class StudioClient:
    def __init__(self, url: str, token: str):
        self.url = url
        self.token = token
        self.counter = 0

    def call(
        self,
        op: str,
        *,
        project_id: str | None = None,
        expected: int | None = None,
        data: dict | None = None,
    ):
        payload: dict = {"op": op}
        if project_id is not None:
            payload["id"] = project_id
        if expected is not None:
            payload["expected"] = expected
        if project_id is not None and op not in (
            "load",
            "preview",
            "export",
            "bibFetch",
            "stepPreview",
            "topology",
        ):
            self.counter += 1
            payload["command"] = f"conn-{op}-{self.counter}"
        if data is not None:
            payload["data"] = data
        status, raw, headers = raw_post(self.url, payload, token=self.token)
        if status != 200:
            msg = raw.decode("utf-8", "replace")[:400]
            if has_credentials(msg):
                msg = "[redacted]"
            raise RuntimeError(f"op={op} HTTP {status}: {msg}")
        if "octet-stream" in headers.get("Content-Type", ""):
            return raw
        return json.loads(raw.decode("utf-8"))


def check_local_zotero_port(host: str = "127.0.0.1", port: int = 23119) -> bool:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(0.8)
    try:
        return sock.connect_ex((host, port)) == 0
    finally:
        sock.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Live read-only verification for academic connectors.")
    parser.add_argument(
        "--confirm-network",
        action="store_true",
        help="Explicitly confirm outbound read-only HTTPS requests to Crossref and OpenAlex.",
    )
    args = parser.parse_args()
    if not args.confirm_network:
        print(
            "Refusing to access external network without --confirm-network.\n"
            "Run: python scripts/verify-connectors-live.py --confirm-network"
        )
        return 2

    cli = find_cli_binary()
    summary: dict = {
        "scope": "live_read_only_connector_verification",
        "sendsProjectBody": False,
        "hostCrossref": {},
        "sdkCrossref": {},
        "sdkOpenAlex": {},
        "zoteroLocal": {},
    }

    dois = [
        "10.4324/9781315094151-38",
        "10.1007/978-3-319-70347-3_7",
    ]

    with tempfile.TemporaryDirectory(prefix="scriptorium-conn-live-") as tmp:
        root = Path(tmp)
        library = root / "library"
        library.mkdir()
        (root / "studio").mkdir()
        proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "apps.host.server",
                "--library",
                str(library),
                "--home",
                str(root / "studio"),
                "--binary",
                str(cli),
                "--port",
                "0",
                "--no-browser",
            ],
            cwd=str(ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            env={**os.environ, "PYTHONUTF8": "1"},
        )
        try:
            url = ""
            token = ""
            deadline = time.monotonic() + 20.0
            while time.monotonic() < deadline:
                line = proc.stdout.readline() if proc.stdout else ""
                if not line:
                    if proc.poll() is not None:
                        stderr_text = proc.stderr.read() if proc.stderr else ""
                        raise RuntimeError(f"Studio Host exited early: {stderr_text[:300]}")
                    time.sleep(0.05)
                    continue
                if "Scriptorium Studio " in line:
                    url = line.split("Scriptorium Studio ", 1)[1].strip()
                    break
            if not url:
                raise RuntimeError("Did not receive Studio Host URL")

            import re

            html = urllib.request.urlopen(url, timeout=10).read().decode("utf-8", "replace")
            m = re.search(r'name="studio-session"\s+content="([^"]+)"', html)
            if m:
                token = m.group(1)
            if not token:
                raise RuntimeError("Did not receive Studio Host CSRF token")

            client = StudioClient(url, token)
            proj = client.call(
                "new",
                data={
                    "title": "Connector Live Smoke (Metadata Only)",
                    "question": "Verify Crossref read-only metadata sync",
                    "budget": 0.0,
                },
            )
            pid = proj["run"]["id"]
            rev = proj["run"]["revision"]
            placeholder = b"Placeholder metadata-binding witness (no external text transmitted)."
            up = client.call(
                "upload",
                project_id=pid,
                expected=rev,
                data={
                    "name": "placeholder.txt",
                    "edition": "Synthetic placeholder",
                    "base64": base64.b64encode(placeholder).decode("ascii"),
                },
            )
            rev = up["run"]["revision"]
            src_id = up["sources"][0]["id"]

            applied = []
            for doi in dois:
                batch = client.call(
                    "bibFetch",
                    project_id=pid,
                    expected=rev,
                    data={"mode": "crossref", "doi": doi, "consent": True},
                )
                assert batch["library"] == "Crossref"
                assert len(batch["records"]) == 1
                res = client.call(
                    "bibApply",
                    project_id=pid,
                    expected=rev,
                    data={"token": batch["token"]},
                )
                rev = res["run"]["revision"]
                rec = batch["records"][0]
                applied.append({"id": rec["id"], "doi": rec["doi"], "title": rec["title"]})

            bound = client.call(
                "bibBind",
                project_id=pid,
                expected=rev,
                data={"source": src_id, "id": applied[0]["id"]},
            )
            rev = bound["run"]["revision"]

            exports = {}
            for fmt in ("csl", "bibtex", "ris"):
                exp = client.call("export", project_id=pid, expected=rev, data={"format": fmt})
                raw_bytes = base64.b64decode(exp["bytes"]) if isinstance(exp, dict) else exp
                text = raw_bytes.decode("utf-8", "replace")
                exports[fmt] = all(d.lower() in text.lower() for d in dois)
                assert exports[fmt], f"{fmt} export missing expected DOI"

            summary["hostCrossref"] = {
                "status": "verified",
                "appliedCount": len(applied),
                "boundSourceId": src_id,
                "exportsContainBothDois": exports,
                "records": applied,
            }

            if check_local_zotero_port():
                try:
                    zbatch = client.call(
                        "bibFetch",
                        project_id=pid,
                        expected=rev,
                        data={"mode": "local", "scope": "users", "number": "0", "consent": True},
                    )
                    summary["zoteroLocal"] = {
                        "status": "verified",
                        "recordCount": len(zbatch["records"]),
                    }
                except (RuntimeError, ValueError, OSError) as exc:
                    summary["zoteroLocal"] = {"status": "reachable_error", "error": str(exc)}
            else:
                summary["zoteroLocal"] = {"status": "not_running_skipped"}
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()

    # 2. Connector SDK live checks via default_http_transport()
    sdk = ac.ConnectorClient()
    transport = ac.default_http_transport(timeout=15.0)

    cr_items = sdk.search("crossref", "commodity fetishism marx", limit=3, transport_fn=transport)
    assert cr_items, "Crossref search returned zero items"
    for item in cr_items:
        assert item["title"] and item["doi"]
        assert item["rights"]["fulltextRead"] is False
        assert item["rights"]["training"] is False

    cr_meta = sdk.get_metadata("crossref", dois[0], transport_fn=transport)
    assert cr_meta["doi"].lower() == dois[0].lower()
    assert "fetishism" in cr_meta["title"].lower()
    summary["sdkCrossref"] = {
        "status": "verified",
        "searchCount": len(cr_items),
        "singleMetadataTitle": cr_meta["title"],
        "fulltextRead": cr_meta["rights"]["fulltextRead"],
        "training": cr_meta["rights"]["training"],
    }

    oa_meta = sdk.get_metadata("openalex", dois[0], transport_fn=transport)
    assert oa_meta["title"] and oa_meta["date"]
    assert oa_meta["rights"]["fulltextRead"] is False
    assert oa_meta["rights"]["training"] is False
    oa_bib = sdk.export_citation(oa_meta, "bibtex").decode("utf-8")
    assert oa_bib.startswith("@book{")

    try:
        oa_search_items = sdk.search(
            "openalex", "commodity fetishism marx", limit=2, transport_fn=transport
        )
        oa_search_status = {"status": "verified", "count": len(oa_search_items)}
    except ValueError as exc:
        msg = str(exc)
        if "API Key" in msg or "额度" in msg or "限流" in msg or "credit" in msg.lower():
            oa_search_status = {"status": "gated_requires_api_key", "detail": msg}
        else:
            oa_search_status = {"status": "error", "detail": msg}

    summary["sdkOpenAlex"] = {
        "status": "verified_single_work",
        "singleMetadataTitle": oa_meta["title"],
        "publicationYear": oa_meta["date"],
        "accessStatus": oa_meta["accessStatus"],
        "fulltextRead": oa_meta["rights"]["fulltextRead"],
        "training": oa_meta["rights"]["training"],
        "bibtexExported": True,
        "search": oa_search_status,
    }

    rendered = json.dumps(summary, ensure_ascii=False, indent=2)
    assert not has_credentials(rendered), "Refusing to print output containing suspected credentials"
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
