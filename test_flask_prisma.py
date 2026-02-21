from flask import Flask
from prisma import traceback, Prisma
import asyncio

app = Flask(__name__)
db = Prisma()

@app.before_first_request
def startup():
    # Wait, before_first_request is deprecated in Flask 2.3+
    pass

@app.route("/")
async def index():
    if not db.is_connected():
        await db.connect()
    
    users = await db.user.find_many()
    return f"Users: {len(users)}"

if __name__ == "__main__":
    app.run(port=5006, debug=True)
