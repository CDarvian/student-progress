import logging
import os
import secrets
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from psycopg import sql

from app import schemas
from app.config import Settings
from app.database import connect
from app.monitoring import JsonLog, Metrics
from app.reports import progress_report
from app.security import hash_password, token_hash, verify_password
from app.services import admin_only, check_subject_access, require_row, validate_record

log = logging.getLogger("progress")
STATIC = Path(__file__).parent / "static"
MODELS = {
    "groups": schemas.Group,
    "students": schemas.Student,
    "subjects": schemas.Subject,
    "enrollments": schemas.Enrollment,
    "grades": schemas.Grade,
}


def create_app(settings=None):
    @asynccontextmanager
    async def lifespan(app):
        cfg = settings or Settings.load()
        app.state.settings = cfg
        handler = logging.StreamHandler()
        handler.setFormatter(JsonLog())
        log.handlers = [handler]
        log.setLevel(cfg.log_level)
        log.info("Application started")
        yield

    app = FastAPI(title="Учёт успеваемости студентов", version="0.3.0", lifespan=lifespan)

    metrics = Metrics()

    def database():
        with connect(app.state.settings.database_url) as db:
            yield db

    def current_user(request: Request, db=Depends(database)):
        token = request.cookies.get("session", "")
        row = db.execute(
            "SELECT u.*,s.csrf_token FROM sessions s JOIN users u ON u.id=s.user_id "
            "WHERE s.token_hash=%s AND s.expires_at>%s",
            (token_hash(token), time.time()),
        ).fetchone()
        if row is None:
            raise HTTPException(401, "Войдите в систему")
        if request.method not in ("GET", "HEAD", "OPTIONS") and not secrets.compare_digest(
            request.headers.get("X-CSRF-Token", ""), row["csrf_token"]
        ):
            raise HTTPException(403, "Недействительный CSRF-токен; обновите страницу")
        return dict(row)

    @app.middleware("http")
    async def request_logging(request, call_next):
        request_id = uuid.uuid4().hex[:12]
        started = time.monotonic()
        try:
            response = await call_next(request)
        except Exception:
            log.exception(
                "unhandled_error",
                extra={
                    "request_id": request_id,
                    "route": getattr(request.scope.get("route"), "path", "unknown"),
                    "method": request.method,
                    "status": 500,
                },
            )
            response = JSONResponse({"detail": "Внутренняя ошибка", "request_id": request_id}, 500)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Cache-Control"] = "no-store"
        route = getattr(request.scope.get("route"), "path", "unknown")
        if route != "/metrics":
            metrics.observe(response.status_code, started)
        log.info(
            "http_request status=%s",
            response.status_code,
            extra={
                "event": "http_request",
                "route": route,
                "status": response.status_code,
                "request_id": request_id,
                "method": request.method,
                "duration_ms": round((time.monotonic() - started) * 1000, 1),
            },
        )
        return response

    @app.exception_handler(psycopg.IntegrityError)
    async def integrity_error(request, exc):
        log.warning("Integrity conflict path=%s", request.url.path)
        return JSONResponse(
            {"detail": "Связанная запись отсутствует, уже используется или нарушена уникальность"},
            409,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        # Do not echo submitted passwords or other input values in validation errors.
        return JSONResponse(
            {
                "detail": "Проверьте обязательные поля и допустимые значения",
                "fields": [".".join(map(str, e["loc"])) for e in exc.errors()],
            },
            422,
        )

    @app.get("/api/version", tags=["service"])
    def version():
        return {"revision": os.getenv("APP_REVISION", "local")}

    @app.get("/metrics", include_in_schema=False)
    def metric_values():
        try:
            with connect(app.state.settings.database_url) as db:
                grades = db.execute("SELECT COUNT(*) AS n FROM grades").fetchone()["n"]
            body = metrics.render(True, grades)
        except psycopg.Error:
            body = metrics.render(False, 0)
        return PlainTextResponse(body)

    @app.get("/api/health", tags=["service"])
    def health():
        try:
            with connect(app.state.settings.database_url) as db:
                db.execute("SELECT 1").fetchone()
            return {"status": "ok", "database": "ok", "version": "0.3.0"}
        except psycopg.Error:
            log.warning("Database health check failed")
            return JSONResponse({"status": "error", "database": "error"}, 503)

    @app.post("/api/auth/login", tags=["auth"])
    def login(payload: schemas.Login, response: Response, request: Request, db=Depends(database)):
        # Same-origin JSON requests only; CORS is intentionally disabled.
        if request.headers.get("sec-fetch-site") == "cross-site":
            raise HTTPException(403, "Вход с другого сайта запрещён")
        user = db.execute("SELECT * FROM users WHERE login=%s", (payload.login,)).fetchone()
        if user is None or not verify_password(payload.password, user["password_hash"]):
            log.warning("Failed authentication")
            raise HTTPException(401, "Неверный логин или пароль")
        token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        db.execute(
            "DELETE FROM sessions WHERE expires_at<=%s OR token_hash=%s",
            (time.time(), token_hash(request.cookies.get("session", ""))),
        )
        db.execute(
            "INSERT INTO sessions VALUES(%s,%s,%s,%s)",
            (
                token_hash(token),
                user["id"],
                time.time() + app.state.settings.session_hours * 3600,
                csrf,
            ),
        )
        response.set_cookie(
            "session",
            token,
            httponly=True,
            samesite="strict",
            secure=app.state.settings.cookie_secure,
            max_age=app.state.settings.session_hours * 3600,
        )
        return {
            "id": user["id"],
            "full_name": user["full_name"],
            "role": user["role"],
            "csrf_token": csrf,
        }

    @app.get("/api/auth/me", tags=["auth"])
    def me(user=Depends(current_user)):
        return {k: user[k] for k in ("id", "login", "full_name", "role", "csrf_token")}

    @app.post("/api/auth/logout", status_code=204, tags=["auth"])
    def logout(
        request: Request, response: Response, user=Depends(current_user), db=Depends(database)
    ):
        db.execute(
            "DELETE FROM sessions WHERE token_hash=%s",
            (token_hash(request.cookies.get("session", "")),),
        )
        response.delete_cookie("session")

    @app.get("/api/users", tags=["users"])
    def users(user=Depends(current_user), db=Depends(database)):
        return [
            dict(r) for r in db.execute("SELECT id,login,full_name,role FROM users ORDER BY id")
        ]

    @app.post("/api/users", status_code=201, tags=["users"])
    def create_user(payload: schemas.User, user=Depends(current_user), db=Depends(database)):
        admin_only(user)
        cursor = db.execute(
            "INSERT INTO users(login,full_name,password_hash,role) VALUES(%s,%s,%s,%s) "
            "RETURNING id",
            (payload.login, payload.full_name, hash_password(payload.password), payload.role),
        )
        return {
            "id": cursor.fetchone()["id"],
            "login": payload.login,
            "full_name": payload.full_name,
            "role": payload.role,
        }

    @app.get("/api/reports/progress", tags=["reports"])
    def report(
        group_id: int | None = Query(default=None, gt=0),
        semester: int | None = Query(default=None, ge=1, le=12),
        debts_only: bool = False,
        user=Depends(current_user),
        db=Depends(database),
    ):
        if group_id is not None:
            require_row(db, "groups", group_id)
        rows = progress_report(db, group_id, semester)
        return [row for row in rows if row["debt_count"]] if debts_only else rows

    def register_resource(table, model):
        def list_rows(user=Depends(current_user), db=Depends(database)):
            return [
                dict(r)
                for r in db.execute(
                    sql.SQL("SELECT * FROM {} ORDER BY id DESC").format(sql.Identifier(table))
                )
            ]

        def get_row(row_id: int, user=Depends(current_user), db=Depends(database)):
            return require_row(db, table, row_id)

        def write_row(payload, user, db, row_id=None):
            # Serialize competing validations and writes, including simultaneous retakes.
            db.execute("SELECT pg_advisory_xact_lock(202602)")
            if row_id:
                require_row(db, table, row_id)
            data = payload.model_dump(mode="json")
            if table == "subjects" and row_id and "archived" not in payload.model_fields_set:
                data.pop("archived")
            validate_record(db, table, data, user, row_id)
            if table == "grades":
                data["author_id"] = user["id"]
            if row_id:
                columns = sql.SQL(",").join(
                    sql.SQL("{}=%s").format(sql.Identifier(k)) for k in data
                )
                db.execute(
                    sql.SQL("UPDATE {} SET {} WHERE id=%s").format(sql.Identifier(table), columns),
                    (*data.values(), row_id),
                )
            else:
                columns = sql.SQL(",").join(map(sql.Identifier, data))
                marks = sql.SQL(",").join(sql.Placeholder() for _ in data)
                cursor = db.execute(
                    sql.SQL("INSERT INTO {} ({}) VALUES ({}) RETURNING id").format(
                        sql.Identifier(table), columns, marks
                    ),
                    tuple(data.values()),
                )
                row_id = cursor.fetchone()["id"]
            log.info("record_saved entity=%s id=%s actor_id=%s", table, row_id, user["id"])
            return require_row(db, table, row_id)

        def create_row(payload: model, user=Depends(current_user), db=Depends(database)):
            return write_row(payload, user, db)

        def update_row(
            row_id: int, payload: model, user=Depends(current_user), db=Depends(database)
        ):
            return write_row(payload, user, db, row_id)

        def delete_row(row_id: int, user=Depends(current_user), db=Depends(database)):
            db.execute("SELECT pg_advisory_xact_lock(202602)")
            row = require_row(db, table, row_id)
            if table == "grades":
                enrollment = require_row(db, "enrollments", row["enrollment_id"])
                check_subject_access(db, enrollment["subject_id"], user)
                if db.execute(
                    "SELECT 1 FROM grades WHERE enrollment_id=%s AND assessment=%s AND attempt>%s",
                    (row["enrollment_id"], row["assessment"], row["attempt"]),
                ).fetchone():
                    raise HTTPException(409, "Сначала удалите более позднюю попытку")
            else:
                admin_only(user)
            db.execute(
                sql.SQL("DELETE FROM {} WHERE id=%s").format(sql.Identifier(table)), (row_id,)
            )
            log.info("record_deleted entity=%s id=%s actor_id=%s", table, row_id, user["id"])
            return Response(status_code=204)

        for path, endpoint, methods, code in [
            (f"/api/{table}", list_rows, ["GET"], 200),
            (f"/api/{table}/{{row_id}}", get_row, ["GET"], 200),
            (f"/api/{table}", create_row, ["POST"], 201),
            (f"/api/{table}/{{row_id}}", update_row, ["PUT"], 200),
            (f"/api/{table}/{{row_id}}", delete_row, ["DELETE"], 204),
        ]:
            app.add_api_route(
                path,
                endpoint,
                methods=methods,
                status_code=code,
                tags=[table],
                name=f"{endpoint.__name__}_{table}",
            )

    for table, model in MODELS.items():
        register_resource(table, model)

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


app = create_app()
