from pathlib import Path
import secrets
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from backend.app.admin.routes import router as admin_router
from backend.app.api.routes.agent import router as agent_router
from backend.app.api.routes.curriculum import router as curriculum_router
from backend.app.api.routes.health import router as health_router
from backend.app.api.routes.devices import router as devices_router
from backend.app.api.routes.camera import router as camera_router
from backend.app.api.routes.student_agents import router as student_agents_router
from backend.app.api.routes.voice import router as voice_router
from backend.app.students.routes import router as student_auth_router
from backend.app.students.learning_routes import router as student_learning_router
from backend.app.students.mission_routes import router as student_mission_router
from backend.app.students.personal_agent_routes import router as personal_agent_router
from backend.app.core.config import settings

STATIC_DIR = Path(__file__).parent / "static"
app = FastAPI(title=settings.app_name, version="0.4.0")
_allowed_origins = [origin.strip().rstrip("/") for origin in settings.frontend_origins.split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token", "X-Device-Token", "Authorization"],
    max_age=600,
)
if STATIC_DIR.is_dir():
    app.mount("/admin-assets", StaticFiles(directory=STATIC_DIR), name="admin-assets")
LAB_ASSET_DIR = STATIC_DIR / "virtual-lab"
if LAB_ASSET_DIR.is_dir():
    app.mount("/virtual-lab-assets", StaticFiles(directory=LAB_ASSET_DIR), name="virtual-lab-assets")
app.include_router(health_router)
app.include_router(agent_router, prefix="/api/v1")
app.include_router(curriculum_router, prefix="/api/v1")
app.include_router(devices_router, prefix="/api/v1")
app.include_router(camera_router, prefix="/api/v1")
app.include_router(voice_router, prefix="/api/v1")
app.include_router(student_agents_router, prefix="/api/v1")
app.include_router(student_auth_router, prefix="/api/v1")
app.include_router(student_learning_router, prefix="/api/v1")
app.include_router(student_mission_router, prefix="/api/v1")
app.include_router(personal_agent_router, prefix="/api/v1")
app.include_router(admin_router, prefix="/api/v1")


@app.get("/virtual-lab", include_in_schema=False)
async def virtual_laboratory():
    lab_page = LAB_ASSET_DIR / "virtual_lab.html"
    if not lab_page.is_file():
        from fastapi import HTTPException
        raise HTTPException(404, "The virtual laboratory page is not included in this deployment.")
    return FileResponse(lab_page, headers={"Cache-Control": "no-store"})


@app.get("/admin", include_in_schema=False)
async def private_admin_console():
    admin_page = STATIC_DIR / "admin.html"
    if not admin_page.is_file():
        from fastapi import HTTPException
        raise HTTPException(404, "The private admin page is not included in this deployment.")
    return FileResponse(admin_page, headers={"Cache-Control": "no-store"})


@app.get("/devices", response_class=HTMLResponse, include_in_schema=False)
async def device_setup_page(request: Request):
    # Serve the existing Web-Bluetooth pairing page from the API origin. This
    # keeps its authenticated API calls same-origin and avoids a separate
    # frontend deployment requirement.
    page_path = Path(__file__).resolve().parents[2] / "website" / "devices.html"
    if not page_path.is_file():
        raise HTTPException(404, "The device setup page is not included in this deployment.")

    nonce = request.state.csp_nonce
    page = page_path.read_text(encoding="utf-8")
    page = page.replace("<style>", f'<style nonce="{nonce}">', 1)
    page = page.replace("<script>", f'<script nonce="{nonce}">', 1)
    page = page.replace('<link rel="manifest" href="manifest.json">', "")
    page = page.replace('<script src="pwa.js" defer></script>', "")
    page = page.replace('href="learning.html"', 'href="/devices"')
    page = page.replace('href="hardware.html"', 'href="/devices"')
    return HTMLResponse(page, headers={"Cache-Control": "no-store"})


@app.middleware("http")
async def security_headers(request, call_next):
    request.state.csp_nonce = secrets.token_urlsafe(18)
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if request.url.path == "/devices":
        nonce = request.state.csp_nonce
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            f"script-src 'self' 'nonce-{nonce}'; "
            f"style-src 'self' 'nonce-{nonce}'; "
            "connect-src 'self'; img-src 'self' data:; "
            "base-uri 'none'; frame-ancestors 'none'; object-src 'none'"
        )
    else:
        response.headers.setdefault("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'; object-src 'none'")
    if request.url.path == "/devices" or request.url.path.startswith(("/admin", "/api/v1/admin", "/api/v1/student")):
        response.headers["Cache-Control"] = "no-store"
    response.headers.setdefault("X-Permitted-Cross-Domain-Policies", "none")
    response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
    return response
