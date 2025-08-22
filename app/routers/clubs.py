from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db import get_db
from app.models.club import Club
from app.models.club_member import ClubMember
from app.schemas.club import ClubCreate, ClubResponse
from app.utils.deps import get_current_user
from app.models.user import User
from app.schemas.club import ClubCreate, ClubResponse, ClubUpdate, MemberResponse
from sqlalchemy.orm import joinedload


router = APIRouter(prefix="/clubs", tags=["Clubs"])

@router.post("/", response_model=ClubResponse)
def create_club(club: ClubCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    existing = db.query(Club).filter(Club.name == club.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="Club already exists")

    new_club = Club(name=club.name, description=club.description, owner_id=current_user.id)
    db.add(new_club)
    db.commit()
    db.refresh(new_club)

    # auto-join owner as member
    membership = ClubMember(user_id=current_user.id, club_id=new_club.id)
    db.add(membership)
    db.commit()

    return new_club

@router.get("/", response_model=list[ClubResponse])
def list_clubs(db: Session = Depends(get_db)):
    return db.query(Club).all()

@router.post("/{club_id}/join")
def join_club(club_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    club = db.query(Club).filter(Club.id == club_id).first()
    if not club:
        raise HTTPException(status_code=404, detail="Club not found")

    already_member = db.query(ClubMember).filter(
        ClubMember.club_id == club_id, ClubMember.user_id == current_user.id
    ).first()
    if already_member:
        raise HTTPException(status_code=400, detail="Already a member")

    membership = ClubMember(user_id=current_user.id, club_id=club_id)
    db.add(membership)
    db.commit()
    return {"message": f"Joined club {club.name} successfully"}


# --- List members of a club ---
@router.get("/{club_id}/members", response_model=list[MemberResponse])
def list_members(club_id: int, db: Session = Depends(get_db)):
    club = db.query(Club).options(joinedload(Club.members).joinedload(ClubMember.user)).filter(Club.id == club_id).first()
    if not club:
        raise HTTPException(status_code=404, detail="Club not found")
    
    return [m.user for m in club.members]

# --- Leave a club ---
@router.post("/{club_id}/leave")
def leave_club(club_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    membership = db.query(ClubMember).filter(
        ClubMember.club_id == club_id, ClubMember.user_id == current_user.id
    ).first()
    if not membership:
        raise HTTPException(status_code=400, detail="You are not a member of this club")

    db.delete(membership)
    db.commit()
    return {"message": "Left the club successfully"}

# --- Update club (owner only) ---
@router.put("/{club_id}", response_model=ClubResponse)
def update_club(
    club_id: int,
    update: ClubUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    club = db.query(Club).filter(Club.id == club_id).first()
    if not club:
        raise HTTPException(status_code=404, detail="Club not found")
    if club.owner_id != current_user.id:  
        raise HTTPException(status_code=403, detail="Not authorized")

    if update.name:
        club.name = update.name
    if update.description:
        club.description = update.description

    db.commit()
    db.refresh(club)
    return club


# --- Delete club (owner only) ---
@router.delete("/{club_id}")
def delete_club(
    club_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    club = db.query(Club).filter(Club.id == club_id).first()
    if not club:
        raise HTTPException(status_code=404, detail="Club not found")
    if club.owner_id != current_user.id:   # ✅ FIXED
        raise HTTPException(status_code=403, detail="Not authorized")

    # delete memberships first
    db.query(ClubMember).filter(ClubMember.club_id == club_id).delete()
    db.delete(club)
    db.commit()
    return {"message": f"Club '{club.name}' deleted successfully"}

# --- Remove Member (owner only) ---

@router.delete("/{club_id}/members/{user_id}", response_model=dict)
def remove_member(
    club_id: int,
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    club = db.query(Club).filter(Club.id == club_id).first()
    if not club:
        raise HTTPException(status_code=404, detail="Club not found")

    # only owner or admins can remove
    membership_self = db.query(ClubMember).filter(
        ClubMember.club_id == club_id,
        ClubMember.user_id == current_user.id
    ).first()
    if not (club.owner_id == current_user.id or (membership_self and membership_self.role == "admin")):
        raise HTTPException(status_code=403, detail="Not authorized")

    membership = db.query(ClubMember).filter(
        ClubMember.club_id == club_id,
        ClubMember.user_id == user_id
    ).first()
    if not membership:
        raise HTTPException(status_code=404, detail="Member not found")

    # prevent removing owner
    if club.owner_id == user_id:
        raise HTTPException(status_code=400, detail="Cannot remove the club owner")

    db.delete(membership)
    db.commit()
    return {"message": "Member removed"}


# ---- Transfer Ownership (owner only) -----------
@router.post("/{club_id}/transfer/{new_owner_id}", response_model=ClubResponse)
def transfer_ownership(
    club_id: int,
    new_owner_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    club = db.query(Club).filter(Club.id == club_id).first()
    if not club:
        raise HTTPException(status_code=404, detail="Club not found")

    if club.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only owner can transfer ownership")

    # check if new owner is member
    membership = db.query(ClubMember).filter(
        ClubMember.club_id == club_id,
        ClubMember.user_id == new_owner_id
    ).first()
    if not membership:
        raise HTTPException(status_code=400, detail="New owner must be a club member")

    club.owner_id = new_owner_id
    db.commit()
    db.refresh(club)
    return club


#  ------ Promote/Demote member (Owner only) ----------

@router.post("/{club_id}/role/{user_id}", response_model=dict)
def change_role(
    club_id: int,
    user_id: int,
    role: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    club = db.query(Club).filter(Club.id == club_id).first()
    if not club:
        raise HTTPException(status_code=404, detail="Club not found")

    if club.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only owner can change roles")

    membership = db.query(ClubMember).filter(
        ClubMember.club_id == club_id,
        ClubMember.user_id == user_id
    ).first()
    if not membership:
        raise HTTPException(status_code=404, detail="Member not found")

    if role not in ["member", "admin"]:
        raise HTTPException(status_code=400, detail="Invalid role")

    membership.role = role
    db.commit()
    return {"message": f"Role updated to {role}"}
