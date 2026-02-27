from __future__ import annotations

import re

from app.core.menu import PIZZA_SIZES, find_menu_item_by_name, vegetarian_options
from app.schemas.order import OrderItem, OrderState, PredictContext, PredictRequest, PredictResponse
from app.services.nlp import (
  extract_fulfillment_method,
  extract_name,
  extract_payment_method,
  extract_phone,
  extract_quantity,
  extract_special_instructions,
  is_no,
  is_yes,
  normalize_ws,
)


def _format_money(v: float) -> str:
  return f"${v:.2f}"


def _compute_total(items: list[OrderItem]) -> float:
  return round(sum(i.quantity * i.price for i in items), 2)


def _menu_summary() -> str:
  return (
    "Burgers: Classic Burger ($12.99), Veggie Burger ($11.99), Chicken Burger ($10.99). "
    "Pizzas: Margherita ($14.99), Pepperoni ($16.99), Vegetarian ($15.99). "
    "Salads: Caesar Salad ($8.99), Greek Salad ($9.99), Garden Salad ($7.99). "
    "Sides: French Fries ($4.99), Onion Rings ($5.99), Coleslaw ($3.99)."
  )


def _order_summary(state: OrderState) -> str:
  lines = []
  for item in state.items:
    size_part = f" ({item.size})" if item.size else ""
    lines.append(f"{item.quantity} x {item.name}{size_part} @ {_format_money(item.price)}")
  items_text = "; ".join(lines) if lines else "No items"
  total = state.total_amount if state.total_amount is not None else _compute_total(state.items)
  addr = state.customer_address or "N/A"
  return (
    f"Name: {state.customer_name or ''}. Phone: {state.customer_phone or ''}. "
    f"Fulfillment: {state.fulfillment_method or ''}. Address: {addr}. "
    f"Payment: {state.payment_method or ''}. Items: {items_text}. Total: {_format_money(total)}."
  )


def _apply_size_to_pending_item(state: OrderState, ctx: PredictContext, text: str):
  if ctx.pending_size_for_item_index is None:
    return state, ctx, False
  t = text.lower()
  size = None
  for s in PIZZA_SIZES:
    if s in t:
      size = s
      break
  if not size:
    return state, ctx, False
  idx = ctx.pending_size_for_item_index
  if idx < 0 or idx >= len(state.items):
    ctx.pending_size_for_item_index = None
    return state, ctx, False
  item = state.items[idx]
  state.items[idx] = OrderItem(
    name=item.name,
    quantity=item.quantity,
    price=item.price,
    size=size,
    special_instructions=item.special_instructions,
  )
  ctx.pending_size_for_item_index = None
  state.total_amount = _compute_total(state.items)
  return state, ctx, True


def _try_add_item_from_text(state: OrderState, ctx: PredictContext, text: str):
  menu_item = find_menu_item_by_name(text)
  if not menu_item:
    if "pizza" in text.lower() and "vegetarian" in text.lower():
      menu_item = {"name": "Vegetarian", "price": 15.99}
    elif "veggie burger" in text.lower() or ("burger" in text.lower() and "veggie" in text.lower()):
      menu_item = {"name": "Veggie Burger", "price": 11.99}
  if not menu_item:
    return state, ctx, False

  quantity = extract_quantity(text) or 1
  special = extract_special_instructions(text)
  item_name = menu_item["name"]
  price = float(menu_item["price"])

  size = None
  t = text.lower()
  if item_name.lower() in {"margherita", "pepperoni", "vegetarian"}:
    for s in PIZZA_SIZES:
      if s in t:
        size = s
        break

  state.items.append(OrderItem(name=item_name, quantity=quantity, price=price, size=size, special_instructions=special))
  state.total_amount = _compute_total(state.items)
  if item_name.lower() in {"margherita", "pepperoni", "vegetarian"} and not size:
    ctx.pending_size_for_item_index = len(state.items) - 1
  return state, ctx, True


def _missing_fields(state: OrderState, ctx: PredictContext) -> list[str]:
  missing = []
  if not state.customer_name:
    missing.append("customer_name")
  if not state.customer_phone:
    missing.append("customer_phone")
  if not ctx.phone_confirmed:
    missing.append("customer_phone_confirmation")
  if not state.fulfillment_method:
    missing.append("fulfillment_method")
  if not state.customer_address:
    missing.append("customer_address")
  if not state.payment_method:
    missing.append("payment_method")
  if not state.items:
    missing.append("items")
  if state.total_amount is None:
    missing.append("total_amount")
  if ctx.pending_size_for_item_index is not None:
    missing.append("item_size")
  if not ctx.order_confirmed:
    missing.append("order_confirmation")
  return missing


