from __future__ import annotations

import os
import logging
from fastapi import APIRouter, HTTPException
from app.schemas.menu_assistant import MenuAssistantRequest, MenuAssistantResponse
import httpx

router = APIRouter()
logger = logging.getLogger(__name__)


def get_openai_config():
    openai_api_key = os.getenv("OPENAI_API_KEY", "")
    use_openai_env = os.getenv("USE_OPENAI", "false").lower() == "true"
    use_openai = use_openai_env or bool(openai_api_key)
    return openai_api_key, use_openai


def get_local_llm_config():
    base_url = os.getenv("LOCAL_LLM_URL", "").rstrip("/")
    api_key = os.getenv("LOCAL_LLM_API_KEY", "")
    enabled = os.getenv("LOCAL_LLM_ENABLED", "false").lower() == "true"
    return base_url, api_key, enabled


def generate_fallback_response(menu_context: str, user_query: str, restaurant_name: str) -> str:
    query_lower = user_query.lower()
    menu_lower = menu_context.lower()
    
    if "addict" in query_lower or "addiction" in query_lower or "alcohol" in query_lower or "drugs" in query_lower:
        return (
            "It sounds like you might be asking about addiction. I can’t give medical or therapeutic advice, "
            "but I can suggest non-alcoholic, low‑sugar, and generally healthier drink options from the menu if that would help. "
            "If you or someone you know is struggling with addiction, it’s important to reach out to a healthcare professional "
            "or local support service for proper help."
        )
    
    if "menu" in query_lower or ("what" in query_lower and ("have" in query_lower or "offer" in query_lower)):
        if menu_context:
            return f"Here's our menu at {restaurant_name}:\n\n{menu_context}\n\nWhat would you like to know more about?"
        return f"I'd be happy to show you our menu! However, our menu is currently being updated. Please check back soon or ask about specific items."
    
    if "weight" in query_lower or "lose" in query_lower or "diet" in query_lower or "healthy" in query_lower:
        healthy_items = []
        if "salad" in menu_lower:
            healthy_items.append("salads")
        if "vegetarian" in menu_lower or "veggie" in menu_lower:
            healthy_items.append("vegetarian options")
        if healthy_items:
            return f"For healthier options, I'd recommend our {', '.join(healthy_items)}. These are lighter choices that can help with weight management. Would you like to know more about any specific item?"
        return "I'd recommend our salads and lighter options for a healthier choice. Would you like to see what we have available?"
    
    if "price" in query_lower or "cost" in query_lower or "how much" in query_lower:
        return "I can help you with pricing! Our menu items range in price. Could you tell me which specific item you're interested in, or would you like to see items within a certain price range?"
    
    if "vegetarian" in query_lower or "vegan" in query_lower:
        if "vegetarian" in menu_lower or "veggie" in menu_lower:
            return "Yes! We have vegetarian options available. We offer vegetarian pizzas, veggie burgers, and several salads. Would you like details on any specific item?"
        return "I can check our vegetarian options for you. Let me know if you'd like to see our menu!"
    
    if "allerg" in query_lower or "dairy" in query_lower or "gluten" in query_lower:
        return "I can help you with allergen information! Our menu items have allergen information listed. Could you tell me which allergens you need to avoid, and I can recommend suitable options?"
    
    if menu_context:
        return f"Based on your question about '{user_query}', I can help you find what you're looking for on our menu. We have a variety of options available. Would you like me to show you our full menu, or do you have a specific item in mind?"
    
    return f"I'm here to help! Could you tell me more about what you're looking for? For example, you could ask about specific menu items, prices, dietary options, or recommendations."


def call_openai_api(prompt: str, menu_context: str) -> str:
    openai_api_key, use_openai = get_openai_config()
    
    if not use_openai or not openai_api_key:
        logger.info(f"[OpenAI] Skipping OpenAI call - USE_OPENAI={use_openai}, API_KEY_SET={bool(openai_api_key)}")
        return None


