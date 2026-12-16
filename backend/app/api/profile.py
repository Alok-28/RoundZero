from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, text

from app.core.auth import current_user_id
from app.core.config import get_settings

router = APIRouter(prefix="/profile", tags=["profile"])


class Profile(BaseModel):
    id: UUID
    display_name: str | None = None
    target_role: str | None = None


class ProfileUpdate(BaseModel):
    display_name: str | None = Field(default=None, max_length=120)
    target_role: str | None = Field(default=None, max_length=160)


@router.get("", response_model=Profile)
def get_profile(user_id: UUID = Depends(current_user_id)) -> Profile:
    engine = create_engine(get_settings().database_url)
    try:
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO profiles (id) VALUES (:id) ON CONFLICT (id) DO NOTHING"), {"id": user_id})
            row = connection.execute(
                text("SELECT id, display_name, target_role FROM profiles WHERE id = :id"),
                {"id": user_id},
            ).mappings().one()
            return Profile.model_validate(dict(row))
    finally:
        engine.dispose()


@router.patch("", response_model=Profile)
def update_profile(payload: ProfileUpdate, user_id: UUID = Depends(current_user_id)) -> Profile:
    engine = create_engine(get_settings().database_url)
    try:
        with engine.begin() as connection:
            row = connection.execute(
                text("""INSERT INTO profiles (id, display_name, target_role)
                    VALUES (:id, :display_name, :target_role)
                    ON CONFLICT (id) DO UPDATE SET
                      display_name = EXCLUDED.display_name,
                      target_role = EXCLUDED.target_role
                    RETURNING id, display_name, target_role"""),
                {"id": user_id, **payload.model_dump()},
            ).mappings().one()
            return Profile.model_validate(dict(row))
    finally:
        engine.dispose()
