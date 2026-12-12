"""Run both sides:  uv run uvicorn lifelane.app:app --reload"""

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import RedirectResponse

from lifelane.coordinators.routes import router as coordinators
from lifelane.public import guard
from lifelane.residents.routes import router as residents
from lifelane.traces.routes import router as traces

load_dotenv()
app = FastAPI(title="Lifelane")
app.middleware("http")(guard)
app.include_router(residents, prefix="/residents", tags=["residents"])
app.include_router(coordinators, prefix="/coordinators", tags=["coordinators"])
app.include_router(traces, prefix="/traces", tags=["traces"])


@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse("/residents")
