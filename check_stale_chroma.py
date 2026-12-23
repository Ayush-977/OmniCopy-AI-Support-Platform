import asyncio

from sqlalchemy import select

from app.core.chroma import get_ticket_collection
from app.core.database import AsyncSessionLocal, engine
from app.models.ticket import Ticket


async def check_stale_records():
    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(Ticket.id))
            postgres_ids = {str(ticket_id) for ticket_id in result.scalars().all()}

        collection = get_ticket_collection()
        chroma_records = collection.get()
        chroma_ids = set(chroma_records.get("ids") or [])
        stale_ids = chroma_ids - postgres_ids

        print(f"PostgreSQL tickets: {len(postgres_ids)}")
        print(f"ChromaDB records: {len(chroma_ids)}")
        print(f"Stale vector records: {len(stale_ids)}")
        if stale_ids:
            print("Stale IDs:", sorted(stale_ids))
        print("No records have been deleted.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(check_stale_records())
