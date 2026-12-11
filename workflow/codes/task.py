"""Load a task folder (task.yaml + codebook.yaml + prompt parts)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import yaml

ROOT = Path(__file__).resolve().parents[1]          # workflow/
TASKS_DIR = ROOT / "tasks"

CODED_TYPES = ("single", "multi", "count")           # compared in reliability analysis
ALL_TYPES = CODED_TYPES + ("text",)


@dataclass
class Category:
    label: str
    definition: Optional[str] = None
    exclusive_with: Any = None          # None | "all" | list[str]


@dataclass
class Variable:
    id: str
    label: str
    type: str                           # single | multi | count | text
    question: str = ""
    number: Optional[int] = None
    section: Optional[str] = None
    categories: list[Category] = field(default_factory=list)
    rules: list[str] = field(default_factory=list)
    uncertainty: Optional[str] = None   # e.g. "Unclear"
    nullable: bool = True
    level: str = "nominal"              # Krippendorff alpha level

    @property
    def labels(self) -> list[str]:
        return [c.label for c in self.categories]

    def column(self, label: str) -> str:
        """Binary column name for one category of a multi-response variable."""
        return f"{self.id}__{label}"

    @property
    def columns(self) -> list[str]:
        if self.type == "multi":
            return [self.column(lbl) for lbl in self.labels]
        return [self.id]


@dataclass
class Task:
    name: str
    version: str
    dir: Path
    cfg: dict
    codebook: dict
    variables: list[Variable]
    instructions: str
    output_instructions: str
    examples: list[dict]
    codebook_text: str = ""             # verbatim codebook embedded in the prompt (optional)
    additions: list[str] = field(default_factory=list)
    schema_file: Optional[dict] = None  # upstream JSON schema used as-is (optional)

    # convenience -----------------------------------------------------------
    @property
    def coded_variables(self) -> list[Variable]:
        return [v for v in self.variables if v.type in CODED_TYPES]

    def var(self, vid: str) -> Variable:
        for v in self.variables:
            if v.id == vid:
                return v
        raise KeyError(vid)

    @property
    def include_rationale(self) -> bool:
        return bool(self.cfg.get("include_rationale", False))

    @property
    def include_uncertainty_flags(self) -> bool:
        return bool(self.cfg.get("include_uncertainty_flags", False))

    @property
    def render_codebook(self) -> bool:
        return bool(self.cfg.get("render_codebook", True))

    @property
    def id_field(self) -> str:
        """Name of the article-id field in the model's JSON output."""
        return self.cfg.get("output_id_field", "article_id")

    @property
    def id_in_prompt(self) -> bool:
        """True if the user message shows the article id (`{article_id}` in user_template).

        If it does not, the model cannot know the id, so whatever it writes into
        the id field is not checked (the input id is what the results keep).
        """
        import string

        return any(f == "article_id" for _, f, _, _ in string.Formatter().parse(self.user_template) if f)

    @property
    def data_cfg(self) -> dict:
        return self.cfg.get("data", {})

    @property
    def prefilter(self) -> Optional[dict]:
        return self.cfg.get("prefilter")

    @property
    def user_template(self) -> str:
        return self.cfg.get("user_template") or "Headline: {headline}\n\n{text}"

    @property
    def consistency_rules(self) -> list[dict]:
        return self.codebook.get("consistency_rules") or []


def _read_text(base: Path, rel: Optional[str]) -> str:
    if not rel:
        return ""
    return (base / rel).read_text(encoding="utf-8").strip()


def _parse_variable(d: dict) -> Variable:
    cats = [Category(**c) if isinstance(c, dict) else Category(label=str(c)) for c in d.get("categories") or []]
    v = Variable(
        id=d["id"],
        label=d.get("label", d["id"]),
        type=d["type"],
        question=d.get("question", ""),
        number=d.get("number"),
        section=d.get("section"),
        categories=cats,
        rules=list(d.get("rules") or []),
        uncertainty=d.get("uncertainty"),
        nullable=d.get("nullable", True),
        level=d.get("level", "ratio" if d["type"] == "count" else "nominal"),
    )
    if v.type not in ALL_TYPES:
        raise ValueError(f"Variable {v.id}: unknown type {v.type!r}")
    if v.type in ("single", "multi") and not v.categories:
        raise ValueError(f"Variable {v.id}: {v.type} variable needs categories")
    labels = v.labels
    if len(labels) != len(set(labels)):
        raise ValueError(f"Variable {v.id}: duplicate category labels")
    if v.uncertainty and v.uncertainty not in labels:
        raise ValueError(f"Variable {v.id}: uncertainty label {v.uncertainty!r} is not a category")
    for c in v.categories:
        if isinstance(c.exclusive_with, list):
            unknown = set(c.exclusive_with) - set(labels)
            if unknown:
                raise ValueError(f"Variable {v.id}: exclusive_with refers to unknown labels {unknown}")
    return v


