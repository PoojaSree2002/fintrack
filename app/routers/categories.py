from typing import Optional
from fastapi import APIRouter, Request, Depends, Form, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models import User, Category, Transaction, Budget, Subscription
from app.auth import get_current_user

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/categories", response_class=HTMLResponse)
def categories_view(
    request: Request,
    msg: Optional[str] = None,
    error: Optional[str] = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    # Fetch all accessible categories (system default + user custom)
    categories = db.query(Category).filter(
        (Category.user_id == user.id) | (Category.user_id.is_(None))
    ).order_by(Category.type.asc(), Category.name.asc()).all()

    # Pre-calculate transaction count and spending/income sum for this user per category
    tx_stats = db.query(
        Transaction.category_id,
        func.count(Transaction.id).label("count"),
        func.sum(Transaction.amount).label("total")
    ).filter(
        Transaction.user_id == user.id
    ).group_by(Transaction.category_id).all()

    stats_map = {row[0]: {"count": row[1], "total": float(row[2] or 0.0)} for row in tx_stats}

    expense_categories = []
    income_categories = []

    for cat in categories:
        st = stats_map.get(cat.id, {"count": 0, "total": 0.0})
        cat_data = {
            "id": cat.id,
            "name": cat.name,
            "type": cat.type,
            "icon": cat.icon or "🏷️",
            "color": cat.color or "#6366f1",
            "is_custom": cat.user_id is not None,
            "user_id": cat.user_id,
            "tx_count": st["count"],
            "total_amount": st["total"]
        }
        if cat.type == "expense":
            expense_categories.append(cat_data)
        else:
            income_categories.append(cat_data)

    total_categories = len(categories)
    custom_count = sum(1 for c in categories if c.user_id is not None)
    expense_count = len(expense_categories)
    income_count = len(income_categories)

    return templates.TemplateResponse(request=request, name="categories.html", context={
        "request": request,
        "user": user,
        "currency": user.currency,
        "expense_categories": expense_categories,
        "income_categories": income_categories,
        "total_categories": total_categories,
        "custom_count": custom_count,
        "expense_count": expense_count,
        "income_count": income_count,
        "msg": msg,
        "error": error,
        "active_page": "categories"
    })


@router.post("/categories/add")
def add_category(
    name: str = Form(...),
    type: str = Form(...),
    color: str = Form("#6366f1"),
    icon: str = Form("🏷️"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    clean_name = name.strip()
    if not clean_name:
        return RedirectResponse(
            url="/categories?error=Category+name+cannot+be+empty",
            status_code=status.HTTP_302_FOUND
        )

    if type not in ["expense", "income"]:
        type = "expense"

    # Check for duplicate category name within user scope or system
    duplicate = db.query(Category).filter(
        (Category.user_id == user.id) | (Category.user_id.is_(None)),
        func.lower(Category.name) == clean_name.lower(),
        Category.type == type
    ).first()

    if duplicate:
        return RedirectResponse(
            url=f"/categories?error=A+{type}+category+named+'{clean_name}'+already+exists",
            status_code=status.HTTP_302_FOUND
        )

    new_cat = Category(
        user_id=user.id,
        name=clean_name,
        type=type,
        icon=icon.strip() or "🏷️",
        color=color.strip() or "#6366f1"
    )
    db.add(new_cat)
    db.commit()

    return RedirectResponse(
        url=f"/categories?msg=Category+'{clean_name}'+created+successfully!",
        status_code=status.HTTP_302_FOUND
    )


@router.post("/categories/{category_id}/edit")
def edit_category(
    category_id: int,
    name: str = Form(...),
    color: str = Form("#6366f1"),
    icon: str = Form("🏷️"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    clean_name = name.strip()
    if not clean_name:
        return RedirectResponse(
            url="/categories?error=Category+name+cannot+be+empty",
            status_code=status.HTTP_302_FOUND
        )

    cat = db.query(Category).filter(
        Category.id == category_id,
        Category.user_id == user.id
    ).first()

    if not cat:
        return RedirectResponse(
            url="/categories?error=Cannot+modify+system+default+categories+or+category+not+found",
            status_code=status.HTTP_302_FOUND
        )

    # Check duplicate name in same type
    dup = db.query(Category).filter(
        (Category.user_id == user.id) | (Category.user_id.is_(None)),
        Category.id != category_id,
        func.lower(Category.name) == clean_name.lower(),
        Category.type == cat.type
    ).first()

    if dup:
        return RedirectResponse(
            url=f"/categories?error=Another+{cat.type}+category+is+already+named+'{clean_name}'",
            status_code=status.HTTP_302_FOUND
        )

    cat.name = clean_name
    cat.icon = icon.strip() or "🏷️"
    cat.color = color.strip() or "#6366f1"
    db.commit()

    return RedirectResponse(
        url=f"/categories?msg=Category+'{clean_name}'+updated+successfully!",
        status_code=status.HTTP_302_FOUND
    )


@router.post("/categories/{category_id}/delete")
def delete_category(
    category_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    cat = db.query(Category).filter(
        Category.id == category_id,
        Category.user_id == user.id
    ).first()

    if not cat:
        return RedirectResponse(
            url="/categories?error=System+default+categories+cannot+be+deleted",
            status_code=status.HTTP_302_FOUND
        )

    # Find fallback category (e.g. 'Other Expense' or 'Other Income')
    fallback = db.query(Category).filter(
        Category.user_id.is_(None),
        Category.type == cat.type,
        Category.name.ilike(f"Other {cat.type.capitalize()}%")
    ).first()

    if not fallback:
        fallback = db.query(Category).filter(
            Category.user_id.is_(None),
            Category.type == cat.type
        ).first()

    # Reassign transactions if any
    linked_txs = db.query(Transaction).filter(
        Transaction.user_id == user.id,
        Transaction.category_id == category_id
    ).all()

    if linked_txs and fallback:
        for t in linked_txs:
            t.category_id = fallback.id

    # Reassign subscriptions if any
    linked_subs = db.query(Subscription).filter(
        Subscription.user_id == user.id,
        Subscription.category_id == category_id
    ).all()

    if linked_subs and fallback:
        for s in linked_subs:
            s.category_id = fallback.id

    # Delete budgets tied to this category
    db.query(Budget).filter(
        Budget.user_id == user.id,
        Budget.category_id == category_id
    ).delete()

    cat_name = cat.name
    db.delete(cat)
    db.commit()

    reassign_msg = f" ({len(linked_txs)} transactions moved to {fallback.name})" if linked_txs and fallback else ""
    return RedirectResponse(
        url=f"/categories?msg=Category+'{cat_name}'+deleted{reassign_msg}!",
        status_code=status.HTTP_302_FOUND
    )

