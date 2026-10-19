from __future__ import annotations

from pydantic import BaseModel, Field


class FlagBase(BaseModel):
    description: str = Field(default="", max_length=280)
    # Master switch. When false the flag is off for everyone, whatever else is set.
    enabled: bool = True
    # Percentage of users the flag is on for, 0-100. Evaluated deterministically per user.
    rollout_percentage: int = Field(default=0, ge=0, le=100)
    # Users the flag is always on for, regardless of the rollout percentage.
    enabled_for: list[str] = Field(default_factory=list)
    # Users the flag is always off for. Takes precedence over enabled_for.
    disabled_for: list[str] = Field(default_factory=list)


class FlagCreate(FlagBase):
    key: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{1,63}$")


class FlagUpdate(FlagBase):
    pass


class Flag(FlagBase):
    key: str


class Evaluation(BaseModel):
    key: str
    user_id: str | None
    enabled: bool
    reason: str
