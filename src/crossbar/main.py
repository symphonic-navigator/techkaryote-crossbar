"""FastAPI application factory."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware

from crossbar.api.chat import router as chat_router
from crossbar.api.discovery import router as discovery_router
from crossbar.config import Settings
from crossbar.observability.logging import configure_logging
from crossbar.observability.metrics import render_metrics
from crossbar.upstreams.anthropic.adapter import AnthropicAdapter
from crossbar.upstreams.registry import AdapterRegistry


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()  # type: ignore[call-arg]
    configure_logging(level=settings.log_level, debug_log_content=settings.debug_log_content)

    registry = AdapterRegistry()
    registry.register(AnthropicAdapter(timeout=settings.upstream_timeout_seconds))

    @asynccontextmanager
    async def lifespan(app: FastAPI):  # type: ignore[type-arg]
        yield
        for adapter in app.state.registry.all():
            if hasattr(adapter, "_http"):
                await adapter._http.aclose()

    app = FastAPI(
        title="Techkaryote Crossbar",
        version="0.1.0",
        description="Unified Rosetta-Stone surface for generative AI.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.registry = registry

    app.include_router(discovery_router)
    app.include_router(chat_router)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/metrics")
    async def metrics() -> Response:
        body, content_type = render_metrics()
        return Response(content=body, media_type=content_type)

    return app


app = create_app()
