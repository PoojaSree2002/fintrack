from datetime import datetime
from collections import defaultdict
from fastapi import APIRouter, Request, Depends, status, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User, Transaction, Category, Budget, Subscription, SavingsGoal
from app.routers.subscriptions import compute_next_due
from app.auth import get_current_user_optional, get_current_user

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/", response_class=HTMLResponse)
def index_redirect(request: Request, db: Session = Depends(get_db)):
    user = get_current_user_optional(request, db)
    if user:
        return RedirectResponse(url="/dashboard", status_code=status.HTTP_302_FOUND)
    return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard_view(
    request: Request,
    welcome: int = 0,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    now = datetime.now()
    current_month_str = now.strftime("%Y-%m")
    current_month_name = now.strftime("%B %Y")

    # Fetch all user transactions
    all_txs = db.query(Transaction).filter(Transaction.user_id == user.id).all()

    # All-time calculations
    total_income_all = sum(t.amount for t in all_txs if t.type == "income")
    total_expense_all = sum(t.amount for t in all_txs if t.type == "expense")
    net_balance = total_income_all - total_expense_all

    # Current month transactions
    month_txs = [t for t in all_txs if t.date.startswith(current_month_str)]
    month_income = sum(t.amount for t in month_txs if t.type == "income")
    month_expense = sum(t.amount for t in month_txs if t.type == "expense")
    month_savings = month_income - month_expense
    savings_rate = round((month_savings / month_income * 100), 1) if month_income > 0 else 0

    # Expense Category breakdown for Chart.js
    category_totals = defaultdict(float)
    for t in month_txs:
        if t.type == "expense" and t.category:
            category_totals[t.category.name] += t.amount

    chart_labels = list(category_totals.keys())
    chart_values = [round(v, 2) for v in category_totals.values()]

    # Colors for charts
    categories = db.query(Category).filter(
        (Category.user_id == user.id) | (Category.user_id.is_(None))
    ).all()
    color_map = {c.name: c.color for c in categories}
    chart_colors = [color_map.get(name, "#6366f1") for name in chart_labels]

    # Recent transactions (top 6 latest)
    recent_transactions = sorted(all_txs, key=lambda x: (x.date, x.created_at), reverse=True)[:6]

    # Monthly Budgets status
    budgets = db.query(Budget).filter(
        Budget.user_id == user.id,
        Budget.month_year == current_month_str
    ).all()

    budget_cards = []
    budget_alerts = []
    for b in budgets:
        spent = category_totals.get(b.category.name, 0.0)
        pct = round((spent / b.monthly_limit * 100), 1) if b.monthly_limit > 0 else 0
        status_color = "success"
        if pct >= 100:
            status_color = "danger"
            budget_alerts.append(f"Over budget in {b.category.name} ({pct}% used)")
        elif pct >= 80:
            status_color = "warning"
            budget_alerts.append(f"Approaching limit in {b.category.name} ({pct}% used)")

        budget_cards.append({
            "category_name": b.category.name,
            "category_icon": b.category.icon,
            "category_color": b.category.color,
            "monthly_limit": b.monthly_limit,
            "spent": spent,
            "remaining": max(0.0, b.monthly_limit - spent),
            "percentage": min(100, pct),
            "raw_percentage": pct,
            "status_color": status_color
        })

    # Fetch active subscriptions & upcoming bills (next 14 days)
    subscriptions = db.query(Subscription).filter(
        Subscription.user_id == user.id,
        Subscription.is_active == True
    ).all()

    upcoming_bills = []
    monthly_commitments = 0.0

    for s in subscriptions:
        m_cost = s.amount if s.billing_cycle == "monthly" else round(s.amount / 12, 2)
        monthly_commitments += m_cost
        next_due_str, days_until, urgency, status_text = compute_next_due(s.due_day, s.billing_cycle)
        if days_until <= 14:
            upcoming_bills.append({
                "id": s.id,
                "name": s.name,
                "amount": s.amount,
                "billing_cycle": s.billing_cycle,
                "category": s.category,
                "days_until": days_until,
                "urgency": urgency,
                "status_text": status_text,
                "next_due": next_due_str
            })

    upcoming_bills.sort(key=lambda x: x["days_until"])

    # Fetch top savings goals
    raw_goals = db.query(SavingsGoal).filter(
        SavingsGoal.user_id == user.id
    ).order_by(SavingsGoal.is_completed.asc(), SavingsGoal.id.desc()).limit(4).all()

    savings_goals = []
    for g in raw_goals:
        pct = round((g.current_amount / g.target_amount * 100), 1) if g.target_amount > 0 else 0
        savings_goals.append({
            "id": g.id,
            "name": g.name,
            "icon": g.icon or "🎯",
            "color": g.color or "#10b981",
            "target_amount": g.target_amount,
            "current_amount": g.current_amount,
            "percentage": min(100.0, pct),
            "raw_percentage": pct,
            "remaining": max(0.0, g.target_amount - g.current_amount),
            "is_completed": g.is_completed or g.current_amount >= g.target_amount
        })

    return templates.TemplateResponse(request=request, name="dashboard.html", context={
        "request": request,
        "user": user,
        "currency": user.currency,
        "current_month_name": current_month_name,
        "net_balance": round(net_balance, 2),
        "month_income": round(month_income, 2),
        "month_expense": round(month_expense, 2),
        "month_savings": round(month_savings, 2),
        "savings_rate": savings_rate,
        "recent_transactions": recent_transactions,
        "categories": categories,
        "chart_labels": chart_labels,
        "chart_values": chart_values,
        "chart_colors": chart_colors,
        "budget_cards": budget_cards[:4],  # show top 4 on dashboard
        "budget_alerts": budget_alerts,
        "upcoming_bills": upcoming_bills[:5],
        "monthly_commitments": round(monthly_commitments, 2),
        "savings_goals": savings_goals,
        "welcome": welcome,
        "active_page": "dashboard"
    })


@router.post("/update-currency")
def update_currency(
    currency: str = Form(...),
    redirect_to: str = Form("/dashboard"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    valid_currencies = ["$", "₹", "€", "£", "¥", "C$", "A$"]
    if currency in valid_currencies:
        user.currency = currency
        db.commit()
    return RedirectResponse(url=redirect_to, status_code=status.HTTP_302_FOUND)

