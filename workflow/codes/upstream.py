"""Snapshots of climate-media-llm-coding files (tasks/<task>/original/).

The workflow never reads the source project at run time; it uses verbatim
copies whose SHA-256 is recorded in original/UPSTREAM.yaml. `check` reports
  * local edits to a snapshot (snapshot hash != recorded hash), and
  * upstream changes not yet pulled (source hash != recorded hash).
`update` copies the current source files over the snapshots and re-records
their hashes (then bump task.yaml `version`).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import shutil
import subprocess
from pathlib import Path
from typing import Optional

import yaml

from .task import ROOT, Task


def _sha(p: Path) -> Optional[str]:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def manifest_path(task: Task) -> Path:
    return task.dir / "original" / "UPSTREAM.yaml"


def load_manifest(task: Task) -> Optional[dict]:
    p = manifest_path(task)
    return yaml.safe_load(p.read_text(encoding="utf-8")) if p.exists() else None


def source_root(man: dict) -> Path:
    return (ROOT / man["source_repo"]).resolve()


def check(task: Task) -> list[dict]:
    """One row per file: status in {ok, local_edit, upstream_changed, source_missing}."""
    man = load_manifest(task)
    if not man:
        return []
    src_root = source_root(man)
    rows = []
    for name, info in man["files"].items():
        snap = _sha(task.dir / "original" / name)
        src = _sha(src_root / info["source"])
        if snap != info["sha256"]:
            status = "local_edit"
        elif src is None:
            status = "source_missing"
        elif src != info["sha256"]:
            status = "upstream_changed"
        else:
            status = "ok"
        rows.append({"file": name, "source": info["source"], "status": status})
    return rows


def update(task: Task) -> list[str]:
    man = load_manifest(task)
    if not man:
        raise FileNotFoundError(manifest_path(task))
    src_root = source_root(man)
    changed = []
    for name, info in man["files"].items():
        src = src_root / info["source"]
        if not src.exists():
            print(f"[warn] source missing, kept snapshot: {src}")
            continue
        dst = task.dir / "original" / name
        if _sha(src) != _sha(dst):
            shutil.copyfile(src, dst)
            changed.append(name)
        info["sha256"] = _sha(dst)
    head = subprocess.run(["git", "-C", str(src_root), "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    man["source_git_head"] = head.stdout.strip() or None
    man["snapshot_date"] = dt.date.today().isoformat()
    cfg = src_root / "prompts" / "prompt_config.yaml"
    if cfg.exists():
        man["upstream_prompt_version"] = (yaml.safe_load(cfg.read_text(encoding="utf-8")) or {}).get("prompt_version")
    manifest_path(task).write_text(
        "# Provenance of the files in this folder (written by `python run.py check-upstream --update`).\n"
        + yaml.safe_dump(man, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    return changed


def warn_if_drift(task: Task) -> None:
    bad = [r for r in check(task) if r["status"] not in ("ok", "source_missing")]
    for r in bad:
        print(f"[upstream] {r['file']}: {r['status']}  (run `python run.py check-upstream --task {task.name}`)")
