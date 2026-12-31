"""Trusted database operator only. Never accept a password on the command line."""

import argparse
import asyncio
import sys
import warnings
from getpass import GetPassWarning, getpass
from uuid import UUID

from argon2 import PasswordHasher
from creatorlens_core.config import Settings
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine


async def replace_password(conn: AsyncConnection, account: UUID, password: str) -> None:
    if not 12 <= len(password) <= 256:
        raise ValueError("Use 12 to 256 characters")
    encoded = await asyncio.to_thread(PasswordHasher().hash, password)
    if not await conn.scalar(
        text(
            "UPDATE accounts SET password_hash=:hash,epoch=epoch+1 WHERE id=:id RETURNING id"
        ),
        {"hash": encoded, "id": account},
    ):
        raise LookupError("Unknown account")


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("account", type=UUID)
    args = parser.parse_args()
    if not sys.stdin.isatty():
        parser.error("Interactive terminal required")
    warnings.simplefilter("error", GetPassWarning)
    password = getpass("New password: ")
    if password != getpass("Confirm password: "):
        parser.error("Passwords differ")
    engine = create_async_engine(str(Settings().database_url), hide_parameters=True)
    try:
        async with engine.begin() as conn:
            await replace_password(conn, args.account, password)
    except (LookupError, ValueError) as exc:
        parser.error(str(exc))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
