"""Plain Python rules. No AI here, so every warning can be explained."""
import re
from datetime import date
from decimal import Decimal, InvalidOperation

HIGH, WARN = "high", "warning"
TOLERANCE = Decimal("0.01")

def money(value):
    try:
        number = Decimal(str(value).replace(",", "").strip())
        return number if number.is_finite() else None
    except InvalidOperation:
        return None

def norm(text):
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())

def check(inv, items, others=(), text="", low=(), checked=False):
    """Return a list of (severity, kind, message)."""
    out = []
    add = lambda sev, msg, kind="check": out.append((sev, kind, msg))

    for field in ("vendor_name", "invoice_number", "invoice_date", "total_amount"):
        if not inv.get(field):
            add(HIGH, f"Missing {field.replace('_', ' ')}")

    for field in ("subtotal", "tax_amount", "total_amount"):
        if inv.get(field) and money(inv[field]) is None:
            add(HIGH, f"{field.replace('_', ' ')} is not a number")
    sub, tax, total = (money(inv.get(f)) for f in ("subtotal", "tax_amount", "total_amount"))

    amounts = []
    for n, item in enumerate(items, 1):
        qty, price, amt = (money(item.get(f)) for f in ("quantity", "unit_price", "amount"))
        if None not in (qty, price, amt) and abs(qty * price - amt) > TOLERANCE:
            add(HIGH, f"Line {n}: {qty} x {price} = {qty * price:.2f}, but invoice shows {amt}")
        if amt is None:
            add(WARN, f"Line {n}: amount missing or unreadable")
        amounts.append(amt)
    if amounts and None not in amounts and sub is not None and abs(sum(amounts) - sub) > TOLERANCE:
        add(HIGH, f"Lines add up to {sum(amounts)}, but subtotal is {sub}")
    if None not in (sub, tax, total):
        if abs(sub + tax - total) > TOLERANCE:
            add(HIGH, f"Subtotal + tax = {sub + tax}, but total is {total}")
    else:
        add(WARN, "Total could not be fully checked (subtotal, tax or total missing)")
    if not items:
        add(WARN, "No line items found")

    dates = {}
    for field in ("invoice_date", "due_date"):
        if inv.get(field):
            try:
                dates[field] = date.fromisoformat(inv[field])
            except ValueError:
                add(WARN, f"{field.replace('_', ' ')} must be a real date (YYYY-MM-DD)")
    if "invoice_date" in dates:
        if dates["invoice_date"] > date.today():
            add(WARN, "Invoice date is in the future")
        if dates.get("due_date", date.max) < dates["invoice_date"]:
            add(WARN, "Due date is before invoice date")

    for o in others:
        same_vendor = norm(inv.get("vendor_name")) == norm(o["vendor_name"])
        same_number = norm(inv.get("invoice_number")) and \
            norm(inv.get("invoice_number")) == norm(o["invoice_number"])
        ref = f"record #{o['id']}"
        if o["same_file"]:
            add(HIGH, f"Same file as {ref}", "duplicate")
        elif same_number:
            add(HIGH if same_vendor else WARN, f"Same invoice number as {ref}", "duplicate")
        elif same_vendor and total is not None and money(o["total_amount"]) == total \
                and inv.get("invoice_date") == o["invoice_date"]:
            add(WARN, f"Same vendor, date and total as {ref}", "duplicate")

    if not checked:
        for field in low:
            add(WARN, f"AI was unsure about: {field.replace('_', ' ')}")
        if not text.strip():
            add(WARN, "No local text reading, so values have no second opinion")
        else:
            page = norm(text)
            if inv.get("invoice_number") and norm(inv["invoice_number"]) not in page:
                add(WARN, "Invoice number not confirmed by local text reading")
            if total is not None and norm(f"{total:.2f}") not in page:
                add(WARN, "Total not confirmed by local text reading")
    return out

def status(findings):
    levels = {f[0] for f in findings}
    if HIGH in levels:
        return "High Risk – Do Not Approve Yet"
    return "Warning – Needs Verification" if WARN in levels else "Ready for Human Review"
