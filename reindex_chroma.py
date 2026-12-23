import asyncio

from sqlalchemy import select

from app.core.database import AsyncSessionLocal, engine
from app.models.ticket import Ticket
from app.services.vector_service import index_ticket


async def main():
    try:
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(Ticket).order_by(Ticket.id)
            )
            tickets = result.scalars().all()

            if not tickets:
                print("No tickets found.")
                return

            successful = 0
            failed = 0

            for ticket in tickets:
                try:
                    index_ticket(ticket)
                    successful += 1
                except Exception as exc:
                    failed += 1
                    print(f"[FAILED] Ticket {ticket.id}: {exc}")

            print(
                f"Re-indexing finished: {successful} successful, "
                f"{failed} failed, {len(tickets)} total."
            )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
