import hashlib, io, json, os, secrets, uuid
from pathlib import Path
from dotenv import load_dotenv
from flask import (Flask, abort, flash, redirect, render_template, request,
                   send_from_directory, session, url_for)
from PIL import Image
from pypdf import PdfReader
import db, extractor, verifier

load_dotenv()
UPLOADS = Path(__file__).parent / "uploads"
TYPES = {".pdf": "application/pdf", ".png": "image/png",
         ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}
app = Flask(__name__)
app.config.update(SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
                  MAX_CONTENT_LENGTH=10 * 1024 * 1024)
app.teardown_appcontext(db.close)

@app.before_request
def require_password():
    """Protects the hosted demo. Any username, password from APP_PASSWORD."""
    password = os.getenv("APP_PASSWORD")
    if not password:
        if os.getenv("RENDER"):
            abort(503, "Set APP_PASSWORD on the server.")
        return None
    auth = request.authorization
    if not auth or not secrets.compare_digest((auth.password or "").encode(), password.encode()):
        return "Password required", 401, {"WWW-Authenticate": 'Basic realm="Invoices"'}

@app.before_request
def csrf_protect():
    session.setdefault("csrf", secrets.token_hex(16))
    if request.method == "POST" and request.form.get("csrf") != session["csrf"]:
        abort(400, "Form expired. Reload the page and try again.")

@app.errorhandler(413)
def too_large(_e):
    flash("File is too large. The limit is 10 MB.")
    return redirect(url_for("dashboard"))

def valid_file(data, ext):
    """Check the contents, not just the file name."""
    try:
        if ext == ".pdf":
            return data.startswith(b"%PDF") and len(PdfReader(io.BytesIO(data)).pages) > 0
        image = Image.open(io.BytesIO(data))
        image.verify()
        return image.format == ("PNG" if ext == ".png" else "JPEG")
    except Exception:
        return False

def reverify(invoice_id):
    conn = db.get()
    inv = dict(conn.execute("SELECT * FROM invoices WHERE id=?", (invoice_id,)).fetchone())
    up = conn.execute("SELECT * FROM uploads WHERE id=?", (inv["upload_id"],)).fetchone()
    items = [dict(r) for r in conn.execute(
        "SELECT * FROM line_items WHERE invoice_id=?", (invoice_id,))]
    others = conn.execute(
        """SELECT i.*, u.sha256 = ? AS same_file FROM invoices i
           JOIN uploads u ON u.id = i.upload_id
           WHERE i.id != ? AND i.decision != 'Rejected'""", (up["sha256"], invoice_id)).fetchall()
    ai = json.loads(up["ai_json"])
    findings = verifier.check(inv, items, others, up["local_text"],
                              ai.get("low_confidence_fields", []), inv["checked"])
    if "error" in ai:
        findings.append(("high" if not inv["checked"] else "warning", "check", ai["error"]))
    conn.execute("DELETE FROM verification_results WHERE invoice_id=?", (invoice_id,))
    conn.executemany(
        "INSERT INTO verification_results(invoice_id,severity,kind,message) VALUES(?,?,?,?)",
        [(invoice_id, *f) for f in findings])
    conn.execute("UPDATE invoices SET status=? WHERE id=?",
                 (verifier.status(findings), invoice_id))
    conn.commit()

def save_items(invoice_id, items):
    conn = db.get()
    conn.execute("DELETE FROM line_items WHERE invoice_id=?", (invoice_id,))
    conn.executemany(
        "INSERT INTO line_items(invoice_id,description,quantity,unit_price,amount) VALUES(?,?,?,?,?)",
        [(invoice_id, *(i.get(f) for f in db.ITEM_FIELDS)) for i in items])

@app.get("/")
def dashboard():
    conn = db.get()
    one = lambda sql: conn.execute(sql).fetchone()[0]
    stats = {
        "Processed": one("SELECT COUNT(*) FROM invoices"),
        "Awaiting a decision": one("SELECT COUNT(*) FROM invoices WHERE decision IN ('Pending','On Hold')"),
        "High risk": one("SELECT COUNT(*) FROM invoices WHERE status LIKE 'High%'"),
        "Duplicate warnings": one("SELECT COUNT(DISTINCT invoice_id) FROM verification_results WHERE kind='duplicate'")}
    recent = conn.execute("""SELECT i.*, u.original_name, u.uploaded_at FROM invoices i
        JOIN uploads u ON u.id=i.upload_id ORDER BY i.id DESC LIMIT 20""").fetchall()
    return render_template("index.html", stats=stats, recent=recent)

