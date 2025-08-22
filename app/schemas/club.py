from pydantic import BaseModel

class ClubBase(BaseModel):
    name: str
    description: str | None = None

class ClubCreate(ClubBase):
    pass

class ClubUpdate(BaseModel):
    name: str | None = None
    description: str | None = None

class ClubResponse(ClubBase):
    id: int
    owner_id: int

    class Config:
        orm_mode = True


class MemberResponse(BaseModel):
    id: int
    email: str
    full_name: str | None

    class Config:
        orm_mode = True