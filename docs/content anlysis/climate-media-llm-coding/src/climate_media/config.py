"""Configuration: standardized field mappings and column resolution.

Source column names are never assumed. Each standardized field is resolved to a
source column either through an explicit mapping or through ordered candidate
names used for auto-detection.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, model_validator

# Standardized fields in the internal article model.
STD_FIELDS: tuple[str, ...] = (
    "article_id",
    "text",
    "outlet",
    "region",
    "title",
    "publication_date",
    "url",
)

# Fields that must resolve to a source column for the pipeline to proceed.
REQUIRED_FIELDS: tuple[str, ...] = ("article_id", "text")

# Ordered candidate source-column names used for auto-detection when no
# explicit mapping is supplied. Detection is exact and case-sensitive.
DEFAULT_CANDIDATES: dict[str, list[str]] = {
    "article_id": [
        "article_id", "id", "doc_id", "document_id", "identifier", "index",
        "编号", "文章编号", "ID", "序号",
    ],
    "text": [
        "text", "body", "content", "full_text", "article_text", "body_text",
        "正文", "内容", "全文", "文章正文",
    ],
    "outlet": [
        "outlet", "newspaper", "media", "source", "publication", "paper",
        "媒体", "报纸", "报刊", "来源",
    ],
    "region": [
        "region", "city", "location", "area", "地区", "区域", "城市",
    ],
    "title": [
        "title", "headline", "标题", "题目",
    ],
    "publication_date": [
        "publication_date", "pub_date", "publish_date", "published_date",
        "date", "发布日期", "日期", "发布时间",
    ],
    "url": [
        "url", "link", "href", "source_url", "链接", "网址",
    ],
}

DEFAULT_COLUMN_PREFIX = "std_"


class ConfigError(ValueError):
    """Raised when a mapping configuration cannot be satisfied."""


class FieldMapping(BaseModel):
    """Maps standardized fields to source columns.

    ``mapping`` holds explicit ``{standard_field: source_column}`` entries that
    take precedence over auto-detection. ``candidates`` holds ordered fallback
    lists of source-column names used for auto-detection.
    """

    mapping: dict[str, str] = Field(default_factory=dict)
    candidates: dict[str, list[str]] = Field(
        default_factory=lambda: {k: list(v) for k, v in DEFAULT_CANDIDATES.items()}
    )
    column_prefix: str = DEFAULT_COLUMN_PREFIX

    @model_validator(mode="after")
    def _check_keys(self) -> "FieldMapping":
        unknown_mapping = set(self.mapping) - set(STD_FIELDS)
        unknown_candidates = set(self.candidates) - set(STD_FIELDS)
        if unknown_mapping or unknown_candidates:
            raise ValueError(
                "Unknown standardized field(s): "
                f"mapping={sorted(unknown_mapping)}, candidates={sorted(unknown_candidates)}. "
                f"Known fields: {STD_FIELDS}"
            )
        return self

    @classmethod
    def from_yaml(cls, path: str | Path) -> "FieldMapping":
        """Load a field mapping from a YAML file.

        ``candidates`` overrides are merged over the defaults so a partial
        override does not wipe candidate lists for the other fields.
        """
        path = Path(path)
        raw: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        mapping = cls.model_validate(raw)
        if raw.get("candidates"):
            merged = {k: list(v) for k, v in DEFAULT_CANDIDATES.items()}
            for field, names in raw["candidates"].items():
                merged[field] = list(names)
            mapping.candidates = merged
        return mapping


def resolve_column_map(columns: list[str], field_mapping: FieldMapping) -> dict[str, str]:
    """Resolve standardized fields to actual source columns."""
    resolved: dict[str, str] = {}
    for std_field in STD_FIELDS:
        explicit = field_mapping.mapping.get(std_field)
        if explicit is not None:
            if explicit not in columns:
                raise ConfigError(
                    f"Explicitly mapped column {explicit!r} for {std_field!r} was not "
                    f"found in the source columns: {columns}"
                )
            resolved[std_field] = explicit
            continue
        for candidate in field_mapping.candidates.get(std_field, []):
            if candidate in columns:
                resolved[std_field] = candidate
                break

    missing = [f for f in REQUIRED_FIELDS if f not in resolved]
    if missing:
        raise ConfigError(
            f"Could not resolve required field(s) {missing}. Available columns: {columns}. "
            "Provide an explicit mapping or extend the candidate names."
        )
    return resolved
