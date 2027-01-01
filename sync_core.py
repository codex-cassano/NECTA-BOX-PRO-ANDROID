"""Offline-first content sync for the NECTA BOX PRO Android app.

Reads the shared manifest from the public GitHub content repository
(codex-cassano/NECTA-BOX-CONTENT), downloads new materials with checksum
verification into the app's private storage and keeps announcements +
notifications in a local JSON library so everything works offline.
"""

import hashlib
import json
import os
import ssl
import urllib.error
import urllib.request
from datetime import datetime

OWNER = "codex-cassano"
REPO = "NECTA-BOX-CONTENT"
BRANCH = "main"
MANIFEST_URL = f"https://raw.githubusercontent.com/{OWNER}/{REPO}/{BRANCH}/manifest.json"
USER_AGENT = "NECTA-BOX-PRO-ANDROID/4.0"
CHUNK = 256 * 1024


class SyncError(Exception):
    pass


def _ssl_context():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def _request(url, timeout=25):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(request, timeout=timeout, context=_ssl_context())


def safe_filename(name):
    keep = []
    for ch in str(name or "").strip():
        if ch.isalnum() or ch in "._- ()+":
            keep.append(ch)
        else:
            keep.append("_")
    cleaned = "".join(keep).strip(" .")
    return cleaned or "file.bin"


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def default_state():
    return {
        "materials": {},
        "announcements": {},
        "notifications": [],
        "last_sync": "",
        "manifest_updated_at": "",
    }


