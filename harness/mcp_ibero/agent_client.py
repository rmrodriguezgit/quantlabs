from __future__ import annotations

from typing import Any

from .service import ibero_ingest_path, ibero_query, ibero_rules, ibero_search, ibero_stats


def run_smoke() -> dict[str, Any]:
    return {"stats": ibero_stats(), "rules": ibero_rules()}