@app.post("/upload")
def upload():
    file = request.files.get("invoice")
    ext = Path(file.filename).suffix.lower() if file else ""
    data = file.read() if file else b""
    if ext not in TYPES or not valid_file(data, ext):
        flash("Upload a readable PDF, JPG, JPEG or PNG file (not empty or password protected).")
        return redirect(url_for("dashboard"))
    UPLOADS.mkdir(exist_ok=True)
    name = uuid.uuid4().hex + ext
    (UPLOADS / name).write_bytes(data)
    try:
        result = extractor.extract(data, TYPES[ext])
    except Exception as error:
        app.logger.error("Extraction failed: %s", type(error).__name__)
        result = {"error": "AI extraction failed. Enter values from the original document."}
    conn = db.get()
    up_id = conn.execute(
        "INSERT INTO uploads(original_name,stored_name,sha256,local_text,ai_json) VALUES(?,?,?,?,?)",
        (file.filename, name, hashlib.sha256(data).hexdigest(),
         extractor.local_text(data, TYPES[ext]), json.dumps(result))).lastrowid
    marks = ",".join("?" * (len(db.FIELDS) + 1))
    inv_id = conn.execute(f"INSERT INTO invoices(upload_id,{','.join(db.FIELDS)}) VALUES({marks})",
                          (up_id, *(result.get(f) for f in db.FIELDS))).lastrowid
    save_items(inv_id, result.get("line_items", []))
    reverify(inv_id)
    return redirect(url_for("detail", invoice_id=inv_id))

def find(invoice_id):
    row = db.get().execute("""SELECT i.*, u.stored_name, u.ai_json FROM invoices i
        JOIN uploads u ON u.id=i.upload_id WHERE i.id=?""", (invoice_id,)).fetchone()
    return row or abort(404)

@app.get("/invoice/<int:invoice_id>")
def detail(invoice_id):
    find(invoice_id)
    reverify(invoice_id)  # catches duplicates uploaded since last time
    inv, conn = find(invoice_id), db.get()
    query = "SELECT * FROM {} WHERE invoice_id=?"
    return render_template(
        "invoice.html", inv=inv, ai=json.loads(inv["ai_json"]), fields=db.FIELDS,
        item_fields=db.ITEM_FIELDS,
        items=conn.execute(query.format("line_items"), (invoice_id,)).fetchall(),
        findings=conn.execute(query.format("verification_results"), (invoice_id,)).fetchall())

@app.post("/invoice/<int:invoice_id>/save")
def save(invoice_id):
    find(invoice_id)
    values = [request.form.get(f, "").strip() or None for f in db.FIELDS]
    sets = ",".join(f"{f}=?" for f in db.FIELDS)
    db.get().execute(f"UPDATE invoices SET {sets}, checked=?, decision='Pending' WHERE id=?",
                     (*values, int("checked" in request.form), invoice_id))
    columns = [request.form.getlist(f) for f in db.ITEM_FIELDS]
    save_items(invoice_id, [dict(zip(db.ITEM_FIELDS, (v.strip() or None for v in row)))
                            for row in zip(*columns) if any(v.strip() for v in row)])
    reverify(invoice_id)
    flash("Corrections saved and checks run again.")
    return redirect(url_for("detail", invoice_id=invoice_id))

@app.post("/invoice/<int:invoice_id>/decide")
def decide(invoice_id):
    find(invoice_id)
    reverify(invoice_id)
    choice = request.form.get("decision")
    if choice not in ("Approved", "Rejected", "On Hold"):
        abort(400)
    if choice == "Approved" and find(invoice_id)["status"].startswith("High"):
        flash("A high-risk invoice cannot be approved. Resolve the problems first.")
    else:
        db.get().execute("UPDATE invoices SET decision=? WHERE id=?", (choice, invoice_id))
        db.get().commit()
        flash(f"Your decision was recorded: {choice}. No payment has been made.")
    return redirect(url_for("detail", invoice_id=invoice_id))

@app.get("/file/<int:invoice_id>")
def original(invoice_id):
    return send_from_directory(UPLOADS, find(invoice_id)["stored_name"])

if __name__ == "__main__":
    app.run()
