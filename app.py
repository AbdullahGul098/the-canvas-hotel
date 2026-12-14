import os
from datetime import datetime, date
from decimal import Decimal
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from flask_wtf.csrf import CSRFProtect

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-before-deployment")
database_url = os.environ.get("DATABASE_URL", "sqlite:///the_canvas.db")
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
CSRFProtect(app)

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="admin")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Room(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    room_number = db.Column(db.String(30), unique=True, nullable=False)
    room_type = db.Column(db.String(80), nullable=False)
    rate = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    status = db.Column(db.String(20), nullable=False, default="Available")

class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    guest_name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(40))
    room_id = db.Column(db.Integer, db.ForeignKey("room.id"), nullable=False)
    check_in = db.Column(db.Date, nullable=False)
    check_out = db.Column(db.Date, nullable=False)
    total_amount = db.Column(db.Numeric(10, 2), nullable=False)
    amount_paid = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    status = db.Column(db.String(20), nullable=False, default="Booked")
    room = db.relationship("Room", backref="bookings")

class Expense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    category = db.Column(db.String(80), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    expense_date = db.Column(db.Date, nullable=False, default=date.today)
    note = db.Column(db.String(500))

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

@app.template_filter("money")
def money(value):
    return f"Rs. {Decimal(value or 0):,.2f}"

@app.route("/")
def home():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = User.query.filter_by(username=request.form.get("username", "").strip()).first()
        if user and user.check_password(request.form.get("password", "")):
            login_user(user)
            return redirect(url_for("dashboard"))
        flash("Incorrect username or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    rooms = Room.query.count()
    bookings = Booking.query.count()
    revenue = db.session.query(db.func.coalesce(db.func.sum(Booking.amount_paid), 0)).scalar()
    expenses = db.session.query(db.func.coalesce(db.func.sum(Expense.amount), 0)).scalar()
    recent = Booking.query.order_by(Booking.id.desc()).limit(5).all()
    return render_template("dashboard.html", rooms=rooms, bookings=bookings,
                           revenue=revenue, expenses=expenses,
                           profit=Decimal(revenue) - Decimal(expenses), recent=recent)

@app.route("/rooms", methods=["GET", "POST"])
@login_required
def rooms_page():
    if request.method == "POST":
        number = request.form.get("room_number", "").strip()
        kind = request.form.get("room_type", "").strip()
        try:
            rate = Decimal(request.form.get("rate", "0"))
            if not number or not kind or rate < 0:
                raise ValueError()
            db.session.add(Room(room_number=number, room_type=kind, rate=rate))
            db.session.commit()
            flash("Room added.", "success")
        except Exception:
            db.session.rollback()
            flash("Please check the room details. Room number may already exist.", "danger")
        return redirect(url_for("rooms_page"))
    return render_template("rooms.html", rooms=Room.query.order_by(Room.room_number).all())

@app.route("/rooms/<int:room_id>/delete", methods=["POST"])
@login_required
def delete_room(room_id):
    room = db.session.get(Room, room_id)
    if room:
        if room.bookings:
            flash("This room has booking history and cannot be deleted.", "danger")
        else:
            db.session.delete(room)
            db.session.commit()
            flash("Room deleted.", "success")
    return redirect(url_for("rooms_page"))

@app.route("/bookings", methods=["GET", "POST"])
@login_required
def bookings_page():
    available_rooms = Room.query.order_by(Room.room_number).all()
    if request.method == "POST":
        try:
            room_id = int(request.form["room_id"])
            check_in = date.fromisoformat(request.form["check_in"])
            check_out = date.fromisoformat(request.form["check_out"])
            total = Decimal(request.form["total_amount"])
            paid = Decimal(request.form.get("amount_paid", "0"))
            room = db.session.get(Room, room_id)
            if not room or check_out <= check_in or total < 0 or paid < 0 or paid > total:
                raise ValueError()
            conflict = Booking.query.filter(
                Booking.room_id == room_id,
                Booking.status != "Cancelled",
                Booking.check_in < check_out,
                Booking.check_out > check_in
            ).first()
            if conflict:
                flash("This room is already booked for the selected dates.", "danger")
            else:
                booking = Booking(
                    guest_name=request.form["guest_name"].strip(),
                    phone=request.form.get("phone", "").strip(),
                    room_id=room_id, check_in=check_in, check_out=check_out,
                    total_amount=total, amount_paid=paid
                )
                db.session.add(booking)
                db.session.commit()
                flash("Booking saved.", "success")
        except Exception:
            db.session.rollback()
            flash("Please enter valid booking details.", "danger")
        return redirect(url_for("bookings_page"))
    bookings = Booking.query.order_by(Booking.id.desc()).all()
    return render_template("bookings.html", rooms=available_rooms, bookings=bookings)

@app.route("/bookings/<int:booking_id>/payment", methods=["POST"])
@login_required
def add_payment(booking_id):
    booking = db.session.get(Booking, booking_id)
    try:
        amount = Decimal(request.form["amount"])
        if not booking or amount <= 0 or booking.amount_paid + amount > booking.total_amount:
            raise ValueError()
        booking.amount_paid += amount
        db.session.commit()
        flash("Payment recorded.", "success")
    except Exception:
        db.session.rollback()
        flash("Payment amount is invalid or exceeds the booking balance.", "danger")
    return redirect(url_for("bookings_page"))

@app.route("/expenses", methods=["GET", "POST"])
@login_required
def expenses_page():
    if request.method == "POST":
        try:
            amount = Decimal(request.form["amount"])
            expense_date = date.fromisoformat(request.form["expense_date"])
            if amount <= 0:
                raise ValueError()
            db.session.add(Expense(title=request.form["title"].strip(),
                                   category=request.form["category"].strip(),
                                   amount=amount, expense_date=expense_date,
                                   note=request.form.get("note", "").strip()))
            db.session.commit()
            flash("Expense saved.", "success")
        except Exception:
            db.session.rollback()
            flash("Please enter valid expense details.", "danger")
        return redirect(url_for("expenses_page"))
    return render_template("expenses.html", expenses=Expense.query.order_by(Expense.expense_date.desc()).all())

@app.route("/reports")
@login_required
def reports():
    revenue = db.session.query(db.func.coalesce(db.func.sum(Booking.amount_paid), 0)).scalar()
    expenses = db.session.query(db.func.coalesce(db.func.sum(Expense.amount), 0)).scalar()
    outstanding = db.session.query(db.func.coalesce(db.func.sum(Booking.total_amount - Booking.amount_paid), 0)).filter(Booking.status != "Cancelled").scalar()
    return render_template("reports.html", revenue=revenue, expenses=expenses,
                           profit=Decimal(revenue)-Decimal(expenses), outstanding=outstanding)

def initialize():
    with app.app_context():
        db.create_all()
        if not User.query.filter_by(username="admin").first():
            admin = User(username="admin", role="admin")
            admin.set_password(os.environ.get("ADMIN_PASSWORD", "ChangeMe123!"))
            db.session.add(admin)
            db.session.commit()

initialize()

if __name__ == "__main__":
    app.run(debug=True)
