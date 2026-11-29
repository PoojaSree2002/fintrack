"""
Seed Demo Data Script (Optional)
Run this script to create a demo user with realistic sample transactions and budgets:
python seed_demo_data.py
Credentials:
Email: demo@fintrack.app
Password: password123
"""

from datetime import datetime, timedelta
from app.database import engine, Base, SessionLocal
from app.models import User, Category, Transaction, Budget, Subscription, SavingsGoal
from app.auth import hash_password
from app.seed import seed_default_categories


def seed_demo():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_default_categories(db)

        # Check if demo user already exists
        demo_user = db.query(User).filter(User.email == "demo@fintrack.app").first()
        if not demo_user:
            demo_user = User(
                full_name="Sarah Connor",
                email="demo@fintrack.app",
                hashed_password=hash_password("password123"),
                currency="$"
            )
            db.add(demo_user)
            db.commit()
            db.refresh(demo_user)
            print("Created demo user: demo@fintrack.app")

        # Map categories
        cats = {c.name: c for c in db.query(Category).all()}

        # Seed sample custom categories for demo user if none exist
        if db.query(Category).filter(Category.user_id == demo_user.id).count() == 0:
            sample_custom_cats = [
                ("Pet Care & Veterinary", "expense", "🐾", "#ec4899"),
                ("Online Freelance & Coaching", "income", "💻", "#06b6d4")
            ]
            for c_name, c_type, c_icon, c_col in sample_custom_cats:
                db.add(Category(
                    user_id=demo_user.id,
                    name=c_name,
                    type=c_type,
                    icon=c_icon,
                    color=c_col
                ))
            db.commit()
            print("Created sample custom categories")
            # Refresh cats mapping
            cats = {c.name: c for c in db.query(Category).all()}
        now = datetime.now()
        current_month = now.strftime("%Y-%m")
        prev_month = (now.replace(day=1) - timedelta(days=5)).strftime("%Y-%m")

        # Set up monthly budgets if not present for current month
        if db.query(Budget).filter(Budget.user_id == demo_user.id, Budget.month_year == current_month).count() == 0:
            sample_budgets = [
                ("Food & Groceries", 700.0),
                ("Rent & Housing", 1500.0),
                ("Entertainment", 200.0),
                ("Bills & Utilities", 250.0),
                ("Transportation", 150.0),
            ]
            for cat_name, limit in sample_budgets:
                if cat_name in cats:
                    db.add(Budget(
                        user_id=demo_user.id,
                        category_id=cats[cat_name].id,
                        monthly_limit=limit,
                        month_year=current_month
                    ))
            db.commit()
            print("Created sample budgets for current month")

        # Sample transactions if current month empty
        if db.query(Transaction).filter(Transaction.user_id == demo_user.id, Transaction.date.startswith(current_month)).count() == 0:
            sample_txs = [
                ("Salary", "income", 5000.0, f"{current_month}-01", "Monthly Tech Salary", "Bank Transfer"),
                ("Rent & Housing", "expense", 1500.0, f"{current_month}-02", "Apartment Monthly Rent", "Bank Transfer"),
                ("Food & Groceries", "expense", 350.00, f"{current_month}-05", "Trader Joe's organic groceries", "Credit Card"),
                ("Bills & Utilities", "expense", 160.00, f"{current_month}-08", "Electric & High-speed Fiber bill", "Debit Card"),
                ("Food & Groceries", "expense", 210.00, f"{current_month}-12", "Whole Foods weekly produce", "Credit Card"),
                ("Transportation", "expense", 65.00, f"{current_month}-14", "Subway transit pass & Uber rides", "Credit Card"),
                ("Freelance & Consulting", "income", 1200.00, f"{current_month}-15", "Client Web App UI Design", "Bank Transfer"),
                ("Food & Groceries", "expense", 26.25, f"{current_month}-16", "Whole Foods Market (OCR Scan)", "Credit Card"),
                ("Entertainment", "expense", 85.00, f"{current_month}-18", "Cinema IMAX tickets & dinner", "Credit Card"),
                ("Investments & Dividends", "income", 180.00, f"{current_month}-20", "Index Fund Quarterly Dividend", "Bank Transfer"),
                ("Subscriptions", "expense", 15.99, f"{current_month}-22", "Netflix Premium 4K (Recurring)", "Credit Card"),
                ("Other Expense", "expense", 150.00, f"{current_month}-24", "Savings Deposit: Emergency Safety Net", "Bank Transfer"),
            ]

            for cat_name, t_type, amount, date_str, desc, method in sample_txs:
                if cat_name in cats:
                    db.add(Transaction(
                        user_id=demo_user.id,
                        category_id=cats[cat_name].id,
                        type=t_type,
                        amount=amount,
                        date=date_str,
                        description=desc,
                        payment_method=method
                    ))
            db.commit()
            print("Created sample transactions for current month")

        # Set up sample subscriptions if not present
        if db.query(Subscription).filter(Subscription.user_id == demo_user.id).count() == 0:
            sample_subs = [
                ("Netflix Premium 4K", 15.99, "monthly", 24, "Credit Card", "Subscriptions"),
                ("Spotify Family", 16.99, "monthly", 5, "Credit Card", "Subscriptions"),
                ("Fiber Broadband Internet", 65.00, "monthly", 28, "Bank Transfer", "Bills & Utilities"),
                ("Fitness Club Membership", 45.00, "monthly", 1, "Credit Card", "Entertainment"),
                ("Amazon Prime Annual", 139.00, "yearly", 15, "Credit Card", "Shopping"),
            ]
            for name, amount, cycle, due_day, method, cat_name in sample_subs:
                cat = cats.get(cat_name) or cats.get("Subscriptions") or cats.get("Bills & Utilities")
                cat_id = cat.id if cat else list(cats.values())[0].id
                db.add(Subscription(
                    user_id=demo_user.id,
                    category_id=cat_id,
                    name=name,
                    amount=amount,
                    billing_cycle=cycle,
                    due_day=due_day,
                    payment_method=method,
                    is_active=True
                ))
            db.commit()
            print("Created sample subscriptions")

        # Set up sample savings goals if not present
        if db.query(SavingsGoal).filter(SavingsGoal.user_id == demo_user.id).count() == 0:
            sample_goals = [
                ("Emergency Safety Net", 6000.0, 4200.0, "2027-06-30", "Emergency Fund", "🛡️", "#10b981", False),
                ("Japan Trip Kyoto & Tokyo", 3500.0, 1850.0, "2027-04-15", "Travel & Vacation", "✈️", "#06b6d4", False),
                ("MacBook Pro M-Series", 2200.0, 2200.0, "2026-12-31", "Tech & Gadgets", "💻", "#6366f1", True),
            ]
            for g_name, g_target, g_curr, g_date, g_cat, g_icon, g_col, g_done in sample_goals:
                db.add(SavingsGoal(
                    user_id=demo_user.id,
                    name=g_name,
                    target_amount=g_target,
                    current_amount=g_curr,
                    target_date=g_date,
                    category_name=g_cat,
                    icon=g_icon,
                    color=g_col,
                    is_completed=g_done
                ))
            db.commit()
            print("Created sample savings goals")

        print("Demo seed completed successfully!")
    finally:
        db.close()


if __name__ == "__main__":
    seed_demo()
