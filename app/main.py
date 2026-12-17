"""HTTP layer: thin FastAPI routes over app.service."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Body, FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import seed, service
from .db import migrate


@asynccontextmanager
async def lifespan(_app):
    if migrate():
        seed.reset()
    yield


app = FastAPI(title="Presales Workbench", version="0.1.0", lifespan=lifespan)


@app.exception_handler(service.Invalid)
def invalid(_request: Request, exc: service.Invalid):
    return JSONResponse({"detail": str(exc)}, status_code=422)


@app.exception_handler(service.NotFound)
def not_found(_request: Request, exc: service.NotFound):
    return JSONResponse({"detail": str(exc)}, status_code=404)


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/api/meta")
def get_meta():
    return service.meta()


@app.get("/api/today")
def get_today(date: str | None = None):
    return service.my_day(date)


@app.get("/api/opportunities")
def get_opportunities():
    return service.list_opportunities()


@app.post("/api/opportunities", status_code=201)
def post_opportunity(data: dict = Body(...)):
    return service.create_opportunity(data)


@app.patch("/api/opportunities/{opp_id}")
def patch_opportunity(opp_id: int, data: dict = Body(...)):
    return service.update_opportunity(opp_id, data)


@app.delete("/api/opportunities/{opp_id}")
def remove_opportunity(opp_id: int):
    service.delete_opportunity(opp_id)
    return {"ok": True}


@app.get("/api/requests")
def get_requests():
    return service.list_requests()


@app.post("/api/requests", status_code=201)
def post_request(data: dict = Body(...)):
    return service.create_request(data)


@app.patch("/api/requests/{req_id}")
def patch_request(req_id: int, data: dict = Body(...)):
    return service.update_request(req_id, data)


@app.delete("/api/requests/{req_id}")
def remove_request(req_id: int):
    service.delete_request(req_id)
    return {"ok": True}


@app.post("/api/demo/reset")
def reset_demo(data: dict = Body(...)):
    if data.get("confirm") is not True:
        raise service.Invalid("confirm must be true")
    seed.reset()
    return {"ok": True}


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
