# 💎 FinTrack — Personal Finance Tracker (MVP)

A modern, responsive personal finance tracking web application built with **Python**, **FastAPI**, **Jinja2 HTML Templates**, **SQLite (SQLAlchemy)**, and **Chart.js**.

---

## 🌟 Key Features Built (Phase 1)

1. **User Authentication & Session Management**:
   - Secure account registration & login with **bcrypt** password hashing.
   - JWT HTTP-only cookie-based authentication.
   - Multi-currency support (`$`, `₹`, `€`, `£`, `¥`, etc.).

2. **Real-Time Financial Dashboard**:
   - **4 Metric Cards**: Total Net Balance, Monthly Income, Monthly Expenses, and Savings Rate %.
   - **Interactive Chart.js Doughnut**: Visual breakdown of expenses by category with customized colors.
   - **Budget Snapshot**: Visual progress bars alerting on approaching limits or overspending.
   - **Recent Activity Feed**: Quick inspection and deletion of recent transactions.

3. **Transaction Management & Full Edit Support**:
   - Log Income and Expenses with category, date, description, and payment method (Cash, Card, Bank, UPI).
   - **Inline Edit Support**: 1-click `✎ Edit` button on any transaction to modify amount, date, description, category, or payment method without re-creating.
   - Multi-criteria filtering: search by keyword, filter by Type (Income vs. Expense), Category, or Month.
   - **CSV Export**: Stream a full backup of all transactions into a `.csv` spreadsheet.

4. **Category Budgets**:
   - Set monthly spending targets for categories (Food, Rent, Bills, Entertainment, etc.).
   - Visual progress gauges showing percentage utilized and remaining budget.
   - Automated caution indicators (green = on track, yellow = 80%+ limit, red = exceeded).

5. **Financial Intelligence & AI Insights**:
   - 6-Month historical cash flow trend (Income vs. Expense grouped bar chart).
   - Top spending category drivers.
   - Rule-based AI Financial Coach offering proactive budgeting advice based on savings rate and spending concentrations.

6. **📷 AI & Offline OCR Receipt Scanner (New!)**:
   - Drag & drop or browse receipt & invoice photos (`.png`, `.jpg`, `.jpeg`, `.webp`).
   - Powered by local Windows native OCR engine with zero cloud latency and no API key required.
   - Automatically extracts **Merchant / Store Name**, **Date**, **Total Amount**, **Payment Method**, and matches the best **Category**.
   - Auto-populates the transaction form for quick 1-click review and saving.

7. **☀️ Modern Light Theme & Theme Switcher (New!)**:
   - Clean, high-contrast, modern Light Theme set as the default across all views and auth pages.
   - Instant 1-click Theme Switcher (☀️ Light / 🌙 Dark) in the sidebar with automatic `localStorage` persistence.

8. **🔄 Recurring Subscriptions & Upcoming Bills Tracker (New!)**:
   - Track monthly and yearly subscriptions (Netflix, Spotify, broadband, gym, insurance).
   - Monthly and annual fixed burn rate calculation.
   - Smart due date engine calculating upcoming dates and color-coded urgency badges (Due Today, Due in X days).
   - Dashboard widget showing upcoming bills within the next 14 days.
   - **1-Click "Log Paid"**: Automatically logs recurring expense transactions to your ledger when paid.
   - Pause/Resume and Edit active subscriptions anytime.

9. **🏷️ Custom Categories Management (New!)**:
   - Manage both Expense and Income categories in a dedicated `/categories` dashboard.
   - Create custom categories with personalized emoji icons and vibrant color hex swatches.
   - Visual activity counters: tracks total transaction count and accumulated spending/income per category.
   - System default protection: core categories remain protected while custom categories can be freely edited and deleted.
   - Safe deletion cascade: automatically reassigns orphaned transactions and subscriptions to fallback categories.
   - Instant integration: newly created categories automatically appear in transaction logging, budget limits, subscription tracking, and OCR recognition!

10. **🎯 Financial Savings Goals & Targets (New!)**:
   - Set financial milestones (e.g. Emergency Fund, Dream Vacation, New Vehicle, Tech Upgrade).
   - Rich visual progress gauges with percentage and milestone status badges.
   - Smart timeline pacing engine: calculates days/months remaining and recommended monthly savings contribution to stay on schedule.
   - Interactive 1-click **+ Deposit** and **- Withdraw** actions with optional auto-logging into the transaction ledger.
   - Dashboard widget displaying top active savings goals alongside budgets and recurring bills.

11. **📄 Downloadable PDF Statement Report (New!)**:
   - Executive-grade, print-ready monthly financial statements generated via ReportLab.
   - Complete with user account verification header, financial KPI snapshot (Income, Expense, Net Savings, Savings Rate %).
   - Category spending and income breakdown table with % share distribution.
   - Comprehensive itemized transaction ledger with dates, descriptions, payment methods, and color-coded amounts.
   - 1-click download from both the main Dashboard and Transactions view.

---

## 🚀 How to Run the App

### 1. Activate the Virtual Environment
In PowerShell:
```powershell
.\env\Scripts\Activate.ps1
```

### 2. Start the FastAPI Development Server
```powershell
uvicorn main:app --reload
```
Open your browser at: **[http://127.0.0.1:8000](http://127.0.0.1:8000)**

---

## 🔑 Quick Demo Credentials (Pre-seeded)
If you'd like to test immediately without signing up:
- **Email:** `demo@fintrack.app`
- **Password:** `password123`

*(You can also register a brand new account anytime via `/register`)*

---

## 📂 Project Architecture

```text
Project/
├── app/
│   ├── auth.py              # Password hashing & JWT cookie auth
│   ├── database.py          # SQLite database connection & SessionLocal
│   ├── models.py            # User, Category, Transaction, Budget models
│   ├── seed.py              # Default system categories seed
│   └── routers/
│       ├── auth.py          # Login, Register, Logout routes
│       ├── dashboard.py     # Metrics, doughnut chart, budget cards
│       ├── transactions.py  # Add, filter, delete, and CSV export
│       ├── budgets.py       # Category limits and progress tracking
│       └── analytics.py     # 6-month trends & AI advice generator
├── static/
│   ├── css/style.css        # Custom dark glassmorphic design system
│   └── js/main.js           # Modal handlers, category filters & toasts
├── templates/
│   ├── base.html            # Navigation sidebar, layout & global modal
│   ├── login.html           # Sign in view
│   ├── register.html        # Sign up view
│   ├── dashboard.html       # Analytics & recent activity
│   ├── transactions.html    # Filterable ledger & CSV export
│   ├── budgets.html         # Budget limit controls
│   └── analytics.html       # Trends & AI coach recommendations
├── main.py                  # FastAPI lifespan & application router setup
├── requirements.txt         # Dependencies
└── seed_demo_data.py        # Seed script for demo user & sample data
```
