from fastapi import FastAPI

from app.routes import health, questions, statements

app = FastAPI()
app.include_router(health.router)
app.include_router(statements.router)
app.include_router(questions.router)
