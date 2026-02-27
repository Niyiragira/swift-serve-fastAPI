from __future__ import annotations

from pydantic import BaseModel


class MenuAssistantRequest(BaseModel):
    text: str
    context: dict | None = None


class MenuAssistantResponse(BaseModel):
    assistant_message: str
    menu_context: str | None = None


