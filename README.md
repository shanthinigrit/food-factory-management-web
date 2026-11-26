# Order-to-Audit System — Internship Prototype

A Flask + SQLite prototype based on the NIT Tiruchirappalli Winter Internship problem statement. Use dummy data only.

## Run on Windows
1. Install Python 3.11+ from https://www.python.org/downloads/ (enable **Add Python to PATH**).
2. Extract this ZIP.
3. Open Command Prompt in the extracted folder.
4. Run:
   ```bat
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   python app.py
   ```
5. Open http://127.0.0.1:5000

## Demo logins
- Admin: `admin` / `admin123`
- Salesman: `salesman` / `sales123`
- Production: `production` / `prod123`
- Auditor: `auditor` / `audit123`
- Owner: `owner` / `owner123`

Delete `factory.db` and restart to reset demo data.

## Included
- Role-gated login with hashed demo passwords
- Place orders, admin stock check, GST invoice math, dispatch stock decrement
- Production run raw-material consumption and finished-stock increment
- Inventory purchase entry and stock movement ledger
- Payment recording and outstanding balances
- Sales/GST/production reports and CSV downloads

## Benchmark walkthrough
1. Admin: Inventory → buy 60 kg flour at ₹45/kg.
2. Production: Production → record 40 kg flour, 10.5 L oil, 1.2 kg spice, 188 good packets, 6 damaged pouches, 9 cartons, ₹1,200 labour, ₹600 gas/power.
3. Salesman: Orders → Retailer A, 150 packets.
4. Admin: Orders → approve, invoice and dispatch.
5. Salesman: Orders → Distributor B, 120 packets. Admin approval should show stock shortage.
6. Admin: Payments → record ₹4,000 against Retailer A invoice.
7. Auditor: Reports and Payments → inspect GST, stock, production and outstanding figures.

## Important limitations
This is a learning prototype, not production-ready accounting software. The benchmark flow is implemented but must be tested on your machine before submission. It is currently centered on one product and one BOM. It does not yet include invoice PDF generation, complete edit/cancel audit trails, offline order sync, batch/expiry handling, full costing with inventory valuation, ageing buckets, Tally integration, or deployment. Do not claim those features are complete. The demo credentials are for local testing only; configure a strong SECRET_KEY and proper security before hosting.
