"""FastAPI application factory."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from crossbar.config import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the FastAPI app. ``settings`` may be injected for tests."""
    settings = settings or Settings()  # type: ignore[call-arg]

    app = FastAPI(
        title="Techkaryote Crossbar",
        version="0.1.0",
        description="Unified Rosetta-Stone surface for generative AI.",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
