"""Turn the codebook into (1) a system prompt, (2) a JSON Schema for
OpenAI Structured Outputs and (3) per-article chat messages.

Layout follows original/prompt_template.txt from climate-media-llm-coding
(system instructions / CODEBOOK / CODING EXAMPLES / ARTICLE / OUTPUT
INSTRUCTIONS), except that the ARTICLE section becomes the last user message
so that OpenAI's automatic prompt caching can reuse the long identical prefix:

    system     instructions + codebook + output instructions (+ additions)  (static)
    user/asst  few-shot examples, if any                                    (static)
    user       ===== ARTICLE ===== ...                                      (varies)

Upstream texts (instructions, codebook, output instructions) are inserted
verbatim; the codebook is rendered from codebook.yaml only for tasks without
a `codebook_text` file.
"""

from __future__ import annotations

import copy
import hashlib
import json
from typing import Any

from .task import Task, Variable

FORMAT_TEXT = {
    "multi": "Multiple response (JSON array of category labels)",
    "single": "Single response (one category label)",
    "count": "Count (non-negative integer)",
    "text": "Free text (string)",
}


# ---------------------------------------------------------------------------
# Codebook -> Markdown
# ---------------------------------------------------------------------------

def render_variable(v: Variable) -> str:
    lines = [f"### {v.number or ''}. `{v.id}` — {v.label}".replace("### . ", "### "), ""]
    if v.question:
        lines.append(f"**Coding question:** {v.question}")
    lines.append(f"**Coding format:** {FORMAT_TEXT[v.type]}")
    if v.categories:
        lines += ["", "**Categories** (use these exact labels):"]
        for c in v.categories:
            line = f"- `{c.label}`"
            if c.definition:
                line += f": {c.definition}"
            if c.exclusive_with == "all":
                line += " *(must be the only label if used)*"
            lines.append(line)
    if v.rules:
        lines += ["", "**Coding rules:**"]
        lines += [f"- {r}" for r in v.rules]
    return "\n".join(lines)


def render_codebook(task: Task) -> str:
    cb = task.codebook
    out = [f"# {cb.get('name', 'Codebook')} (version {cb.get('version', '?')})", ""]
    gi = cb.get("general_instructions") or []
    if gi:
        out += ["## General coding instructions", ""]
        out += [f"{i}. {t}" for i, t in enumerate(gi, 1)]
        out.append("")
    section = None
    for v in task.model_variables:
        if v.section and v.section != section:
            section = v.section
            out += [f"## {section}", ""]
        out += [render_variable(v), ""]
    return "\n".join(out).strip()


# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

def build_system_prompt(task: Task) -> str:
    parts = [task.instructions]
    if task.codebook_text:
        parts += ["===== CODEBOOK =====", task.codebook_text]
    elif task.render_codebook:
        parts += ["===== CODEBOOK =====", render_codebook(task)]
    if task.notes:
        parts += ["===== OPERATIONAL NOTES ====="] + task.notes
    if task.output_instructions or (task.include_rationale and task.additions):
        parts.append("===== OUTPUT INSTRUCTIONS =====")
        parts.append(task.output_instructions)
        if task.include_rationale:
            parts += task.additions
    return "\n\n".join(p for p in parts if p).strip()


# ---------------------------------------------------------------------------
# JSON Schema (OpenAI Structured Outputs, strict mode)
# ---------------------------------------------------------------------------

def _var_schema(v: Variable) -> dict[str, Any]:
    if v.type == "single":
        enum: list[Any] = list(v.labels)
        typ: Any = "string"
        if v.nullable:
            enum.append(None)
            typ = ["string", "null"]
        return {"type": typ, "enum": enum}
    if v.type == "multi":
        return {
            "type": ["array", "null"] if v.nullable else "array",
            "items": {"type": "string", "enum": list(v.labels)},
        }
    if v.type == "count":
        return {"type": ["integer", "null"] if v.nullable else "integer"}
    return {"type": "string"}


def build_schema(task: Task) -> dict[str, Any]:
    """Strict JSON schema: every property required, no additional properties.

    If the task names a schema file (the upstream schema), it is used as-is and
    only the optional `rationale` object is inserted right after the id field.
    """
    if task.schema_file:
        return _from_schema_file(task)
    props: dict[str, Any] = {task.id_field: {"type": "string"}}
    if task.include_rationale:
        props["rationale"] = _rationale_schema(task)
    props["codes"] = {
        "type": "object",
        "properties": {v.id: _var_schema(v) for v in task.model_variables},
        "required": [v.id for v in task.model_variables],
        "additionalProperties": False,
    }
    if task.include_uncertainty_flags:
        props["uncertainty_flags"] = {
            "type": "array",
            "items": {"type": "string", "enum": [v.id for v in task.coded_variables]},
        }
    return {
        "type": "object",
        "properties": props,
        "required": list(props),
        "additionalProperties": False,
    }


def _rationale_schema(task: Task) -> dict[str, Any]:
    rv = [v.id for v in task.coded_variables]
    return {
        "type": "object",
        "properties": {vid: {"type": "string"} for vid in rv},
        "required": rv,
        "additionalProperties": False,
        "description": "Brief justification per variable, written before the codes. Not a coding result.",
    }


def _from_schema_file(task: Task) -> dict[str, Any]:
    base = copy.deepcopy(task.schema_file)
    props: dict[str, Any] = {}
    for k, v in base["properties"].items():
        if k == "uncertainty_flags" and not task.include_uncertainty_flags:
            continue
        props[k] = v
        if k == task.id_field and task.include_rationale:
            props["rationale"] = _rationale_schema(task)
    base["properties"] = props
    base["required"] = list(props)
    base["additionalProperties"] = False
    return base


def response_format(task: Task) -> dict[str, Any]:
    return {
        "type": "json_schema",
        "json_schema": {"name": f"{task.name}_result", "strict": True, "schema": build_schema(task)},
    }


# ---------------------------------------------------------------------------
# Messages
# ---------------------------------------------------------------------------

class _SafeDict(dict):
    def __missing__(self, key):  # leave unknown placeholders untouched
        return "{" + key + "}"


def build_user_message(task: Task, article: dict) -> str:
    """Article text is inserted verbatim (no truncation / translation)."""
    values = _SafeDict({k: ("" if v is None else str(v)) for k, v in article.items()})
    return task.user_template.format_map(values).strip()


def build_messages(task: Task, article: dict, system_prompt: str | None = None) -> list[dict]:
    msgs = [{"role": "system", "content": system_prompt or build_system_prompt(task)}]
    for ex in task.examples:
        msgs.append({"role": "user", "content": build_user_message(task, ex)})
        msgs.append({"role": "assistant", "content": json.dumps(ex["output"], ensure_ascii=False)})
    msgs.append({"role": "user", "content": build_user_message(task, article)})
    return msgs


def prompt_fingerprint(task: Task) -> str:
    """SHA-256 over everything that defines the prompt (except the article)."""
    payload = json.dumps(
        {
            "system": build_system_prompt(task),
            "schema": build_schema(task),
            "examples": task.examples,
            "user_template": task.user_template,
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def estimate_tokens(text: str) -> int:
    """Token estimate; exact if `tiktoken` is installed."""
    try:
        import tiktoken

        return len(tiktoken.get_encoding("o200k_base").encode(text))
    except Exception:  # rough: CJK ~1 token/char, latin ~4 chars/token
        cjk = sum(1 for ch in text if "⺀" <= ch <= "鿿" or "豈" <= ch <= "﫿")
        return int(cjk + (len(text) - cjk) / 4)
