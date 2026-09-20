from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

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


@app.middleware("http")
async def csrf_protection_middleware(request: Request, call_next):
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        # Skip for health checks or specific internal endpoints if needed
        path = request.url.path
        if not path.endswith("/health"):
            origin = request.headers.get("origin")
            referer = request.headers.get("referer")
            allowed_origins = [settings.frontend_origin]
            if settings.csrf_allowed_origins:
                allowed_origins.extend(
                    [o.strip() for o in settings.csrf_allowed_origins.split(",") if o.strip()]
                )
            if origin or referer:
                matched = False
                source = origin or referer
                for ao in allowed_origins:
                    if source.startswith(ao):
                        matched = True
                        break
                if not matched and settings.app_env == "production":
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
