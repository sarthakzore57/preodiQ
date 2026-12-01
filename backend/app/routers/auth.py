from fastapi import APIRouter, Depends, HTTPException, status
from ..auth import create_access_token, ensure_demo_admin_user, get_current_admin, verify_password
from ..database import get_sync_db
from ..models.user import LoginRequest, TokenResponse, UserOut

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest):
    ensure_demo_admin_user()
    db = get_sync_db()
    user = db.users.find_one({"email": payload.email})
    if not user or not verify_password(payload.password, user.get("hashed_password", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.get("is_active", True):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

    uid = str(user["_id"])
    token = create_access_token({"sub": uid, "email": user["email"], "role": user.get("role", "admin")})
    return TokenResponse(
        access_token=token,
        user=UserOut(
            id=uid,
            email=user["email"],
            full_name=user.get("full_name", "Administrator"),
            role=user.get("role", "admin"),
            is_active=user.get("is_active", True),
            created_at=user.get("created_at"),
        ),
    )


@router.get("/me", response_model=UserOut)
def get_me(current_admin: dict = Depends(get_current_admin)):
    return UserOut(**current_admin)


@router.post("/logout")
def logout(current_admin: dict = Depends(get_current_admin)):
    return {"message": "Logged out successfully"}
