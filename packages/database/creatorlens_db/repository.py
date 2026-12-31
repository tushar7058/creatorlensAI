from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class Grant(BaseModel):
    allowed: bool
    basis: str
    revoked: bool = False


def permitted(creator: Grant | None, item: Grant | None) -> bool:
    def valid(g: Grant) -> bool:
        return g.allowed and g.basis == "synthetic_demo" and not g.revoked

    return creator is not None and valid(creator) and (item is None or valid(item))


async def authorized(
    db: AsyncSession, creator: UUID, item: UUID | None, purpose: str
) -> bool:
    rows = await db.execute(
        text("""SELECT content_id,allowed,basis,revoked_at IS NOT NULL AS revoked
    FROM policy_records WHERE creator_id=:creator AND purpose=:purpose
    AND (content_id IS NULL OR content_id=:item) ORDER BY policy_version DESC FOR SHARE"""),
        {"creator": creator, "item": item, "purpose": purpose},
    )
    grants: dict[UUID | None, Grant] = {}
    for row in rows.mappings():
        grants.setdefault(row["content_id"], Grant.model_validate(row))
    return permitted(grants.get(None), grants.get(item) if item else None)
