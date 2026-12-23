from uuid import uuid4
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.limits import check
from app.models.user import User
from app.models.knowledge import Article
from app.models.platform import record
from app.services.knowledge import split, fingerprint, embeddings, search_articles

router = APIRouter(prefix="/knowledge", tags=["Private knowledge base"])


class Create(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=2, max_length=150, pattern=r"^[^\r\n\x00]+$")
    text: str = Field(min_length=30, max_length=20000, pattern=r"^[^\x00]+$")


def summary(a):
    return dict(
        id=a.id,
        title=a.title,
        created_at=a.created_at,
        sections=len(a.passages),
        mode="Hybrid" if a.vectors else "BM25",
    )


@router.get("")
async def articles(
    u: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    rows = (
        await db.scalars(
            select(Article)
            .where(Article.owner == u.id)
            .order_by(Article.created_at.desc())
        )
    ).all()
    return [summary(r) for r in rows]


@router.post("", status_code=201)
async def add(
    data: Create,
    u: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await check("kb-write", u.id, 15)
    if (
        await db.scalar(
            select(func.count()).select_from(Article).where(Article.owner == u.id)
        )
        >= 50
    ):
        raise HTTPException(
            409, "Remove an article before adding another. The limit is 50."
        )
    parts = split(data.text)
    vectors = await embeddings([data.title + "\n" + p for p in parts])
    a = Article(
        id=uuid4().hex,
        owner=u.id,
        title=data.title,
        fingerprint=fingerprint(data.text),
        passages=parts,
        vectors=vectors,
    )
    db.add(a)
    record(db, u.id, "knowledge.added")
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "This article is already in your knowledge base.")
    return summary(a)


@router.get("/search")
async def lookup(
    q: str = Query(min_length=2, max_length=2000),
    u: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await search_articles(db, u.id, q)


async def owned(db, owner, article_id):
    row = await db.scalar(
        select(Article).where(Article.id == article_id, Article.owner == owner)
    )
    if not row:
        raise HTTPException(404, "This article is unavailable.")
    return row


@router.get("/{article_id}")
async def read(
    article_id: str,
    u: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    a = await owned(db, u.id, article_id)
    return summary(a) | {"passages": a.passages}


@router.delete("/{article_id}")
async def remove(
    article_id: str,
    u: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await db.delete(await owned(db, u.id, article_id))
    record(db, u.id, "knowledge.removed")
    await db.commit()
    return {"deleted": True}
