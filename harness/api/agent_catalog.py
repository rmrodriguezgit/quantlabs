from __future__ import annotations

from flask import Blueprint, jsonify, request

from api.auth import require_auth
from agent_catalog import AgentCatalogService


agent_catalog_bp = Blueprint("agent_catalog", __name__)


def _service() -> AgentCatalogService:
    return AgentCatalogService()


@agent_catalog_bp.get("/catalog")
@require_auth({"admin", "teacher", "trader"})
def catalog():
    return jsonify({"agents": _service().list_agents()})


@agent_catalog_bp.get("/catalog/<agent_id>")
@require_auth({"admin", "teacher", "trader"})
def catalog_agent(agent_id: str):
    try:
        return jsonify({"agent": _service().get_agent(agent_id)})
    except KeyError:
        return jsonify({"error": "agent not found"}), 404


@agent_catalog_bp.post("/catalog/<agent_id>/validate")
@require_auth({"admin", "teacher", "trader"})
def validate_agent(agent_id: str):
    data = request.get_json(silent=True) or {}
    try:
        return jsonify({"validation": _service().validate_agent(agent_id, prompt=data.get("prompt"), dry_run=bool(data.get("dry_run", True)))})
    except KeyError:
        return jsonify({"error": "agent not found"}), 404


@agent_catalog_bp.get("/catalog/<agent_id>/source")
@require_auth({"admin", "teacher", "trader"})
def get_agent_source(agent_id: str):
    try:
        return jsonify({"source": _service().source_for_agent(agent_id)})
    except KeyError:
        return jsonify({"error": "agent not found"}), 404


@agent_catalog_bp.post("/catalog/<agent_id>/source")
@require_auth({"admin", "teacher", "trader"})
def save_agent_source(agent_id: str):
    data = request.get_json(force=True)
    try:
        return jsonify({"source": _service().save_source_override(agent_id, data)})
    except KeyError:
        return jsonify({"error": "agent not found"}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@agent_catalog_bp.post("/docs")
@require_auth({"admin", "teacher", "trader"})
def generate_docs():
    data = request.get_json(silent=True) or {}
    return jsonify(_service().generate_docs(data.get("agent_id")))


@agent_catalog_bp.get("/pipelines")
@require_auth({"admin", "teacher", "trader"})
def list_pipelines():
    return jsonify({"pipelines": _service().list_pipelines()})


@agent_catalog_bp.get("/pipelines/<pipeline_id>")
@require_auth({"admin", "teacher", "trader"})
def get_pipeline(pipeline_id: str):
    try:
        return jsonify({"pipeline": _service().get_pipeline(pipeline_id)})
    except KeyError:
        return jsonify({"error": "pipeline not found"}), 404


@agent_catalog_bp.post("/pipelines")
@require_auth({"admin", "teacher", "trader"})
def save_pipeline():
    data = request.get_json(force=True)
    return jsonify({"pipeline": _service().save_pipeline(data)})


@agent_catalog_bp.post("/pipelines/<pipeline_id>/validate")
@require_auth({"admin", "teacher", "trader"})
def validate_pipeline(pipeline_id: str):
    try:
        pipeline = _service().get_pipeline(pipeline_id)
    except KeyError:
        return jsonify({"error": "pipeline not found"}), 404
    return jsonify({"validation": _service().validate_pipeline(pipeline)})


@agent_catalog_bp.post("/pipelines/<pipeline_id>/dry-run")
@require_auth({"admin", "teacher", "trader"})
def dry_run_pipeline(pipeline_id: str):
    try:
        return jsonify(_service().dry_run_pipeline(pipeline_id))
    except KeyError:
        return jsonify({"error": "pipeline not found"}), 404


@agent_catalog_bp.post("/pipelines/<pipeline_id>/run")
@require_auth({"admin", "teacher", "trader"})
def run_pipeline(pipeline_id: str):
    data = request.get_json(silent=True) or {}
    try:
        return jsonify({"run": _service().run_pipeline(
            pipeline_id,
            data,
            role=request.identity.get("role") or "teacher",
            user_id=request.identity.get("user_id") or "shared",
        )})
    except KeyError:
        return jsonify({"error": "pipeline not found"}), 404


@agent_catalog_bp.get("/pipeline-runs/<run_id>")
@require_auth({"admin", "teacher", "trader"})
def get_pipeline_run(run_id: str):
    try:
        return jsonify({"run": _service().get_pipeline_run(run_id)})
    except KeyError:
        return jsonify({"error": "pipeline run not found"}), 404


@agent_catalog_bp.post("/pipeline-runs/<run_id>/cancel")
@require_auth({"admin", "teacher", "trader"})
def cancel_pipeline_run(run_id: str):
    return jsonify({"run": _service().cancel_pipeline_run(run_id)})
