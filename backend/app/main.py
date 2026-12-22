from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import (
    activities,
    auth,
    automations,
    change_requests,
    dashboard,
    documents,
    github_integrations,
    google_drive_integrations,
    health,
    intelligence,
    jira_integrations,
    n8n_internal,
    notifications,
    organizations,
    projects,
    reports,
    requirements,
    slack_integrations,
    webhooks,
)
from app.core.config import get_settings
from app.core.logging import logger
from app.middleware.request_logging import RequestLoggingMiddleware

settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="REQSORA — AI Requirement & Delivery Intelligence Platform API",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RequestLoggingMiddleware)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled server error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred."},
    )


api_prefix = settings.API_PREFIX.rstrip("/")
app.include_router(health.router, prefix=api_prefix)
app.include_router(auth.router, prefix=api_prefix)
app.include_router(organizations.router, prefix=api_prefix)
app.include_router(projects.router, prefix=api_prefix)
app.include_router(requirements.router, prefix=api_prefix)
app.include_router(activities.router, prefix=api_prefix)
app.include_router(dashboard.router, prefix=api_prefix)
app.include_router(github_integrations.router, prefix=api_prefix)
app.include_router(jira_integrations.router, prefix=api_prefix)
app.include_router(slack_integrations.router, prefix=api_prefix)
app.include_router(google_drive_integrations.router, prefix=api_prefix)
app.include_router(documents.router, prefix=api_prefix)
app.include_router(intelligence.router, prefix=api_prefix)
app.include_router(change_requests.router, prefix=api_prefix)
app.include_router(automations.router, prefix=api_prefix)
app.include_router(n8n_internal.router, prefix=api_prefix)
app.include_router(notifications.router, prefix=api_prefix)
app.include_router(reports.router, prefix=api_prefix)
app.include_router(webhooks.router, prefix=api_prefix)
