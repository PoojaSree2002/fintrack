from datetime import datetime, timedelta
from collections import defaultdict
from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User, Transaction, Category
from app.auth import get_current_user

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/analytics", response_class=HTMLResponse)
def analytics_view(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    all_txs = db.query(Transaction).filter(Transaction.user_id == user.id).all()

    # Generate last 6 months list (chronological)
    today = datetime.now()
    months = []
    for i in range(5, -1, -1):
        # Approximate 30 days back
        d = today.replace(day=1) - timedelta(days=i * 28)
        month_key = d.strftime("%Y-%m")
        month_label = d.strftime("%b %Y")
        if (month_key, month_label) not in months:
            months.append((month_key, month_label))

    # Keep exactly 6 distinct months
    unique_months = []
    seen = set()
    for m_key, m_lbl in months:
        if m_key not in seen:
            unique_months.append((m_key, m_lbl))
            seen.add(m_key)
    unique_months = unique_months[-6:]

    trend_labels = [m[1] for m in unique_months]
    trend_income = []
    trend_expense = []

    for m_key, _ in unique_months:
        inc = sum(t.amount for t in all_txs if t.type == "income" and t.date.startswith(m_key))
        exp = sum(t.amount for t in all_txs if t.type == "expense" and t.date.startswith(m_key))
        trend_income.append(round(inc, 2))
        trend_expense.append(round(exp, 2))

    # Top spending categories all-time / current month
    current_month_key = today.strftime("%Y-%m")
    month_expense_txs = [t for t in all_txs if t.type == "expense" and t.date.startswith(current_month_key)]
    total_month_expense = sum(t.amount for t in month_expense_txs)

    category_spent = defaultdict(float)
    for t in month_expense_txs:
        if t.category:
            category_spent[t.category.name] += t.amount

    sorted_categories = sorted(category_spent.items(), key=lambda x: x[1], reverse=True)
    top_categories = []
    for name, amt in sorted_categories:
        pct = round((amt / total_month_expense * 100), 1) if total_month_expense > 0 else 0
        top_categories.append({"name": name, "amount": round(amt, 2), "percentage": pct})

    # AI / Smart Financial Advice generation
    advice_items = []
    curr_inc = sum(t.amount for t in all_txs if t.type == "income" and t.date.startswith(current_month_key))
    curr_exp = total_month_expense
    savings_rate = round(((curr_inc - curr_exp) / curr_inc * 100), 1) if curr_inc > 0 else 0

    if curr_inc == 0 and curr_exp == 0:
        advice_items.append({
            "type": "info",
            "title": "Welcome to Your Financial Journey",
            "body": "Start logging your income and daily expenses to unlock intelligent budgeting insights and personalized spending trends."
        })
    else:
        if savings_rate >= 30:
            advice_items.append({
                "type": "success",
                "title": "Superb Savings Rate (Over 30%)",
                "body": f"Your current savings rate is {savings_rate}%. You are in an excellent position to build an emergency fund or allocate extra savings into investments."
            })
        elif savings_rate >= 10:
            advice_items.append({
                "type": "info",
                "title": "Healthy Financial Habit",
                "body": f"Your current savings rate is {savings_rate}%. Aim to incrementally increase this toward 20% by monitoring non-essential discretionary purchases."
            })
        elif savings_rate >= 0:
            advice_items.append({
                "type": "warning",
                "title": "Tight Budget Alert (<10% Savings)",
                "body": "Your expenses are consuming most of your income. Consider setting strict monthly limits on dining out, shopping, or discretionary entertainment."
            })
        else:
            advice_items.append({
                "type": "danger",
                "title": "Deficit Spending Warning",
                "body": "Your expenses currently exceed your recorded income for this month. Review your recent transactions to avoid debt and balance your cash flow."
            })

        if top_categories:
            top_cat = top_categories[0]
            if top_cat["percentage"] > 40:
                advice_items.append({
                    "type": "warning",
                    "title": f"High Concentration in {top_cat['name']}",
                    "body": f"{top_cat['name']} accounts for {top_cat['percentage']}% of your monthly expenses ({user.currency}{top_cat['amount']}). Consider setting a dedicated category budget."
                })

        advice_items.append({
            "type": "tip",
            "title": "The 50/30/20 Guideline",
            "body": "A popular balanced framework: 50% for Needs (Rent, Utilities, Food), 30% for Wants (Entertainment, Dining), and 20% for Savings and Debt Repayment."
        })

    return templates.TemplateResponse(request=request, name="analytics.html", context={
        "request": request,
        "user": user,
        "currency": user.currency,
        "trend_labels": trend_labels,
        "trend_income": trend_income,
        "trend_expense": trend_expense,
        "top_categories": top_categories[:5],
        "total_month_expense": round(total_month_expense, 2),
        "savings_rate": savings_rate,
        "advice_items": advice_items,
        "active_page": "analytics"
    })
