
import asyncio

from sqlalchemy import select

from app.core.database import AsyncSessionLocal, engine
from app.models.ticket import Ticket
from app.services.vector_service import index_ticket


async def reindex_all_tickets():
    print("Starting ticket re-indexing...")

    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(Ticket).order_by(Ticket.id)
            )

            tickets = result.scalars().all()

            print(f"Found {len(tickets)} tickets in PostgreSQL.")

            successful = 0
            failed = 0

            for ticket in tickets:
                try:
                    # Upsert updates the existing ChromaDB record
                    # because we retain the original ticket ID.
                    index_ticket(ticket)

                    successful += 1
                    print(
                        f"[SUCCESS] Ticket {ticket.id}: "
                        f"{ticket.title}"
                    )

                except Exception as error:
                    failed += 1
                    print(
                        f"[FAILED] Ticket {ticket.id}: {error}"
                    )

            print("\n========== RE-INDEXING SUMMARY ==========")
            print(f"Total tickets: {len(tickets)}")
            print(f"Successfully indexed: {successful}")
            print(f"Failed: {failed}")
            print("=========================================")

    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(reindex_all_tickets())
