from datetime import datetime, date
from typing import Optional
import math
from fastapi import APIRouter, Request, Depends, Form, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, SavingsGoal, Transaction, Category
from app.auth import get_current_user

router = APIRouter()
templates = Jinja2Templates(directory="templates")


def compute_goal_plan(target_date_str: Optional[str], remaining: float):
    """
    Computes time remaining and required monthly contribution to reach target.
    """
    if not target_date_str or remaining <= 0:
        return None, None, None

    try:
        t_date = datetime.strptime(target_date_str, "%Y-%m-%d").date()
        today = date.today()
        days_left = (t_date - today).days

        if days_left <= 0:
            return "Target date passed", 0, round(remaining, 2)

        # Approximate months remaining (at least 1)
        months_left = max(1, math.ceil(days_left / 30.4))
        monthly_needed = round(remaining / months_left, 2)
        days_label = f"{days_left} days left" if days_left < 60 else f"{months_left} months left"
        return days_label, months_left, monthly_needed
    except Exception:
        return None, None, None


@router.get("/goals", response_class=HTMLResponse)
def goals_view(
    request: Request,
    msg: Optional[str] = None,
    error: Optional[str] = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    goals = db.query(SavingsGoal).filter(
        SavingsGoal.user_id == user.id
    ).order_by(SavingsGoal.is_completed.asc(), SavingsGoal.id.desc()).all()

    goal_list = []
    total_target = 0.0
    total_saved = 0.0
    completed_count = 0

    for g in goals:
        total_target += g.target_amount
        total_saved += g.current_amount

        pct = round((g.current_amount / g.target_amount * 100), 1) if g.target_amount > 0 else 0
        is_reached = g.current_amount >= g.target_amount or g.is_completed
        if is_reached:
            completed_count += 1

        remaining = max(0.0, g.target_amount - g.current_amount)
        time_left_str, months_left, monthly_needed = compute_goal_plan(g.target_date, remaining)

        goal_list.append({
            "id": g.id,
            "name": g.name,
            "target_amount": g.target_amount,
            "current_amount": g.current_amount,
            "target_date": g.target_date,
            "category_name": g.category_name,
            "icon": g.icon or "🎯",
            "color": g.color or "#10b981",
            "is_completed": is_reached,
            "percentage": min(100.0, pct),
            "raw_percentage": pct,
            "remaining": remaining,
            "time_left_str": time_left_str,
            "monthly_needed": monthly_needed
        })

    overall_pct = round((total_saved / total_target * 100), 1) if total_target > 0 else 0
    active_count = len(goals) - completed_count

    return templates.TemplateResponse(request=request, name="goals.html", context={
        "request": request,
        "user": user,
        "currency": user.currency,
        "goals": goal_list,
        "total_target": round(total_target, 2),
        "total_saved": round(total_saved, 2),
        "total_remaining": round(max(0.0, total_target - total_saved), 2),
        "overall_percentage": min(100.0, overall_pct),
        "raw_overall_percentage": overall_pct,
        "completed_count": completed_count,
        "active_count": active_count,
        "msg": msg,
        "error": error,
        "active_page": "goals"
    })


@router.post("/goals/add")
def add_goal(
    name: str = Form(...),
    target_amount: float = Form(...),
    current_amount: float = Form(0.0),
    target_date: Optional[str] = Form(None),
    category_name: str = Form("Savings"),
    icon: str = Form("🎯"),
    color: str = Form("#10b981"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    clean_name = name.strip()
    if not clean_name:
        return RedirectResponse(url="/goals?error=Goal+name+cannot+be+empty", status_code=status.HTTP_302_FOUND)

    if target_amount <= 0:
        return RedirectResponse(url="/goals?error=Target+amount+must+be+greater+than+0", status_code=status.HTTP_302_FOUND)

    init_saved = max(0.0, current_amount)
    is_done = init_saved >= target_amount

    new_goal = SavingsGoal(
        user_id=user.id,
        name=clean_name,
        target_amount=round(target_amount, 2),
        current_amount=round(init_saved, 2),
        target_date=target_date.strip() if target_date and target_date.strip() else None,
        category_name=category_name.strip() or "Savings",
        icon=icon.strip() or "🎯",
        color=color.strip() or "#10b981",
        is_completed=is_done
    )
    db.add(new_goal)
    db.commit()

    return RedirectResponse(
        url=f"/goals?msg=Savings+goal+'{clean_name}'+created+successfully!",
        status_code=status.HTTP_302_FOUND
    )


@router.post("/goals/{goal_id}/deposit")
def deposit_goal(
    goal_id: int,
    amount: float = Form(...),
    log_transaction: Optional[str] = Form(None),
    redirect_to: str = Form("/goals"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    goal = db.query(SavingsGoal).filter(
        SavingsGoal.id == goal_id,
        SavingsGoal.user_id == user.id
    ).first()

    if not goal:
        return RedirectResponse(url=f"{redirect_to}?error=Goal+not+found", status_code=status.HTTP_302_FOUND)

    if amount <= 0:
        return RedirectResponse(url=f"{redirect_to}?error=Deposit+amount+must+be+greater+than+0", status_code=status.HTTP_302_FOUND)

    goal.current_amount = round(goal.current_amount + amount, 2)
    if goal.current_amount >= goal.target_amount:
        goal.is_completed = True

    # Optionally log as an expense/savings transfer in transaction ledger
    if log_transaction:
        today_str = date.today().strftime("%Y-%m-%d")
        # Try finding a 'Subscriptions' or 'Other Expense' category
        cat = db.query(Category).filter(
            (Category.user_id == user.id) | (Category.user_id.is_(None)),
            Category.type == "expense"
        ).first()

        if cat:
            tx = Transaction(
                user_id=user.id,
                category_id=cat.id,
                type="expense",
                amount=amount,
                date=today_str,
                description=f"Savings Deposit: {goal.name}",
                payment_method="Bank Transfer"
            )
            db.add(tx)

    db.commit()
    celebrate = "+🎉+Goal+Achieved!" if goal.is_completed else ""
    return RedirectResponse(
        url=f"{redirect_to}?msg=Deposited+{user.currency}{amount:,.2f}+to+{goal.name}{celebrate}!",
        status_code=status.HTTP_302_FOUND
    )


@router.post("/goals/{goal_id}/withdraw")
def withdraw_goal(
    goal_id: int,
    amount: float = Form(...),
    redirect_to: str = Form("/goals"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    goal = db.query(SavingsGoal).filter(
        SavingsGoal.id == goal_id,
        SavingsGoal.user_id == user.id
    ).first()

    if not goal:
        return RedirectResponse(url=f"{redirect_to}?error=Goal+not+found", status_code=status.HTTP_302_FOUND)

    if amount <= 0:
        return RedirectResponse(url=f"{redirect_to}?error=Withdrawal+amount+must+be+greater+than+0", status_code=status.HTTP_302_FOUND)

    goal.current_amount = round(max(0.0, goal.current_amount - amount), 2)
    if goal.current_amount < goal.target_amount:
        goal.is_completed = False

    db.commit()
    return RedirectResponse(
        url=f"{redirect_to}?msg=Withdrew+{user.currency}{amount:,.2f}+from+{goal.name}!",
        status_code=status.HTTP_302_FOUND
    )


@router.post("/goals/{goal_id}/edit")
def edit_goal(
    goal_id: int,
    name: str = Form(...),
    target_amount: float = Form(...),
    target_date: Optional[str] = Form(None),
    category_name: str = Form("Savings"),
    icon: str = Form("🎯"),
    color: str = Form("#10b981"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    goal = db.query(SavingsGoal).filter(
        SavingsGoal.id == goal_id,
        SavingsGoal.user_id == user.id
    ).first()

    if not goal:
        return RedirectResponse(url="/goals?error=Goal+not+found", status_code=status.HTTP_302_FOUND)

    clean_name = name.strip()
    if not clean_name:
        return RedirectResponse(url="/goals?error=Goal+name+cannot+be+empty", status_code=status.HTTP_302_FOUND)

    if target_amount <= 0:
        return RedirectResponse(url="/goals?error=Target+amount+must+be+greater+than+0", status_code=status.HTTP_302_FOUND)

    goal.name = clean_name
    goal.target_amount = round(target_amount, 2)
    goal.target_date = target_date.strip() if target_date and target_date.strip() else None
    goal.category_name = category_name.strip() or "Savings"
    goal.icon = icon.strip() or "🎯"
    goal.color = color.strip() or "#10b981"
    goal.is_completed = goal.current_amount >= goal.target_amount

    db.commit()
    return RedirectResponse(url=f"/goals?msg=Goal+'{clean_name}'+updated+successfully!", status_code=status.HTTP_302_FOUND)


@router.post("/goals/{goal_id}/delete")
def delete_goal(
    goal_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    goal = db.query(SavingsGoal).filter(
        SavingsGoal.id == goal_id,
        SavingsGoal.user_id == user.id
    ).first()

    if goal:
        name = goal.name
        db.delete(goal)
        db.commit()
        return RedirectResponse(url=f"/goals?msg=Goal+'{name}'+deleted!", status_code=status.HTTP_302_FOUND)

    return RedirectResponse(url="/goals?error=Goal+not+found", status_code=status.HTTP_302_FOUND)

