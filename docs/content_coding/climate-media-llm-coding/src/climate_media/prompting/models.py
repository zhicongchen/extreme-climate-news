"""Data models for assembled prompt artifacts."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class PromptArtifact(BaseModel):
    """A fully assembled coding prompt plus its provenance metadata.

    ``prompt`` is the final text handed to the model. ``codebook_version``,
    ``prompt_version``, and ``file_hashes`` record exactly which inputs produced
    it so any result can be traced back to its source files.
    """

    prompt: str
    prompt_version: str
    codebook_version: Optional[str] = None
    codebook_path: str
    article_id: str
    include_id: Optional[str] = None
    file_hashes: dict[str, str]
    generated_at: datetime
