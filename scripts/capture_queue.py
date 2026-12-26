#!/usr/bin/env python3
"""Private, resumable capture delivery. Discovery is a separate input step.

Run on a trusted persistent Linux host, never in public CI. See --help and
the capture section of workflow/CREATIVE_ENGINE.md. No credentials or
capture data belong in Git. Google authentication is optional for staging.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import time
import unicodedata
from urllib.parse import parse_qs, quote, urlsplit
import uuid

HEADERS = ["Captured At", "Artifact Date", "Type", "Title", "Source Platform",
           "Source URL / Reference", "Capture Folder", "Status",
           "Canonical Destination", "Associated Assets", "Notes"]
TYPES = {"reddit-post", "sermon", "comic", "lyrics", "chapter", "transmission",
         "research", "comment-thread", "other"}
FOLDERS = {"reddit", "lyrics", "eschatoncomics", "transmissions", "chapters",
           "research", "unsorted"}
SCOPES = ["https://www.googleapis.com/auth/drive",
          "https://www.googleapis.com/auth/spreadsheets"]
URL_RE = re.compile(r"https?://[^\s<>\[\](),;]+", re.I)


class Review(RuntimeError):
    """Stop before a potentially duplicative or destructive action."""


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def norm_title(value: str) -> str:
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", value).casefold()))


def source_key(value: str) -> str:
    value = value.strip().rstrip(".,;)")
    parsed = urlsplit(value)
    host = (parsed.hostname or "").lower()
    if host in {"www.reddit.com", "old.reddit.com", "reddit.com", "new.reddit.com"}:
        match = re.search(r"/comments/([a-z0-9]+)", parsed.path, re.I)
        if match:
            return "reddit:" + match.group(1).lower()
    if host in {"www.youtube.com", "youtube.com", "m.youtube.com"}:
        vid = parse_qs(parsed.query).get("v", [""])[0]
        if not vid and parsed.path.startswith(("/shorts/", "/live/")):
            vid = parsed.path.split("/")[2]
        if vid:
            return "youtube:" + vid
    if host == "youtu.be" and parsed.path.strip("/"):
        return "youtube:" + parsed.path.strip("/").split("/")[0]
    if host:
        return parsed._replace(fragment="").geturl().rstrip("/")
    return value


def normalize(candidate: dict) -> dict:
    required = ["title", "artifact_date", "type", "folder", "source_platform",
                "source_refs", "body", "status"]
    if any(k not in candidate for k in required):
        raise ValueError("Missing required candidate fields")
    c = {k: candidate[k] for k in required}
    for k in required:
        if k != "source_refs" and not isinstance(c[k], str):
            raise ValueError("Candidate text fields must be strings")
    if not c["title"].strip() or not c["source_platform"].strip():
        raise ValueError("Title and source platform are required")
    if c["type"] not in TYPES or c["folder"] not in FOLDERS:
        raise ValueError("Unknown artifact type or capture folder")
    if c["status"] not in {"raw", "captured"}:
        raise ValueError("Intake may only assign raw or captured status")
    if c["artifact_date"]:
        datetime.strptime(c["artifact_date"], "%Y-%m-%d")
    elif c["status"] != "raw":
        raise ValueError("Missing dates must remain raw")
    refs = c["source_refs"]
    if not isinstance(refs, list) or not refs or not all(isinstance(r, str) and r.strip() for r in refs):
        raise ValueError("At least one explicit source reference is required")
    c["source_refs"] = list(dict.fromkeys(r.strip() for r in refs))
    for k in ("context", "associated_assets", "notes"):
        c[k] = candidate.get(k, "")
        if not isinstance(c[k], str):
            raise ValueError("Optional fields must be strings")
    if not c["body"].strip() and c["status"] != "raw":
        raise ValueError("Missing body must remain raw")
    return c


def identity(c: dict) -> str:
    # Body hashes cannot establish identity for incompletely recovered material.
    raw = json.dumps([norm_title(c["title"]), c["type"],
                      c["body"] if c["body"].strip() else sorted(map(source_key, c["source_refs"]))],
                     ensure_ascii=False, separators=(",", ":")).encode()
    return digest(raw)


def encode(c: dict, key: str) -> bytes:
    metadata = {k: v for k, v in c.items() if k != "body"}
    metadata["capture_key"] = key
    # Preserve exact original body after a machine-readable provenance header.
    return (json.dumps(metadata, ensure_ascii=False, indent=2)
            + "\n\n--- ORIGINAL BODY ---\n" + c["body"]).encode("utf-8")


@contextmanager
def queue(path: Path):
    # Single local writer, including across network requests. The database must
    # live on one private persistent filesystem; multiple hosts are unsupported.
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.with_suffix(path.suffix + ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with sqlite3.connect(path) as db:
            db.row_factory = sqlite3.Row
            db.execute("""CREATE TABLE IF NOT EXISTS artifacts (
                key TEXT PRIMARY KEY, candidate TEXT NOT NULL, staged_at TEXT NOT NULL,
                file_id TEXT, ledger_attempted INTEGER NOT NULL DEFAULT 0,
                state TEXT NOT NULL DEFAULT 'queued', attempts INTEGER NOT NULL DEFAULT 0,
                note TEXT NOT NULL DEFAULT '')""")
            db.commit()
            yield db


def stage(db, c: dict) -> str:
    c = normalize(c)
    key = identity(c)
    refs = set(map(source_key, c["source_refs"]))
    for row in db.execute("SELECT * FROM artifacts"):
        old = json.loads(row["candidate"])
        overlap = refs.intersection(map(source_key, old["source_refs"]))
        same_body = bool(c["body"].strip()) and c["body"] == old["body"]
        same_title = norm_title(c["title"]) == norm_title(old["title"])
        if row["key"] == key or overlap or (same_body and (same_title or len(c["body"]) >= 100)):
            if row["key"] != key:
                raise Review("Overlapping source or body with different metadata; reconcile manually")
            joined = list(dict.fromkeys(old["source_refs"] + c["source_refs"]))
            for field in c:
                if field not in {"source_refs", "context"} and c[field] != old[field]:
                    raise Review("Metadata conflict on queued capture")
            context = old["context"]
            if c["context"] and c["context"] not in context:
                context = "\n".join(filter(None, [context, c["context"]]))
            if joined != old["source_refs"] or context != old["context"]:
                if row["file_id"] or row["state"] != "queued":
                    raise Review("New provenance for a started or delivered capture; reconcile existing entry")
                old["source_refs"] = joined
                old["context"] = context
                db.execute("UPDATE artifacts SET candidate=? WHERE key=?",
                           (json.dumps(old, ensure_ascii=False), key))
                db.commit()
            return key
        if same_title:
            raise Review("Similar queued title; reconcile before intake")
    db.execute("INSERT INTO artifacts(key,candidate,staged_at) VALUES(?,?,?)",
               (key, json.dumps(c, ensure_ascii=False),
                datetime.now(timezone.utc).isoformat(timespec="seconds")))
    db.commit()
    return key


class Google:
    """Small API adapter. ADC must be configured on the private worker host."""

    def __init__(self, config):
        import google.auth
        from google.auth.transport.requests import AuthorizedSession
        creds, _ = google.auth.default(scopes=SCOPES)
        self.session = AuthorizedSession(creds)
        self.cfg = config
        self.base = "https://www.googleapis.com/drive/v3/files"
        tab = "'" + config["sheet_name"].replace("'", "''") + "'"
        self.sheet = ("https://sheets.googleapis.com/v4/spreadsheets/"
                      + quote(config["ledger_id"], safe="") + "/values/"
                      + quote(tab + "!A:K", safe=""))

    def request(self, method, url, *, allow404=False, allow409=False, content=False, **kwargs):
        # Retry only reads. The single create operation uses a persisted ID;
        # Sheets append is deliberately never retried automatically.
        for attempt in range(3 if method == "GET" else 1):
            try:
                response = self.session.request(method, url, timeout=45, **kwargs)
            except Exception:
                if method == "GET" and attempt < 2:
                    time.sleep(2 ** attempt)
                    continue
                raise
            if method == "GET" and response.status_code in {429, 500, 502, 503, 504} and attempt < 2:
                time.sleep(2 ** attempt)
                continue
            if (allow404 and response.status_code == 404) or (allow409 and response.status_code == 409):
                return None
            response.raise_for_status()
            return response.content if content else response.json()
        raise RuntimeError("Request retries exhausted")

    def ledger(self):
        values = self.request("GET", self.sheet).get("values", [])
        if not values or values[0] != HEADERS:
            raise Review("Ledger header mismatch; no write")
        return [list(r) + [""] * max(0, 11 - len(r)) for r in values[1:]]

    def info(self, file_id):
        return self.request("GET", self.base + "/" + quote(file_id, safe=""),
                            allow404=True, params={"fields": "id,name,parents,trashed,mimeType,appProperties"})

    def folder(self, category):
        root = self.cfg["capture_root_id"]
        target = self.cfg["folders"][category]
        meta = self.info(target)
        if not meta or meta.get("trashed") or root not in meta.get("parents", []) or meta.get("mimeType") != "application/vnd.google-apps.folder":
            raise Review("Configured destination is not a direct child of capture root")
        if meta.get("name") != category:
            raise Review("Configured destination name mismatch")
        return target

    def inventory(self):
        # Search the complete capture tree, including dated subfolders. Abort
        # if any page read fails; never treat an incomplete listing as empty.
        pending = [self.cfg["capture_root_id"]]
        visited = set()
        files = []
        while pending:
            folder = pending.pop()
            if folder in visited:
                continue
            visited.add(folder)
            page = None
            while True:
                q = "'" + folder.replace("'", "\\'") + "' in parents and trashed = false"
                params = {"q": q, "fields": "nextPageToken,incompleteSearch,files(id,name,mimeType,appProperties)",
                          "pageSize": 1000}
                if page:
                    params["pageToken"] = page
                result = self.request("GET", self.base, params=params)
                if result.get("incompleteSearch"):
                    raise Review("Drive returned an incomplete capture listing")
                for item in result.get("files", []):
                    if item.get("mimeType") == "application/vnd.google-apps.folder":
                        pending.append(item["id"])
                    else:
                        files.append(item)
                page = result.get("nextPageToken")
                if not page:
                    break
        return files

    def new_id(self):
        return self.request("GET", self.base + "/generateIds",
                            params={"count": 1, "space": "drive"})["ids"][0]

    def create(self, file_id, parent, name, body, key):
        meta = {"id": file_id, "name": name, "mimeType": "text/plain",
                "parents": [parent], "appProperties": {"blinkverse_capture_key": key}}
        boundary = uuid.uuid4().hex
        data = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode()
                + json.dumps(meta).encode() + f"\r\n--{boundary}\r\nContent-Type: text/plain; charset=UTF-8\r\n\r\n".encode()
                + body + f"\r\n--{boundary}--\r\n".encode())
        self.request("POST", "https://www.googleapis.com/upload/drive/v3/files",
                     allow409=True, params={"uploadType": "multipart", "fields": "id"},
                     headers={"Content-Type": f"multipart/related; boundary={boundary}"}, data=data)

    def media(self, file_id):
        return self.request("GET", self.base + "/" + quote(file_id, safe=""),
                            params={"alt": "media"}, content=True)

    def append(self, row):
        self.request("POST", self.sheet + ":append",
                     params={"valueInputOption": "RAW", "insertDataOption": "INSERT_ROWS"},
                     json={"values": [row]})


def marker(key):
    return "capture-key:" + key


def ledger_row(c, key, file_id, parent, staged_at):
    link = "https://drive.google.com/open?id=" + file_id
    notes = "\n".join(filter(None, [marker(key), "Capture file: " + link,
                                    "Context: " + c["context"] if c["context"] else "",
                                    c["notes"]]))
    return [staged_at, c["artifact_date"], c["type"], c["title"], c["source_platform"],
            "\n".join(c["source_refs"]), "https://drive.google.com/drive/folders/" + parent,
            c["status"], "", c["associated_assets"], notes]


def reconcile(db, api, row):
    key = row["key"]
    c = json.loads(row["candidate"])
    parent = api.folder(c["folder"])
    rows = api.ledger()
    files = api.inventory()
    exact = [r for r in rows if marker(key) in str(r[10]).splitlines()]
    if len(exact) > 1:
        raise Review("Duplicate ledger marker; review required")
    file_id = row["file_id"]
    wanted = encode(c, key)
    # When recovering an interrupted append, verify both distant writes before
    # marking complete. A marker alone does not prove a good transaction.
    if exact:
        if not file_id or exact[0] != ledger_row(c, key, file_id, parent, row["staged_at"]):
            raise Review("Existing marker but ledger contents differ")
        meta = api.info(file_id)
        if not meta or meta.get("trashed") or parent not in meta.get("parents", []) or api.media(file_id) != wanted:
            raise Review("Existing ledger row has missing or changed capture")
        db.execute("UPDATE artifacts SET state='verified',note='' WHERE key=?", (key,))
        db.commit()
        return "verified"
    if row["ledger_attempted"]:
        raise Review("Earlier ledger append outcome unresolved; inspect sheet before any retry")

    refs = set(map(source_key, c["source_refs"]))
    title = norm_title(c["title"])
    for existing in rows:
        old_refs = set(map(source_key, URL_RE.findall(str(existing[5]) + " " + str(existing[10]))))
        old_refs.update(map(source_key, str(existing[5]).splitlines()))
        if refs.intersection(old_refs) or title == norm_title(str(existing[3])):
            raise Review("Existing ledger match; update/reconcile the original entry manually")
    for existing in files:
        if existing["id"] == file_id:
            continue
        old_title = norm_title(Path(existing["name"]).stem)
        if existing.get("appProperties", {}).get("blinkverse_capture_key") == key or (
                title and (" " + title + " ") in (" " + old_title + " ")):
            raise Review("Possible existing capture file; reconcile before creating another")

    if not file_id:
        file_id = api.new_id()
        db.execute("UPDATE artifacts SET file_id=? WHERE key=?", (file_id, key))
        db.commit()  # Persist the remote file ID before requesting creation.
    meta = api.info(file_id)
    if not meta:
        slug = re.sub(r"[^\w.-]+", "-", c["title"], flags=re.UNICODE).strip(".-")[:90] or "capture"
        api.create(file_id, parent, f"{c['artifact_date'] or 'undated'}-{slug}-{key[:12]}.txt",
                   wanted, key)
        meta = api.info(file_id)
    if not meta or meta.get("trashed") or parent not in meta.get("parents", []) or api.media(file_id) != wanted:
        raise Review("Capture upload could not be verified; no ledger write")

    # Re-read immediately before append; one host must be the sole writer.
    rows = api.ledger()
    for existing in rows:
        old_refs = set(map(source_key, URL_RE.findall(str(existing[5]) + " " + str(existing[10]))))
        old_refs.update(map(source_key, str(existing[5]).splitlines()))
        if marker(key) in str(existing[10]).splitlines() or refs.intersection(old_refs) or title == norm_title(str(existing[3])):
            raise Review("Ledger changed during delivery; reconcile, do not append")
    expected = ledger_row(c, key, file_id, parent, row["staged_at"])
    db.execute("UPDATE artifacts SET ledger_attempted=1 WHERE key=?", (key,))
    db.commit()  # Never reissue an ambiguous non-idempotent append.
    api.append(expected)
    result = [r for r in api.ledger() if marker(key) in str(r[10]).splitlines()]
    if result != [expected]:
        raise Review("Ledger append not verified, no automatic reissue")
    db.execute("UPDATE artifacts SET state='verified',note='' WHERE key=?", (key,))
    db.commit()
    return "verified"


def sync_one(db, api):
    # A held entry blocks additional writes until it is reconciled; never
    # leapfrog an ambiguous transaction by capturing another artifact.
    row = db.execute("SELECT * FROM artifacts WHERE state != 'verified' ORDER BY staged_at,key LIMIT 1").fetchone()
    if not row:
        return "no pending candidate"
    db.execute("UPDATE artifacts SET attempts=attempts+1 WHERE key=?", (row["key"],))
    db.commit()
    try:
        return reconcile(db, api, row)
    except Review as exc:
        db.execute("UPDATE artifacts SET state='review',note=? WHERE key=?", (str(exc), row["key"]))
        db.commit()
        return "review required: " + str(exc)
    except Exception as exc:
        # Do not print request URLs, response bodies, token information, or
        # private capture content. The local DB records the failure category.
        db.execute("UPDATE artifacts SET note=? WHERE key=?", (type(exc).__name__, row["key"]))
        db.commit()
        return "retry pending: " + type(exc).__name__


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", required=True, type=Path, help="Private persistent SQLite file outside Git")
    sub = p.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser("stage", help="Stage trusted, explicitly sourced JSONL candidates")
    add.add_argument("input", type=Path)
    run = sub.add_parser("sync", help="Deliver at most one pending candidate to configured Drive and ledger")
    run.add_argument("--config", required=True, type=Path)
    sub.add_parser("status", help="Print only queue state counts, not private candidate data")
    args = p.parse_args()
    with queue(args.db) as db:
        if args.cmd == "stage":
            count = 0
            for line in args.input.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    stage(db, json.loads(line))
                    count += 1
            print(f"Processed {count} candidates")
        elif args.cmd == "status":
            for row in db.execute("SELECT state,count(*) AS n FROM artifacts GROUP BY state"):
                print(row["state"], row["n"])
        else:
            cfg = json.loads(args.config.read_text(encoding="utf-8"))
            if not set(cfg["folders"]).issubset(FOLDERS):
                raise ValueError("Unknown configured folder")
            result = sync_one(db, Google(cfg))
            print(result)
            if result.startswith(("review required", "retry pending")):
                return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
