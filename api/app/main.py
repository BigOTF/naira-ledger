from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes import accounts, health, questions, statements

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)
app.include_router(accounts.router)
app.include_router(health.router)
app.include_router(statements.router)
app.include_router(questions.router)
