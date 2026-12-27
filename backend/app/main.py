from contextlib import asynccontextmanager
from time import time

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError

from . import api, auth, devices, invitations, learning, maintenance, study_tools
from .review import router as review_router
from .db import Session
from .models import Job


@asynccontextmanager
async def lifespan(app):
    with Session() as db:
        auth.bootstrap(db)
        db.execute(
            update(Job)
            .where(Job.state.in_(["queued", "running"]))
            .values(state="failed", detail="服务重启导致任务中断，请重试")
        )
        db.commit()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def headers(request: Request, call_next):
    if request.method not in ("GET", "HEAD") and request.headers.get("x-recall") != "1":
        return JSONResponse({"detail": "缺少同源请求标记"}, 403)
    r = await call_next(request)
    r.headers["Cache-Control"] = "no-store"
    r.headers["X-Recall-Time"] = str(int(time()))
    r.headers["X-Content-Type-Options"] = "nosniff"
    return r


@app.exception_handler(IntegrityError)
async def conflict(request, exc):
    return JSONResponse({"detail": "名称已存在或关联记录有变更，请刷新后重试"}, 409)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    err = exc.errors()[0]
    return JSONResponse(
        {"detail": "字段不符合要求 / " + ".".join(map(str, err["loc"])) + " / " + err["msg"]}, 422
    )


@app.get("/api/health")
def health():
    return {"ok": True}


app.include_router(auth.router, prefix="/api")
app.include_router(devices.router, prefix="/api")
app.include_router(invitations.router, prefix="/api")
app.include_router(maintenance.router, prefix="/api")
app.include_router(study_tools.router, prefix="/api")
app.include_router(review_router,prefix="/api")
app.include_router(api.router, prefix="/api")
app.include_router(learning.router, prefix="/api")
