import asyncio
import os
from uuid import uuid4

import pytest
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory
from creatorlens_core.config import Settings
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine


@pytest.mark.skipif(os.getenv("RUN_INGESTION") != "1", reason="isolated database")
def test_password_transition():
    def migrate(conn):
        scripts = ScriptDirectory.from_config(Config("alembic.ini"))
        schema = "auth_" + uuid4().hex
        conn.execute(text(f"CREATE SCHEMA {schema}"))
        conn.execute(text(f"SET LOCAL search_path TO {schema}"))
        with Operations.context(MigrationContext.configure(conn)):
            scripts.get_revision("005").module.upgrade()
            conn.execute(
                text("""INSERT INTO accounts(email,password_hash,role,disabled) VALUES
            ('owner@example.com','hash','admin',false),
            ('disabled@example.com','old','operator',true),
            ('google@example.com',NULL,'viewer',false)""")
            )
            conn.execute(
                text(
                    "INSERT INTO account_identities SELECT 'issuer','subject',id FROM accounts WHERE password_hash IS NULL"
                )
            )
            saved = conn.execute(text("SELECT * FROM accounts ORDER BY email")).all()
            scripts.get_revision("006").module.upgrade()
            assert (
                saved
                == conn.execute(text("SELECT * FROM accounts ORDER BY email")).all()
            )
            assert (
                conn.scalar(
                    text(
                        "SELECT count(*) FROM account_identities JOIN accounts ON id=account_id"
                    )
                )
                == 1
            )
            assert (
                conn.scalar(
                    text(
                        "INSERT INTO accounts(email,password_hash) VALUES ('new@example.com','encoded') RETURNING verified_at"
                    )
                )
                is None
            )
            with pytest.raises(RuntimeError):
                scripts.get_revision("006").module.downgrade()

    async def run():
        engine = create_async_engine(str(Settings().database_url))
        async with engine.connect() as conn:
            await conn.run_sync(migrate)
            await conn.rollback()
        await engine.dispose()

    asyncio.run(run())


@pytest.mark.skipif(os.getenv("RUN_INGESTION") != "1", reason="isolated database")
def test_reset():
    from argon2 import PasswordHasher
    from creatorlens.password import replace_password

    async def run():
        engine = create_async_engine(str(Settings().database_url))
        async with engine.connect() as conn:
            uid = await conn.scalar(
                text(
                    "INSERT INTO accounts(email,role,disabled) VALUES (:e,'operator',true) RETURNING id"
                ),
                {"e": uuid4().hex + "@example.com"},
            )
            secret = uuid4().hex
            await replace_password(conn, uid, secret)
            row = (
                await conn.execute(
                    text("SELECT * FROM accounts WHERE id=:id"), {"id": uid}
                )
            ).one()
            assert row.disabled and row.role == "operator" and row.epoch == 1
            assert PasswordHasher().verify(row.password_hash, secret)
            with pytest.raises(ValueError):
                await replace_password(conn, uid, "short")
            with pytest.raises(LookupError):
                await replace_password(conn, uuid4(), secret)
            await conn.rollback()
        await engine.dispose()

    asyncio.run(run())
