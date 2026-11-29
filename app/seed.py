from sqlalchemy.orm import Session
from app.models import Category

DEFAULT_CATEGORIES = [
    # Expenses
    {"name": "Food & Groceries", "type": "expense", "icon": "utensils", "color": "#f59e0b"},
    {"name": "Rent & Housing", "type": "expense", "icon": "home", "color": "#ef4444"},
    {"name": "Bills & Utilities", "type": "expense", "icon": "zap", "color": "#3b82f6"},
    {"name": "Transportation", "type": "expense", "icon": "car", "color": "#06b6d4"},
    {"name": "Entertainment", "type": "expense", "icon": "film", "color": "#8b5cf6"},
    {"name": "Health & Medical", "type": "expense", "icon": "heart", "color": "#ec4899"},
    {"name": "Shopping", "type": "expense", "icon": "shopping-bag", "color": "#14b8a6"},
    {"name": "Subscriptions", "type": "expense", "icon": "repeat", "color": "#f97316"},
    {"name": "Other Expense", "type": "expense", "icon": "tag", "color": "#64748b"},
    # Incomes
    {"name": "Salary", "type": "income", "icon": "briefcase", "color": "#10b981"},
    {"name": "Freelance & Consulting", "type": "income", "icon": "laptop", "color": "#06b6d4"},
    {"name": "Investments & Dividends", "type": "income", "icon": "trending-up", "color": "#8b5cf6"},
    {"name": "Gift & Allowance", "type": "income", "icon": "gift", "color": "#f59e0b"},
    {"name": "Other Income", "type": "income", "icon": "plus-circle", "color": "#64748b"},
]


def seed_default_categories(db: Session):
    existing_count = db.query(Category).filter(Category.user_id.is_(None)).count()
    if existing_count == 0:
        for cat in DEFAULT_CATEGORIES:
            db_cat = Category(
                name=cat["name"],
                type=cat["type"],
                icon=cat["icon"],
                color=cat["color"],
                user_id=None
            )
            db.add(db_cat)
        db.commit()
