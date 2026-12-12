"""Run both sides:  uv run uvicorn lifelane.app:app --reload"""

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import RedirectResponse

from lifelane.coordinators.routes import router as coordinators
from lifelane.residents.routes import router as residents

load_dotenv()
app = FastAPI(title="Lifelane")
app.include_router(residents, prefix="/residents", tags=["residents"])
app.include_router(coordinators, prefix="/coordinators", tags=["coordinators"])


@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse("/residents")
