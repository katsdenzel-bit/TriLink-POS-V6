
import os, secrets, string, csv, io, datetime as dt
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_file
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('FLASK_SECRET','dev-key')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///trilink.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "admin_login"

BUSINESS_EMAIL=os.getenv('BUSINESS_EMAIL','katsdenzel@gmail.com')
BUSINESS_PHONE=os.getenv('BUSINESS_PHONE','0771 611570')

# Models
class Admin(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)  # store hashed in production

class Plan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True)
    name = db.Column(db.String(100))
    price = db.Column(db.Integer)  # UGX
    duration_hours = db.Column(db.Integer)

class Voucher(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(24), unique=True, index=True)
    plan_code = db.Column(db.String(50))
    is_redeemed = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=dt.datetime.utcnow)

class Purchase(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    phone = db.Column(db.String(50))
    plan_code = db.Column(db.String(50))
    plan_name = db.Column(db.String(100))
    amount = db.Column(db.Integer)
    voucher_code = db.Column(db.String(24))
    created_at = db.Column(db.DateTime, default=dt.datetime.utcnow)

class Device(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    phone = db.Column(db.String(50))
    mac = db.Column(db.String(50), unique=True)
    blocked = db.Column(db.Boolean, default=False)

class Session(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    phone = db.Column(db.String(50))
    mac = db.Column(db.String(50))
    voucher_code = db.Column(db.String(24))
    plan_code = db.Column(db.String(50))
    started_at = db.Column(db.DateTime, default=dt.datetime.utcnow)
    expires_at = db.Column(db.DateTime)
    active = db.Column(db.Boolean, default=True)
    bytes_used = db.Column(db.Integer, default=0)  # placeholder for future

class Loyalty(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    phone = db.Column(db.String(50), unique=True)
    points = db.Column(db.Integer, default=0)  # 1 point per 1000 UGX
    last_purchase = db.Column(db.DateTime)

@login_manager.user_loader
def load_user(uid):
    return Admin.query.get(int(uid))

def seed():
    db.create_all()
    # seed admin
    if not Admin.query.first():
        admin = Admin(email=os.getenv('ADMIN_EMAIL','admin@example.com'),
                      password=os.getenv('ADMIN_PASSWORD','admin123'))
        db.session.add(admin)
    # seed plans
    defaults = [
        dict(code='daily', name='Instant Surf (Daily)', price=1500, duration_hours=24),
        dict(code='weekly', name='Flexi Surf (Weekly)', price=9975, duration_hours=24*7),
        dict(code='monthly', name='Endless Surf (Monthly)', price=40500, duration_hours=24*30),
    ]
    for d in defaults:
        p = Plan.query.filter_by(code=d['code']).first()
        if not p:
            db.session.add(Plan(**d))
    db.session.commit()

@app.context_processor
def inject_globals():
    plans = {p.code:p for p in Plan.query.all()}
    return dict(plans=plans, year=dt.datetime.utcnow().year, business_email=BUSINESS_EMAIL, business_phone=BUSINESS_PHONE)

@app.route('/')
def index():
    return render_template('index.html', title="TriLink — Home")

@app.route('/pricing')
def pricing():
    return render_template('pricing.html', title="TriLink — Plans")

def random_code(n=12):
    alphabet = string.ascii_uppercase + string.digits
    return ''.join(secrets.choice(alphabet) for _ in range(n))

@app.route('/buy', methods=['POST'])
def buy():
    phone = request.form['phone'].strip()
    mac = request.form.get('mac','').strip()
    plan_code = request.form['plan_code']
    plan = Plan.query.filter_by(code=plan_code).first_or_404()

    # create voucher + purchase
    code = random_code(12)
    db.session.add(Voucher(code=code, plan_code=plan_code))
    purchase = Purchase(phone=phone, plan_code=plan_code, plan_name=plan.name, amount=plan.price, voucher_code=code)
    db.session.add(purchase)

    # loyalty
    lp = Loyalty.query.filter_by(phone=phone).first()
    add_points = max(1, plan.price//1000)
    if not lp:
        lp = Loyalty(phone=phone, points=add_points, last_purchase=dt.datetime.utcnow())
        db.session.add(lp)
    else:
        lp.points += add_points
        lp.last_purchase = dt.datetime.utcnow()

    # device registration (optional)
    if mac:
        d = Device.query.filter_by(mac=mac).first()
        if not d:
            db.session.add(Device(phone=phone, mac=mac))

    db.session.commit()
    flash(f"Voucher generated: {code}. Use it on the Redeem page.", "success")
    return redirect(url_for('index'))

@app.route('/redeem', methods=['GET','POST'])
def redeem():
    session_id=None
    if request.method=='POST':
        code = request.form['code'].strip().upper()
        phone = request.form['phone'].strip()
        mac = request.form['mac'].strip().lower()

        # device block check
        dev = Device.query.filter_by(mac=mac).first()
        if dev and dev.blocked:
            flash("Device is blocked. Contact support.", "error")
            return redirect(url_for('redeem'))

        v = Voucher.query.filter_by(code=code).first()
        if not v or v.is_redeemed:
            flash("Invalid or already used voucher.", "error")
            return redirect(url_for('redeem'))

        plan = Plan.query.filter_by(code=v.plan_code).first()
        now = dt.datetime.utcnow()
        expires = now + dt.timedelta(hours=plan.duration_hours)
        s = Session(phone=phone, mac=mac, voucher_code=code, plan_code=v.plan_code, started_at=now, expires_at=expires, active=True)
        v.is_redeemed=True
        db.session.add(s)
        db.session.commit()
        session_id = str(s.id)
        flash("Session started! Enjoy unlimited browsing.", "success")
    return render_template('redeem.html', session_id=session_id, title="Redeem Voucher")

@app.route('/api/heartbeat', methods=['POST'])
def api_heartbeat():
    sid = request.json.get('session_id')
    s = Session.query.get(int(sid)) if sid else None
    now = dt.datetime.utcnow()
    if not s:
        return jsonify(active=False)
    if not s.active or now >= s.expires_at:
        s.active=False
        db.session.commit()
        return jsonify(active=False)
    remaining = int((s.expires_at - now).total_seconds())
    return jsonify(active=True, remaining_seconds=remaining)

@app.route('/disconnected')
def disconnected():
    return render_template('disconnected.html', title="Disconnected")

@app.route('/loyalty', methods=['GET','POST'])
def loyalty():
    data=None
    if request.method=='POST':
        phone=request.form['phone'].strip()
        lp=Loyalty.query.filter_by(phone=phone).first()
        rewards=[]
        tier="Bronze"
        if lp:
            if lp.points>=400: tier="Silver"
            if lp.points>=1200: tier="Gold"
            # milestone rewards (simplified, based on months purchased count)
            months = Purchase.query.filter_by(phone=phone, plan_code='monthly').count()
            if months>=12: rewards.append("Free 1-week Endless Surf voucher")
            elif months>=6: rewards.append("Free 3-day access")
            elif months>=3: rewards.append("Free 1-day access")
            data=dict(points=lp.points, tier=tier, rewards=rewards)
        else:
            data=dict(points=0, tier="Bronze", rewards=[])
    return render_template('loyalty.html', loyalty=data, title="Loyalty")

# Admin
@app.route('/admin/login', methods=['GET','POST'])
def admin_login():
    if request.method=='POST':
        email=request.form['email'].strip().lower()
        pw=request.form['password']
        admin=Admin.query.filter_by(email=email, password=pw).first()
        if admin:
            login_user(admin)
            return redirect(url_for('admin_dashboard'))
        flash("Invalid credentials", "error")
    return render_template('admin_login.html', title="Admin Login")

@app.route('/admin/logout')
@login_required
def admin_logout():
    logout_user()
    return redirect(url_for('admin_login'))

@app.route('/admin')
@login_required
def admin_dashboard():
    recent = Purchase.query.order_by(Purchase.created_at.desc()).limit(20).all()
    devices = Device.query.order_by(Device.id.desc()).all()
    return render_template('admin_dashboard.html', recent=recent, devices=devices, title="Admin Dashboard")

@app.route('/admin/pricing', methods=['POST'])
@login_required
def admin_pricing():
    for code in ['daily','weekly','monthly']:
        val=request.form.get(code)
        if val:
            p=Plan.query.filter_by(code=code).first()
            try:
                p.price=int(val)
                db.session.add(p)
            except: pass
    db.session.commit()
    flash("Pricing updated.", "success")
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/vouchers', methods=['POST'])
@login_required
def admin_vouchers():
    plan_code=request.form['plan_code']
    qty=int(request.form.get('qty', '1'))
    codes=[]
    for _ in range(qty):
        code=random_code(12)
        db.session.add(Voucher(code=code, plan_code=plan_code))
        codes.append(code)
    db.session.commit()
    flash(f"Generated {qty} vouchers for {plan_code}: " + ', '.join(codes[:5]) + ("..." if qty>5 else ""), "success")
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/devices/toggle', methods=['POST'])
@login_required
def admin_devices_toggle():
    mac=request.form['mac'].lower()
    d=Device.query.filter_by(mac=mac).first()
    if d:
        d.blocked=not d.blocked
        db.session.commit()
        flash(("Blocked" if d.blocked else "Unblocked")+f" {mac}", "success")
    return redirect(url_for('admin_dashboard'))

def _report_query_date(date):
    start=dt.datetime.combine(date, dt.time.min)
    end=dt.datetime.combine(date, dt.time.max)
    rows=Purchase.query.filter(Purchase.created_at>=start, Purchase.created_at<=end).order_by(Purchase.created_at).all()
    total=sum(r.amount for r in rows)
    return rows, total

def _report_query_month(year, month):
    start=dt.datetime(year, month, 1)
    if month==12:
        end=dt.datetime(year+1,1,1)-dt.timedelta(seconds=1)
    else:
        end=dt.datetime(year, month+1,1)-dt.timedelta(seconds=1)
    rows=Purchase.query.filter(Purchase.created_at>=start, Purchase.created_at<=end).order_by(Purchase.created_at).all()
    total=sum(r.amount for r in rows)
    return rows, total

@app.route('/admin/reports')
@login_required
def admin_reports():
    date_str=request.args.get('date')
    month_str=request.args.get('month')
    rows=[]; total=0; scope=""
    if date_str:
        d=dt.datetime.strptime(date_str, "%Y-%m-%d").date()
        rows,total=_report_query_date(d)
        scope=f"Daily ({d.isoformat()})"
    elif month_str:
        y,m=map(int, month_str.split('-'))
        rows,total=_report_query_month(y,m)
        scope=f"Monthly ({month_str})"
    return render_template('reports.html', rows=rows, total=total, scope=scope or "Select a range")

@app.route('/admin/export.csv')
@login_required
def admin_export_csv():
    output=io.StringIO()
    writer=csv.writer(output)
    writer.writerow(['created_at','phone','plan_name','amount','voucher_code'])
    for r in Purchase.query.order_by(Purchase.created_at).all():
        writer.writerow([r.created_at, r.phone, r.plan_name, r.amount, r.voucher_code])
    mem=io.BytesIO(output.getvalue().encode('utf-8'))
    mem.seek(0)
    return send_file(mem, mimetype='text/csv', as_attachment=True, download_name='transactions.csv')

@app.before_request
def enforce_expiry():
    # server-side: mark sessions expired if past due
    now=dt.datetime.utcnow()
    for s in Session.query.filter_by(active=True).all():
        if now>=s.expires_at:
            s.active=False
    db.session.commit()

if __name__ == '__main__':
    with app.app_context():
        seed()
    app.run(debug=True)
