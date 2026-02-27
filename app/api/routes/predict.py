from __future__ import annotations

from fastapi import APIRouter

from app.schemas.order import PredictRequest, PredictResponse
from app.services.dialogue import handle_predict


router = APIRouter()


@router.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest):
  return handle_predict(req)