def call_local_llm_api(prompt: str, menu_context: str, user_query: str, conversation_history: list) -> str:
    base_url, api_key, enabled = get_local_llm_config()
    if not enabled or not base_url:
        logger.info(f"[Local LLM] Skipping local LLM call - ENABLED={enabled}, URL_SET={bool(base_url)}")
        return None

    url = f"{base_url}/chat"

    payload = {
        "text": user_query,
        "prompt": prompt,
        "context": {
            "menu_context": menu_context,
            "conversation_history": conversation_history,
        },
    }

    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    try:
        logger.info(f"[Local LLM] Calling local LLM at {url}")
        with httpx.Client(timeout=15.0) as client:
            response = client.post(url, json=payload, headers=headers)

        if response.status_code != 200:
            logger.error(f"[Local LLM] Non-200 status code: {response.status_code}")
            return None

        data = response.json()
        message = data.get("assistant_message") or data.get("message") or data.get("text")
        if isinstance(message, str) and message.strip():
            logger.info("[Local LLM] Received response from local LLM")
            return message.strip()

        logger.warning("[Local LLM] Response JSON did not contain assistant_message/text field")
        return None
    except Exception as e:
        logger.error(f"[Local LLM] Error calling local LLM: {type(e).__name__}: {str(e)}", exc_info=True)
        return None

    try:
        logger.info("[OpenAI] Attempting to call OpenAI API...")
        from openai import OpenAI
        
        client = OpenAI(api_key=openai_api_key)
        model = os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")
        
        logger.info(f"[OpenAI] Using model: {model}")
        logger.debug(f"[OpenAI] Prompt length: {len(prompt)} characters")
        
        system_message = """You are a helpful and friendly menu assistant for a restaurant. Your job is to help customers discover menu items, answer questions about the menu, make recommendations, and provide information about dietary restrictions, allergens, and pricing.

Be conversational and natural. Use short paragraphs and bullet lists when describing menu items so they are easy to read.

If the user asks about addiction, alcohol abuse, or drug use:
- Do not give medical or therapeutic instructions.
- Gently encourage them to seek help from healthcare professionals or local support services.
- You may suggest non‑alcoholic or healthier options from the menu, but avoid trivializing addiction."""

        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_message},
                {"role": "user", "content": prompt},
            ],
            temperature=0.7,
            max_tokens=500,
        )

        if response.choices and len(response.choices) > 0:
            content = response.choices[0].message.content.strip()
            usage = response.usage
            logger.info(f"[OpenAI] Success! Response length: {len(content)} characters")
            if usage:
                logger.info(f"[OpenAI] Tokens used - Prompt: {usage.prompt_tokens}, Completion: {usage.completion_tokens}, Total: {usage.total_tokens}")
            return content
        logger.warning("[OpenAI] No choices in response")
        return None
    except Exception as e:
        logger.error(f"[OpenAI] API error: {type(e).__name__}: {str(e)}", exc_info=True)
        return None


@router.post("/menu-assistant", response_model=MenuAssistantResponse)
def menu_assistant(req: MenuAssistantRequest):
    try:
        menu_context = req.context.get("menu_context", "") if req.context else ""
        restaurant_name = req.context.get("restaurant_name", "the restaurant") if req.context else "the restaurant"
        conversation_history = req.context.get("conversation_history", []) if req.context else []
        
        logger.info(f"[Menu Assistant] Request received - Restaurant: {restaurant_name}, Query: '{req.text[:50]}...'")
        logger.debug(f"[Menu Assistant] Menu context length: {len(menu_context)}, History items: {len(conversation_history)}")
        
        prompt = req.context.get("prompt", "") if req.context else ""
        
        if not prompt:
            prompt = f"""You are a helpful menu assistant for {restaurant_name}.

Menu:
{menu_context}

Previous conversation:
{chr(10).join([f"{msg.get('role', 'user')}: {msg.get('content', '')}" for msg in conversation_history[-4:]]) if conversation_history else "None"}

User question: {req.text}

Provide a helpful, friendly, and specific response about the menu items. Reference specific items from the menu when relevant. Avoid generic responses."""

        provider = os.getenv("LLM_PROVIDER").lower()
        assistant_message = None

        if provider == "local":
            logger.info("[Menu Assistant] Using local LLM provider")
            assistant_message = call_local_llm_api(prompt, menu_context, req.text, conversation_history)

        if not assistant_message:
            logger.info("[Menu Assistant] Using OpenAI provider")
            assistant_message = call_openai_api(prompt, menu_context)
        
        if not assistant_message:
            logger.info("[Menu Assistant] Using fallback response (OpenAI not available or failed)")
            assistant_message = generate_fallback_response(menu_context, req.text, restaurant_name)
        else:
            logger.info("[Menu Assistant] Using LLM response")

        return MenuAssistantResponse(
            assistant_message=assistant_message,
            menu_context=menu_context,
        )
    except Exception as e:
        error_msg = f"Error processing request: {str(e)}"
        logger.error(f"[Menu Assistant] {error_msg}", exc_info=True)
        menu_context = req.context.get("menu_context", "") if req.context else ""
        restaurant_name = req.context.get("restaurant_name", "the restaurant") if req.context else "the restaurant"
        fallback = generate_fallback_response(menu_context, req.text, restaurant_name)
        return MenuAssistantResponse(
            assistant_message=fallback,
            menu_context=menu_context,
        )


