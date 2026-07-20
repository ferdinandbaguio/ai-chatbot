# ai-chatbot

A conversational AI chatbot API built with **FastAPI** and **OpenAI GPT**, designed to support multi-turn conversations.

## Features

- Multi-turn conversation with in-memory history
- Swappable system prompt per request
- OpenAI GPT-4o-mini (configurable)
- Dockerized for easy deployment
- Clean REST API via FastAPI

## Project Structure

```
ai-chatbot/
├── app/
│   ├── models/       # Pydantic request/response schemas
│   ├── routes/       # API route handlers
│   └── services/     # LLM integration (OpenAI)
├── main.py           # FastAPI app entry point
├── Dockerfile
├── requirements.txt
└── .env.example
```

## Getting Started

### 1. Clone & install dependencies

```bash
git clone https://github.com/YOUR_USERNAME/ai-chatbot.git
cd ai-chatbot
pip install -r requirements.txt
```

### 2. Set up environment variables

```bash
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY
```

### 3. Run the API

```bash
uvicorn main:app --reload
```

API docs available at: http://localhost:8000/docs

### 4. Run with Docker

```bash
docker build -t ai-chatbot .
docker run -p 8000:8000 --env-file .env ai-chatbot
```

## API Endpoints

| Method | Endpoint         | Description              |
|--------|------------------|--------------------------|
| GET    | `/health`        | Health check             |
| POST   | `/api/v1/chat`   | Send a chat message      |

### Example request

```json
POST /api/v1/chat
{
  "message": "What is RAG in AI?",
  "system_prompt": "You are an AI engineering tutor."
}
```

### Example response

```json
{
  "reply": "RAG stands for Retrieval-Augmented Generation...",
  "conversation_id": "abc123"
}
```

## Tech Stack

- [FastAPI](https://fastapi.tiangolo.com/)
- [OpenAI Python SDK](https://github.com/openai/openai-python)
- [Pydantic v2](https://docs.pydantic.dev/)
- [Docker](https://www.docker.com/)
