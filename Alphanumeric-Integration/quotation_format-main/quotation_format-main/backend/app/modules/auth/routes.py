from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.security import CurrentUser, require_pingo_page_user
from app.db.session import get_db
from app.modules.users.models import User

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.get("/pingo-page", status_code=204, dependencies=[Depends(require_pingo_page_user)])
def pingo_page():
    return None

@router.get("/me")
def me(clerk_user_id: CurrentUser, db: Session = Depends(get_db)):
    user = db.execute(select(User).where(User.clerk_user_id == clerk_user_id)).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=403, detail="User not registered in the application")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account disabled")
    return {"authenticated": True, "user": {
        "id": user.id, "clerk_user_id": user.clerk_user_id,
        "email": user.email, "full_name": user.full_name,
        "role": user.role, "is_active": user.is_active,
    }}
