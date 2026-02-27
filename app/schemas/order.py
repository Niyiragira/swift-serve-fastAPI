from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class OrderItem(BaseModel):
  name: str
  quantity: int
  price: float
  size: str | None = None
  special_instructions: str | None = None


class OrderState(BaseModel):
  customer_name: str | None = None
  customer_phone: str | None = None
  fulfillment_method: Literal["pickup", "delivery", "dine_in"] | None = None
  customer_address: str | None = None
  payment_method: str | None = None
  items: list[OrderItem] = Field(default_factory=list)
  total_amount: float | None = None
  notes: str | None = None


class PredictContext(BaseModel):
  channel: str | None = None
  session_id: str | None = None
  order_state: OrderState | None = None
  phone_confirmed: bool | None = None
  pending_size_for_item_index: int | None = None
  awaiting_more_items: bool | None = None
  order_confirmed: bool | None = None
  placed_order_id: str | None = None


class PredictRequest(BaseModel):
  text: str
  context: PredictContext | None = None


class PredictResponse(BaseModel):
  assistant_message: str
  order_state: OrderState
  ready_to_place: bool
  validation_errors: list[str]
  context: PredictContext








