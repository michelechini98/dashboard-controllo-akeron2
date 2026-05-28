from __future__ import annotations

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.data_loader import STORE


app = FastAPI(title="Akeron PM Control Center", version="0.1.0")
app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse("app/static/index.html")


@app.get("/api/health")
def health() -> dict:
    ds = STORE.dataset()
    return {
        "ok": True,
        "loadedAt": ds.loaded_at.isoformat(timespec="seconds"),
        "dataDir": str(ds.data_dir),
        "tables": {key: len(value) for key, value in ds.tables.items()},
    }


@app.post("/api/reload")
def reload_data() -> dict:
    ds = STORE.dataset(force=True)
    STORE.model(force=True)
    return {
        "ok": True,
        "loadedAt": ds.loaded_at.isoformat(timespec="seconds"),
        "tables": {key: len(value) for key, value in ds.tables.items()},
    }


@app.get("/api/dashboard")
def dashboard() -> dict:
    return STORE.model()


@app.get("/api/projects")
def projects(status: str | None = Query(default=None), search: str | None = Query(default=None)) -> dict:
    model = STORE.model()
    rows = model["projects"]
    if status:
        rows = [row for row in rows if str(row.get("ProjectStatusDesc", "")).lower() == status.lower()]
    if search:
        needle = search.lower()
        rows = [
            row
            for row in rows
            if needle in str(row.get("IdProject", "")).lower()
            or needle in str(row.get("ProjectDesc", "")).lower()
            or needle in str(row.get("CustomerName", "")).lower()
        ]
    return {"rows": rows}


@app.get("/api/resources")
def resources(search: str | None = Query(default=None)) -> dict:
    model = STORE.model()
    rows = model["resources"]
    if search:
        needle = search.lower()
        rows = [
            row
            for row in rows
            if needle in str(row.get("IdHResource", "")).lower()
            or needle in str(row.get("ResourceName", "")).lower()
            or needle in str(row.get("AreaDesc", "")).lower()
            or needle in str(row.get("BusinessUnitDesc", "")).lower()
        ]
    return {"rows": rows}


@app.get("/api/gantt")
def gantt() -> dict:
    model = STORE.model()
    return {"rows": model["gantt"]}
