from __future__ import annotations

import os
import re

import phonenumbers

YES_WORDS = {"yes", "y", "yep", "yeah", "correct", "confirm", "confirmed", "ok", "okay", "sure"}
NO_WORDS = {"no", "n", "nope", "nah"}
PHONE_REGION = os.getenv("PHONE_REGION", "US")
SPACY_MODEL = os.getenv("SPACY_MODEL", "en_core_web_sm")
_NLP = None


def get_nlp():
  global _NLP
  if _NLP is not None:
    return _NLP
  try:
    import spacy
    _NLP = spacy.load(SPACY_MODEL)
  except Exception:
    _NLP = None
  return _NLP


def normalize_ws(text: str) -> str:
  return re.sub(r"\s+", " ", text).strip()


def extract_phone(text: str) -> str | None:
  text_lower = text.lower()
  
  phone_keywords = [
    r"phone\s*(?:number|num|#)?\s*(?:is|:)?\s*([0-9\-\(\)\s\.]+)",
    r"call\s*(?:me\s*)?(?:at|on)?\s*([0-9\-\(\)\s\.]+)",
    r"number\s*(?:is|:)?\s*([0-9\-\(\)\s\.]+)",
  ]
  
  for pattern in phone_keywords:
    matches = re.finditer(pattern, text_lower, re.IGNORECASE)
    for match in matches:
      candidate = match.group(1) if match.groups() else match.group(0)
      digits = re.sub(r"\D", "", candidate)
      
      if len(digits) >= 7:
        if len(digits) == 10:
          return digits
        if len(digits) == 11 and digits.startswith("1"):
          return digits[1:]
        if len(digits) >= 7 and len(digits) < 10:
          return digits
  
  formatted_patterns = [
    r"(\d{3}[-.\s]?\d{3}[-.\s]?\d{4})",
    r"\((\d{3})\)\s*(\d{3})[-.\s]?(\d{4})",
    r"(\d{3})\s*[-.\s]?\s*(\d{3})\s*[-.\s]?\s*(\d{4})",
  ]
  
  for pattern in formatted_patterns:
    matches = re.finditer(pattern, text, re.IGNORECASE)
    for match in matches:
      if match.groups():
        digits = "".join(match.groups())
      else:
        digits = re.sub(r"\D", "", match.group(0))
      
      if len(digits) == 10:
        return digits
      if len(digits) == 11 and digits.startswith("1"):
        return digits[1:]
  
  try:
    for match in phonenumbers.PhoneNumberMatcher(text, PHONE_REGION):
      national = phonenumbers.format_number(match.number, phonenumbers.PhoneNumberFormat.NATIONAL)
      digits = re.sub(r"\D", "", national)
      if len(digits) == 10:
        return digits
      if len(digits) == 11 and digits.startswith("1"):
        return digits[1:]
  except Exception:
    pass
  
  try:
    all_digits = re.sub(r"\D", "", text)
    if len(all_digits) >= 7:
      if len(all_digits) == 10:
        return all_digits
      if len(all_digits) == 11 and all_digits.startswith("1"):
        return all_digits[1:]
      if len(all_digits) >= 7 and len(all_digits) < 10:
        return all_digits
      if len(all_digits) > 10:
        return all_digits[-10:]
  except Exception:
    pass
  
  return None


def extract_name(text: str) -> str | None:
  nlp = get_nlp()
  if nlp is not None:
    try:
      doc = nlp(text)
      persons = [ent.text for ent in doc.ents if ent.label_ == "PERSON"]
      if persons:
        return normalize_ws(persons[0])
    except Exception:
      pass
  t = text.strip()
  m = re.search(r"\bmy name is\s+([A-Za-z][A-Za-z' -]{1,80})", t, re.IGNORECASE)
  if m:
    candidate = normalize_ws(m.group(1))
    candidate = re.split(r"\b(and|phone|number is|my phone|,)\b", candidate, 1)[0]
    parts = candidate.split()
    if not parts:
      return None
    return normalize_ws(" ".join(parts[:3]))
  m = re.search(r"\bname\s*:\s*([A-Za-z][A-Za-z' -]{1,80})", t, re.IGNORECASE)
  if m:
    candidate = normalize_ws(m.group(1))
    candidate = re.split(r"\b(and|phone|number is|my phone|,)\b", candidate, 1)[0]
    parts = candidate.split()
    if not parts:
      return None
    return normalize_ws(" ".join(parts[:3]))
  if 1 <= len(t.split()) <= 4 and re.fullmatch(r"[A-Za-z][A-Za-z' -]{1,60}", t):
    return normalize_ws(t)
  return None


def is_yes(text: str) -> bool:
  t = normalize_ws(text).lower()
  return t in YES_WORDS or any(w in t.split() for w in YES_WORDS)


def is_no(text: str) -> bool:
  t = normalize_ws(text).lower()
  return t in NO_WORDS or any(w in t.split() for w in NO_WORDS)


def extract_fulfillment_method(text: str):
  t = text.lower()
  if "pickup" in t or "pick up" in t:
    return "pickup"
  if "delivery" in t or "deliver" in t:
    return "delivery"
  if "dine in" in t or "dine-in" in t or "dinein" in t:
    return "dine_in"
  return None


def extract_payment_method(text: str) -> str | None:
  t = text.lower()
  if "cash" in t:
    return "cash"
  if "card" in t or "credit" in t or "debit" in t:
    return "card"
  if "apple pay" in t:
    return "apple_pay"
  if "google pay" in t:
    return "google_pay"
  if "online" in t:
    return "online"
  if t.strip():
    return normalize_ws(text)
  return None


def extract_quantity(text: str) -> int | None:
  t = text.lower()
  m = re.search(r"\b(\d+)\b", t)
  if m:
    n = int(m.group(1))
    return n if n > 0 else None
  mapping = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
  }
  for k, v in mapping.items():
    if re.search(rf"\b{k}\b", t):
      return v
  return None


def extract_special_instructions(text: str) -> str | None:
  t = text.lower()
  if "no " in t or "extra " in t or "without " in t:
    return normalize_ws(text)
  return None





