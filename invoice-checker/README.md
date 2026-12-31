# The Invoice That Almost Got Paid: Ramesh

## The problem, in my words
A council accounts team retypes hundreds of supplier invoices a week. Mistakes slip through, and last month one invoice was paid twice. A clerk needs extracted data they can check, with clear signs of what is risky. The tool helps the clerk decide; it does not decide or pay.

## Questions I asked (and the answers), and questions I'd still ask
Asked: <add any question you sent SmartDocs and the reply, or write "None">

Still to ask:
- What counts as a duplicate, and can the tool see past payments?
- Is there a supplier or purchase order list to match against?
- Which languages, currencies and tax layouts occur? Is there handwriting?
- May invoices be sent to an external AI service?
- Who can approve, and is a second approver needed for large amounts?

## Assumptions I made
- One invoice per file, in English, with printed text.
- Total = subtotal + tax. Discounts, shipping and credit notes are not handled.
- One clerk, no roles.
- Only fictional data is used.

## What I built and how to run it
A Flask and SQLite web app. A clerk uploads a PDF or image, a Groq-hosted vision model (`qwen/qwen3.8-27b`) extracts the fields, Python rules check them and flag duplicates, and the clerk corrects values and records a decision. High-risk invoices cannot be approved.

```powershell
py -m venv venv
.\venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env   # add GROQ_API_KEY and GROQ_MODEL
.\venv\Scripts\python app.py  # http://127.0.0.1:5000
```

Design choices:
- The AI only reads. The checks are plain Python, so they can be tested and explained.
- The original AI values are kept separately from the clerk's corrections.
- I planned to use Gemini, but the model was not available to my setup, so I switched to Groq.

Known limits: no user accounts or full audit trail; PDFs over 3 pages need manual entry; image OCR needs Tesseract; free hosting may lose data on restart.

## How I checked it works
- `python -m pytest` (rules for a clean invoice, a wrong total and a duplicate).
- Manual comparison of extracted values with the original documents.
- Results for each test invoice: [docs/verification_log.md](docs/verification_log.md).

## How I used AI tools
AI (Claude) proposed the design and wrote the code, test invoices and draft documents. A Groq-hosted model does the extraction inside the app. I ran the app, fixed the model configuration with AI help, and <add what you checked, changed and learned>. Transcript: <link>

## What I'd do next with more time
User logins, an audit history, permanent storage, purchase order matching and better handling of scans.

## Demo: https://drive.google.com/file/d/1rHbNmEOXD1Oc06pFbtRch6mmPj0H2jCu/view?usp=drive_link
