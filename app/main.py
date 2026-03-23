import os
from datetime import date, datetime
from dotenv import load_dotenv
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session, joinedload

load_dotenv()

from app.database import get_db, init_db
from app.models import Team, Commitment, Update
from app.agent import parse_email_content, generate_weekly_summary, generate_alerts

app = FastAPI(title="LightWork Ops Agent")

# --- Pydantic schemas ---

class TeamCreate(BaseModel):
    name: str

class CommitmentCreate(BaseModel):
    team_id: int
    title: str
    description: str | None = None
    owner: str | None = None
    deadline: date

class CommitmentPatch(BaseModel):
    title: str | None = None
    description: str | None = None
    owner: str | None = None
    deadline: date | None = None
    status: str | None = None

class UpdateCreate(BaseModel):
    content: str
    source: str = "manual"
    author: str | None = None

class EmailInbound(BaseModel):
    from_address: str
    subject: str
    body: str


# --- Team endpoints ---

@app.get("/api/teams")
def list_teams(db: Session = Depends(get_db)):
    teams = db.query(Team).order_by(Team.name).all()
    result = []
    for t in teams:
        td = t.to_dict()
        commitments = (
            db.query(Commitment)
            .options(joinedload(Commitment.updates))
            .filter(Commitment.team_id == t.id)
            .all()
        )
        statuses = [c.derived_status for c in commitments]
        td["commitment_count"] = len(commitments)
        td["on_track"] = statuses.count("on_track")
        td["at_risk"] = statuses.count("at_risk")
        td["missed"] = statuses.count("missed")
        td["completed"] = statuses.count("completed")
        result.append(td)
    return result


@app.post("/api/teams", status_code=201)
def create_team(data: TeamCreate, db: Session = Depends(get_db)):
    existing = db.query(Team).filter(Team.name == data.name).first()
    if existing:
        raise HTTPException(400, "Team already exists")
    team = Team(name=data.name)
    db.add(team)
    db.commit()
    db.refresh(team)
    return team.to_dict()


@app.delete("/api/teams/{team_id}")
def delete_team(team_id: int, db: Session = Depends(get_db)):
    team = db.query(Team).filter(Team.id == team_id).first()
    if not team:
        raise HTTPException(404, "Team not found")
    db.delete(team)
    db.commit()
    return {"ok": True}


# --- Commitment endpoints ---

@app.get("/api/commitments")
def list_commitments(
    team_id: int | None = Query(None),
    status: str | None = Query(None),
    db: Session = Depends(get_db),
):
    q = db.query(Commitment).options(
        joinedload(Commitment.updates), joinedload(Commitment.team)
    )
    if team_id:
        q = q.filter(Commitment.team_id == team_id)
    commitments = q.order_by(Commitment.deadline).all()
    results = [c.to_dict() for c in commitments]
    if status:
        results = [r for r in results if r["status"] == status]
    return results


@app.post("/api/commitments", status_code=201)
def create_commitment(data: CommitmentCreate, db: Session = Depends(get_db)):
    team = db.query(Team).filter(Team.id == data.team_id).first()
    if not team:
        raise HTTPException(404, "Team not found")
    commitment = Commitment(
        team_id=data.team_id,
        title=data.title,
        description=data.description,
        owner=data.owner,
        deadline=data.deadline,
    )
    db.add(commitment)
    db.commit()
    db.refresh(commitment)
    return commitment.to_dict()


@app.get("/api/commitments/{commitment_id}")
def get_commitment(commitment_id: int, db: Session = Depends(get_db)):
    c = (
        db.query(Commitment)
        .options(joinedload(Commitment.updates), joinedload(Commitment.team))
        .filter(Commitment.id == commitment_id)
        .first()
    )
    if not c:
        raise HTTPException(404, "Commitment not found")
    return c.to_dict(include_updates=True)


@app.patch("/api/commitments/{commitment_id}")
def update_commitment(
    commitment_id: int, data: CommitmentPatch, db: Session = Depends(get_db)
):
    c = db.query(Commitment).filter(Commitment.id == commitment_id).first()
    if not c:
        raise HTTPException(404, "Commitment not found")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(c, field, value)
    c.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(c)
    return c.to_dict()


@app.delete("/api/commitments/{commitment_id}")
def delete_commitment(commitment_id: int, db: Session = Depends(get_db)):
    c = db.query(Commitment).filter(Commitment.id == commitment_id).first()
    if not c:
        raise HTTPException(404, "Commitment not found")
    db.delete(c)
    db.commit()
    return {"ok": True}


# --- Update endpoints ---

