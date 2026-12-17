from contextlib import closing
from hashlib import pbkdf2_hmac, sha256
from hmac import compare_digest
from pathlib import Path
from secrets import token_bytes, token_hex
from sqlite3 import IntegrityError, connect
from time import time


def digest(token: str) -> str:
    return sha256(token.encode()).hexdigest()


class Accounts:
    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        self.path = root / "accounts.db"
        with closing(connect(self.path)) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS users(
                    name TEXT PRIMARY KEY, owner TEXT UNIQUE, salt BLOB, verifier BLOB
                );
                CREATE TABLE IF NOT EXISTS sessions(
                    hash TEXT PRIMARY KEY, owner TEXT, expires INTEGER
                );
            """)

    def authenticate(self, name: str, password: str, *, register: bool) -> str | None:
        with closing(connect(self.path)) as db, db:
            user = db.execute(
                "SELECT owner,salt,verifier FROM users WHERE name=?", (name,)
            ).fetchone()
            salt = user[1] if user else token_bytes(16)
            verifier = pbkdf2_hmac("sha256", password.encode(), salt, 600_000)
            if register:
                owner = token_hex(16)
                try:
                    db.execute(
                        "INSERT INTO users VALUES(?,?,?,?)",
                        (name, owner, salt, verifier),
                    )
                except IntegrityError:
                    return None
            elif user and compare_digest(verifier, user[2]):
                owner = user[0]
            else:
                return None
            token = token_hex(32)
            now = int(time())
            db.execute("DELETE FROM sessions WHERE expires<=?", (now,))
            db.execute(
                "INSERT INTO sessions VALUES(?,?,?)",
                (digest(token), owner, now + 43200),
            )
            return token

    def owner(self, token: str) -> str | None:
        with closing(connect(self.path)) as db:
            row = db.execute(
                "SELECT owner FROM sessions WHERE hash=? AND expires>?",
                (digest(token), int(time())),
            ).fetchone()
            return row[0] if row else None

    def logout(self, token: str) -> None:
        with closing(connect(self.path)) as db, db:
            db.execute("DELETE FROM sessions WHERE hash=?", (digest(token),))
