"""Persistent ``Global_ID`` -> ``Include_ID`` assignment.

``Include_ID`` is a convenience identifier (``INC-0001``, ``INC-0002``, ...)
for the included-article corpus, assigned in source row order. ``Global_ID``
remains the stable internal matching key. Assignments are persisted to a JSON
file so future imports reuse existing identifiers instead of renumbering.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Optional

DEFAULT_INCLUDE_ID_MAPPING = "data/processed/include_id_mapping.json"

_INC_RE = re.compile(r"^INC-(\d+)$")


class IncludeIDAssigner:
    """Assigns stable ``INC-####`` identifiers keyed by ``Global_ID``.

    Existing assignments are loaded from the mapping file and reused. New
    ``Global_ID`` values receive the next sequential number without renumbering
    any previously assigned identifier.
    """

    def __init__(self, mapping_path: Optional[str | Path] = None):
        self.mapping_path = Path(mapping_path) if mapping_path else None
        self._map: dict[str, str] = {}
        self._load()

    def _load(self) -> None:
        if self.mapping_path and self.mapping_path.exists():
            raw = json.loads(self.mapping_path.read_text(encoding="utf-8"))
            self._map = {str(k): str(v) for k, v in raw.items()}

    @property
    def mapping(self) -> dict[str, str]:
        """A copy of the current Global_ID -> Include_ID mapping."""
        return dict(self._map)

    def _next_number(self) -> int:
        if not self._map:
            return 1
        numbers = [
            int(match.group(1))
            for value in self._map.values()
            if (match := _INC_RE.match(value))
        ]
        return (max(numbers) + 1) if numbers else 1

    def assign(self, global_ids: list[str]) -> list[Optional[str]]:
        """Return an Include_ID per global id, reusing existing assignments.

        A missing/empty Global_ID yields ``None`` (no stable key, so no
        Include_ID is assigned). New Global_IDs receive the next sequential
        number; previously assigned identifiers are never renumbered.
        """
        next_number = self._next_number()
        result: list[Optional[str]] = []
        for gid in global_ids:
            if not gid:
                result.append(None)
                continue
            if gid in self._map:
                result.append(self._map[gid])
            else:
                inc = f"INC-{next_number:04d}"
                self._map[gid] = inc
                result.append(inc)
                next_number += 1
        return result

    def save(self) -> Optional[Path]:
        """Persist the mapping (no-op when no mapping path was configured)."""
        if self.mapping_path is None:
            return None
        self.mapping_path.parent.mkdir(parents=True, exist_ok=True)
        self.mapping_path.write_text(
            json.dumps(self._map, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return self.mapping_path
