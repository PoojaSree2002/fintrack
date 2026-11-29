from fastapi import APIRouter, Request, Depends, Form, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User
from app.auth import hash_password, verify_password, create_access_token, get_current_user_optional

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, msg: str = None, error: str = None, db: Session = Depends(get_db)):
    user = get_current_user_optional(request, db)
    if user:
        return RedirectResponse(url="/dashboard", status_code=status.HTTP_302_FOUND)
    return templates.TemplateResponse(request=request, name="login.html", context={
        "request": request,
        "msg": msg,
        "error": error
    })


@router.post("/login", response_class=HTMLResponse)
def login_post(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    email = email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(password, user.hashed_password):
        return templates.TemplateResponse(request=request, name="login.html", context={
            "request": request,
            "error": "Invalid email or password",
            "email": email
        })

    token = create_access_token({"sub": str(user.id), "email": user.email})
    response = RedirectResponse(url="/dashboard", status_code=status.HTTP_302_FOUND)
    response.set_cookie(
        key="access_token",
        value=f"Bearer {token}",
        httponly=True,
        max_age=60 * 60 * 24 * 7,
        samesite="lax"
    )
    return response


@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request, error: str = None, db: Session = Depends(get_db)):
    user = get_current_user_optional(request, db)
    if user:
        return RedirectResponse(url="/dashboard", status_code=status.HTTP_302_FOUND)
    return templates.TemplateResponse(request=request, name="register.html", context={
        "request": request,
        "error": error
    })


@router.post("/register", response_class=HTMLResponse)
def register_post(
    request: Request,
    full_name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    confirm_password: str = Form(...),
    currency: str = Form("$"),
    db: Session = Depends(get_db)
):
    email = email.strip().lower()
    full_name = full_name.strip()

    if password != confirm_password:
        return templates.TemplateResponse(request=request, name="register.html", context={
            "request": request,
            "error": "Passwords do not match",
            "full_name": full_name,
            "email": email,
            "currency": currency
        })

    if len(password) < 6:
        return templates.TemplateResponse(request=request, name="register.html", context={
            "request": request,
            "error": "Password must be at least 6 characters",
            "full_name": full_name,
            "email": email,
            "currency": currency
        })

    existing_user = db.query(User).filter(User.email == email).first()
    if existing_user:
        return templates.TemplateResponse(request=request, name="register.html", context={
            "request": request,
            "error": "An account with this email already exists",
            "full_name": full_name,
            "email": email,
            "currency": currency
        })

    new_user = User(
        full_name=full_name,
        email=email,
        hashed_password=hash_password(password),
        currency=currency
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    token = create_access_token({"sub": str(new_user.id), "email": new_user.email})
    response = RedirectResponse(url="/dashboard?welcome=1", status_code=status.HTTP_302_FOUND)
    response.set_cookie(
        key="access_token",
        value=f"Bearer {token}",
        httponly=True,
        max_age=60 * 60 * 24 * 7,
        samesite="lax"
    )
    return response


@router.get("/logout")
def logout():
    response = RedirectResponse(url="/login?msg=Successfully+logged+out", status_code=status.HTTP_302_FOUND)
    response.delete_cookie(key="access_token")
    return response
