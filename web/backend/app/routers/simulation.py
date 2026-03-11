"""Simulation management API routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.models.schemas import SimulationRequest, SimulationInfo
from app.services.result_store import store
from app.services.simulator_service import run_simulation
from app.services import incident_service

router = APIRouter(prefix="/api/simulations", tags=["simulation"])


@router.post("", response_model=SimulationInfo)
def create_simulation(req: SimulationRequest):
    """Run a simulation with given parameters."""
    # Resolve incidents
    incidents = [inc.model_dump() for inc in req.incidents]

    # If incident_file specified, load and merge
    if req.incident_file:
        data = incident_service.load_file(req.incident_file)
        if data and "incidents" in data:
            incidents.extend(data["incidents"])

    result = run_simulation(
        model=req.model,
        seed=req.seed,
        max_events=req.max_events,
        incidents=incidents if incidents else None,
        date=req.date,
    )

    return SimulationInfo(
        id=result.id,
        status=result.status,
        params=result.params,
        created_at=result.created_at,
        summary=result.summary,
        error=result.error,
    )


@router.get("", response_model=list[SimulationInfo])
def list_simulations():
    """List recent simulations."""
    items = store.list_all()
    return [SimulationInfo(**item) for item in items]


@router.get("/{sim_id}", response_model=SimulationInfo)
def get_simulation(sim_id: str):
    """Get simulation status."""
    result = store.get(sim_id)
    if not result:
        raise HTTPException(404, f"Simulation {sim_id} not found")
    return SimulationInfo(
        id=result.id,
        status=result.status,
        params=result.params,
        created_at=result.created_at,
        summary=result.summary,
        error=result.error,
    )


@router.delete("/{sim_id}")
def delete_simulation(sim_id: str):
    """Delete simulation results."""
    if store.delete(sim_id):
        return {"status": "deleted", "id": sim_id}
    raise HTTPException(404, f"Simulation {sim_id} not found")
