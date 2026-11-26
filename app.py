
from flask import Flask, request, redirect, url_for, session, flash, render_template_string, abort, Response
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime
import sqlite3, os, csv, io

ROOT=os.path.dirname(os.path.abspath(__file__))
DB=os.path.join(ROOT,"factory.db")
app=Flask(__name__)
app.secret_key=os.environ.get("SECRET_KEY","dev-only-change-before-deployment")

def connect():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; c.execute("PRAGMA foreign_keys=ON"); return c
def dec(x): return Decimal(str(x))
def amt(x): return dec(x).quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)
def stamp(): return datetime.now().isoformat(timespec="seconds")
def money(x): return f"₹{amt(x):,.2f}"

def init():
    c=connect()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,username TEXT UNIQUE,password_hash TEXT,role TEXT);
    CREATE TABLE IF NOT EXISTS customers(id INTEGER PRIMARY KEY,name TEXT,state TEXT,kind TEXT);
    CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY,name TEXT,pack TEXT,price_paise INTEGER,gst_rate INTEGER,hsn TEXT);
    CREATE TABLE IF NOT EXISTS materials(id INTEGER PRIMARY KEY,name TEXT,unit TEXT,rate_paise INTEGER,balance REAL);
    CREATE TABLE IF NOT EXISTS bom(product_id INTEGER,material_id INTEGER,qty REAL,PRIMARY KEY(product_id,material_id));
    CREATE TABLE IF NOT EXISTS finished_stock(product_id INTEGER PRIMARY KEY,balance INTEGER);
    CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY AUTOINCREMENT,salesman_id INTEGER,customer_id INTEGER,status TEXT,created TEXT);
    CREATE TABLE IF NOT EXISTS order_items(order_id INTEGER,product_id INTEGER,qty INTEGER,unit_price_paise INTEGER);
    CREATE TABLE IF NOT EXISTS invoices(id INTEGER PRIMARY KEY AUTOINCREMENT,order_id INTEGER UNIQUE,invoice_no TEXT UNIQUE,taxable_paise INTEGER,cgst_paise INTEGER,sgst_paise INTEGER,igst_paise INTEGER,total_paise INTEGER,created TEXT);
    CREATE TABLE IF NOT EXISTS payments(id INTEGER PRIMARY KEY AUTOINCREMENT,invoice_id INTEGER,amount_paise INTEGER,created TEXT);
    CREATE TABLE IF NOT EXISTS production_runs(id INTEGER PRIMARY KEY AUTOINCREMENT,product_id INTEGER,expected INTEGER,actual INTEGER,labour_paise INTEGER,utilities_paise INTEGER,created TEXT);
    CREATE TABLE IF NOT EXISTS stock_ledger(id INTEGER PRIMARY KEY AUTOINCREMENT,item_type TEXT,item_id INTEGER,qty REAL,unit TEXT,source TEXT,source_id INTEGER,note TEXT,created TEXT);
    """)
    if c.execute("SELECT COUNT(*) FROM users").fetchone()[0]==0:
        users=[("admin","admin123","admin"),("salesman","sales123","salesman"),("production","prod123","production"),("auditor","audit123","auditor"),("owner","owner123","owner")]
        c.executemany("INSERT INTO users(username,password_hash,role) VALUES(?,?,?)",[(u,generate_password_hash(p),r) for u,p,r in users])
        c.executemany("INSERT INTO customers(name,state,kind) VALUES(?,?,?)",[("Retailer A","Tamil Nadu","Retailer"),("Distributor B","Karnataka","Distributor")])
        c.execute("INSERT INTO products(name,pack,price_paise,gst_rate,hsn) VALUES('Murukku','200 g',5000,5,'190590')")
        # rates in paise for money; stock in native units
        c.executemany("INSERT INTO materials(name,unit,rate_paise,balance) VALUES(?,?,?,?)",[
          ("Flour","kg",4200,100),("Cooking oil","litre",14000,30),("Salt and spice mix","kg",20000,5),
          ("200 g pouch","piece",250,500),("Carton (20 packets)","piece",1500,30)])
        c.execute("INSERT INTO finished_stock(product_id,balance) VALUES(1,50)")
        c.executemany("INSERT INTO bom(product_id,material_id,qty) VALUES(1,?,?)",[(1,40),(2,10),(3,1.2),(4,200),(5,10)])
    c.commit(); c.close()

def require(*roles):
    def wrap(fn):
        @wraps(fn)
        def inner(*a,**k):
            if not session.get("uid"): return redirect(url_for("login"))
            if roles and session.get("role") not in roles: abort(403)
            return fn(*a,**k)
        return inner
    return wrap

STYLE="""<meta name=viewport content='width=device-width, initial-scale=1'><style>
*{box-sizing:border-box}body{font:15px system-ui,Arial;margin:0;background:#f3f5f7;color:#17212b}
header{background:#12304a;color:white;padding:15px 4%;display:flex;gap:14px;justify-content:space-between;flex-wrap:wrap}
nav a{color:white;margin-right:12px;text-decoration:none}.wrap{max-width:1100px;margin:22px auto;padding:0 14px}
.card{background:white;border-radius:10px;padding:18px;margin:14px 0;box-shadow:0 2px 8px #0001}
input,select,button{font:inherit;padding:9px;margin:4px;border:1px solid #cbd3da;border-radius:6px}
button,.btn{background:#155e91;color:white;border:0;padding:10px 13px;border-radius:6px;cursor:pointer;text-decoration:none}
table{border-collapse:collapse;width:100%;overflow:auto}th,td{text-align:left;padding:9px;border-bottom:1px solid #e1e5e8}th{background:#f8fafb}
.notice{background:#e7f3ff;padding:10px;border-radius:6px}.muted{color:#687783}.danger{color:#a42a20}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px}
</style>"""
def page(title,body):
    nav=""
    if session.get("uid"):
        nav="<a href='/'>Home</a><a href='/orders'>Orders</a><a href='/production'>Production</a><a href='/inventory'>Inventory</a><a href='/payments'>Payments</a><a href='/reports'>Reports</a><a href='/logout'>Logout</a>"
    msgs="".join(f"<p class='notice'>{m}</p>" for m in []) # flashes rendered below
    return render_template_string(f"""<!doctype html><html><head><title>{title}</title>{STYLE}</head><body>
    <header><b>Order-to-Audit | Factory Prototype</b><nav>{nav}</nav></header><main class=wrap>
    {{% for m in get_flashed_messages() %}}<p class=notice>{{{{m}}}}</p>{{% endfor %}}
    {body}</main></body></html>""")

@app.route("/login",methods=["GET","POST"])
def login():
    if request.method=="POST":
        c=connect(); u=c.execute("SELECT * FROM users WHERE username=?",(request.form["username"].strip(),)).fetchone(); c.close()
        if u and check_password_hash(u["password_hash"],request.form["password"]):
            session.update(uid=u["id"],user=u["username"],role=u["role"]); return redirect("/")
        flash("Login failed. Check your username and password.")
    return page("Login","""<div class=card style='max-width:460px;margin:50px auto'><h1>Sign in</h1><form method=post>
    <p><input name=username placeholder=Username required></p><p><input name=password type=password placeholder=Password required></p><button>Login</button></form>
    <p class=muted>Demo accounts: admin/admin123 · salesman/sales123 · production/prod123 · auditor/audit123 · owner/owner123</p></div>""")
@app.route("/logout")
def logout(): session.clear(); return redirect("/login")

@app.route("/")
@require()
def home():
    c=connect()
    stock=c.execute("SELECT balance FROM finished_stock WHERE product_id=1").fetchone()[0]
    pending=c.execute("SELECT COUNT(*) FROM orders WHERE status='Submitted'").fetchone()[0]
    mats=c.execute("SELECT name,balance,unit FROM materials ORDER BY id").fetchall()
    c.close()
    rows="".join(f"<tr><td>{m['name']}</td><td>{m['balance']:g} {m['unit']}</td></tr>" for m in mats)
    return page("Overview",f"""<h1>Factory overview</h1><div class=grid>
    <div class=card><h3>Finished goods</h3><p><b>{stock} packets</b></p></div>
    <div class=card><h3>Orders awaiting approval</h3><p><b>{pending}</b></p></div></div>
    <div class=card><h2>Raw-material balances</h2><table><tr><th>Material</th><th>Balance</th></tr>{rows}</table></div>
    <p class=muted>Signed in as {session['user']} ({session['role']}). Use the navigation to test the workflows.</p>""")

@app.route("/orders",methods=["GET","POST"])
@require("salesman","admin","owner")
def orders():
    c=connect()
    if request.method=="POST":
        cid=int(request.form["customer_id"]); qty=int(request.form["qty"])
        if qty<=0: flash("Quantity must be positive.")
        else:
            c.execute("INSERT INTO orders(salesman_id,customer_id,status,created) VALUES(?,?,?,?)",(session["uid"],cid,"Submitted",stamp()))
            oid=c.execute("SELECT last_insert_rowid()").fetchone()[0]
            p=c.execute("SELECT * FROM products LIMIT 1").fetchone()
            c.execute("INSERT INTO order_items VALUES(?,?,?,?)",(oid,p["id"],qty,p["price_paise"]))
            c.commit(); flash(f"Order #{oid} submitted.")
    customers=c.execute("SELECT * FROM customers").fetchall()
    records=c.execute("""SELECT o.id,o.status,c.name customer,oi.qty FROM orders o JOIN customers c ON c.id=o.customer_id JOIN order_items oi ON oi.order_id=o.id ORDER BY o.id DESC""").fetchall()
    c.close()
    opts="".join(f"<option value={x['id']}>{x['name']} — {x['state']}</option>" for x in customers)
    rows="".join(f"<tr><td>{r['id']}</td><td>{r['customer']}</td><td>{r['qty']}</td><td>{r['status']}</td><td>{('<form method=post action=/approve/'+str(r['id'])+'><button>Approve + invoice + dispatch</button></form>') if session['role'] in ('admin','owner') and r['status']=='Submitted' else ''}</td></tr>" for r in records)
    form=f"""<div class=card><h2>Place order</h2><form method=post><select name=customer_id>{opts}</select>
    <input type=number name=qty min=1 value=150 required><button>Submit</button></form></div>""" if session["role"] in ("salesman","admin","owner") else ""
    return page("Orders",f"<h1>Orders</h1>{form}<div class=card><h2>Orders</h2><table><tr><th>ID</th><th>Customer</th><th>Qty</th><th>Status</th><th>Action</th></tr>{rows}</table></div>")

@app.route("/approve/<int:oid>",methods=["POST"])
@require("admin","owner")
def approve(oid):
    c=connect()
    try:
        c.execute("BEGIN IMMEDIATE")
        o=c.execute("""SELECT o.*,cu.state,oi.product_id,oi.qty,oi.unit_price_paise FROM orders o JOIN customers cu ON cu.id=o.customer_id JOIN order_items oi ON oi.order_id=o.id WHERE o.id=?""",(oid,)).fetchone()
        if not o: abort(404)
        if o["status"]!="Submitted": flash("Order is already processed.")
        else:
            stock=c.execute("SELECT balance FROM finished_stock WHERE product_id=?",(o["product_id"],)).fetchone()[0]
            if o["qty"]>stock: flash(f"Insufficient stock: {stock} available; shortage {o['qty']-stock}. No invoice or dispatch created.")
            else:
                taxable=o["qty"]*o["unit_price_paise"]
                tax=(taxable*5+50)//100 # total GST in paise, rounded half-up
                if o["state"]=="Tamil Nadu": cgst=(tax+1)//2; sgst=tax-cgst; igst=0
                else: cgst=sgst=0; igst=tax
                total=taxable+cgst+sgst+igst
                invoice=f"FY26-27-{oid:04d}"
                c.execute("INSERT INTO invoices(order_id,invoice_no,taxable_paise,cgst_paise,sgst_paise,igst_paise,total_paise,created) VALUES(?,?,?,?,?,?,?,?)",(oid,invoice,taxable,cgst,sgst,igst,total,stamp()))
                c.execute("UPDATE orders SET status='Dispatched' WHERE id=?",(oid,))
                c.execute("UPDATE finished_stock SET balance=balance-? WHERE product_id=?",(o["qty"],o["product_id"]))
                c.execute("INSERT INTO stock_ledger(item_type,item_id,qty,unit,source,source_id,note,created) VALUES('Finished goods',? ,?,'packet','Dispatch',?,?,?)",(o["product_id"],-o["qty"],oid,f"Invoice {invoice}",stamp()))
                flash(f"Invoice {invoice} created; dispatch recorded. Total {money(Decimal(total)/100)}.")
        c.commit()
    except Exception:
        c.rollback(); raise
    finally: c.close()
    return redirect("/orders")

@app.route("/production",methods=["GET","POST"])
@require("production","admin","owner")
def production():
    c=connect()
    if request.method=="POST":
        vals={k:float(request.form[k]) for k in ("flour","oil","spice")}
        actual=int(request.form["actual"]); damaged=int(request.form["damaged"]); cartons=int(request.form["cartons"])
        labour=int(amt(request.form["labour"])*100); utilities=int(amt(request.form["utilities"])*100)
        if min(vals.values())<0 or min(actual,damaged,cartons)<0: flash("Values cannot be negative.")
        else:
            c.execute("BEGIN IMMEDIATE")
            needs={1:vals["flour"],2:vals["oil"],3:vals["spice"],4:actual+damaged,5:cartons}
            balances={r["id"]:r["balance"] for r in c.execute("SELECT id,balance FROM materials")}
            shortage=[f"{c.execute('SELECT name FROM materials WHERE id=?',(mid,)).fetchone()[0]}: need {q}, have {balances[mid]}" for mid,q in needs.items() if q>balances[mid]]
            if shortage:
                c.rollback(); flash("Insufficient material stock. "+"; ".join(shortage))
            else:
                c.execute("INSERT INTO production_runs(product_id,expected,actual,labour_paise,utilities_paise,created) VALUES(1,200,?,?,?,?)",(actual,labour,utilities,stamp()))
                runid=c.execute("SELECT last_insert_rowid()").fetchone()[0]
                for mid,q in needs.items():
                    c.execute("UPDATE materials SET balance=balance-? WHERE id=?",(q,mid))
                    unit=c.execute("SELECT unit FROM materials WHERE id=?",(mid,)).fetchone()[0]
                    c.execute("INSERT INTO stock_ledger(item_type,item_id,qty,unit,source,source_id,note,created) VALUES('Raw material',?,?,?,'Production run',?,?,?)",(mid,-q,unit,runid,"Material consumption",stamp()))
                c.execute("UPDATE finished_stock SET balance=balance+? WHERE product_id=1",(actual,))
                c.execute("INSERT INTO stock_ledger(item_type,item_id,qty,unit,source,source_id,note,created) VALUES('Finished goods',1,?,'packet','Production run',?,'Good output',?)",(actual,runid,stamp()))
                c.commit(); flash(f"Run #{runid} saved. Expected 200, actual {actual}; yield variance {(actual-200)/200*100:.1f}%.")
    runs=c.execute("SELECT * FROM production_runs ORDER BY id DESC").fetchall(); c.close()
    rows="".join(f"<tr><td>{r['id']}</td><td>{r['expected']}</td><td>{r['actual']}</td><td>{(r['actual']-r['expected'])/r['expected']*100:.1f}%</td><td>{money(Decimal(r['labour_paise']+r['utilities_paise'])/100)}</td></tr>" for r in runs)
    return page("Production",f"""<h1>Production</h1><div class=card><h2>Record run — Murukku 200 g</h2>
    <p>Benchmark standard: 40 kg flour, 10 L oil, 1.2 kg spice, expected output 200 packets.</p>
    <form method=post><label>Flour kg <input name=flour type=number step=.1 value=40 required></label>
    <label>Oil L <input name=oil type=number step=.1 value=10.5 required></label><label>Spice kg <input name=spice type=number step=.1 value=1.2 required></label><br>
    <label>Good packets <input name=actual type=number value=188 required></label><label>Damaged pouches <input name=damaged type=number value=6 required></label><label>Cartons <input name=cartons type=number value=9 required></label><br>
    <label>Labour ₹ <input name=labour type=number step=.01 value=1200 required></label><label>Gas/power ₹ <input name=utilities type=number step=.01 value=600 required></label><button>Save run</button></form></div>
    <div class=card><h2>Run history</h2><table><tr><th>Run</th><th>Expected</th><th>Actual</th><th>Yield variance</th><th>Labour + utilities</th></tr>{rows}</table></div>""")

@app.route("/inventory",methods=["GET","POST"])
@require()
def inventory():
    c=connect()
    if request.method=="POST":
        if session["role"] not in ("admin","owner"): abort(403)
        mid=int(request.form["mid"]); qty=float(request.form["qty"]); rate=int(amt(request.form["rate"])*100)
        m=c.execute("SELECT * FROM materials WHERE id=?",(mid,)).fetchone()
        if qty<=0: flash("Purchase quantity must be positive.")
        else:
            c.execute("UPDATE materials SET balance=balance+?,rate_paise=? WHERE id=?",(qty,rate,mid))
            c.execute("INSERT INTO stock_ledger(item_type,item_id,qty,unit,source,source_id,note,created) VALUES('Raw material',?,?,?,'Purchase',NULL,'Purchase entry',?)",(mid,qty,m["unit"],stamp()))
            c.commit(); flash(f"Purchase recorded: {qty:g} {m['unit']} {m['name']}.")
    mats=c.execute("SELECT * FROM materials").fetchall()
    ledger=c.execute("SELECT * FROM stock_ledger ORDER BY id DESC LIMIT 50").fetchall(); c.close()
    opts="".join(f"<option value={m['id']}>{m['name']}</option>" for m in mats)
    form=f"""<div class=card><h2>Record purchase</h2><form method=post><select name=mid>{opts}</select><input name=qty type=number step=.01 min=.01 placeholder=Quantity required><input name=rate type=number step=.01 min=0 placeholder='Rate ₹ per unit' required><button>Record</button></form></div>""" if session["role"] in ("admin","owner") else ""
    mrows="".join(f"<tr><td>{m['name']}</td><td>{m['balance']:g} {m['unit']}</td><td>{money(Decimal(m['rate_paise'])/100)}</td></tr>" for m in mats)
    lrows="".join(f"<tr><td>{r['item_type']}</td><td>{r['item_id']}</td><td>{r['qty']:g} {r['unit']}</td><td>{r['source']}</td><td>{r['note']}</td><td>{r['created']}</td></tr>" for r in ledger)
    return page("Inventory",f"<h1>Inventory</h1>{form}<div class=card><h2>Current raw stock</h2><table><tr><th>Item</th><th>Balance</th><th>Rate</th></tr>{mrows}</table></div><div class=card><h2>Recent stock ledger</h2><table><tr><th>Type</th><th>ID</th><th>Movement</th><th>Source</th><th>Note</th><th>Time</th></tr>{lrows}</table></div>")

@app.route("/payments",methods=["GET","POST"])
@require("admin","owner","auditor")
def payments():
    c=connect()
    if request.method=="POST":
        iid=int(request.form["invoice_id"]); paise=int(amt(request.form["amount"])*100)
        inv=c.execute("SELECT * FROM invoices WHERE id=?",(iid,)).fetchone()
        paid=c.execute("SELECT COALESCE(SUM(amount_paise),0) FROM payments WHERE invoice_id=?",(iid,)).fetchone()[0]
        if not inv or paise<=0 or paid+paise>inv["total_paise"]: flash("Invalid payment or payment exceeds outstanding amount.")
        else:
            c.execute("INSERT INTO payments(invoice_id,amount_paise,created) VALUES(?,?,?)",(iid,paise,stamp())); c.commit(); flash("Payment recorded.")
    invs=c.execute("""SELECT i.id,i.invoice_no,i.total_paise,c.name FROM invoices i JOIN orders o ON o.id=i.order_id JOIN customers c ON c.id=o.customer_id ORDER BY i.id""").fetchall()
    rows=[]
    for i in invs:
        paid=c.execute("SELECT COALESCE(SUM(amount_paise),0) FROM payments WHERE invoice_id=?",(i["id"],)).fetchone()[0]
        rows.append((i,paid))
    c.close()
    opts="".join(f"<option value={i['id']}>{i['invoice_no']} — {i['name']} — outstanding {money(Decimal(i['total_paise']-p)/100)}</option>" for i,p in rows if p<i["total_paise"])
    form=f"<div class=card><h2>Record collection</h2><form method=post><select name=invoice_id>{opts}</select><input name=amount type=number min=.01 step=.01 placeholder='Amount ₹' required><button>Record payment</button></form></div>" if opts else "<div class=card>No invoices with outstanding balance.</div>"
    table="".join(f"<tr><td>{i['invoice_no']}</td><td>{i['name']}</td><td>{money(Decimal(i['total_paise'])/100)}</td><td>{money(Decimal(p)/100)}</td><td>{money(Decimal(i['total_paise']-p)/100)}</td></tr>" for i,p in rows)
    return page("Payments",f"<h1>Payments & receivables</h1>{form}<div class=card><table><tr><th>Invoice</th><th>Customer</th><th>Total</th><th>Paid</th><th>Outstanding</th></tr>{table}</table></div>")

@app.route("/reports")
@require("admin","owner","auditor")
def reports():
    c=connect()
    invoices=c.execute("""SELECT i.*,cu.name customer FROM invoices i JOIN orders o ON o.id=i.order_id JOIN customers cu ON cu.id=o.customer_id ORDER BY i.id""").fetchall()
    total=c.execute("SELECT COALESCE(SUM(taxable_paise),0),COALESCE(SUM(total_paise),0) FROM invoices").fetchone()
    stock=c.execute("SELECT balance FROM finished_stock WHERE product_id=1").fetchone()[0]
    runs=c.execute("SELECT * FROM production_runs ORDER BY id").fetchall()
    mats=c.execute("SELECT * FROM materials").fetchall()
    c.close()
    it="".join(f"<tr><td>{i['invoice_no']}</td><td>{i['customer']}</td><td>{money(Decimal(i['taxable_paise'])/100)}</td><td>{money(Decimal(i['cgst_paise'])/100)}</td><td>{money(Decimal(i['sgst_paise'])/100)}</td><td>{money(Decimal(i['igst_paise'])/100)}</td><td>{money(Decimal(i['total_paise'])/100)}</td></tr>" for i in invoices)
    rt="".join(f"<tr><td>{r['id']}</td><td>{r['expected']}</td><td>{r['actual']}</td><td>{(r['actual']-r['expected'])/r['expected']*100:.1f}%</td><td>{money(Decimal(r['labour_paise']+r['utilities_paise'])/100)}</td></tr>" for r in runs)
    return page("Reports",f"""<h1>Reports</h1><div class=card><h2>Sales and GST</h2><p>Taxable sales <b>{money(Decimal(total[0])/100)}</b> · Invoice total <b>{money(Decimal(total[1])/100)}</b> · Finished stock <b>{stock}</b></p>
    <p><a class=btn href=/export/invoices.csv>Download invoice CSV</a> <a class=btn href=/export/stock.csv>Download stock CSV</a></p>
    <table><tr><th>Invoice</th><th>Customer</th><th>Taxable</th><th>CGST</th><th>SGST</th><th>IGST</th><th>Total</th></tr>{it}</table></div>
    <div class=card><h2>Production</h2><table><tr><th>Run</th><th>Expected</th><th>Actual</th><th>Yield variance</th><th>Labour+utilities</th></tr>{rt}</table></div>
    <p class=muted>Prototype: costing is not yet a full FIFO/weighted-average ledger valuation; ageing, PDF invoices, full audit event log and robust financial-year numbering remain to be completed.</p>""")

@app.route("/export/<kind>.csv")
@require("admin","owner","auditor")
def export(kind):
    c=connect(); out=io.StringIO(); w=csv.writer(out)
    if kind=="invoices":
        w.writerow(["Invoice","Customer","Taxable ₹","CGST ₹","SGST ₹","IGST ₹","Total ₹"])
        rows=c.execute("""SELECT i.*,cu.name FROM invoices i JOIN orders o ON o.id=i.order_id JOIN customers cu ON cu.id=o.customer_id""")
        for r in rows: w.writerow([r["invoice_no"],r["name"],r["taxable_paise"]/100,r["cgst_paise"]/100,r["sgst_paise"]/100,r["igst_paise"]/100,r["total_paise"]/100])
    elif kind=="stock":
        w.writerow(["Material","Balance","Unit","Rate ₹"])
        for r in c.execute("SELECT * FROM materials"): w.writerow([r["name"],r["balance"],r["unit"],r["rate_paise"]/100])
        w.writerow(["Finished goods","Murukku 200 g",c.execute("SELECT balance FROM finished_stock WHERE product_id=1").fetchone()[0],"packets"])
    else: abort(404)
    c.close()
    return Response(out.getvalue(),mimetype="text/csv",headers={"Content-Disposition":f"attachment; filename={kind}.csv"})

@app.errorhandler(403)
def forbidden(e): return page("Access denied","<div class=card><h1>Access denied</h1><p>Your role cannot access this page.</p></div>"),403

if __name__=="__main__":
    init()
    app.run(host="127.0.0.1",port=5000,debug=False)
