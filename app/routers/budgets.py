from datetime import datetime
from collections import defaultdict
from typing import Optional
from fastapi import APIRouter, Request, Depends, Form, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User, Budget, Category, Transaction
from app.auth import get_current_user

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/budgets", response_class=HTMLResponse)
def budgets_view(
    request: Request,
    month: Optional[str] = None,
    msg: Optional[str] = None,
    error: Optional[str] = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    current_month_str = month if month else datetime.now().strftime("%Y-%m")

    # Get user budgets for selected month
    budgets = db.query(Budget).filter(
        Budget.user_id == user.id,
        Budget.month_year == current_month_str
    ).all()

    # Get transactions for selected month
    month_txs = db.query(Transaction).filter(
        Transaction.user_id == user.id,
        Transaction.date.startswith(current_month_str),
        Transaction.type == "expense"
    ).all()

    category_spent = defaultdict(float)
    for t in month_txs:
        category_spent[t.category_id] += t.amount

    # Build rich budget stats
    total_budgeted = sum(b.monthly_limit for b in budgets)
    total_spent_budgeted = 0.0

    budget_list = []
    budgeted_category_ids = set()

    for b in budgets:
        spent = category_spent.get(b.category_id, 0.0)
        total_spent_budgeted += spent
        pct = round((spent / b.monthly_limit * 100), 1) if b.monthly_limit > 0 else 0

        status_class = "normal"
        if pct >= 100:
            status_class = "danger"
        elif pct >= 80:
            status_class = "warning"

        budget_list.append({
            "id": b.id,
            "category_id": b.category_id,
            "category_name": b.category.name,
            "category_icon": b.category.icon,
            "category_color": b.category.color,
            "monthly_limit": b.monthly_limit,
            "spent": round(spent, 2),
            "remaining": round(max(0.0, b.monthly_limit - spent), 2),
            "percentage": min(100, pct),
            "raw_percentage": pct,
            "status_class": status_class
        })
        budgeted_category_ids.add(b.category_id)

    # Get expense categories available to add new budget
    all_expense_categories = db.query(Category).filter(
        (Category.user_id == user.id) | (Category.user_id.is_(None)),
        Category.type == "expense"
    ).all()

    overall_pct = round((total_spent_budgeted / total_budgeted * 100), 1) if total_budgeted > 0 else 0

    return templates.TemplateResponse(request=request, name="budgets.html", context={
        "request": request,
        "user": user,
        "currency": user.currency,
        "budgets": budget_list,
        "total_budgeted": round(total_budgeted, 2),
        "total_spent_budgeted": round(total_spent_budgeted, 2),
        "overall_remaining": round(max(0.0, total_budgeted - total_spent_budgeted), 2),
        "overall_percentage": min(100, overall_pct),
        "current_month_str": current_month_str,
        "available_categories": all_expense_categories,
        "msg": msg,
        "error": error,
        "active_page": "budgets"
    })


@router.post("/budgets/set")
def set_budget(
    category_id: int = Form(...),
    monthly_limit: float = Form(...),
    month_year: str = Form(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    if monthly_limit <= 0:
        return RedirectResponse(
            url=f"/budgets?month={month_year}&error=Budget+limit+must+be+greater+than+0",
            status_code=status.HTTP_302_FOUND
        )

    # Check if budget for category & month already exists
    existing = db.query(Budget).filter(
        Budget.user_id == user.id,
        Budget.category_id == category_id,
        Budget.month_year == month_year
    ).first()

    if existing:
        existing.monthly_limit = round(monthly_limit, 2)
    else:
        new_b = Budget(
            user_id=user.id,
            category_id=category_id,
            monthly_limit=round(monthly_limit, 2),
            month_year=month_year
        )
        db.add(new_b)

    db.commit()
    return RedirectResponse(
        url=f"/budgets?month={month_year}&msg=Budget+updated+successfully!",
        status_code=status.HTTP_302_FOUND
    )


@router.post("/budgets/{budget_id}/delete")
def delete_budget(
    budget_id: int,
    month_year: str = Form(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    b = db.query(Budget).filter(
        Budget.id == budget_id,
        Budget.user_id == user.id
    ).first()

    if b:
        db.delete(b)
        db.commit()

    return RedirectResponse(
        url=f"/budgets?month={month_year}&msg=Budget+removed",
        status_code=status.HTTP_302_FOUND
    )