def handle_predict(req: PredictRequest) -> PredictResponse:
  text = normalize_ws(req.text or "")
  ctx = req.context or PredictContext()
  state = ctx.order_state or OrderState()
  ctx.channel = ctx.channel or "web_order_chat"

  if ctx.placed_order_id:
    msg = "Your order has already been placed. If you need to make a new order, tell me you'd like to place another order."
    return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=[], context=ctx)

  state, ctx, applied = _apply_size_to_pending_item(state, ctx, text)
  if applied:
    ctx.awaiting_more_items = True
    msg = "Got it. Would you like anything else?"
    return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=[], context=ctx)

  if not state.customer_name or not state.customer_phone:
    name = extract_name(text)
    phone = extract_phone(text)
    if name:
      state.customer_name = name
    if phone:
      state.customer_phone = phone
    if state.customer_name and state.customer_phone:
      ctx.phone_confirmed = False
      msg = f"Ok just to make sure, your phone number is {state.customer_phone}. Is that correct?"
      return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=["customer_name", "customer_phone_confirmation"], context=ctx)
    msg = "Welcome to our restaurant. Can I start by getting your name and phone number?"
    return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=["customer_name", "customer_phone"], context=ctx)

  if not ctx.phone_confirmed:
    extracted_phone = extract_phone(text)
    phone_matches = False
    if extracted_phone and state.customer_phone:
      phone_digits_stored = re.sub(r"\D", "", str(state.customer_phone))
      phone_digits_extracted = re.sub(r"\D", "", str(extracted_phone))
      phone_matches = phone_digits_extracted == phone_digits_stored or phone_digits_extracted.endswith(phone_digits_stored) or phone_digits_stored.endswith(phone_digits_extracted)
    
    if is_yes(text) or phone_matches:
      ctx.phone_confirmed = True
      msg = "Thanks. Will this be pickup, delivery, or dine in?"
      return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=["fulfillment_method"], context=ctx)
    if is_no(text) and extracted_phone:
      state.customer_phone = extracted_phone
      ctx.phone_confirmed = False
      msg = f"Thanks. Ok just to make sure, your phone number is {state.customer_phone}. Is that correct?"
      return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=["customer_phone_confirmation"], context=ctx)
    msg = f"Ok just to make sure, your phone number is {state.customer_phone}. Is that correct?"
    return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=["customer_phone_confirmation"], context=ctx)

  if not state.fulfillment_method:
    fm = extract_fulfillment_method(text)
    if not fm:
      msg = "Will this be pickup, delivery, or dine in?"
      return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=["fulfillment_method"], context=ctx)
    state.fulfillment_method = fm
    msg = "Noted. Please provide your address (you can say 'N/A' if not applicable)."
    return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=["customer_address"], context=ctx)

  if not state.customer_address:
    addr = text.strip()
    if not addr:
      msg = "Please provide your address (you can say 'N/A' if not applicable)."
      return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=["customer_address"], context=ctx)
    if state.fulfillment_method == "delivery" and addr.lower() in {"n/a", "na", "none"}:
      msg = "For delivery, please confirm the full delivery address."
      return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=["customer_address"], context=ctx)
    state.customer_address = addr
    msg = f"Perfect, thank you. What can I get started for you? {_menu_summary()}"
    return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=["items"], context=ctx)

  if ctx.awaiting_more_items:
    if is_no(text):
      ctx.awaiting_more_items = False
      if not state.payment_method:
        msg = "Great. How would you like to pay?"
        return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=["payment_method"], context=ctx)
      msg = _order_summary(state) + " Please reply 'confirm' to place the order."
      return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=["order_confirmation"], context=ctx)
    state, ctx, added = _try_add_item_from_text(state, ctx, text)
    if added:
      if ctx.pending_size_for_item_index is not None:
        msg = "What size would you like for that pizza? Small, medium, or large?"
        return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=["item_size"], context=ctx)
      msg = "Got it. Would you like anything else?"
      return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=[], context=ctx)
    msg = "What else would you like to add?"
    return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=["items"], context=ctx)

  if not state.items:
    if "vegetarian" in text.lower() and "option" in text.lower():
      opts = vegetarian_options()
      items_str = ", ".join([f'{o["name"]} ({_format_money(float(o["price"]))})' for o in opts])
      msg = f"Yes, we have vegetarian options including: {items_str}. What would you like to order?"
      return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=["items"], context=ctx)

    state, ctx, added = _try_add_item_from_text(state, ctx, text)
    if not added:
      msg = f"I can help with that. What would you like to order? {_menu_summary()}"
      return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=["items"], context=ctx)
    ctx.awaiting_more_items = True
    if ctx.pending_size_for_item_index is not None:
      msg = "What size would you like for that pizza? Small, medium, or large?"
      return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=["item_size"], context=ctx)
    msg = "Got it. Would you like anything else?"
    return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=[], context=ctx)

  if not state.payment_method:
    pm = extract_payment_method(text)
    if not pm:
      msg = "How would you like to pay?"
      return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=["payment_method"], context=ctx)
    state.payment_method = pm
    state.total_amount = _compute_total(state.items)
    msg = _order_summary(state) + " Please reply 'confirm' to place the order."
    return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=["order_confirmation"], context=ctx)

  if not ctx.order_confirmed:
    if is_yes(text) or "confirm" in text.lower():
      ctx.order_confirmed = True
    else:
      msg = _order_summary(state) + " Please reply 'confirm' to place the order."
      return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=False, validation_errors=["order_confirmation"], context=ctx)

  state.total_amount = _compute_total(state.items)
  missing = _missing_fields(state, ctx)
  ready = len(missing) == 0
  msg = "Ok perfect. I'll go ahead and place this order."
  return PredictResponse(assistant_message=msg, order_state=state, ready_to_place=ready, validation_errors=missing, context=ctx)