def load_state(data_dir):
    path = os.path.join(data_dir, "library.json")
    try:
        with open(path, "r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        if isinstance(loaded, dict):
            state = default_state()
            state.update(loaded)
            return state
    except Exception:
        pass
    return default_state()


def save_state(data_dir, state):
    os.makedirs(data_dir, exist_ok=True)
    path = os.path.join(data_dir, "library.json")
    temp = path + ".tmp"
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(state, handle, ensure_ascii=False, indent=1)
    os.replace(temp, path)


def add_notification(state, kind, cloud_id, title, message):
    ids = [n.get("id", 0) for n in state.get("notifications", [])]
    state.setdefault("notifications", []).append({
        "id": (max(ids) + 1) if ids else 1,
        "kind": kind,
        "cloud_id": cloud_id,
        "title": title,
        "message": message,
        "date": _now(),
        "read": False,
    })


def _remove_notifications(state, cloud_id):
    state["notifications"] = [
        n for n in state.get("notifications", []) if n.get("cloud_id") != cloud_id
    ]


def fetch_manifest(timeout=20):
    try:
        with _request(MANIFEST_URL, timeout) as response:
            raw = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise SyncError(f"GitHub manifest error ({exc.code}). Try again later.")
    except urllib.error.URLError:
        raise SyncError("No internet connection. Showing saved materials.")
    except Exception as exc:
        raise SyncError(f"Could not reach GitHub: {exc}")
    try:
        data = json.loads(raw)
    except Exception:
        raise SyncError("Manifest file from GitHub is invalid.")
    return data if isinstance(data, dict) else None


def _file_matches(path, expected_size, expected_sha):
    if not path or not os.path.isfile(path):
        return False
    try:
        if expected_size and os.path.getsize(path) != int(expected_size):
            return False
        if expected_sha and sha256_file(path) != expected_sha:
            return False
    except Exception:
        return False
    return True


def download_file(url, dest, expected_sha="", expected_size=0):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    part = dest + ".part"
    try:
        with _request(url, 180) as response, open(part, "wb") as handle:
            while True:
                block = response.read(CHUNK)
                if not block:
                    break
                handle.write(block)
    except Exception as exc:
        try:
            os.remove(part)
        except OSError:
            pass
        raise SyncError(f"Download failed: {exc}")
    if expected_size and os.path.getsize(part) != int(expected_size):
        os.remove(part)
        raise SyncError("Downloaded file size does not match.")
    if expected_sha and sha256_file(part) != expected_sha:
        os.remove(part)
        raise SyncError("Downloaded file checksum does not match.")
    os.replace(part, dest)


def sync(data_dir, progress=None):
    state = load_state(data_dir)
    manifest = fetch_manifest()
    result = {
        "connected": True,
        "new_materials": 0,
        "updated_materials": 0,
        "new_announcements": 0,
        "updated_announcements": 0,
        "removed_materials": 0,
        "removed_announcements": 0,
        "errors": [],
        "updated_at": "",
    }
    if manifest is None:
        result["connected"] = False
        result["note"] = "No manifest published yet."
        return result

    mats_dir = os.path.join(data_dir, "materials")
    os.makedirs(mats_dir, exist_ok=True)

    manifest_materials = {
        str(m.get("cloud_id") or ""): m
        for m in (manifest.get("materials") or [])
        if isinstance(m, dict) and m.get("cloud_id")
    }

    total = len(manifest_materials)
    for index, (cloud_id, item) in enumerate(manifest_materials.items(), start=1):
        title = item.get("title") or item.get("file_name") or "Material"
        if progress:
            try:
                progress(f"Downloading {index}/{total}: {title}")
            except Exception:
                pass
        file_name = safe_filename(item.get("file_name") or item.get("asset_name") or f"{cloud_id}.bin")
        target = os.path.join(mats_dir, f"{cloud_id}_{file_name}")
        meta = {
            "cloud_id": cloud_id,
            "title": title,
            "category": item.get("category", ""),
            "content_type": item.get("content_type", ""),
            "description": item.get("description", ""),
            "file_name": item.get("file_name", ""),
            "size": int(item.get("size") or 0),
            "sha256": item.get("sha256", ""),
            "url": item.get("url", ""),
            "date_added": item.get("date_added", ""),
            "file_path": target,
        }
        existing = state["materials"].get(cloud_id)
        if existing:
            changed = any(
                existing.get(key) != meta[key]
                for key in ("title", "category", "content_type", "description")
            )
            file_ok = _file_matches(existing.get("file_path", ""), meta["size"], meta["sha256"])
            needs_download = (
                existing.get("sha256") != meta["sha256"]
                or existing.get("url") != meta["url"]
                or not file_ok
            )
            if needs_download and meta["url"]:
                try:
                    download_file(meta["url"], target, meta["sha256"], meta["size"])
                    file_ok = True
                except SyncError as exc:
                    result["errors"].append(f"{title}: {exc}")
            if changed or needs_download:
                if not file_ok and existing.get("file_path") and os.path.isfile(existing.get("file_path")):
                    meta["file_path"] = existing["file_path"]
                state["materials"][cloud_id] = meta
                result["updated_materials"] += 1
        else:
            if not meta["url"]:
                result["errors"].append(f"{title}: missing download link")
                continue
            try:
                download_file(meta["url"], target, meta["sha256"], meta["size"])
            except SyncError as exc:
                result["errors"].append(f"{title}: {exc}")
                continue
            state["materials"][cloud_id] = meta
            add_notification(state, "material", cloud_id, "New Learning Material",
                             f"{title} has been added.")
            result["new_materials"] += 1

    for cloud_id in list(state["materials"].keys()):
        if cloud_id not in manifest_materials:
            old = state["materials"].pop(cloud_id)
            path = old.get("file_path", "")
            if path and os.path.isfile(path) and os.path.abspath(path).startswith(os.path.abspath(mats_dir)):
                try:
                    os.remove(path)
                except OSError:
                    pass
            _remove_notifications(state, cloud_id)
            result["removed_materials"] += 1

    manifest_announcements = {
        str(a.get("cloud_id") or ""): a
        for a in (manifest.get("announcements") or [])
        if isinstance(a, dict) and a.get("cloud_id")
    }
    for cloud_id, item in manifest_announcements.items():
        title = item.get("title") or "Announcement"
        meta = {
            "cloud_id": cloud_id,
            "title": title,
            "message": item.get("message", ""),
            "author": item.get("author", "Admin"),
            "date_created": item.get("date_created", ""),
            "date_updated": item.get("date_updated", ""),
        }
        existing = state["announcements"].get(cloud_id)
        if existing:
            if any(existing.get(key) != meta[key] for key in ("title", "message")):
                state["announcements"][cloud_id] = meta
                result["updated_announcements"] += 1
        else:
            state["announcements"][cloud_id] = meta
            add_notification(state, "announcement", cloud_id, "New Announcement",
                             f"{title}: {meta['message'][:90]}")
            result["new_announcements"] += 1

    for cloud_id in list(state["announcements"].keys()):
        if cloud_id not in manifest_announcements:
            state["announcements"].pop(cloud_id)
            _remove_notifications(state, cloud_id)
            result["removed_announcements"] += 1

    state["last_sync"] = _now()
    state["manifest_updated_at"] = manifest.get("updated_at", "")
    save_state(data_dir, state)
    result["updated_at"] = state["manifest_updated_at"]
    return result


def mark_all_read(data_dir):
    state = load_state(data_dir)
    changed = False
    for item in state.get("notifications", []):
        if not item.get("read"):
            item["read"] = True
            changed = True
    if changed:
        save_state(data_dir, state)
    return state


def unread_count(state):
    return sum(1 for n in state.get("notifications", []) if not n.get("read"))
