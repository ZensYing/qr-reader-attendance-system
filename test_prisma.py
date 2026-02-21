import asyncio
from prisma import Prisma

async def main():
    db = Prisma()
    await db.connect()
    user = await db.user.create(data={"name": "Test User"})
    print(user.name)
    await db.disconnect()

if __name__ == "__main__":
    asyncio.run(main())
