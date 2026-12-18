from hashlib import pbkdf2_hmac, sha256
from hmac import compare_digest
from pathlib import Path
from secrets import token_bytes, token_hex
from time import time

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError

from app.db.engine import limits, local, mailboxes, recovery, sessions, users


def digest(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def verifier(password, salt):
    return pbkdf2_hmac("sha256", password.encode(), salt, 600_000)


class Accounts:
    def __init__(self, root: Path, engine: sa.Engine | None = None):
        self.root = root
        self.db = engine or local(root)

    def allowed(self, client: str) -> bool:
        # Fixed windows shared across processes. Count before hashing a password.
        now = int(time())
        window = now // 600
        bucket = digest(f"{window}:{client}")
        with self.db.begin() as db:
            db.execute(limits.delete().where(limits.c.expires <= now))
            count = db.scalar(
                sa.text("""INSERT INTO auth_limits(bucket,attempts,expires)
                VALUES (:bucket,1,:expires) ON CONFLICT(bucket) DO UPDATE
                SET attempts=auth_limits.attempts+1 RETURNING attempts"""),
                {"bucket": bucket, "expires": (window + 1) * 600},
            )
            return count <= 10

    def authenticate(self, name, password, *, register):
        with self.db.begin() as db:
            query = sa.select(users).where(users.c.name == name)
            user = db.execute(query.with_for_update()).first()
            salt = user.salt if user else token_bytes(16)
            check = verifier(password, salt)
            if register:
                owner = token_hex(16)
                try:
                    db.execute(
                        users.insert().values(
                            name=name, owner=owner, salt=salt, verifier=check
                        )
                    )
                except IntegrityError:
                    return None
            elif user and compare_digest(check, user.verifier):
                owner = user.owner
            else:
                return None
            code = None
            if not db.scalar(
                sa.select(mailboxes.c.email).where(mailboxes.c.owner == owner)
            ) and not db.scalar(
                sa.select(recovery.c.digest).where(recovery.c.owner == owner)
            ):
                code = token_hex(16)
                db.execute(recovery.insert().values(owner=owner, digest=digest(code)))
            token = token_hex(32)
            now = int(time())
            db.execute(sessions.delete().where(sessions.c.expires <= now))
            db.execute(
                sessions.insert().values(
                    hash=digest(token), owner=owner, expires=now + 43200
                )
            )
            return token, code

    def reset(self, name, password, code):
        with self.db.begin() as db:
            owner = db.scalar(
                sa.select(users.c.owner).where(users.c.name == name).with_for_update()
            )
            if not owner:
                return False
            mailbox = mailboxes.c.owner == owner
            if db.scalar(sa.select(mailboxes.c.email).where(mailbox)):
                used = db.execute(
                    mailboxes.update()
                    .where(
                        mailbox,
                        mailboxes.c.reset_hash == digest(code),
                        mailboxes.c.reset_until > int(time()),
                    )
                    .values(
                        reset_hash=None, reset_until=None, pending=None, challenge=None
                    )
                )
            else:
                used = db.execute(
                    recovery.delete().where(
                        recovery.c.owner == owner, recovery.c.digest == digest(code)
                    )
                )
                if used.rowcount:
                    db.execute(mailboxes.delete().where(mailbox))
            if not used.rowcount:
                return False
            salt = token_bytes(16)
            db.execute(
                users.update()
                .where(users.c.owner == owner)
                .values(salt=salt, verifier=verifier(password, salt))
            )
            db.execute(sessions.delete().where(sessions.c.owner == owner))
            return True

    def identity(self, token):
        with self.db.connect() as db:
            return db.execute(
                sa.select(users.c.owner, users.c.name)
                .join(sessions, users.c.owner == sessions.c.owner)
                .where(
                    sessions.c.hash == digest(token), sessions.c.expires > int(time())
                )
            ).first()

    def logout(self, token):
        with self.db.begin() as db:
            db.execute(sessions.delete().where(sessions.c.hash == digest(token)))
