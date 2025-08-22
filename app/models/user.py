from sqlalchemy import Column, Integer, String, Boolean
from app.db import Base
from sqlalchemy.orm import relationship


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    full_name = Column(String, nullable=True)
    clubs = relationship("Club", back_populates="owner")
    memberships = relationship("ClubMember", back_populates="user")