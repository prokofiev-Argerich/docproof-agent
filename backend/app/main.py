from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.health import router as health_router
from app.api.routes.files import router as files_router
from app.api.routes.tasks import router as tasks_router
from app.api.routes.downloads import router as downloads_router
from app.core.config import settings

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    debug=settings.DEBUG,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router, prefix="/api", tags=["health"])
app.include_router(files_router, prefix="/api/files", tags=["files"])
app.include_router(tasks_router, prefix="/api/tasks", tags=["tasks"])
app.include_router(downloads_router, prefix="/api", tags=["downloads"])
