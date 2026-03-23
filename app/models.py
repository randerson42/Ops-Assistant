from datetime import datetime, date, timedelta
from sqlalchemy import String, Text, ForeignKey, Date, DateTime, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    commitments: Mapped[list["Commitment"]] = relationship(
        back_populates="team", cascade="all, delete-orphan"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "created_at": self.created_at.isoformat(),
        }


class Commitment(Base):
    __tablename__ = "commitments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    owner: Mapped[str | None] = mapped_column(String(100), nullable=True)
    deadline: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="on_track")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    team: Mapped["Team"] = relationship(back_populates="commitments")
    updates: Mapped[list["Update"]] = relationship(
        back_populates="commitment", cascade="all, delete-orphan",
        order_by="Update.created_at.desc()"
    )

    @property
    def derived_status(self) -> str:
        if self.status == "completed":
            return "completed"
        today = date.today()
        if self.deadline < today:
            return "missed"
        days_until = (self.deadline - today).days
        if self.updates:
            last_update = max(u.created_at for u in self.updates)
            days_since_update = (datetime.utcnow() - last_update).days
        else:
            days_since_update = (datetime.utcnow() - self.created_at).days
        if days_until <= 3 and days_since_update >= 5:
            return "at_risk"
        if self.status == "at_risk":
            return "at_risk"
        return "on_track"

    def to_dict(self, include_updates=False):
        result = {
            "id": self.id,
            "team_id": self.team_id,
            "team_name": self.team.name if self.team else None,
            "title": self.title,
            "description": self.description,
            "owner": self.owner,
            "deadline": self.deadline.isoformat(),
            "status": self.derived_status,
            "raw_status": self.status,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "days_remaining": (self.deadline - date.today()).days,
            "update_count": len(self.updates) if self.updates else 0,
        }
        if include_updates:
            result["updates"] = [u.to_dict() for u in self.updates]
        return result


class Update(Base):
    __tablename__ = "updates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    commitment_id: Mapped[int] = mapped_column(
        ForeignKey("commitments.id"), nullable=False
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(20), default="manual")  # manual, email, agent
    author: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    commitment: Mapped["Commitment"] = relationship(back_populates="updates")

    def to_dict(self):
        return {
            "id": self.id,
            "commitment_id": self.commitment_id,
            "content": self.content,
            "source": self.source,
            "author": self.author,
            "created_at": self.created_at.isoformat(),
        }