@app.get("/api/commitments/{commitment_id}/updates")
def list_updates(commitment_id: int, db: Session = Depends(get_db)):
    c = db.query(Commitment).filter(Commitment.id == commitment_id).first()
    if not c:
        raise HTTPException(404, "Commitment not found")
    updates = (
        db.query(Update)
        .filter(Update.commitment_id == commitment_id)
        .order_by(Update.created_at.desc())
        .all()
    )
    return [u.to_dict() for u in updates]


@app.post("/api/commitments/{commitment_id}/updates", status_code=201)
def create_update(
    commitment_id: int, data: UpdateCreate, db: Session = Depends(get_db)
):
    c = db.query(Commitment).filter(Commitment.id == commitment_id).first()
    if not c:
        raise HTTPException(404, "Commitment not found")
    update = Update(
        commitment_id=commitment_id,
        content=data.content,
        source=data.source,
        author=data.author,
    )
    db.add(update)
    c.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(update)
    return update.to_dict()


# --- Email inbound ---

@app.post("/api/email/inbound")
async def email_inbound(data: EmailInbound, db: Session = Depends(get_db)):
    commitments = (
        db.query(Commitment)
        .options(joinedload(Commitment.team), joinedload(Commitment.updates))
        .all()
    )
    commitment_summaries = [
        {"id": c.id, "title": c.title, "team": c.team.name, "owner": c.owner}
        for c in commitments
    ]

    result = await parse_email_content(
        from_address=data.from_address,
        subject=data.subject,
        body=data.body,
        commitments=commitment_summaries,
    )

    if result.get("commitment_id"):
        c = db.query(Commitment).filter(
            Commitment.id == result["commitment_id"]
        ).first()
        if c:
            update = Update(
                commitment_id=c.id,
                content=result.get("parsed_update", data.body),
                source="email",
                author=data.from_address,
            )
            db.add(update)
            c.updated_at = datetime.utcnow()
            db.commit()
            db.refresh(update)
            return {
                "matched": True,
                "commitment_id": c.id,
                "commitment_title": c.title,
                "update": update.to_dict(),
            }

    return {
        "matched": False,
        "reason": result.get("reason", "Could not match to a commitment"),
        "parsed_update": result.get("parsed_update"),
    }


# --- AI endpoints ---

@app.get("/api/summary")
async def weekly_summary(db: Session = Depends(get_db)):
    teams = db.query(Team).all()
    commitments = (
        db.query(Commitment)
        .options(joinedload(Commitment.team), joinedload(Commitment.updates))
        .all()
    )
    data = []
    for t in teams:
        team_commitments = [c for c in commitments if c.team_id == t.id]
        data.append({
            "team": t.name,
            "commitments": [
                {
                    "title": c.title,
                    "owner": c.owner,
                    "deadline": c.deadline.isoformat(),
                    "status": c.derived_status,
                    "days_remaining": (c.deadline - date.today()).days,
                    "latest_update": c.updates[0].content if c.updates else "No updates logged",
                    "last_update_date": c.updates[0].created_at.isoformat() if c.updates else None,
                }
                for c in team_commitments
            ],
        })
    summary = await generate_weekly_summary(data)
    return {"summary": summary, "generated_at": datetime.utcnow().isoformat()}


@app.get("/api/alerts")
def get_alerts(db: Session = Depends(get_db)):
    commitments = (
        db.query(Commitment)
        .options(joinedload(Commitment.team), joinedload(Commitment.updates))
        .filter(Commitment.status != "completed")
        .all()
    )
    alerts = []
    today = date.today()
    for c in commitments:
        days_remaining = (c.deadline - today).days
        if c.updates:
            last_update = max(u.created_at for u in c.updates)
            days_since_update = (datetime.utcnow() - last_update).days
        else:
            days_since_update = (datetime.utcnow() - c.created_at).days

        reasons = []
        if days_remaining < 0:
            reasons.append(f"Deadline missed by {abs(days_remaining)} day(s)")
        elif days_remaining <= 3:
            reasons.append(f"Deadline in {days_remaining} day(s)")
        if days_since_update >= 5:
            reasons.append(f"No update for {days_since_update} day(s)")

        if reasons:
            alerts.append({
                "commitment_id": c.id,
                "title": c.title,
                "team": c.team.name,
                "owner": c.owner,
                "deadline": c.deadline.isoformat(),
                "status": c.derived_status,
                "days_remaining": days_remaining,
                "days_since_update": days_since_update,
                "reasons": reasons,
            })

    alerts.sort(key=lambda a: a["days_remaining"])
    return alerts


# --- Static files & SPA ---

static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")
app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/")
def serve_spa():
    return FileResponse(os.path.join(static_dir, "index.html"))


@app.on_event("startup")
def on_startup():
    init_db()
