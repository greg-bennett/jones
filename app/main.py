"""HTTP layer: thin FastAPI routes over app.service."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Body, Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import auth, seed, service, users
from .auth import RESET_DATA, User, current_user
from .db import migrate


@asynccontextmanager
async def lifespan(_app):
    if migrate():
        seed.reset()
    yield


app = FastAPI(title="Jones", version="0.1.0", lifespan=lifespan)


@app.exception_handler(service.Invalid)
def invalid(_request: Request, exc: service.Invalid):
    return JSONResponse({"detail": str(exc)}, status_code=422)


@app.exception_handler(service.NotFound)
def not_found(_request: Request, exc: service.NotFound):
    return JSONResponse({"detail": str(exc)}, status_code=404)


@app.exception_handler(auth.Unauthorized)
def unauthorized(_request: Request, exc: auth.Unauthorized):
    return JSONResponse({"detail": str(exc)}, status_code=401)


@app.exception_handler(auth.Forbidden)
def forbidden(_request: Request, exc: auth.Forbidden):
    return JSONResponse({"detail": str(exc)}, status_code=403)


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/api/meta")
def get_meta(user: User = Depends(current_user)):
    return service.meta()


@app.get("/api/today")
def get_today(date: str | None = None, user: User = Depends(current_user)):
    return service.my_day(user, date)


@app.get("/api/opportunities")
def get_opportunities(user: User = Depends(current_user)):
    return service.list_opportunities(user)


@app.post("/api/opportunities", status_code=201)
def post_opportunity(data: dict = Body(...), user: User = Depends(current_user)):
    return service.create_opportunity(user, data)


@app.patch("/api/opportunities/{opp_id}")
def patch_opportunity(opp_id: int, data: dict = Body(...), user: User = Depends(current_user)):
    return service.update_opportunity(user, opp_id, data)


@app.delete("/api/opportunities/{opp_id}")
def remove_opportunity(opp_id: int, user: User = Depends(current_user)):
    service.delete_opportunity(user, opp_id)
    return {"ok": True}


@app.get("/api/requests")
def get_requests(user: User = Depends(current_user)):
    return service.list_requests(user)


@app.post("/api/requests", status_code=201)
def post_request(data: dict = Body(...), user: User = Depends(current_user)):
    return service.create_request(user, data)


@app.patch("/api/requests/{req_id}")
def patch_request(req_id: int, data: dict = Body(...), user: User = Depends(current_user)):
    return service.update_request(user, req_id, data)


@app.delete("/api/requests/{req_id}")
def remove_request(req_id: int, user: User = Depends(current_user)):
    service.delete_request(user, req_id)
    return {"ok": True}


@app.post("/api/demo/reset")
def reset_demo(data: dict = Body(...), user: User = Depends(current_user)):
    user.require(RESET_DATA)
    if data.get("confirm") is not True:
        raise service.Invalid("confirm must be true")
    seed.reset()
    return {"ok": True}


# User administration. Hidden until user management is switched on.


def admin_user(user: User = Depends(current_user)) -> User:
    if not auth.enabled():
        raise service.NotFound("not found")
    return user


@app.get("/api/users")
def get_users(user: User = Depends(admin_user)):
    return users.list_users(user)


@app.post("/api/users", status_code=201)
def post_user(data: dict = Body(...), user: User = Depends(admin_user)):
    return users.create_user(user, data)


@app.patch("/api/users/{user_id}")
def patch_user(user_id: int, data: dict = Body(...), user: User = Depends(admin_user)):
    return users.update_user(user, user_id, data)


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
