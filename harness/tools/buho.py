from __future__ import annotations

from buho import BuhoSupervisor

from .base import BaseTool


class BuhoTool(BaseTool):
    name = "buho"

    def run(
        self,
        action: str | None = None,
        role: str | None = None,
        question: str | None = None,
        top_k: int = 6,
        path: str | None = None,
        name: str | None = None,
        force: bool = False,
        citations: list[str] | None = None,
        **_,
    ):
        if role not in {"admin", "teacher", "trader"}:
            raise PermissionError("buho requires an authenticated role")
        supervisor = BuhoSupervisor()
        action = action or "query"
        if action == "rules":
            return supervisor.rules()
        if action == "stats":
            return supervisor.stats()
        if action == "query":
            return supervisor.query(question or "", top_k=top_k)
        if action == "ingest_path":
            if role != "admin":
                raise PermissionError("buho ingest requires admin role")
            if not path:
                raise ValueError("path required")
            return supervisor.ingest_path(path, name=name, force=force)
        if action == "citation_verify":
            return supervisor.verify_citations(citations or [])
        raise ValueError("unsupported buho action")
