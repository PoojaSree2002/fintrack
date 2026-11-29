import csv
import io
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Request, Depends, Form, status, Query, Response, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User, Transaction, Category
from app.auth import get_current_user
from app.services.ocr import scan_and_parse_receipt
from app.services.pdf_report import generate_pdf_statement

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/transactions", response_class=HTMLResponse)
def transactions_list(
    request: Request,
    q: Optional[str] = None,
    type: Optional[str] = None,
    category_id: Optional[str] = None,
    month: Optional[str] = None,
    msg: Optional[str] = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    query = db.query(Transaction).filter(Transaction.user_id == user.id)

    if q and q.strip():
        query = query.filter(Transaction.description.ilike(f"%{q.strip()}%"))

    if type and type in ["income", "expense"]:
        query = query.filter(Transaction.type == type)

    cat_id_int = None
    if category_id and category_id.strip().isdigit():
        cat_id_int = int(category_id.strip())
        query = query.filter(Transaction.category_id == cat_id_int)

    if month and month.strip():
        query = query.filter(Transaction.date.startswith(month.strip()))

    transactions = query.order_by(Transaction.date.desc(), Transaction.id.desc()).all()

    # Get user categories for filters and modal
    categories = db.query(Category).filter(
        (Category.user_id == user.id) | (Category.user_id.is_(None))
    ).all()

    # Calculate summary of filtered results
    total_in = sum(t.amount for t in transactions if t.type == "income")
    total_ex = sum(t.amount for t in transactions if t.type == "expense")

    today_str = datetime.now().strftime("%Y-%m-%d")

    return templates.TemplateResponse(request=request, name="transactions.html", context={
        "request": request,
        "user": user,
        "currency": user.currency,
        "transactions": transactions,
        "categories": categories,
        "q": q or "",
        "selected_type": type or "",
        "selected_category_id": cat_id_int or 0,
        "selected_month": month or "",
        "total_in": round(total_in, 2),
        "total_ex": round(total_ex, 2),
        "today_str": today_str,
        "msg": msg,
        "active_page": "transactions"
    })


@router.post("/transactions/add")
def add_transaction(
    request: Request,
    type: str = Form(...),
    amount: float = Form(...),
    category_id: int = Form(...),
    date: str = Form(...),
    description: Optional[str] = Form(None),
    payment_method: str = Form("Card"),
    redirect_to: str = Form("/transactions"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    if amount <= 0:
        return RedirectResponse(
            url=f"{redirect_to}?error=Amount+must+be+greater+than+0",
            status_code=status.HTTP_302_FOUND
        )

    # Ensure category exists
    category = db.query(Category).filter(Category.id == category_id).first()
    if not category:
        return RedirectResponse(
            url=f"{redirect_to}?error=Invalid+category+selected",
            status_code=status.HTTP_302_FOUND
        )

    new_tx = Transaction(
        user_id=user.id,
        category_id=category_id,
        type=type,
        amount=round(amount, 2),
        date=date.strip(),
        description=description.strip() if description else category.name,
        payment_method=payment_method
    )
    db.add(new_tx)
    db.commit()

    return RedirectResponse(
        url=f"{redirect_to}?msg=Transaction+logged+successfully!",
        status_code=status.HTTP_302_FOUND
    )


@router.post("/transactions/{transaction_id}/delete")
def delete_transaction(
    transaction_id: int,
    redirect_to: str = Form("/transactions"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    tx = db.query(Transaction).filter(
        Transaction.id == transaction_id,
        Transaction.user_id == user.id
    ).first()

    if tx:
        db.delete(tx)
        db.commit()

    return RedirectResponse(
        url=f"{redirect_to}?msg=Transaction+deleted",
        status_code=status.HTTP_302_FOUND
    )


@router.post("/transactions/{transaction_id}/edit")
def edit_transaction(
    transaction_id: int,
    type: str = Form(...),
    amount: float = Form(...),
    category_id: int = Form(...),
    date: str = Form(...),
    description: Optional[str] = Form(None),
    payment_method: str = Form("Card"),
    redirect_to: str = Form("/transactions"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    tx = db.query(Transaction).filter(
        Transaction.id == transaction_id,
        Transaction.user_id == user.id
    ).first()

    if not tx:
        return RedirectResponse(
            url=f"{redirect_to}?error=Transaction+not+found",
            status_code=status.HTTP_302_FOUND
        )

    if amount <= 0:
        return RedirectResponse(
            url=f"{redirect_to}?error=Amount+must+be+greater+than+0",
            status_code=status.HTTP_302_FOUND
        )

    category = db.query(Category).filter(Category.id == category_id).first()
    if not category:
        return RedirectResponse(
            url=f"{redirect_to}?error=Invalid+category+selected",
            status_code=status.HTTP_302_FOUND
        )

    tx.type = type
    tx.amount = round(amount, 2)
    tx.category_id = category_id
    tx.date = date.strip()
    tx.description = description.strip() if description else category.name
    tx.payment_method = payment_method

    db.commit()

    return RedirectResponse(
        url=f"{redirect_to}?msg=Transaction+updated+successfully!",
        status_code=status.HTTP_302_FOUND
    )


@router.get("/transactions/export/csv")
def export_csv(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    transactions = db.query(Transaction).filter(
        Transaction.user_id == user.id
    ).order_by(Transaction.date.desc()).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Date", "Type", "Category", "Amount", "Description", "Payment Method"])

    for t in transactions:
        writer.writerow([
            t.id,
            t.date,
            t.type.capitalize(),
            t.category.name if t.category else "Uncategorized",
            t.amount,
            t.description or "",
            t.payment_method
        ])

    output.seek(0)
    filename = f"finance_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode("utf-8")),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@router.get("/transactions/export/pdf")
def export_pdf(
    month: Optional[str] = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    """
    Generates and downloads a clean, multi-page PDF financial statement.
    """
    month_str = month if month and month.strip() else datetime.now().strftime("%Y-%m")

    transactions = db.query(Transaction).filter(
        Transaction.user_id == user.id,
        Transaction.date.startswith(month_str)
    ).order_by(Transaction.date.desc(), Transaction.id.desc()).all()

    # If selected month is empty, include all records so statement has data
    if not transactions:
        all_txs = db.query(Transaction).filter(
            Transaction.user_id == user.id
        ).order_by(Transaction.date.desc(), Transaction.id.desc()).all()
        if all_txs:
            transactions = all_txs
            month_str = "All-Time"

    pdf_buffer = generate_pdf_statement(user, month_str, transactions)
    safe_name = "".join(c for c in user.full_name.lower().replace(" ", "_") if c.isalnum() or c == "_")
    filename = f"statement_{month_str}_{safe_name}.pdf"

    return Response(
        content=pdf_buffer.getvalue(),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )



@router.post("/api/scan-receipt")
async def scan_receipt(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    """
    Accepts an uploaded receipt image, runs OCR parsing, and returns structured data.
    """
    if not file.content_type or not file.content_type.startswith("image/"):
        return JSONResponse(
            status_code=400,
            content={"success": False, "error": "Please upload a valid receipt image (PNG, JPG, JPEG, WebP)."}
        )

    try:
        content = await file.read()
        if len(content) > 10 * 1024 * 1024:  # 10 MB limit
            return JSONResponse(
                status_code=400,
                content={"success": False, "error": "Image file too large (Max 10MB)."}
            )

        categories = db.query(Category).filter(
            (Category.user_id == user.id) | (Category.user_id.is_(None))
        ).all()

        parsed_data = await scan_and_parse_receipt(content, categories)
        return JSONResponse(content=parsed_data)
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": f"Failed to process receipt: {str(e)}"}
        )
