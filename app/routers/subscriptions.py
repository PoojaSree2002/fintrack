from datetime import datetime, date, timedelta
import calendar
from typing import Optional
from fastapi import APIRouter, Request, Depends, Form, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User, Subscription, Category, Transaction
from app.auth import get_current_user

router = APIRouter()
templates = Jinja2Templates(directory="templates")


def compute_next_due(due_day: int, billing_cycle: str = "monthly"):
    """
    Computes next occurrence date and days remaining from today.
    """
    today = date.today()
    # Clamp day to max days in current month
    max_days_current = calendar.monthrange(today.year, today.month)[1]
    clamped_day = min(due_day, max_days_current)

    current_month_due = date(today.year, today.month, clamped_day)

    if current_month_due >= today:
        next_due = current_month_due
    else:
        # Move to next month
        if today.month == 12:
            next_year = today.year + 1
            next_month = 1
        else:
            next_year = today.year
            next_month = today.month + 1
        max_days_next = calendar.monthrange(next_year, next_month)[1]
        next_due = date(next_year, next_month, min(due_day, max_days_next))

    days_until = (next_due - today).days

    if days_until == 0:
        urgency = "danger"
        status_text = "Due Today"
    elif days_until == 1:
        urgency = "danger"
        status_text = "Due Tomorrow"
    elif days_until <= 7:
        urgency = "warning"
        status_text = f"Due in {days_until} days"
    else:
        urgency = "normal"
        status_text = next_due.strftime("%b %d")

    return next_due.strftime("%Y-%m-%d"), days_until, urgency, status_text


