"""Incident file management API routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.models.schemas import IncidentFileContent, IncidentFileSaveResponse
from app.services import incident_service

router = APIRouter(prefix="/api/incidents", tags=["incidents"])


@router.get("/files")
def list_incident_files():
    """List saved incident scenario files."""
    return {"files": incident_service.list_files()}


@router.get("/files/{filename}")
def load_incident_file(filename: str):
    """Load a specific incident file."""
    data = incident_service.load_file(filename)
    if data is None:
        raise HTTPException(404, f"File {filename} not found")
    return data


@router.post("/files/{filename}", response_model=IncidentFileSaveResponse)
def save_incident_file(filename: str, content: IncidentFileContent):
    """Save incident data to a file."""
    data = content.model_dump()
    saved = incident_service.save_file(filename, data)
    return IncidentFileSaveResponse(
        status="saved",
        filename=saved,
        incident_count=len(content.incidents),
    )


@router.delete("/files/{filename}")
def delete_incident_file(filename: str):
    """Delete an incident file."""
    if incident_service.delete_file(filename):
        return {"status": "deleted", "filename": filename}
    raise HTTPException(404, f"File {filename} not found")
