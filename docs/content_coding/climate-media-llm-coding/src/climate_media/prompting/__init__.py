"""Phase 2A prompt builder infrastructure (no LLM/API calls).

This subpackage assembles coding prompts from researcher-approved source files
(the codebook, a generic template, and editable system-instructions / examples /
output-instructions files). It never calls an API and never modifies the
codebook.
"""

from .builder import (
    PromptBuilder,
    extract_codebook_version,
    load_prompt_version,
    render_prompt,
    save_prompt_artifact,
)
from .hashing import sha256_file, sha256_text
from .models import PromptArtifact

__all__ = [
    "PromptArtifact",
    "PromptBuilder",
    "extract_codebook_version",
    "load_prompt_version",
    "render_prompt",
    "save_prompt_artifact",
    "sha256_file",
    "sha256_text",
]