def resolve_task_dir(name_or_path: str) -> Path:
    p = Path(name_or_path)
    if p.is_dir() and (p / "task.yaml").exists():
        return p.resolve()
    p = TASKS_DIR / name_or_path
    if (p / "task.yaml").exists():
        return p
    available = sorted(d.name for d in TASKS_DIR.iterdir() if (d / "task.yaml").exists())
    raise FileNotFoundError(f"Task {name_or_path!r} not found. Available: {available}")


def load_task(name_or_path: str) -> Task:
    tdir = resolve_task_dir(name_or_path)
    cfg = yaml.safe_load((tdir / "task.yaml").read_text(encoding="utf-8"))
    codebook = yaml.safe_load((tdir / cfg["codebook"]).read_text(encoding="utf-8"))
    variables = [_parse_variable(v) for v in codebook["variables"]]
    ids = [v.id for v in variables]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate variable ids in codebook")

    examples: list[dict] = []
    if cfg.get("examples"):
        ex = yaml.safe_load((tdir / cfg["examples"]).read_text(encoding="utf-8")) or {}
        examples = ex.get("examples") or []

    schema_file = None
    if cfg.get("schema"):
        schema_file = json.loads((tdir / cfg["schema"]).read_text(encoding="utf-8"))

    task = Task(
        name=cfg["name"],
        version=str(cfg["version"]),
        dir=tdir,
        cfg=cfg,
        codebook=codebook,
        variables=variables,
        instructions=_read_text(tdir, cfg.get("instructions")),
        output_instructions=_read_text(tdir, cfg.get("output_instructions")),
        examples=examples,
        codebook_text=_read_text(tdir, cfg.get("codebook_text")),
        additions=[_read_text(tdir, a) for a in cfg.get("additions") or []],
        schema_file=schema_file,
    )
    problems = check_codebook_alignment(task)
    if problems:
        raise ValueError(
            "codebook.yaml does not match the upstream schema / codebook text:\n  - " + "\n  - ".join(problems)
        )
    return task


def check_codebook_alignment(task: Task) -> list[str]:
    """codebook.yaml must agree with the schema file and the verbatim codebook text."""
    problems: list[str] = []
    if task.schema_file:
        props = task.schema_file["properties"]
        if task.id_field not in props:
            problems.append(f"schema has no {task.id_field!r} field (output_id_field)")
        sch = props["codes"]["properties"]
        ours = {v.id: v for v in task.variables}
        for vid in sorted(set(sch) ^ set(ours)):
            problems.append(f"variable {vid!r} is in only one of schema / codebook.yaml")
        for vid in set(sch) & set(ours):
            spec, v = sch[vid], ours[vid]
            types = set(spec["type"] if isinstance(spec["type"], list) else [spec["type"]])
            want = {"single": "string", "multi": "array", "count": "integer", "text": "string"}[v.type]
            if want not in types:
                problems.append(f"{vid}: schema type {sorted(types)} but codebook.yaml type {v.type}")
            enum = spec.get("enum") or (spec.get("items") or {}).get("enum") or []
            enum = [e for e in enum if e is not None]
            if v.categories and enum != v.labels:
                problems.append(f"{vid}: labels differ (schema {enum} vs codebook.yaml {v.labels})")
    if task.codebook_text:
        norm = " ".join(task.codebook_text.split())
        for v in task.variables:
            if v.question and " ".join(v.question.split()) not in norm:
                problems.append(f"{v.id}: coding question not found in codebook text")
            for lbl in v.labels:
                if lbl not in norm:
                    problems.append(f"{v.id}: label {lbl!r} not found in codebook text")
    return problems


def load_config(path: Optional[str] = None) -> dict:
    p = Path(path) if path else ROOT / "config.yaml"
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


def resolve_path(p: str | Path) -> Path:
    """Resolve a path relative to the workflow root (workflow/)."""
    p = Path(p)
    return p if p.is_absolute() else (ROOT / p).resolve()
