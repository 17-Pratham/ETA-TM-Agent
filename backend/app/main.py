from fastapi import Depends, FastAPI, HTTPException

from .assistant import AssistantRequest, AssistantUnavailable, GeneralAssistantRequest, investigate, investigate_general
from .external import cached_evidence, investigate_external
from .eta_assessment import assess
from .poc_eta import poc_assess
from .recommendation import recommend
from .shipments import ShipmentDataUnavailable, ShipmentRepository, get_repository

app = FastAPI(title="Smart Inbound Intelligence")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/shipments")
def list_shipments(repository: ShipmentRepository = Depends(get_repository)):
    try:
        return repository.list_shipments()
    except ShipmentDataUnavailable:
        raise HTTPException(status_code=503, detail="Shipment data is unavailable.") from None


@app.get("/api/shipments/{shipment_id}")
def shipment_detail(shipment_id: str, repository: ShipmentRepository = Depends(get_repository)):
    try:
        result = repository.get_shipment(shipment_id)
    except ShipmentDataUnavailable:
        raise HTTPException(status_code=503, detail="Shipment data is unavailable.") from None
    if result is None:
        raise HTTPException(status_code=404, detail="Shipment not found.")
    result['recommendation'] = recommend(result['shipment'], result['investigation'])
    external = cached_evidence(shipment_id, result)
    result['etaAssessment'] = assess(result, external)
    result['pocAssessment'] = poc_assess(result, external)
    return result


@app.post("/api/shipments/{shipment_id}/assistant")
def shipment_assistant(shipment_id: str, request: AssistantRequest, repository: ShipmentRepository = Depends(get_repository)):
    if any(item.shipmentId != shipment_id for item in request.history):
        raise HTTPException(status_code=400, detail="Conversation history does not match the selected shipment.")
    try:
        record = repository.get_shipment(shipment_id)
    except ShipmentDataUnavailable:
        raise HTTPException(status_code=503, detail="Shipment data is unavailable.") from None
    if record is None:
        raise HTTPException(status_code=404, detail="Shipment not found.")
    try:
        return investigate(shipment_id, record, request)
    except AssistantUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None


@app.post("/api/assistant")
def general_assistant(request: GeneralAssistantRequest, repository: ShipmentRepository = Depends(get_repository)):
    try:
        shipments = repository.list_shipments()
    except ShipmentDataUnavailable:
        raise HTTPException(status_code=503, detail="Shipment data is unavailable.") from None
    try:
        return investigate_general(request, shipments)
    except AssistantUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None


@app.post("/api/shipments/{shipment_id}/external-evidence")
def external_evidence(shipment_id: str, repository: ShipmentRepository = Depends(get_repository)):
    try:
        record = repository.get_shipment(shipment_id)
    except ShipmentDataUnavailable:
        raise HTTPException(status_code=503, detail="Shipment data is unavailable.") from None
    if record is None:
        raise HTTPException(status_code=404, detail="Shipment not found.")
    result = investigate_external(shipment_id, record)
    external = cached_evidence(shipment_id, record)
    return {**result, 'etaAssessment': assess(record, external), 'pocAssessment': poc_assess(record, external)}
