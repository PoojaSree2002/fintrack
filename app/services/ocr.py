import io
import re
from datetime import datetime
from typing import Optional, Dict, Any, List
from PIL import Image

try:
    import winocr
except ImportError:
    winocr = None

try:
    import pytesseract
except ImportError:
    pytesseract = None



CATEGORY_KEYWORDS = {
    "Food & Groceries": [
        "grocery", "supermarket", "market", "cafe", "coffee", "bakery", "restaurant",
        "food", "diner", "pizza", "burger", "bar", "bistro", "trader joe", "whole foods",
        "walmart", "starbucks", "subway", "mcdonald", "chipotle", "kfc", "domino",
        "kitchen", "grill", "bread", "produce", "meat", "deli", "snack"
    ],
    "Transportation": [
        "uber", "lyft", "shell", "chevron", "exxon", "bp", "gas", "fuel", "petrol",
        "parking", "metro", "transit", "cab", "taxi", "airline", "flight", "railway",
        "subway", "toll", "garage", "mobil"
    ],
    "Bills & Utilities": [
        "utility", "electric", "power", "water", "internet", "fiber", "broadband",
        "telecom", "verizon", "at&t", "t-mobile", "sewer", "energy", "trash"
    ],
    "Entertainment": [
        "cinema", "movie", "amc", "theater", "theatre", "netflix", "spotify", "disney",
        "hulu", "ticket", "concert", "bowling", "steam", "playstation", "xbox", "game"
    ],
    "Shopping": [
        "target", "amazon", "costco", "clothing", "apparel", "shoes", "mall",
        "retail", "electronics", "best buy", "ikea", "zara", "h&m", "nordstrom",
        "department", "fashion", "boutique", "goods"
    ],
    "Health & Medical": [
        "pharmacy", "cvs", "walgreens", "clinic", "hospital", "medical", "doctor",
        "dental", "health", "rx", "medicine", "care", "wellness", "physician"
    ],
    "Subscriptions": [
        "subscription", "membership", "recurring", "monthly pass", "annual pass"
    ]
}


