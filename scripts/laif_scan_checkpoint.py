"""Transactional, process-exclusive local storage for completed LAIF scan windows."""
from contextlib import contextmanager
import hashlib
import json

from scripts.laif_local_read import encoded

# A private SQLite format. Never initialise tables in somebody else's database.
APPLICATION_ID = int.from_bytes(b"LASC", "big")
VERSION = 1


class Checkpoint:
    def __init__(self, db):
        self.db = db
        self.repairs = []

    def saved_long_line_policy(self):
        prior = self.db.execute("SELECT identity FROM scan WHERE id = 1").fetchone()
        if prior is None:
            return None
        return json.loads(prior[0])["method"].get("long_line_policy") == "character-ranges-v1"

    def bind(self, source, method, *, compatible_wrappers=()):
        # The attempt cap affects the selected work, never the actual model request.
        saved_method = {k: v for k, v in method.items() if k != "max_windows"}
        identity = encoded({"source": source, "method": saved_method})
        previous = self.db.execute("SELECT identity FROM scan WHERE id = 1").fetchone()
        if previous is None:
            if self.db.execute("SELECT 1 FROM receipts LIMIT 1").fetchone():
                raise ValueError("The checkpoint has saved windows but its source identity is missing.")
            self.db.execute("INSERT INTO scan VALUES (1, ?)", (identity,))
            self.db.commit()
        elif previous[0] != identity:
            # A known wrapper-only upgrade preserves every source and reader setting.
            # Keep the checkpoint's original identity; get() still independently verifies each receipt.
            if any(previous[0] == encoded({"source": source, "method": {**saved_method, "scanner_sha256": prior}})
                   for prior in compatible_wrappers):
                return
            raise ValueError("Checkpoint source, model, runtime, or scan settings differ. "
                             "Use the original settings or choose a new checkpoint file.")

    def get(self, window_id, check):
        row = self.db.execute("SELECT body, sha256 FROM receipts WHERE window_id = ?", (window_id,)).fetchone()
        if row is None:
            return None
        body, digest = row
        try:
            if hashlib.sha256(body).hexdigest() != digest:
                raise ValueError("Stored receipt checksum differs.")
            receipt = json.loads(body)
            check(receipt)
        except (ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
            # Preserve the damaged bytes. A later retry can safely replace only this window.
            with self.db:
                self.db.execute("INSERT INTO damaged(window_id, body, sha256, reason) VALUES (?, ?, ?, ?)",
                                (window_id, body, digest, str(exc)))
                self.db.execute("DELETE FROM receipts WHERE window_id = ?", (window_id,))
            self.repairs.append(window_id)
            return None
        return receipt

    def put(self, window_id, receipt):
        body = encoded(receipt)
        with self.db:
            self.db.execute("INSERT INTO receipts VALUES (?, ?, ?)",
                            (window_id, body, hashlib.sha256(body).hexdigest()))


@contextmanager
def open_checkpoint(path):
    if path is None:
        yield None
        return
    try:
        import sqlite3
    except ImportError as exc:
        raise OSError("This Python installation needs sqlite3 to use a checkpoint.") from exc
    db = None
    try:
        db = sqlite3.connect(path, timeout=0)
        try:
            db.execute("PRAGMA locking_mode = EXCLUSIVE")
            db.execute("PRAGMA synchronous = FULL")
            db.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as exc:
            if "locked" in str(exc).lower() or "busy" in str(exc).lower():
                raise ValueError("Another process is using this checkpoint. Resume after it finishes.") from exc
            raise
        app_id = db.execute("PRAGMA application_id").fetchone()[0]
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if app_id == 0 and version == 0 and not db.execute("SELECT 1 FROM sqlite_master").fetchone():
            db.execute("CREATE TABLE scan(id INTEGER PRIMARY KEY CHECK (id = 1), identity BLOB NOT NULL)")
            db.execute("CREATE TABLE receipts(window_id INTEGER PRIMARY KEY, body BLOB NOT NULL, sha256 TEXT NOT NULL)")
            db.execute("CREATE TABLE damaged(window_id INTEGER, body BLOB, sha256 TEXT, reason TEXT)")
            db.execute(f"PRAGMA application_id = {APPLICATION_ID}")
            db.execute(f"PRAGMA user_version = {VERSION}")
        elif (app_id, version) != (APPLICATION_ID, VERSION):
            raise ValueError("The selected file is not a supported LAIF scan checkpoint.")
        db.commit()
        yield Checkpoint(db)
    except sqlite3.Error as exc:
        raise OSError(f"Cannot use scan checkpoint {path}: {exc}") from exc
    finally:
        if db is not None:
            db.close()
