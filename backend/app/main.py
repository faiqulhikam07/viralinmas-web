from urllib.parse import urlsplit

from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.commerce_webhooks import DOKU_NOTIFICATION_ROUTE_PATH
from app.api.v1.router import api_router
from app.core.config import settings


app = FastAPI(
    title=settings.app_name,
    version="1.0A",
    docs_url="/docs" if settings.app_env != "production" else None,
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


def _canonical_origin(value: str, *, allow_path: bool = False) -> str | None:
    try:
        parsed = urlsplit(value.strip())
    except ValueError:
        return None
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return None
    if not allow_path and (parsed.path not in {"", "/"} or parsed.query or parsed.fragment):
        return None
    try:
        port = parsed.port
    except ValueError:
        return None
    host = parsed.hostname.lower()
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    default_port = 80 if parsed.scheme == "http" else 443
    port_suffix = f":{port}" if port is not None and port != default_port else ""
    return f"{parsed.scheme}://{host}{port_suffix}"


def _allowed_csrf_origins() -> set[str]:
    values = [settings.frontend_origin]
    if settings.csrf_allowed_origins:
        values.extend(settings.csrf_allowed_origins.split(","))
    return {
        origin
        for value in values
        if (origin := _canonical_origin(value)) is not None
    }


def _csrf_source_matches(source: str, allowed_origins: set[str], *, is_referer: bool) -> bool:
    origin = _canonical_origin(source, allow_path=is_referer)
    return origin is not None and origin in allowed_origins


# COM-009: the provider notification endpoint is a machine-to-machine POST.
# CSRF semantics do not apply (it carries no browser session and its
# authenticity comes from the DOKU signature), and an intermediary-injected
# Origin/Referer header must not be able to block payment notifications.
_CSRF_EXEMPT_PATHS = frozenset(
    {f"{settings.api_v1_prefix}{DOKU_NOTIFICATION_ROUTE_PATH}"}
)


@app.middleware("http")
async def csrf_protection_middleware(request: Request, call_next):
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        # Skip for health checks or specific internal endpoints if needed
        path = request.url.path
        if not path.endswith("/health") and path not in _CSRF_EXEMPT_PATHS:
            origin = request.headers.get("origin")
            referer = request.headers.get("referer")
            if origin or referer:
                allowed_origins = _allowed_csrf_origins()
                source = origin or referer
                if not _csrf_source_matches(
                    source,
                    allowed_origins,
                    is_referer=origin is None,
                ) and settings.app_env == "production":
                    return JSONResponse(
                        status_code=status.HTTP_403_FORBIDDEN,
                        content={"detail": "CSRF validation failed: Invalid Origin/Referer."},
                    )
    response = await call_next(request)
    return response


app.include_router(api_router, prefix=settings.api_v1_prefix)



@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    return {
        "service": settings.app_name,
        "version": "1.0A",
        "health": f"{settings.api_v1_prefix}/health",
    }
