"""Modular prompt builder for LLM-assisted content coding.

Reads researcher-approved source files (the codebook and the prompt component
files) plus a generic template, then assembles a coding prompt for one article.
Article identifiers, headlines, and full texts are inserted **verbatim** — the
builder performs no truncation, summarization, translation, or rewriting, and it
never calls an LLM API.

The codebook is opened strictly read-only and its content is embedded exactly as
read.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import yaml

from ..models import Article
from .hashing import sha256_file
from .models import PromptArtifact

#: Placeholders the generic template may use. ``{{token}}`` is matched with an
#: ASCII identifier between the braces.
_PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")

#: Best-effort ``vX.Y`` / ``vX.Y.Z`` version marker.
_VERSION_RE = re.compile(r"v(\d+\.\d+(?:\.\d+)?)", re.IGNORECASE)


def render_prompt(template: str, values: dict[str, str]) -> str:
    """Substitute ``{{placeholder}}`` tokens in ``template`` in a single pass.

    Replacement values are inserted literally and are **never re-scanned** for
    placeholders, so article text that itself contains ``{{...}}`` (or stray
    braces) is preserved byte-for-byte. Unknown placeholders are left untouched
    rather than silently dropped.
    """

    return _PLACEHOLDER_RE.sub(
        lambda match: values.get(match.group(1), match.group(0)), template
    )


def extract_codebook_version(text: str, filename: str) -> Optional[str]:
    """Best-effort extraction of a codebook version string (never invents one).

    Prefers an explicit ``vX.Y`` marker in the filename (e.g.
    ``codebook_v0.4_pilot.md`` -> ``0.4``), then falls back to the codebook text.
    Returns ``None`` when no version marker is discoverable.
    """

    match = _VERSION_RE.search(filename)
    if match:
        return match.group(1)
    match = _VERSION_RE.search(text)
    return match.group(1) if match else None


def load_prompt_version(config_path: str | Path) -> str:
    """Load ``prompt_version`` from a small YAML config file."""

    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Prompt config file not found: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    version = data.get("prompt_version")
    if not version:
        raise ValueError(f"'prompt_version' is missing from {path}")
    return str(version)


class PromptBuilder:
    """Assembles coding prompts from editable component files + a codebook."""

    def __init__(
        self,
        *,
        codebook_path: str | Path,
        template_path: str | Path,
        system_instructions_path: str | Path,
        examples_path: str | Path,
        output_instructions_path: str | Path,
        prompt_version: str,
    ) -> None:
        self.codebook_path = Path(codebook_path)
        self.template_path = Path(template_path)
        self.system_instructions_path = Path(system_instructions_path)
        self.examples_path = Path(examples_path)
        self.output_instructions_path = Path(output_instructions_path)
        self.prompt_version = prompt_version

        # All inputs are read once, read-only, at construction time.
        self._codebook = self._read(self.codebook_path)
        self._template = self._read(self.template_path)
        self._system_instructions = self._read(self.system_instructions_path)
        self._examples = self._read(self.examples_path)
        self._output_instructions = self._read(self.output_instructions_path)

        self.codebook_version = extract_codebook_version(
            self._codebook, self.codebook_path.name
        )

    @staticmethod
    def _read(path: Path) -> str:
        if not path.exists():
            raise FileNotFoundError(f"Required prompt/codebook file not found: {path}")
        return path.read_text(encoding="utf-8")

    def file_hashes(self) -> dict[str, str]:
        """SHA-256 hashes of every source file, keyed by component name."""

        return {
            "codebook": sha256_file(self.codebook_path),
            "template": sha256_file(self.template_path),
            "system_instructions": sha256_file(self.system_instructions_path),
            "examples": sha256_file(self.examples_path),
            "output_instructions": sha256_file(self.output_instructions_path),
        }

    def build(self, article: Article) -> PromptArtifact:
        """Assemble the full prompt for one article and record provenance."""

        values = {
            "system_instructions": self._system_instructions,
            "codebook": self._codebook,
            "examples": self._examples,
            "article_id": article.article_id,
            "headline": article.title or "",
            "text": article.text,
            "output_instructions": self._output_instructions,
        }
        prompt = render_prompt(self._template, values)
        return PromptArtifact(
            prompt=prompt,
            prompt_version=self.prompt_version,
            codebook_version=self.codebook_version,
            codebook_path=str(self.codebook_path),
            article_id=article.article_id,
            include_id=article.include_id,
            file_hashes=self.file_hashes(),
            generated_at=datetime.now(timezone.utc),
        )


def save_prompt_artifact(
    artifact: PromptArtifact,
    output_dir: str | Path,
    prefix: Optional[str] = None,
) -> tuple[Path, Path]:
    """Write the assembled prompt and a provenance manifest to disk.

    This is the inspection/test mode: it produces files for human review and
    never makes an API call. The prompt text is written to ``<name>_prompt.txt``
    and the metadata (versions + hashes) to ``<name>_prompt_manifest.json``.
    """

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    name = prefix or artifact.article_id
    prompt_path = out / f"{name}_prompt.txt"
    manifest_path = out / f"{name}_prompt_manifest.json"

    prompt_path.write_text(artifact.prompt, encoding="utf-8")
    manifest = artifact.model_dump(mode="json", exclude={"prompt"})
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return prompt_path, manifest_path
