"""Persistencia de DuckyLab: SQLite (desarrollo) / PostgreSQL (producción).

Esquema SQL estándar; para PostgreSQL basta instalar psycopg y cambiar
``DUCKYLAB_DB`` (p. ej. postgresql://…). Este módulo usa sqlite3 stdlib.
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
import uuid

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    target_os TEXT DEFAULT 'WINDOWS',
    layout TEXT DEFAULT 'en-us',
    code TEXT DEFAULT '',
    created_at REAL, updated_at REAL
);
CREATE TABLE IF NOT EXISTS project_versions (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    version_no INTEGER NOT NULL,
    code TEXT NOT NULL,
    message TEXT DEFAULT '',
    created_at REAL
);
CREATE TABLE IF NOT EXISTS executions (
    id TEXT PRIMARY KEY,
    project_id TEXT,
    payload_name TEXT,
    language_version TEXT,
    target_os TEXT,
    provider TEXT,
    machine_id TEXT,
    layout TEXT,
    mode TEXT,
    breakpoints TEXT,
    started_at REAL,
    duration_ms REAL,
    result TEXT,
    error TEXT
);
CREATE TABLE IF NOT EXISTS execution_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    execution_id TEXT NOT NULL,
    seq INTEGER NOT NULL,
    t TEXT,
    payload TEXT
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL,
    actor TEXT,
    action TEXT,
    target TEXT,
    detail TEXT
);
"""


