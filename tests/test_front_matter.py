import pytest

from scriptorium.plugin.core import ResearchTools


@pytest.mark.parametrize("end", ["---", "..."])
@pytest.mark.parametrize("nl", ["\r\n", "\n"])
def test_front_matter_never_supports_a_claim(tmp_path, end, nl):
    tools = ResearchTools(str(tmp_path))
    try:
        header = nl.join(["\ufeff---", "title: 原典😀", "status: 待核", end, ""])
        text = header + "原典😀 正文。"
        source = tools.import_source(text)["source_id"]
        for quote in ("status: 待核", end + nl + "原典😀"):
            assert not tools.verify_quote(source, quote)["verified"]
        assert not tools.verify_quote(source, "原典😀", text.index("原典😀"))["verified"]
        result = tools.verify_quote(source, "原典😀")
        assert result["verified"] and result["start"] == len(header)
        assert tools.read(source)["text"] == text
    finally:
        tools.close()


def test_unterminated_metadata_is_not_evidence(tmp_path):
    tools = ResearchTools(str(tmp_path))
    try:
        doc = tools.import_source("---\ntitle: 候选\n")
        assert not tools.verify_quote(doc["source_id"], "候选")["verified"]
    finally:
        tools.close()
