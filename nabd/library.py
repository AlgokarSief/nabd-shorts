# -*- coding: utf-8 -*-
"""مكتبة المشاريع: كل فيديو اتضاف، تفريغه وإعداداته، وكل شورت اتعمل.

بتتحفظ في فولدر بيانات البرنامج (%APPDATA%\\NabdShorts على ويندوز) — مش جنب الـ exe
ومش في جذر الـ C — عشان تفضل موجودة حتى لو البرنامج اتشغّل من فولدر للقراءة فقط.
"""
from __future__ import annotations

import json
import os
import time
import uuid

from . import config

VERSION = 1
MAX_OUTPUTS = 300


def _now() -> float:
    return time.time()


def norm(path: str) -> str:
    try:
        return os.path.normcase(os.path.abspath(path))
    except Exception:
        return path or ""


class Library:
    def __init__(self):
        self.path = os.path.join(config.app_data_dir(), "library.json")
        self.data = {"version": VERSION, "projects": [], "outputs": []}
        self.load()

    # ---------------------------------------------------------------- ملف
    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                d = json.load(f)
        except FileNotFoundError:
            return
        except Exception:
            # ملف تالف: نبعده ونبدأ جديد من غير ما نمسح حاجة المستخدم
            try:
                os.replace(self.path, self.path + ".broken")
            except OSError:
                pass
            return
        if isinstance(d, dict):
            self.data["projects"] = [p for p in d.get("projects", []) if isinstance(p, dict)]
            self.data["outputs"] = [o for o in d.get("outputs", []) if isinstance(o, dict)][:MAX_OUTPUTS]

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
        except OSError:
            pass

    # ---------------------------------------------------------------- مشاريع
    def find(self, path: str):
        key = norm(path)
        for p in self.data["projects"]:
            if norm(p.get("path", "")) == key:
                return p
        return None

    def get(self, pid: str):
        for p in self.data["projects"]:
            if p.get("id") == pid:
                return p
        return None

    def upsert_project(self, path: str, info: dict | None = None, name: str | None = None) -> dict:
        p = self.find(path)
        if p is None:
            p = {
                "id": uuid.uuid4().hex[:12],
                "path": path,
                "added_at": _now(),
                "segments": [],
                "outputs": [],
            }
            self.data["projects"].insert(0, p)
        p["name"] = name or os.path.basename(path) or p.get("name", "")
        if info:
            for k in ("duration", "width", "height"):
                if info.get(k):
                    p[k] = info[k]
        p["last_opened"] = _now()
        self.save()
        return p

    def relink(self, pid: str, new_path: str, info: dict | None = None):
        p = self.get(pid)
        if not p:
            return None
        # لو فيه مشروع تاني بنفس المسار، نستخدمه
        other = self.find(new_path)
        if other and other.get("id") != pid:
            other["segments"] = p.get("segments") or other.get("segments") or []
            self.remove_project(pid)
            p = other
        p["path"] = new_path
        p["name"] = os.path.basename(new_path)
        if info:
            for k in ("duration", "width", "height"):
                if info.get(k):
                    p[k] = info[k]
        p["last_opened"] = _now()
        self.save()
        return p

    def set_segments(self, pid: str, segs, model_key: str | None = None, lang: str | None = None):
        p = self.get(pid)
        if not p:
            return
        p["segments"] = [
            {"start": float(s["start"]), "end": float(s["end"]), "text": str(s["text"])}
            for s in (segs or [])
        ]
        p["transcribed_at"] = _now()
        if model_key:
            p["model_key"] = model_key
        if lang:
            p["lang"] = lang
        self.save()

    def set_settings(self, pid: str, settings: dict):
        p = self.get(pid)
        if not p:
            return
        p["settings"] = dict(settings or {})
        self.save()

    def remove_project(self, pid: str):
        self.data["projects"] = [p for p in self.data["projects"] if p.get("id") != pid]
        self.save()

    def projects(self):
        return list(self.data["projects"])

    def exists(self, path: str) -> bool:
        return bool(path) and os.path.exists(path)

    # ---------------------------------------------------------------- مخرجات
    def add_output(self, path: str, kind: str = "caption", source_id: str | None = None):
        key = norm(path)
        self.data["outputs"] = [o for o in self.data["outputs"] if norm(o.get("path", "")) != key]
        o = {
            "id": uuid.uuid4().hex[:12],
            "path": path,
            "name": os.path.basename(path),
            "kind": kind,
            "at": _now(),
            "source": source_id,
        }
        self.data["outputs"].insert(0, o)
        self.data["outputs"] = self.data["outputs"][:MAX_OUTPUTS]
        self.save()
        return o

    def remove_output(self, oid: str):
        self.data["outputs"] = [o for o in self.data["outputs"] if o.get("id") != oid]
        self.save()

    def outputs(self):
        return list(self.data["outputs"])
