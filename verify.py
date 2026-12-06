import asyncio
import io
import json
from pathlib import Path
import tempfile
from urllib.error import HTTPError
from unittest.mock import patch

from open_webui.utils.plugin import load_tool_module_by_id
from open_webui.utils.tools import get_tool_specs


fixture = {
    "currency": "USD",
    "models": [
        {"slug": "synthetic-video-model", "kind": "video", "generationAvailable": False, "prices": [
            {"operation": "image-to-video", "resolution": "720p", "duration": 5,
             "amount": "0.123456", "unit": "second", "when": {"audio": False}},
            {"operation": "image-to-video", "resolution": "1080p", "duration": 5,
             "amount": "0.345678", "unit": "second"},
        ]},
        {"slug": "synthetic-listing-model", "kind": "image", "generationAvailable": False, "prices": []},
    ],
}


async def main():
    source = Path("/bundle/giky_catalog.py").read_text()
    tool, metadata, module = await load_tool_module_by_id("giky_catalog_review", source)
    assert metadata["author_url"] == "https://gikyapi.com/"
    specs = {spec["name"]: spec for spec in get_tool_specs(tool)}
    assert set(specs) == {"compare_giky_rates", "list_giky_models"}
    assert specs["compare_giky_rates"]["parameters"]["properties"]["model_slugs"]["type"] == "array"
    with tempfile.TemporaryDirectory() as directory:
        file = Path(directory) / "catalog.json"
        file.write_text(json.dumps(fixture))
        tool.valves.catalog_snapshot = str(file)
        inventory = await tool.list_giky_models("video")
        assert [model["slug"] for model in inventory["models"]] == ["synthetic-video-model"]
        rows = await tool.compare_giky_rates(["synthetic-video-model"], "image-to-video", "720p")
        rate = rows["models"][0]["rates"][0]
        assert rate["amount"] == "0.123456" and rate["unit"] == "second"
        assert rate["when"] == {"audio": False}
        assert (await tool.compare_giky_rates(["synthetic-video-model"], "image-to-video", "480p"))["models"][0]["rates"] == []
        assert "Unknown model" in (await tool.compare_giky_rates(["missing"], "image-to-video"))["error"]
    tool.valves.catalog_snapshot = ""
    with patch.object(module, "build_opener") as opener:
        opener.return_value.open.return_value = io.BytesIO(json.dumps(fixture).encode())
        assert (await tool.list_giky_models())["catalog_url"] == "https://gikyapi.com/api/catalog"
        req = opener.return_value.open.call_args.args[0]
        assert req.full_url == "https://gikyapi.com/api/catalog" and req.get_method() == "GET"
        assert not req.has_header("Authorization")
        opener.return_value.open.side_effect = HTTPError(req.full_url, 403, "Forbidden", {}, None)
        opener.return_value.open.reset_mock()
        assert (await tool.list_giky_models())["error"] == "The public catalog returned HTTP 403."
        assert opener.return_value.open.call_count == 1
    print("Open WebUI native loader verified two tool schemas, rates, the offline fixture, and intercepted catalog HTTP errors.")


asyncio.run(main())