class Store:
    def __init__(self, path: str | None = None):
        path = path or os.environ.get(
            "DUCKYLAB_DB", os.path.join(os.path.dirname(__file__), "..", "duckylab.db"))
        self.path = path.replace("sqlite:///", "").replace("sqlite://", "")
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.executescript(SCHEMA)

    # ------------------------------------------------------------- helpers
    def _exec(self, sql: str, params=()):
        with self._lock:
            cur = self._conn.execute(sql, params)
            self._conn.commit()
            return cur

    def audit(self, actor: str, action: str, target: str, detail: str = ""):
        self._exec("INSERT INTO audit_log (ts, actor, action, target, detail) "
                   "VALUES (?,?,?,?,?)",
                   (time.time(), actor, action, target, detail))

    # ------------------------------------------------------------ proyectos
    def create_project(self, name: str, code: str = "", description: str = "",
                       target_os: str = "WINDOWS", layout: str = "en-us") -> dict:
        pid = uuid.uuid4().hex[:12]
        now = time.time()
        self._exec("INSERT INTO projects (id,name,description,target_os,layout,"
                   "code,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?)",
                   (pid, name, description, target_os, layout, code, now, now))
        self.save_version(pid, code, "creación")
        self.audit("local", "project.create", pid, name)
        return self.get_project(pid)

    def get_project(self, pid: str) -> dict | None:
        row = self._exec("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
        return dict(row) if row else None

    def list_projects(self) -> list[dict]:
        rows = self._exec("SELECT id,name,target_os,layout,updated_at,length(code)"
                          " AS size FROM projects ORDER BY updated_at DESC").fetchall()
        return [dict(r) for r in rows]

    def update_project(self, pid: str, code: str | None = None, name: str | None = None,
                       description: str | None = None, target_os: str | None = None,
                       layout: str | None = None, save_version: bool = False,
                       message: str = "") -> dict | None:
        cur = self.get_project(pid)
        if cur is None:
            return None
        code = cur["code"] if code is None else code
        name = cur["name"] if name is None else name
        description = cur["description"] if description is None else description
        target_os = cur["target_os"] if target_os is None else target_os
        layout = cur["layout"] if layout is None else layout
        self._exec("UPDATE projects SET code=?, name=?, description=?, "
                   "target_os=?, layout=?, updated_at=? WHERE id=?",
                   (code, name, description, target_os, layout, time.time(), pid))
        if save_version:
            self.save_version(pid, code, message)
        self.audit("local", "project.update", pid, name)
        return self.get_project(pid)

    def delete_project(self, pid: str) -> bool:
        if self.get_project(pid) is None:
            return False
        self._exec("DELETE FROM projects WHERE id=?", (pid,))
        self._exec("DELETE FROM project_versions WHERE project_id=?", (pid,))
        self.audit("local", "project.delete", pid)
        return True

    def duplicate_project(self, pid: str) -> dict | None:
        src = self.get_project(pid)
        if src is None:
            return None
        return self.create_project(f"{src['name']} (copia)", src["code"],
                                   src["description"], src["target_os"],
                                   src["layout"])

    def save_version(self, pid: str, code: str, message: str = "") -> None:
        n = self._exec("SELECT COALESCE(MAX(version_no),0)+1 AS n FROM "
                       "project_versions WHERE project_id=?", (pid,)
                       ).fetchone()["n"]
        self._exec("INSERT INTO project_versions (id,project_id,version_no,"
                   "code,message,created_at) VALUES (?,?,?,?,?,?)",
                   (uuid.uuid4().hex[:12], pid, n, code, message, time.time()))

    def list_versions(self, pid: str) -> list[dict]:
        rows = self._exec("SELECT id,version_no,message,created_at FROM "
                          "project_versions WHERE project_id=? ORDER BY "
                          "version_no DESC", (pid,)).fetchall()
        return [dict(r) for r in rows]

    def get_version(self, pid: str, version_no: int) -> dict | None:
        row = self._exec("SELECT * FROM project_versions WHERE project_id=? AND "
                         "version_no=?", (pid, version_no)).fetchone()
        return dict(row) if row else None

    # ----------------------------------------------------------- ejecuciones
    def start_execution(self, meta: dict) -> str:
        eid = uuid.uuid4().hex[:12]
        self._exec("INSERT INTO executions (id,project_id,payload_name,"
                   "language_version,target_os,provider,machine_id,layout,mode,"
                   "breakpoints,started_at,result) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                   (eid, meta.get("project_id"), meta.get("payload_name", "sin título"),
                    meta.get("language_version"), meta.get("target_os"),
                    meta.get("provider"), meta.get("machine_id"), meta.get("layout"),
                    meta.get("mode"), json.dumps(meta.get("breakpoints", [])),
                    time.time(), "running"))
        self.audit("local", "execution.start", eid,
                   f"{meta.get('provider')}/{meta.get('machine_id')} "
                   f"{meta.get('target_os')} {meta.get('layout')}")
        return eid

    def finish_execution(self, eid: str, result: str, error: str = "",
                         duration_ms: float = 0.0):
        self._exec("UPDATE executions SET result=?, error=?, duration_ms=? "
                   "WHERE id=?", (result, error, duration_ms, eid))
        self.audit("local", "execution.finish", eid, f"{result} {error[:120]}")

    def append_event(self, eid: str, seq: int, event: dict):
        self._exec("INSERT INTO execution_events (execution_id,seq,t,payload) "
                   "VALUES (?,?,?,?)",
                   (eid, seq, event.get("t", "?"),
                    json.dumps(event, ensure_ascii=False)))

    def get_execution(self, eid: str) -> dict | None:
        row = self._exec("SELECT * FROM executions WHERE id=?", (eid,)).fetchone()
        if row is None:
            return None
        d = dict(row)
        d["breakpoints"] = json.loads(d["breakpoints"] or "[]")
        return d

    def list_executions(self, limit: int = 100) -> list[dict]:
        rows = self._exec("SELECT id,project_id,payload_name,language_version,"
                          "target_os,provider,machine_id,layout,mode,started_at,"
                          "duration_ms,result,error FROM executions ORDER BY "
                          "started_at DESC "
                          f"LIMIT {int(limit)}").fetchall()
        return [dict(r) for r in rows]

    def get_events(self, eid: str) -> list[dict]:
        rows = self._exec("SELECT seq,payload FROM execution_events WHERE "
                          "execution_id=? ORDER BY seq", (eid,)).fetchall()
        return [json.loads(r["payload"]) for r in rows]