def clean_line(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def extract_amount(lines: List[str]) -> Optional[float]:
    """Finds the total purchase amount from receipt lines."""
    # Priority 1: Search lines containing 'total', 'grand total', 'balance due', 'amount due' (excluding subtotal)
    for i, line in enumerate(lines):
        low = line.lower()
        if any(k in low for k in ["total", "balance due", "amount due", "net due"]) and "subtotal" not in low and "sub total" not in low:
            # Look for decimal numbers on the same line
            nums = re.findall(r"\b\d+[.,]\d{2}\b", line)
            if nums:
                try:
                    val = float(nums[-1].replace(",", "."))
                    if 0 < val < 50000:
                        return val
                except ValueError:
                    pass

            # If not on same line, check the immediate next line
            if i + 1 < len(lines):
                next_nums = re.findall(r"\b\d+[.,]\d{2}\b", lines[i + 1])
                if next_nums:
                    try:
                        val = float(next_nums[-1].replace(",", "."))
                        if 0 < val < 50000:
                            return val
                    except ValueError:
                        pass

    # Priority 2: Max float amount found anywhere on receipt (total is typically the largest number)
    all_amounts = []
    for line in lines:
        for match in re.findall(r"\b\d+[.,]\d{2}\b", line):
            try:
                amt = float(match.replace(",", "."))
                if 0.5 <= amt < 50000:
                    all_amounts.append(amt)
            except ValueError:
                continue

    if all_amounts:
        return max(all_amounts)

    return None


def extract_date(lines: List[str]) -> str:
    """Extracts date in YYYY-MM-DD format, defaulting to today if not found."""
    today_str = datetime.now().strftime("%Y-%m-%d")

    # YYYY-MM-DD or YYYY/MM/DD
    iso_pattern = re.compile(r"\b(20\d\d)[-/.](0[1-9]|1[0-2])[-/.](0[1-9]|[12]\d|3[01])\b")
    # MM/DD/YYYY or DD/MM/YYYY
    slash_pattern = re.compile(r"\b(0[1-9]|1[0-2]|[12]\d|3[01])[-/.](0[1-9]|1[0-2]|[12]\d|3[01])[-/.](20\d\d|\d{2})\b")

    for line in lines:
        m_iso = iso_pattern.search(line)
        if m_iso:
            y, m, d = m_iso.groups()
            return f"{y}-{m}-{d}"

        m_slash = slash_pattern.search(line)
        if m_slash:
            p1, p2, yr = m_slash.groups()
            year = f"20{yr}" if len(yr) == 2 else yr
            # Standard US MM/DD/YYYY
            try:
                month, day = int(p1), int(p2)
                if month <= 12 and day <= 31:
                    return f"{year}-{month:02d}-{day:02d}"
                elif day <= 12 and month <= 31:
                    return f"{year}-{day:02d}-{month:02d}"
            except Exception:
                pass

    return today_str


def extract_merchant(lines: List[str]) -> str:
    """Extracts store or merchant name from the top header lines."""
    ignore_words = [
        "receipt", "tax invoice", "invoice", "welcome", "customer", "copy",
        "store", "tel", "phone", "order", "cashier", "terminal", "date",
        "time", "trans", "register", "check", "guest", "table", "bill",
        "visa", "mastercard", "amex", "debit", "credit", "cash", "sale"
    ]

    for line in lines[:6]:
        cleaned = clean_line(line)
        if len(cleaned) < 3 or len(cleaned) > 40:
            continue
        # Skip pure numbers or dates
        if re.match(r"^[\d\s\W]+$", cleaned):
            continue
        # Skip if contains common receipt header keywords only
        low = cleaned.lower()
        if any(w in low for w in ignore_words) and len(cleaned.split()) <= 2:
            continue
        return cleaned.title()

    return "Receipt Purchase"


def extract_payment_method(text: str) -> str:
    """Infers payment method from full text."""
    low = text.lower()
    if "cash" in low:
        return "Cash"
    if any(k in low for k in ["visa", "mastercard", "amex", "american express", "credit card", "credit"]):
        return "Credit Card"
    if "debit" in low:
        return "Debit Card"
    if any(k in low for k in ["upi", "gpay", "google pay", "phonepe", "apple pay", "paypal"]):
        return "UPI / Wallet"
    if any(k in low for k in ["wire", "ach", "transfer"]):
        return "Bank Transfer"
    return "Credit Card"


def match_category(full_text: str, categories: List[Any]) -> Optional[int]:
    """Matches OCR text against available categories to find best category ID."""
    low_text = full_text.lower()
    cat_by_name = {c.name: c.id for c in categories}

    for cat_name, keywords in CATEGORY_KEYWORDS.items():
        if cat_name in cat_by_name:
            for kw in keywords:
                if kw in low_text:
                    return cat_by_name[cat_name]

    # Fallback to general category matching against category names themselves
    for cat in categories:
        if cat.type == "expense" and cat.name.lower() in low_text:
            return cat.id

    # Default to first expense category if available
    for cat in categories:
        if cat.type == "expense":
            return cat.id

    return categories[0].id if categories else None


async def scan_and_parse_receipt(image_bytes: bytes, categories: List[Any]) -> Dict[str, Any]:
    """
    Main entry point: runs OCR on image bytes and parses receipt data asynchronously.
    """
    try:
        img = Image.open(io.BytesIO(image_bytes))
        # Upscale small images to ensure crisp text OCR recognition
        if img.width < 1000:
            scale = max(2.0, 1000 / img.width)
            new_w, new_h = int(img.width * scale), int(img.height * scale)
            img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        if img.mode != "RGBA":
            img = img.convert("RGBA")
    except Exception as e:
        raise ValueError(f"Invalid image format: {str(e)}")

    lines = []
    full_text = ""

    if winocr:
        for lang in ["en-GB", "en"]:
            try:
                ocr_op = winocr.recognize_pil(img, lang)
                result = await winocr.to_coroutine(ocr_op)
                if result and hasattr(result, "lines") and len(result.lines) > 0:
                    # Extract words with coordinates to group horizontal rows naturally
                    words = []
                    for line_obj in result.lines:
                        if hasattr(line_obj, "words"):
                            for w in line_obj.words:
                                rect = w.bounding_rect
                                words.append((rect.y, rect.x, w.text))

                    if words:
                        words.sort(key=lambda item: (item[0], item[1]))
                        grouped_lines = []
                        current_line = []
                        current_y = None
                        for y, x, text in words:
                          if current_y is None or abs(y - current_y) <= 14:
                            current_line.append((x, text))
                            if current_y is None:
                              current_y = y
                          else:
                            current_line.sort(key=lambda item: item[0])
                            grouped_lines.append(
                                " ".join(t for _, t in current_line)
                            )
                            current_line = [(x, text)]
                            current_y = y
                        if current_line:
                          current_line.sort(key=lambda item: item[0])
                          grouped_lines.append(
                              " ".join(t for _, t in current_line)
                          )

                        for gl in grouped_lines:
                          cl = clean_line(gl)
                          if cl:
                            lines.append(cl)
                    else:
                      for line_obj in result.lines:
                        txt = clean_line(
                            line_obj.text if hasattr(line_obj, "text") else ""
                        )
                        if txt:
                          lines.append(txt)

                    if lines:
                      full_text = "\n".join(lines)
                      break
            except Exception:
              continue

    # Fallback to pytesseract on Linux/Render or when winocr is unavailable
    if not lines and pytesseract:
        try:
            raw_text = pytesseract.image_to_string(img)
            if raw_text:
                for raw_l in raw_text.splitlines():
                    cl = clean_line(raw_l)
                    if cl:
                        lines.append(cl)
                if lines:
                    full_text = "\n".join(lines)
        except Exception:
            pass

    # If no lines were detected by any engine
    if not lines:
        engine_hint = "No OCR engine configured on this server environment. Please enter details manually." if not winocr and not pytesseract else "Could not detect clear text on receipt. Please enter details manually."
        return {
            "success": False,
            "error": engine_hint,
            "amount": 0.0,
            "date": datetime.now().strftime("%Y-%m-%d"),
            "description": "",
            "payment_method": "Card",
            "category_id": categories[0].id if categories else None,
            "raw_text": ""
        }

    # Extract parsed fields
    amount = extract_amount(lines)
    date_str = extract_date(lines)
    merchant = extract_merchant(lines)
    payment_method = extract_payment_method(full_text)
    category_id = match_category(full_text, categories)

    return {
        "success": True,
        "amount": amount or 0.0,
        "date": date_str,
        "description": merchant,
        "payment_method": payment_method,
        "category_id": category_id,
        "raw_text": full_text[:500]  # snippet for reference
    }