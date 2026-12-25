"""SQLite metadata + immutable artifact directories and normalized references."""
from contextlib import contextmanager
from pathlib import Path
import hashlib
import json
import sqlite3
import uuid


class Store:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.db = self.root / "ttc3d.sqlite3"
        with self.connect() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS projects(
                    id TEXT PRIMARY KEY, name TEXT NOT NULL,
                    created TEXT DEFAULT CURRENT_TIMESTAMP);
                CREATE TABLE IF NOT EXISTS photos(
                    id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
                    name TEXT NOT NULL, path TEXT NOT NULL, UNIQUE(project_id,path));
                CREATE TABLE IF NOT EXISTS versions(
                    id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
                    parent_id TEXT REFERENCES versions(id), seq INTEGER NOT NULL,
                    spec TEXT NOT NULL, review TEXT NOT NULL, request TEXT NOT NULL,
                    photos TEXT NOT NULL, path TEXT NOT NULL,
                    created TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(project_id,seq));
                CREATE TABLE IF NOT EXISTS messages(
                    id INTEGER PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
                    version_id TEXT NOT NULL REFERENCES versions(id), role TEXT NOT NULL,
                    content TEXT NOT NULL);
            """)

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.db, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _rows(self, sql, args=()):
        with self.connect() as c:
            return [dict(r) for r in c.execute(sql, args)]

    def projects(self):
        return self._rows("SELECT * FROM projects ORDER BY created DESC, rowid DESC")

    def create_project(self, name):
        name = name.strip()
        if not name or len(name) > 100:
            raise ValueError("Название: 1–100 символов")
        pid = uuid.uuid4().hex
        with self.connect() as c:
            c.execute("INSERT INTO projects(id,name) VALUES(?,?)", (pid,name))
        return pid

    def add_photo(self, pid, name, data):
        if not self._rows("SELECT id FROM projects WHERE id=?", (pid,)):
            raise ValueError("Проект не найден")
        digest = hashlib.sha256(data).hexdigest()
        folder = self.root / "projects" / pid / "photos"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / (digest + ".jpg")
        # Each upload is normalized before this call.
        if not path.exists():
            tmp = folder / (uuid.uuid4().hex + ".tmp")
            tmp.write_bytes(data)
            tmp.replace(path)
        rel = path.relative_to(self.root).as_posix()
        with self.connect() as c:
            c.execute("INSERT OR IGNORE INTO photos VALUES(?,?,?,?)",
                      (uuid.uuid4().hex,pid,name[:200],rel))
            return dict(c.execute("SELECT * FROM photos WHERE project_id=? AND path=?", (pid,rel)).fetchone())

    def photos(self, pid):
        return self._rows("SELECT * FROM photos WHERE project_id=? ORDER BY rowid", (pid,))

    def versions(self, pid):
        rows = self._rows("SELECT * FROM versions WHERE project_id=? ORDER BY seq DESC", (pid,))
        for row in rows:
            for field in ("spec", "review", "photos"):
                row[field] = json.loads(row[field])
        return rows

    def artifact_dir(self, pid, vid):
        for value in (pid, vid):
            if uuid.UUID(value).hex != value:
                raise ValueError("Некорректный идентификатор")
        return self.root / "projects" / pid / "versions" / vid

    def save_version(self, pid, vid, parent_id, spec, review, request, photos, answer):
        folder = self.artifact_dir(pid, vid)
        for filename in ("rack.glb", "rack.blend", "front.png", "angle.png", "spec.json"):
            if not (folder / filename).is_file():
                raise ValueError(f"Нет артефакта: {filename}")
        if spec.get("mode")=="generated" and not (folder/"model.py").is_file():
            raise ValueError("Нет исходника генеративной модели")
        if spec.get("mode")=="bpy" and any(not (folder/name).is_file() for name in ("scene.blend","session_info.json","model.py")):
            raise ValueError("Нет артефактов bpy-сессии")
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            if parent_id and not c.execute("SELECT 1 FROM versions WHERE id=? AND project_id=?", (parent_id,pid)).fetchone():
                raise ValueError("Родительская версия другого проекта")
            known = {r[0] for r in c.execute("SELECT id FROM photos WHERE project_id=?", (pid,))}
            if not set(photos) <= known:
                raise ValueError("Фото другого проекта")
            seq = c.execute("SELECT COALESCE(MAX(seq),0)+1 FROM versions WHERE project_id=?", (pid,)).fetchone()[0]
            c.execute("INSERT INTO versions(id,project_id,parent_id,seq,spec,review,request,photos,path) VALUES(?,?,?,?,?,?,?,?,?)",
                      (vid,pid,parent_id,seq,json.dumps(spec),json.dumps(review),request,json.dumps(photos),folder.relative_to(self.root).as_posix()))
            c.executemany("INSERT INTO messages(project_id,version_id,role,content) VALUES(?,?,?,?)",
                          [(pid,vid,"user",request),(pid,vid,"assistant",answer)])
        return seq

    def messages(self, pid):
        return self._rows("SELECT * FROM messages WHERE project_id=? ORDER BY id", (pid,))

    def branch_messages(self, pid, parent_id, turns=3):
        """Only ancestors of selected version, never unrelated branches."""
        if not parent_id or turns <= 0:
            return []
        rows = self._rows("""
            WITH RECURSIVE chain(id,parent_id,depth) AS (
                SELECT id,parent_id,1 FROM versions WHERE id=? AND project_id=?
                UNION ALL
                SELECT v.id,v.parent_id,chain.depth+1 FROM versions v JOIN chain ON v.id=chain.parent_id
                WHERE v.project_id=? AND chain.depth<?
            )
            SELECT m.* FROM messages m JOIN chain ON m.version_id=chain.id
            WHERE m.project_id=? ORDER BY chain.depth DESC, m.id
        """, (parent_id,pid,pid,turns,pid))
        return rows
