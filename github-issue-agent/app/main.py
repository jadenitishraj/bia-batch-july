"""Start here: create FastAPI and attach the routes."""

from fastapi import FastAPI

from app.routes import router

app = FastAPI(
    title="GitHub Issue Agent",
    description="GitHub webhook → classify an issue → route it to a team.",
)
app.include_router(router)
