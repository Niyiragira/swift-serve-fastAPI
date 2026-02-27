from __future__ import annotations

from fastapi import APIRouter

from app.api.routes.predict import router as predict_router
from app.api.routes.menu_assistant import router as menu_assistant_router


api_router = APIRouter()
api_router.include_router(predict_router)
api_router.include_router(menu_assistant_router)








