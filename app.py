from fastapi import FastAPI, Form
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

import db

app = FastAPI()
db.init_db()
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
def landing():
    return FileResponse("static/index.html")


@app.post("/submit")
def submit(
    name: str = Form(...),
    email: str = Form(...),
    detected_source: str = Form(""),
    stated_source: str = Form(""),
    last_source: str = Form(""),
):
    db.save_lead(name, email, detected_source, stated_source, last_source)
    return RedirectResponse("/dashboard", status_code=303)


@app.get("/api/stats")
def stats():
    return {
        "per_source": db.leads_per_source(),
        "recent": db.recent_leads(),
        "quality": db.quality_stats(),
    }


@app.get("/dashboard")
def dashboard():
    return FileResponse("static/dashboard.html")
