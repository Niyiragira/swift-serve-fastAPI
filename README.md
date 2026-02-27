## MindSpore Chat (FastAPI)

### Run locally

```bash
cd /opt/mindspore-chat
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -m spacy download en_core_web_sm
uvicorn main:app --host 0.0.0.0 --port 8000
```

### Environment Variables

Create a `.env` file in this directory with:

```env
OPENAI_API_KEY=sk-your-api-key-here
OPENAI_MODEL=gpt-3.5-turbo
```

**See `OPENAI_SETUP_GUIDE.md` for detailed step-by-step instructions on obtaining your OpenAI API key.**

### Endpoints

- `POST /predict` - Order chat prediction
- `POST /menu-assistant` - Menu assistant with AI-powered responses

### Menu Assistant Request:

```json
{
  "text": "What vegetarian options do you have?",
  "context": {
    "menu_context": "Menu items...",
    "restaurant_name": "Restaurant Name",
    "conversation_history": []
  }
}
```




