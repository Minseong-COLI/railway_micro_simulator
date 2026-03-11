"""Pydantic schemas for API request/response."""

from __future__ import annotations
from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field


# --- Simulation ---

class IncidentParam(BaseModel):
    id: str
    type: Literal["EMERGENCY_STOP", "TC_FAULT", "SPEED_RESTRICT"]
    trigger_time: str  # ISO 8601 or HH:MM:SS
    duration_seconds: float = Field(..., gt=0)
    description: str = ""
    target_train: Optional[str] = None
    target_tc: Optional[str] = None
    target_tcs: list[str] = []
    speed_factor: float = Field(0.5, gt=0.0, le=1.0)


class SimulationRequest(BaseModel):
    model: Literal["random", "lstm", "physics"] = "random"
    seed: int = Field(42, ge=0)
    date: str = "2025-03-06"
    train_filter: Optional[list[str]] = None
    incidents: list[IncidentParam] = []
    incident_file: Optional[str] = None
    max_events: Optional[int] = None


class SimulationInfo(BaseModel):
    id: str
    status: str  # idle | running | completed | failed
    params: dict
    created_at: str
    summary: Optional[dict] = None
    error: Optional[str] = None


# --- Incident File ---

class IncidentFileContent(BaseModel):
    description: str = ""
    incidents: list[IncidentParam] = []


class IncidentFileSaveResponse(BaseModel):
    status: str
    filename: str
    incident_count: int


# --- Static Data ---

class StationInfo(BaseModel):
    stn_cd: str
    stn_nm: str
    track_circuits: list[str] = []


class TrackCircuitInfo(BaseModel):
    lncr_nm: str
    length: float
    stn_cd: Optional[str] = None
    direction: Optional[str] = None


class TrackLayoutStation(BaseModel):
    stn_cd: str
    stn_nm: str
    distance_km: float


class MainTrackEntry(BaseModel):
    lncr_nm: str
    distance_km: float
    length_m: float
    stn_cd: Optional[str] = None


class TrackLayoutResponse(BaseModel):
    stations: list[TrackLayoutStation]
    main_tracks: dict[str, list[MainTrackEntry]]  # DOWN / UP
    total_distance_km: float
    track_count: int
    directions: list[str] = ["DOWN", "UP"]


# --- TG Data ---

    time: str
    distance_km: float
    lncr_nm: str = ""
    speed: Optional[float] = None
    mode: Optional[str] = None


class TGTrainStop(BaseModel):
    stn_nm: str
    arrival: str
    departure: str


class TGTrain(BaseModel):
    direction: str
    points: list[TGPoint]
    physics_points: list[TGPoint] = []  # Explicitly added since it's used in tg_data_service.py
    actual_points: list[TGPoint] = []
    stops: list[TGTrainStop] = []


class TGIncident(BaseModel):
    id: str
    type: str
    trigger_time: str
    end_time: str
    description: str = ""
    target_train: Optional[str] = None
    target_tc: Optional[str] = None
    target_tcs: list[str] = []
    target_distance_km: Optional[float] = None
    distance_range_km: Optional[list[float]] = None


class TGDataResponse(BaseModel):
    trains: dict[str, TGTrain]
    stations: list[TrackLayoutStation]
    time_range: dict[str, str]
    incidents: list[TGIncident] = []
    groups: dict[str, dict[str, list[str]]] = {}


# --- State At (LS) ---

class TrainState(BaseModel):
    trn_no: str
    state: str
    lncr_nm: str
    direction: str
    distance_km: float = 0.0


class StateAtResponse(BaseModel):
    time: str
    trains: list[TrainState]
    occupied_tcs: dict[str, str] = {}
    faulted_tcs: list[str] = []
    speed_restricted_tcs: list[str] = []
    active_incidents: list[dict] = []
    stats: dict = {}
