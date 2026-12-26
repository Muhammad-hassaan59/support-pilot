
from dotenv import load_dotenv

# Load environment variables from the project root .env file
load_dotenv()

from fastapi import FastAPI
from backend.database import initialize_database

# Ensure schema migrations run before routers use the database.
initialize_database()

from backend.api.documents import router as documents_router
from backend.api.chat import router as chat_router
from backend.api.auth import router as auth_router
from backend.api.tickets import router as tickets_router


app = FastAPI(
    title="SupportPilot API",
    description="AI-powered customer support platform",
    version="0.6.0"
)


@app.get("/")
def home():
    return {
        "message": "Welcome to SupportPilot",
        "status": "running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "project": "SupportPilot"
    }


# Register API routes
app.include_router(auth_router)
app.include_router(documents_router)
app.include_router(chat_router)

# Ticket management API
app.include_router(tickets_router)
