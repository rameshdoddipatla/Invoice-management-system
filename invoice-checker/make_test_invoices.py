"""Creates fictional test invoices in test_invoices/."""
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.pdfgen import canvas

def lines(number, total="1,180.00", vendor="Sharma Stationery Pvt Ltd"):
    rows = [vendor, "TAX INVOICE"]
    if number:
        rows.append(f"Invoice No: {number}")
    return rows + ["Invoice Date: 2026-12-10    Due Date: 2027-01-09", "PO: PO-4471", "",
                   "Description        Qty    Unit price    Amount",
                   "A4 paper box        4       200.00       800.00",
                   "Toner cartridge     1       200.00       200.00", "",
                   "Subtotal: INR 1,000.00", "Tax: INR 180.00", f"Total: INR {total}"]

def pdf(name, rows):
    c = canvas.Canvas(f"test_invoices/{name}")
    c.setFont("Courier", 11)
    for i, row in enumerate(rows):
        c.drawString(50, 780 - i * 20, row)
    c.save()

def image(name, rows, messy=False):
    img = Image.new("L", (900, 700), 255)
    draw = ImageDraw.Draw(img)
    for i, row in enumerate(rows):
        draw.text((40, 40 + i * 40), row, fill=0, font=ImageFont.load_default(size=22))
    if messy:  # coffee stain over the total, tilt and blur
        draw.ellipse((150, 505, 290, 565), fill=110)
        img = img.rotate(4, expand=True, fillcolor=200).filter(ImageFilter.GaussianBlur(1.1))
    img.save(f"test_invoices/{name}")

pdf("1_clean.pdf", lines("SS-1001"))
pdf("2_wrong_total.pdf", lines("SS-1002", total="1,810.00"))
pdf("3_duplicate_reformatted.pdf", lines("ss 1001") + ["", "Reminder copy"])
image("4_no_number.png", lines(None))
image("5_messy_scan.jpg", lines("SS-1005"), messy=True)
pdf("6_not_an_invoice.pdf", ["Dear team,", "Our office is closed on 1 January.", "Regards"])