@router.get("/subscriptions", response_class=HTMLResponse)
def subscriptions_view(
    request: Request,
    msg: Optional[str] = None,
    error: Optional[str] = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    subscriptions = db.query(Subscription).filter(
        Subscription.user_id == user.id
    ).order_by(Subscription.is_active.desc(), Subscription.due_day.asc()).all()

    categories = db.query(Category).filter(
        (Category.user_id == user.id) | (Category.user_id.is_(None)),
        Category.type == "expense"
    ).all()

    sub_list = []
    total_monthly = 0.0
    active_count = 0

    for s in subscriptions:
        monthly_cost = s.amount if s.billing_cycle == "monthly" else round(s.amount / 12, 2)
        if s.is_active:
            total_monthly += monthly_cost
            active_count += 1

        next_due_str, days_until, urgency, status_text = compute_next_due(s.due_day, s.billing_cycle)

        sub_list.append({
            "id": s.id,
            "name": s.name,
            "amount": s.amount,
            "monthly_cost": monthly_cost,
            "billing_cycle": s.billing_cycle,
            "due_day": s.due_day,
            "payment_method": s.payment_method,
            "is_active": s.is_active,
            "category": s.category,
            "category_id": s.category_id,
            "next_due": next_due_str,
            "days_until": days_until,
            "urgency": urgency,
            "status_text": status_text
        })

    # Sort active subscriptions by closest due date
    sub_list.sort(key=lambda x: (not x["is_active"], x["days_until"]))

    total_yearly = round(total_monthly * 12, 2)

    return templates.TemplateResponse(request=request, name="subscriptions.html", context={
        "request": request,
        "user": user,
        "currency": user.currency,
        "subscriptions": sub_list,
        "categories": categories,
        "total_monthly": round(total_monthly, 2),
        "total_yearly": total_yearly,
        "active_count": active_count,
        "msg": msg,
        "error": error,
        "active_page": "subscriptions"
    })


@router.post("/subscriptions/add")
def add_subscription(
    name: str = Form(...),
    amount: float = Form(...),
    category_id: int = Form(...),
    billing_cycle: str = Form("monthly"),
    due_day: int = Form(1),
    payment_method: str = Form("Card"),
    redirect_to: str = Form("/subscriptions"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    if amount <= 0:
        return RedirectResponse(
            url=f"{redirect_to}?error=Amount+must+be+greater+than+0",
            status_code=status.HTTP_302_FOUND
        )

    if due_day < 1 or due_day > 31:
        due_day = 1

    new_sub = Subscription(
        user_id=user.id,
        category_id=category_id,
        name=name.strip(),
        amount=round(amount, 2),
        billing_cycle=billing_cycle,
        due_day=due_day,
        payment_method=payment_method,
        is_active=True
    )
    db.add(new_sub)
    db.commit()

    return RedirectResponse(
        url=f"{redirect_to}?msg=Subscription+added+successfully!",
        status_code=status.HTTP_302_FOUND
    )


@router.post("/subscriptions/{sub_id}/edit")
def edit_subscription(
    sub_id: int,
    name: str = Form(...),
    amount: float = Form(...),
    category_id: int = Form(...),
    billing_cycle: str = Form("monthly"),
    due_day: int = Form(1),
    payment_method: str = Form("Card"),
    redirect_to: str = Form("/subscriptions"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    sub = db.query(Subscription).filter(
        Subscription.id == sub_id,
        Subscription.user_id == user.id
    ).first()

    if not sub:
        return RedirectResponse(
            url=f"{redirect_to}?error=Subscription+not+found",
            status_code=status.HTTP_302_FOUND
        )

    if amount <= 0:
        return RedirectResponse(
            url=f"{redirect_to}?error=Amount+must+be+greater+than+0",
            status_code=status.HTTP_302_FOUND
        )

    sub.name = name.strip()
    sub.amount = round(amount, 2)
    sub.category_id = category_id
    sub.billing_cycle = billing_cycle
    sub.due_day = max(1, min(31, due_day))
    sub.payment_method = payment_method

    db.commit()

    return RedirectResponse(
        url=f"{redirect_to}?msg=Subscription+updated+successfully!",
        status_code=status.HTTP_302_FOUND
    )


@router.post("/subscriptions/{sub_id}/delete")
def delete_subscription(
    sub_id: int,
    redirect_to: str = Form("/subscriptions"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    sub = db.query(Subscription).filter(
        Subscription.id == sub_id,
        Subscription.user_id == user.id
    ).first()

    if sub:
        db.delete(sub)
        db.commit()

    return RedirectResponse(
        url=f"{redirect_to}?msg=Subscription+removed",
        status_code=status.HTTP_302_FOUND
    )


@router.post("/subscriptions/{sub_id}/toggle")
def toggle_subscription(
    sub_id: int,
    redirect_to: str = Form("/subscriptions"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    sub = db.query(Subscription).filter(
        Subscription.id == sub_id,
        Subscription.user_id == user.id
    ).first()

    if sub:
        sub.is_active = not sub.is_active
        db.commit()

    return RedirectResponse(
        url=f"{redirect_to}?msg=Status+updated",
        status_code=status.HTTP_302_FOUND
    )


@router.post("/subscriptions/{sub_id}/log-payment")
def log_subscription_payment(
    sub_id: int,
    redirect_to: str = Form("/subscriptions"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    """
    1-Click: Logs a payment for this subscription directly into the transactions table!
    """
    sub = db.query(Subscription).filter(
        Subscription.id == sub_id,
        Subscription.user_id == user.id
    ).first()

    if not sub:
        return RedirectResponse(
            url=f"{redirect_to}?error=Subscription+not+found",
            status_code=status.HTTP_302_FOUND
        )

    today_str = datetime.now().strftime("%Y-%m-%d")

    tx = Transaction(
        user_id=user.id,
        category_id=sub.category_id,
        type="expense",
        amount=sub.amount,
        date=today_str,
        description=f"{sub.name} (Recurring Payment)",
        payment_method=sub.payment_method
    )
    db.add(tx)
    db.commit()

    return RedirectResponse(
        url=f"{redirect_to}?msg=Logged+payment+for+{sub.name}+to+ledger!",
        status_code=status.HTTP_302_FOUND
    )

