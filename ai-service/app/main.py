import logging

from fastapi import FastAPI

from app.api import chat, extract

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

app = FastAPI(title="AI Service")

app.include_router(extract.router)
app.include_router(chat.router)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "ai-service"}
