"""
title: Giky API Catalog Review
author: Giky API
author_url: https://gikyapi.com/
description: Read public image and video model prices and rate conditions before planning media jobs.
version: 0.1.0
"""

import asyncio
import json
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from pydantic import BaseModel, Field


_CATALOG = "https://gikyapi.com/api/catalog"
_MAX_CATALOG_BYTES = 10 * 1024 * 1024
_SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,128}\Z")


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Tools:
    class Valves(BaseModel):
        catalog_snapshot: str = Field(
            default="",
            description="Optional operator-configured path to an existing public Giky API catalog JSON snapshot.",
        )

    def __init__(self):
        self.valves = self.Valves()

    def _read_models(self):
        try:
            if self.valves.catalog_snapshot:
                with Path(self.valves.catalog_snapshot).open("rb") as reader:
                    data = reader.read(_MAX_CATALOG_BYTES + 1)
            else:
                request = Request(_CATALOG, headers={"Accept": "application/json"})
                with build_opener(_NoRedirect()).open(request, timeout=15) as reader:
                    data = reader.read(_MAX_CATALOG_BYTES + 1)
        except HTTPError as error:
            raise ValueError(f"The public catalog returned HTTP {error.code}.") from None
        except (OSError, URLError, TimeoutError):
            raise ValueError("The configured catalog could not be read.") from None
        if len(data) > _MAX_CATALOG_BYTES:
            raise ValueError("The catalog exceeds 10 MiB.")
        try:
            value = json.loads(data)
        except (UnicodeError, ValueError):
            raise ValueError("The catalog does not contain valid JSON.") from None
        if not isinstance(value, dict) or value.get("currency") != "USD" or not isinstance(value.get("models"), list):
            raise ValueError("Expected a USD catalog with a models array.")
        models = {}
        for model in value["models"]:
            if not isinstance(model, dict) or not isinstance(model.get("slug"), str) or not _SLUG.fullmatch(model["slug"]):
                raise ValueError("The catalog has an invalid model slug.")
            if model["slug"] in models:
                raise ValueError("The catalog has a duplicate model slug.")
            models[model["slug"]] = model
        return models

    async def list_giky_models(self, kind: str = "") -> dict:
        """List image and video model slugs for a media production brief.

        :param kind: Filter by image or video, or leave empty to list both.
        """
        if kind not in ("", "image", "video"):
            return {"error": "Kind must be image, video, or empty."}
        try:
            models = await asyncio.to_thread(self._read_models)
        except ValueError as error:
            return {"error": str(error)}
        result = [
            {"slug": slug, "kind": model.get("kind"), "generation_available": model.get("generationAvailable")}
            for slug, model in sorted(models.items()) if model.get("kind") in ("image", "video")
            and (not kind or model.get("kind") == kind)
        ]
        return {"models": result, "catalog_url": _CATALOG}

    async def compare_giky_rates(self, model_slugs: list[str], operation: str, resolution: str = "") -> dict:
        """Compare exact published base rates and input-image fees for selected models.

        :param model_slugs: One to four exact slugs returned by list_giky_models.
        :param operation: Exact catalog operation, for example image-to-video.
        :param resolution: Exact catalog resolution, or leave empty for every resolution.
        """
        if not isinstance(model_slugs, list) or not 1 <= len(model_slugs) <= 4 or any(
            not isinstance(slug, str) or not _SLUG.fullmatch(slug) for slug in model_slugs
        ):
            return {"error": "Provide one to four exact model slugs."}
        if not operation or not re.fullmatch(r"[a-z-]{3,30}", operation):
            return {"error": "Provide an exact catalog operation such as image-to-video."}
        try:
            catalog = await asyncio.to_thread(self._read_models)
            comparisons = []
            for slug in dict.fromkeys(model_slugs):
                model = catalog.get(slug)
                if model is None:
                    raise ValueError(f"Unknown model slug: {slug}.")
                rows = model.get("prices")
                if not isinstance(rows, list):
                    raise ValueError(f"Model {slug} does not contain a price list.")
                selected = []
                for row in rows:
                    if not isinstance(row, dict):
                        raise ValueError(f"Model {slug} contains an invalid rate row.")
                    if row.get("operation") != operation or (resolution and row.get("resolution") != resolution):
                        continue
                    if not isinstance(row.get("amount"), str) or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", row["amount"]):
                        raise ValueError(f"Model {slug} contains a malformed base rate.")
                    selected.append({key: row[key] for key in (
                        "amount", "unit", "resolution", "duration", "operation", "when", "inputImageFee",
                    ) if key in row})
                if len(selected) > 100:
                    raise ValueError("A selected model has more than 100 matching price rows. Add a resolution filter.")
                comparisons.append({"slug": slug, "rates": selected})
        except ValueError as error:
            return {"error": str(error)}
        return {"currency": "USD", "models": comparisons, "catalog_url": _CATALOG}
