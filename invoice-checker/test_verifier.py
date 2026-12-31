from verifier import check, status

INV = {"vendor_name": "Acme Ltd", "invoice_number": "A-1", "invoice_date": "2026-01-10",
       "due_date": "2026-02-10", "subtotal": "100.00", "tax_amount": "18.00", "total_amount": "118.00"}
ITEMS = [{"quantity": "2", "unit_price": "50.00", "amount": "100.00"}]
TEXT = "Invoice A-1 Total 118.00"

def test_clean():
    assert status(check(INV, ITEMS, text=TEXT)) == "Ready for Human Review"

def test_wrong_total():
    bad = {**INV, "total_amount": "181.00"}
    assert status(check(bad, ITEMS, text=TEXT)).startswith("High")

def test_duplicate_ignores_punctuation():
    other = {**INV, "id": 1, "invoice_number": "a1", "same_file": 0}
    assert status(check(INV, ITEMS, [other], TEXT)).startswith("High")
