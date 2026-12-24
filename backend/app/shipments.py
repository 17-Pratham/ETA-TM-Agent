"""Read the generated active shipment bundle behind a replaceable interface."""
import json
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr, ValidationError


class Shipment(BaseModel):
    model_config = ConfigDict(extra='allow')
    id: StrictStr
    origin: StrictStr
    destination: StrictStr
    mode: StrictStr
    carrier: StrictStr
    plannedEta: StrictStr
    status: StrictStr
    latestEta: StrictStr
    etaSource: StrictStr
    etaReceived: StrictStr
    etaFresh: StrictBool
    arrivalStatus: StrictStr


class Leg(BaseModel):
    model_config = ConfigDict(extra='allow')
    sequence: StrictInt
    type: StrictStr
    to: StrictStr
    mode: StrictStr
    status: StrictStr
    planned: StrictStr
    estimated: StrictStr
    actual: StrictStr
    updated: StrictStr

    from_: StrictStr = Field(alias='from')


class Milestone(BaseModel):
    model_config = ConfigDict(extra='allow')
    name: StrictStr
    location: StrictStr
    planned: StrictStr
    estimated: StrictStr
    actual: StrictStr
    status: StrictStr
    source: StrictStr
    updated: StrictStr
    zone: StrictStr
    order: StrictInt


class Evidence(BaseModel):
    model_config = ConfigDict(extra='allow')
    description: StrictStr
    location: StrictStr
    source: StrictStr
    occurred: StrictStr
    received: StrictStr
    zone: StrictStr


class SourceEta(BaseModel):
    model_config = ConfigDict(extra='allow')
    source: StrictStr
    value: StrictStr
    timeKind: StrictStr
    scope: StrictStr
    received: StrictStr
    zone: StrictStr
    scenarioId: StrictStr
    reference: StrictStr
    derived: StrictBool
    stale: StrictBool | None
    reason: StrictStr = ''


class Investigation(BaseModel):
    model_config = ConfigDict(extra='allow')
    legs: list[Leg]
    milestones: list[Milestone]
    evidence: list[Evidence]
    ports: list[StrictStr]
    sourceEtas: list[SourceEta] = Field(default_factory=list)
    referenceTime: StrictStr = ''


class Bundle(BaseModel):
    model_config = ConfigDict(extra='allow')
    shipments: list[Shipment]
    investigations: dict[StrictStr, Investigation]


class ShipmentDataUnavailable(Exception):
    """The active shipment bundle cannot be served."""


class ShipmentRepository(Protocol):
    def list_shipments(self) -> list[dict]: ...
    def get_shipment(self, shipment_id: str) -> dict | None: ...


class JsonShipmentRepository:
    def __init__(self, path: Path):
        self.path = path

    def _read(self) -> dict:
        try:
            with self.path.open(encoding='utf-8') as file:
                raw = json.load(file)
            bundle = Bundle.model_validate(raw)
            ids = [shipment.id for shipment in bundle.shipments]
            if any(not identifier for identifier in ids) or len(ids) != len(set(ids)) or set(ids) != set(bundle.investigations):
                raise ValueError('Invalid shipment identifiers or investigation links')
            return bundle.model_dump(by_alias=True)
        except (OSError, UnicodeError, ValueError, ValidationError, RecursionError) as exc:
            raise ShipmentDataUnavailable() from exc

    def list_shipments(self) -> list[dict]:
        return self._read()['shipments']

    def get_shipment(self, shipment_id: str) -> dict | None:
        bundle = self._read()
        shipment = next((item for item in bundle['shipments'] if item['id'] == shipment_id), None)
        return {'shipment': shipment, 'investigation': bundle['investigations'][shipment_id]} if shipment else None


repository = JsonShipmentRepository(Path(__file__).resolve().parents[2] / 'frontend/src/features/shipments/data/active-shipments.json')


def get_repository() -> ShipmentRepository:
    return repository
