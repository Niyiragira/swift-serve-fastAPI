from __future__ import annotations

import os
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from app.api.router import api_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Load variables from .env before anything else reads os.environ
load_dotenv()


def create_app() -> FastAPI:
  app = FastAPI(title="MindSpore Chat", version=os.getenv("APP_VERSION", "0.1.0"))
  
  openai_api_key = os.getenv("OPENAI_API_KEY", "")
  use_openai = os.getenv("USE_OPENAI", "false").lower() == "true"
  openai_model = os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")
  
  
  if openai_api_key:
    use_openai_effective = use_openai or bool(openai_api_key)
    if not use_openai_effective:
      logger.warning("OpenAI API key is set but USE_OPENAI=false - OpenAI will NOT be used")
  else:
    logger.warning("OPENAI_API_KEY is not set - Using fallback responses only")
  
  logger.info("=" * 60)
  
  app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
  )
  
  app.include_router(api_router)
  return app


app = create_app()
