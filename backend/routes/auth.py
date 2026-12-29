from datetime import datetime, timedelta
import secrets, time, threading
from fastapi import APIRouter, Depends, HTTPException, Response, Request
from sqlalchemy.orm import Session
from backend.config import settings
from backend.database import get_db
from backend.models import User, RefreshToken, PasswordResetToken, AuditLog
from backend.schemas import RegisterIn, LoginIn, PasswordResetRequest, PasswordResetIn
from backend.security import hash_password, verify_password, create_access_token, hash_token, decode_token, current_user
from backend.services.emailer import send_reset_email

router=APIRouter(prefix="/api/auth",tags=["Authentication"])
_attempts={}; _attempt_lock=threading.Lock()
def check_rate_limit(request:Request, bucket="login", limit=10, window=600):
    ip=request.client.host if request.client else "unknown"; key=f"{bucket}:{ip}"; now=time.monotonic()
    with _attempt_lock:
        recent=[t for t in _attempts.get(key,[]) if now-t<window]
        if len(recent)>=limit: raise HTTPException(429,"Too many attempts. Please wait and try again later.")
        recent.append(now); _attempts[key]=recent


def public_user(user): return {"id":user.id,"name":user.name,"email":user.email,"role":user.role}
def issue_session(user, db, response):
    raw=secrets.token_urlsafe(48); family=secrets.token_hex(16)
    db.add(RefreshToken(user_id=user.id,token_hash=hash_token(raw),family_id=family,expires_at=datetime.utcnow()+timedelta(days=settings.refresh_token_days)))
    db.commit()
    response.set_cookie("sc_refresh",raw,max_age=settings.refresh_token_days*86400,httponly=True,secure=settings.cookie_secure,samesite=settings.cookie_samesite,path="/api/auth")
    return {"access_token":create_access_token(user),"token_type":"bearer","user":public_user(user)}

@router.post("/register",status_code=201)
def register(data:RegisterIn,response:Response,db:Session=Depends(get_db)):
    if db.query(User).filter(User.email==data.email.lower()).first(): raise HTTPException(409,"Email already registered")
    if data.phone and db.query(User).filter(User.phone==data.phone).first(): raise HTTPException(409,"Phone already registered")
    user=User(name=data.name.strip(),email=data.email.lower(),phone=data.phone,password_hash=hash_password(data.password),role="customer")
    db.add(user); db.commit(); db.refresh(user)
    return issue_session(user,db,response)

@router.post("/login")
def login(data:LoginIn,response:Response,request:Request,db:Session=Depends(get_db)):
    check_rate_limit(request,"login",10,600)
    user=db.query(User).filter(User.email==data.email.lower()).first()
    if not user or not user.is_active or not verify_password(data.password,user.password_hash): raise HTTPException(401,"Incorrect email or password")
    return issue_session(user,db,response)

@router.post("/refresh")
def refresh(request:Request,response:Response,db:Session=Depends(get_db)):
    raw=request.cookies.get("sc_refresh")
    if not raw: raise HTTPException(401,"Refresh session missing")
    token_hash=hash_token(raw); row=db.query(RefreshToken).filter(RefreshToken.token_hash==token_hash).first()
    if not row:
        # A previously rotated token may indicate token theft; revoke its entire family.
        try:
            # Hash lookup by family is not possible for unknown token; fail closed.
            pass
        finally: raise HTTPException(401,"Refresh session invalid")
    if row.revoked_at or row.expires_at<datetime.utcnow():
        family=row.family_id
        db.query(RefreshToken).filter(RefreshToken.family_id==family).update({"revoked_at":datetime.utcnow()})
        db.commit(); raise HTTPException(401,"Refresh session expired or reused")
    user=db.get(User,row.user_id)
    if not user or not user.is_active: raise HTTPException(401,"Account unavailable")
    row.revoked_at=datetime.utcnow(); new_raw=secrets.token_urlsafe(48)
    db.add(RefreshToken(user_id=user.id,token_hash=hash_token(new_raw),family_id=row.family_id,expires_at=datetime.utcnow()+timedelta(days=settings.refresh_token_days)))
    db.commit()
    response.set_cookie("sc_refresh",new_raw,max_age=settings.refresh_token_days*86400,httponly=True,secure=settings.cookie_secure,samesite=settings.cookie_samesite,path="/api/auth")
    return {"access_token":create_access_token(user),"token_type":"bearer","user":public_user(user)}

@router.post("/logout")
def logout(request:Request,response:Response,db:Session=Depends(get_db)):
    raw=request.cookies.get("sc_refresh")
    if raw:
        row=db.query(RefreshToken).filter(RefreshToken.token_hash==hash_token(raw)).first()
        if row: row.revoked_at=datetime.utcnow(); db.commit()
    response.delete_cookie("sc_refresh",path="/api/auth")
    return {"message":"Signed out"}

@router.get("/me")
def me(user:User=Depends(current_user)): return public_user(user)

@router.post("/forgot-password")
def forgot_password(data:PasswordResetRequest,request:Request,db:Session=Depends(get_db)):
    check_rate_limit(request,"forgot",5,3600)
    user=db.query(User).filter(User.email==data.email.lower(),User.is_active==True).first()
    # Avoid account enumeration: same response whether account exists or not.
    if not user: return {"message":"If the account exists, reset instructions will be sent."}
    raw=secrets.token_urlsafe(40); db.add(PasswordResetToken(user_id=user.id,token_hash=hash_token(raw),expires_at=datetime.utcnow()+timedelta(minutes=20))); db.commit()
    sent=send_reset_email(user.email,raw)
    result={"message":"If the account exists, reset instructions will be sent."}
    if not sent and settings.smtp_host=="": result["development_reset_token"]=raw
    return result

@router.post("/reset-password")
def reset_password(data:PasswordResetIn,db:Session=Depends(get_db)):
    row=db.query(PasswordResetToken).filter(PasswordResetToken.token_hash==hash_token(data.token),PasswordResetToken.used_at.is_(None),PasswordResetToken.expires_at>datetime.utcnow()).first()
    if not row: raise HTTPException(400,"Reset token is invalid or expired")
    user=db.get(User,row.user_id); user.password_hash=hash_password(data.new_password); row.used_at=datetime.utcnow()
    db.query(RefreshToken).filter(RefreshToken.user_id==user.id,RefreshToken.revoked_at.is_(None)).update({"revoked_at":datetime.utcnow()})
    db.commit(); return {"message":"Password reset successfully. Please sign in again."}
