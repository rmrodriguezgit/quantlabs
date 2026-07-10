from __future__ import annotations
from typing import Any
from buho import BuhoSupervisor

def sup(): return BuhoSupervisor()
def buho_query(question: str, top_k: int = 6) -> dict[str, Any]: return sup().query(question, top_k=top_k)
def buho_stats() -> dict[str, Any]: return sup().stats()
def buho_rules() -> dict[str, Any]: return sup().rules()
def buho_verify_citations(citations: list[str]) -> dict[str, Any]: return sup().verify_citations(citations)
def buho_ingest_path(path: str, name: str | None = None, force: bool = False) -> dict[str, Any]: return sup().ingest_path(path, name=name, force=force)
