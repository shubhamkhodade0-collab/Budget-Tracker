from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, login_required, logout_user, UserMixin, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from sqlalchemy import func
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'secret123'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'


# ================= DATABASE MODELS =================

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True)
    password = db.Column(db.String(200))

from datetime import datetime
class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(10))
    category = db.Column(db.String(100))
    amount = db.Column(db.Float)
    date = db.Column(db.Date, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))



@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ================= ROUTES =================

@app.route("/")
def index():
    return render_template("index.html")


# ---------- REGISTER ----------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        password = generate_password_hash(request.form.get("password"))

        if User.query.filter_by(username=username).first():
            flash("Username already exists")
            return redirect(url_for("register"))

        new_user = User(username=username, password=password)
        db.session.add(new_user)
        db.session.commit()

        flash("Registration successful! Please login.")
        return redirect(url_for("login"))

    return render_template("register.html")


# ---------- LOGIN ----------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        user = User.query.filter_by(username=username).first()

        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for("dashboard"))

        flash("Invalid credentials")

    return render_template("login.html")


# ---------- DASHBOARD ----------
@app.route("/dashboard")
@login_required
def dashboard():
    transactions = Transaction.query.filter_by(user_id=current_user.id).all()

    income = sum(t.amount for t in transactions if t.type == "income")
    expense = sum(t.amount for t in transactions if t.type == "expense")
    balance = income - expense

    return render_template("dashboard.html",
                           transactions=transactions,
                           income=income,
                           expense=expense,
                           balance=balance)


# ---------- ADD TRANSACTION ----------
@app.route("/add", methods=["GET", "POST"])
@login_required
def add_transaction():
    if request.method == "POST":

        type = request.form.get("type")
        category = request.form.get("category")
        amount = float(request.form.get("amount"))

        date_value = request.form.get("date")
        formatted_date = datetime.strptime(date_value, "%Y-%m-%d")

        new_transaction = Transaction(
            type=type,
            category=category,
            amount=amount,
            date=formatted_date,
            user_id=current_user.id
        )

        db.session.add(new_transaction)
        db.session.commit()

        return redirect(url_for("dashboard"))

    return render_template("add_transaction.html")


# ---------- EDIT TRANSACTION ----------
@app.route("/edit/<int:id>", methods=["GET", "POST"])
@login_required
def edit_transaction(id):
    transaction = Transaction.query.get_or_404(id)

    if transaction.user_id != current_user.id:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        transaction.type = request.form.get("type")
        transaction.category = request.form.get("category")
        transaction.amount = float(request.form.get("amount"))
        db.session.commit()
        return redirect(url_for("dashboard"))

    return render_template("edit_transaction.html", transaction=transaction)


# ---------- DELETE TRANSACTION ----------
@app.route("/delete/<int:id>")
@login_required
def delete_transaction(id):
    transaction = Transaction.query.get_or_404(id)

    if transaction.user_id == current_user.id:
        db.session.delete(transaction)
        db.session.commit()

    return redirect(url_for("dashboard"))

# ---------- ANALYTICS ----------
from datetime import datetime

@app.route("/analytics", methods=["GET", "POST"])
@login_required
def analytics():

    selected_month = request.args.get("month")

    query = Transaction.query.filter_by(user_id=current_user.id)

    # ✅ Filter by month if selected
    if selected_month:
        year, month = selected_month.split("-")
        query = query.filter(
            func.strftime("%Y", Transaction.date) == year,
            func.strftime("%m", Transaction.date) == month
        )

    transactions = query.all()

    # ✅ Total Income & Expense
    income = sum(t.amount for t in transactions if t.type == "income")
    expense = sum(t.amount for t in transactions if t.type == "expense")

    # ✅ Expense by Category (THIS IS IMPORTANT)
    expense_data = db.session.query(
        Transaction.category,
        func.sum(Transaction.amount)
    ).filter(
        Transaction.type == "expense",
        Transaction.user_id == current_user.id
    )

    # Apply month filter to category query
    if selected_month:
        expense_data = expense_data.filter(
            func.strftime("%Y", Transaction.date) == year,
            func.strftime("%m", Transaction.date) == month
        )

    expense_data = expense_data.group_by(Transaction.category).all()

    categories = [item[0] for item in expense_data]
    amounts = [float(item[1]) for item in expense_data]

    return render_template("analytics.html",
                           income=income,
                           expense=expense,
                           categories=categories,
                           amounts=amounts,
                           selected_month=selected_month)





# ---------- LOGOUT ----------
@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("index"))


# ================= RUN =================
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
