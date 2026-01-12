from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify, send_file, make_response, Response
import pandas as pd
import numpy as np
from implicit.als import AlternatingLeastSquares
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash
import os
from werkzeug.utils import secure_filename
from datetime import datetime, date, timedelta
from flask_apscheduler import APScheduler
import csv
from io import StringIO
from sqlalchemy import func
from recommendation import quick_recommend, get_dataframes_from_db
from sqlalchemy import extract

app = Flask(__name__)
app.secret_key = 'MSEAO1234MSEO1234MSEOA1234'  # Change this to a random, secret value in production

# MySQL Database configuration
# app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:Sama2004@localhost/library_management_system'
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:Sama2004@localhost/library_management_system'

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

class Config:
    SCHEDULER_API_ENABLED = True
app.config.from_object(Config())
scheduler = APScheduler()
scheduler.init_app(app)
scheduler.start()

# UserRole model (was Role)
class UserRole(db.Model):
    __tablename__ = 'roles'
    role_id = db.Column(db.Integer, primary_key=True)
    role_name = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.String(255))
    users = db.relationship('User', backref='role', lazy=True)

# Update User model to reference roles.role_id
class User(db.Model):
    __tablename__ = 'users'
    user_id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False)
    first_name = db.Column(db.String(255))
    last_name = db.Column(db.String(255))
    phone = db.Column(db.String(50))
    role_id = db.Column(db.Integer, db.ForeignKey('roles.role_id'), nullable=False)
    account_status = db.Column(db.String(50), default='active')
    created_at = db.Column(db.DateTime)
    updated_at = db.Column(db.DateTime)
    loans = db.relationship('Loan', backref='user', lazy=True)
    reservations = db.relationship('Reservation', backref='user', lazy=True)
    fines = db.relationship('Fine', backref='user', lazy=True)
    payments = db.relationship('Payment', backref='user', lazy=True)
    # audit_logs = db.relationship('AuditLog', backref='user', lazy=True)

# BookCopy model for book_copies table
class BookCopy(db.Model):
    __tablename__ = 'book_copies'
    copy_id = db.Column(db.Integer, primary_key=True)
    book_id = db.Column(db.Integer, db.ForeignKey('books.book_id'), nullable=False)
    barcode = db.Column(db.String(100), unique=True)
    status = db.Column(db.String(50), default='available')
    location = db.Column(db.String(100))

# Category model
class Category(db.Model):
    __tablename__ = 'categories'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.String(255))

# Genre model
class Genre(db.Model):
    __tablename__ = 'genre'
    genre_id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.String(255))

# Book model
class Book(db.Model):
    __tablename__ = 'books'
    book_id = db.Column(db.Integer, primary_key=True)
    isbn = db.Column(db.String(50), unique=True, nullable=False)
    title = db.Column(db.String(255), nullable=False)
    author = db.Column(db.String(255), nullable=False)
    publisher = db.Column(db.String(255))
    publication_year = db.Column(db.Integer)
    # genre = db.Column(db.String(100))  # REMOVE or COMMENT OUT this line
    description = db.Column(db.Text)
    cover_image = db.Column(db.String(255))
    total_copies = db.Column(db.Integer, default=1)
    available_copies = db.Column(db.Integer, default=1)
    location = db.Column(db.String(100))
    created_at = db.Column(db.DateTime)
    genre_id = db.Column(db.Integer, db.ForeignKey('genre.genre_id'))
    genre = db.relationship('Genre', backref='books')
    status = db.Column(db.String(50), default='available')
    quantity = db.Column(db.Integer, default=1)
    copies = db.relationship('BookCopy', backref='book', lazy=True)

# Loan model
class Loan(db.Model):
    __tablename__ = 'loans'
    loan_id = db.Column(db.Integer, primary_key=True)
    copy_id = db.Column(db.Integer, db.ForeignKey('book_copies.copy_id'))
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), nullable=False)
    checkout_date = db.Column(db.Date)
    due_date = db.Column(db.Date)
    return_date = db.Column(db.Date)
    status = db.Column(db.String(50), default='active')  # active, returned, overdue
    fines = db.relationship('Fine', backref='loan', lazy=True)
    copy = db.relationship('BookCopy', backref='loans', lazy=True)

# Reservation model
class Reservation(db.Model):
    __tablename__ = 'reservations'
    reservation_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), nullable=False)
    book_id = db.Column(db.Integer, db.ForeignKey('books.book_id'), nullable=False)
    reservation_date = db.Column(db.Date, nullable=False)
    expiry_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(50), default='pending')  # pending, fulfilled, cancelled
    book = db.relationship('Book', backref='reservations')

# Fine model
class Fine(db.Model):
    __tablename__ = 'fines'
    fine_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), nullable=False)
    loan_id = db.Column(db.Integer, db.ForeignKey('loans.loan_id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(50), default='unpaid')  # unpaid, paid, waived
    due_date = db.Column(db.Date)
    payments = db.relationship('Payment', backref='fine', lazy=True)

# Payment model
class Payment(db.Model):
    __tablename__ = 'payments'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), nullable=False)
    fine_id = db.Column(db.Integer, db.ForeignKey('fines.fine_id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    payment_date = db.Column(db.Date, nullable=False)
    method = db.Column(db.String(50))  # cash, card, etc.
    notes = db.Column(db.String(255))

# SystemSettings model for system_settings table
class SystemSettings(db.Model):
    __tablename__ = 'system_settings'
    setting_id = db.Column(db.Integer, primary_key=True)
    setting_name = db.Column(db.String(100), unique=True, nullable=False)
    setting_value = db.Column(db.String(255))
    description = db.Column(db.Text)
    last_updated = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f'<SystemSettings {self.setting_name}>'

# AuditLog model for audit_log table
class AuditLog(db.Model):
    __tablename__ = 'audit_log'
    log_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'))
    action = db.Column(db.String(500))  # Increased from default size
    table_affected = db.Column(db.String(255))
    record_id = db.Column(db.Integer)
    old_values = db.Column(db.Text)
    new_values = db.Column(db.Text)
    action_time = db.Column(db.DateTime)
    ip_address = db.Column(db.String(45))
    user = db.relationship('User')

# FineRules model
class FineRules(db.Model):
    __tablename__ = 'fine_rules'
    id = db.Column(db.Integer, primary_key=True)
    late_return_fee = db.Column(db.Numeric(10,2), nullable=False)
    lost_book_penalty = db.Column(db.Numeric(10,2), nullable=False)
    max_fine_amount = db.Column(db.Numeric(10,2), nullable=False)
    grace_period = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

# Wishlist model
class Wishlist(db.Model):
    __tablename__ = 'wishlist'
    wishlist_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), nullable=False)
    book_id = db.Column(db.Integer, db.ForeignKey('books.book_id'), nullable=False)
    user = db.relationship('User', backref='wishlist_items')
    book = db.relationship('Book', backref='wishlisted_by')

# Issue model
class Issue(db.Model):
    __tablename__ = 'issues'
    issue_id = db.Column(db.Integer, primary_key=True)
    loan_id = db.Column(db.Integer, db.ForeignKey('loans.loan_id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'), nullable=False)
    issue_type = db.Column(db.String(100), nullable=False)
    notes = db.Column(db.Text)
    reported_at = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(50), default='open')
    loan = db.relationship('Loan', backref='issues')
    user = db.relationship('User', backref='issues')


@app.route('/')
def index():
    # Get total books count
    total_books = Book.query.count()
    
    # Get active loans count
    active_loans = Loan.query.filter_by(status='active').count()
    
    # Get overdue books count
    today = datetime.now().date()
    overdue_books = Loan.query.filter(
        Loan.status == 'active',
        Loan.due_date < today
    ).count()
    
    # Get total revenue from fines
    revenue_fines = db.session.query(db.func.sum(Fine.amount)).filter(
        Fine.status == 'paid'
    ).scalar() or 0
    
    # Get recent activities (last 5)
    recent_activities = []
    
    # Get recent loans
    recent_loans = Loan.query.order_by(Loan.checkout_date.desc()).limit(3).all()
    for loan in recent_loans:
        loan_date = loan.checkout_date.date() if isinstance(loan.checkout_date, datetime) else loan.checkout_date
        days_ago = (datetime.now().date() - loan_date).days
        recent_activities.append({
            'icon': 'fa-book',
            'description': f"{loan.user.first_name} {loan.user.last_name} borrowed {loan.copy.book.title}",
            'timestamp': f"{days_ago} days ago"
        })
    
    # Get recent returns
    recent_returns = Loan.query.filter(Loan.return_date.isnot(None)).order_by(Loan.return_date.desc()).limit(3).all()
    for loan in recent_returns:
        return_date = loan.return_date.date() if isinstance(loan.return_date, datetime) else loan.return_date
        days_ago = (datetime.now().date() - return_date).days
        recent_activities.append({
            'icon': 'fa-undo',
            'description': f"{loan.user.first_name} {loan.user.last_name} returned {loan.copy.book.title}",
            'timestamp': f"{days_ago} days ago"
        })
    
    # Get recent fine payments
    recent_payments = Payment.query.order_by(Payment.payment_date.desc()).limit(3).all()
    for payment in recent_payments:
        payment_date = payment.payment_date.date() if isinstance(payment.payment_date, datetime) else payment.payment_date
        days_ago = (datetime.now().date() - payment_date).days
        recent_activities.append({
            'icon': 'fa-money-bill',
            'description': f"{payment.user.first_name} {payment.user.last_name} paid a fine of ${payment.amount}",
            'timestamp': f"{days_ago} days ago"
        })
    
    # Sort activities by timestamp and get top 5
    recent_activities.sort(key=lambda x: int(x['timestamp'].split()[0]))  # Sort by number of days
    recent_activities = recent_activities[:5]
    
    # Get most borrowed books
    most_borrowed = db.session.query(
        Book.title,
        db.func.count(Loan.loan_id).label('borrow_count')
    ).select_from(Book)\
     .join(BookCopy, Book.book_id == BookCopy.book_id)\
     .join(Loan, BookCopy.copy_id == Loan.copy_id)\
     .group_by(Book.title)\
     .order_by(db.desc('borrow_count'))\
     .limit(5).all()
    
    borrowed_books_labels = [book[0] for book in most_borrowed]
    borrowed_books_data = [book[1] for book in most_borrowed]
    
    # Get fines collected over last 3 months
    three_months_ago = datetime.now().date() - timedelta(days=90)
    monthly_fines = db.session.query(
        db.func.date_format(Payment.payment_date, '%Y-%m').label('month'),
        db.func.sum(Payment.amount).label('total')
    ).filter(
        Payment.payment_date >= three_months_ago
    ).group_by('month').order_by('month').all()
    fines_labels = [datetime.strptime(fine[0], '%Y-%m').strftime('%B') for fine in monthly_fines]
    fines_data = [float(fine[1]) for fine in monthly_fines]

    # --- New: Fines by hour, day, week, month, year ---
    now = datetime.now()
    today = now.date()
    # Hourly (last 48 hours)
    start_hour = now - timedelta(hours=47)
    hourly_fines = db.session.query(
        db.func.date_format(Payment.payment_date, '%Y-%m-%d %H').label('hour'),
        db.func.sum(Payment.amount).label('total')
    ).filter(
        Payment.payment_date >= start_hour
    ).group_by('hour').order_by('hour').all()
    fines_labels_hour = [h[0] for h in hourly_fines]
    fines_data_hour = [float(h[1]) for h in hourly_fines]

    # Daily (last 30 days)
    start_day = today - timedelta(days=29)
    daily_fines = db.session.query(
        db.func.date_format(Payment.payment_date, '%Y-%m-%d').label('day'),
        db.func.sum(Payment.amount).label('total')
    ).filter(
        Payment.payment_date >= start_day
    ).group_by('day').order_by('day').all()
    fines_labels_day = [d[0] for d in daily_fines]
    fines_data_day = [float(d[1]) for d in daily_fines]

    # Weekly (last 12 weeks)
    start_week = today - timedelta(weeks=11)
    weekly_fines = db.session.query(
        db.func.year(Payment.payment_date).label('year'),
        db.func.week(Payment.payment_date, 1).label('week'),
        db.func.sum(Payment.amount).label('total')
    ).filter(
        Payment.payment_date >= start_week
    ).group_by('year', 'week').order_by('year', 'week').all()
    fines_labels_week = [f"{w[0]}-W{w[1]:02d}" for w in weekly_fines]
    fines_data_week = [float(w[2]) for w in weekly_fines]

    # Monthly (last 12 months)
    start_month = (today.replace(day=1) - timedelta(days=365))
    monthly_fines_full = db.session.query(
        db.func.date_format(Payment.payment_date, '%Y-%m').label('month'),
        db.func.sum(Payment.amount).label('total')
    ).filter(
        Payment.payment_date >= start_month
    ).group_by('month').order_by('month').all()
    fines_labels_month = [m[0] for m in monthly_fines_full]
    fines_data_month = [float(m[1]) for m in monthly_fines_full]

    # Yearly (last 5 years)
    start_year = today.replace(month=1, day=1) - timedelta(days=5*365)
    yearly_fines = db.session.query(
        db.func.year(Payment.payment_date).label('year'),
        db.func.sum(Payment.amount).label('total')
    ).filter(
        Payment.payment_date >= start_year
    ).group_by('year').order_by('year').all()
    fines_labels_year = [str(y[0]) for y in yearly_fines]
    fines_data_year = [float(y[1]) for y in yearly_fines]

    return render_template(
        'admin/dashboard.html',
        total_books=total_books,
        active_loans=active_loans,
        overdue_books=overdue_books,
        revenue_fines=revenue_fines,
        recent_activities=recent_activities,
        borrowed_books_labels=borrowed_books_labels,
        borrowed_books_data=borrowed_books_data,
        fines_labels=fines_labels,
        fines_data=fines_data,
        fines_labels_hour=fines_labels_hour,
        fines_data_hour=fines_data_hour,
        fines_labels_day=fines_labels_day,
        fines_data_day=fines_data_day,
        fines_labels_week=fines_labels_week,
        fines_data_week=fines_data_week,
        fines_labels_month=fines_labels_month,
        fines_data_month=fines_data_month,
        fines_labels_year=fines_labels_year,
        fines_data_year=fines_data_year
    )

@app.route('/users')
def users():
    users = User.query.all()
    return render_template('admin/users.html', users=users)

@app.route('/books')
def books():
    books = Book.query.all()
    genres = Genre.query.all()
    return render_template('admin/books.html', books=books, genres=genres)

@app.route('/categories')
def categories():
    # Get all genres and count books for each
    genres = Genre.query.all()
    categories = []
    for genre in genres:
        book_count = Book.query.filter_by(genre_id=genre.genre_id).count()
        categories.append({
            'id': genre.genre_id,
            'name': genre.name,
            'description': genre.description,
            'book_count': book_count
        })
    return render_template('admin/categories.html', categories=categories)

@app.route('/fines')
def fines():
    fine_rules = FineRules.query.order_by(FineRules.id.desc()).first()
    
    # Calculate total fines collected (sum of all paid fines)
    total_fines_collected = db.session.query(db.func.sum(Fine.amount)).filter(
        Fine.status == 'paid'
    ).scalar() or 0
    
    # Calculate pending fines (sum of all unpaid fines)
    pending_fines = db.session.query(db.func.sum(Fine.amount)).filter(
        Fine.status == 'unpaid'
    ).scalar() or 0
    
    # Get all fines for the table with user and book information
    fines = []
    fine_records = Fine.query.all()
    for fine in fine_records:
        user = User.query.get(fine.user_id)
        book_title = 'Unknown Book'
        if fine.loan and fine.loan.copy and fine.loan.copy.book:
            book_title = fine.loan.copy.book.title
        
        fines.append({
            'id': fine.fine_id,
            'date': fine.due_date.strftime('%Y-%m-%d') if fine.due_date else '',
            'user_name': f"{user.first_name or ''} {user.last_name or ''}".strip() or user.username,
            'book_title': book_title,
            'type': 'Late Return',  # You can expand this based on fine type
            'amount': fine.amount,
            'status': fine.status
        })
    
    fines_chart_labels = []
    fines_chart_data = []

    # --- New: Fines by hour, day, week, month, year ---
    from datetime import datetime, timedelta
    now = datetime.now()
    today = now.date()
    # Hourly (last 48 hours)
    start_hour = now - timedelta(hours=47)
    hourly_fines = db.session.query(
        db.func.date_format(Payment.payment_date, '%Y-%m-%d %H').label('hour'),
        db.func.sum(Payment.amount).label('total')
    ).filter(
        Payment.payment_date >= start_hour
    ).group_by('hour').order_by('hour').all()
    fines_labels_hour = [h[0] for h in hourly_fines]
    fines_data_hour = [float(h[1]) for h in hourly_fines]

    # Daily (last 30 days)
    start_day = today - timedelta(days=29)
    daily_fines = db.session.query(
        db.func.date_format(Payment.payment_date, '%Y-%m-%d').label('day'),
        db.func.sum(Payment.amount).label('total')
    ).filter(
        Payment.payment_date >= start_day
    ).group_by('day').order_by('day').all()
    fines_labels_day = [d[0] for d in daily_fines]
    fines_data_day = [float(d[1]) for d in daily_fines]

    # Weekly (last 12 weeks)
    start_week = today - timedelta(weeks=11)
    weekly_fines = db.session.query(
        db.func.year(Payment.payment_date).label('year'),
        db.func.week(Payment.payment_date, 1).label('week'),
        db.func.sum(Payment.amount).label('total')
    ).filter(
        Payment.payment_date >= start_week
    ).group_by('year', 'week').order_by('year', 'week').all()
    fines_labels_week = [f"{w[0]}-W{w[1]:02d}" for w in weekly_fines]
    fines_data_week = [float(w[2]) for w in weekly_fines]

    # Monthly (last 12 months)
    start_month = (today.replace(day=1) - timedelta(days=365))
    monthly_fines_full = db.session.query(
        db.func.date_format(Payment.payment_date, '%Y-%m').label('month'),
        db.func.sum(Payment.amount).label('total')
    ).filter(
        Payment.payment_date >= start_month
    ).group_by('month').order_by('month').all()
    fines_labels_month = [m[0] for m in monthly_fines_full]
    fines_data_month = [float(m[1]) for m in monthly_fines_full]

    # Yearly (last 5 years)
    start_year = today.replace(month=1, day=1) - timedelta(days=5*365)
    yearly_fines = db.session.query(
        db.func.year(Payment.payment_date).label('year'),
        db.func.sum(Payment.amount).label('total')
    ).filter(
        Payment.payment_date >= start_year
    ).group_by('year').order_by('year').all()
    fines_labels_year = [str(y[0]) for y in yearly_fines]
    fines_data_year = [float(y[1]) for y in yearly_fines]

    return render_template(
        'admin/fines.html',
        fine_rules=fine_rules,
        fines=fines,
        fines_chart_labels=fines_chart_labels,
        fines_chart_data=fines_chart_data,
        total_fines_collected=total_fines_collected,
        pending_fines=pending_fines,
        fines_labels_hour=fines_labels_hour,
        fines_data_hour=fines_data_hour,
        fines_labels_day=fines_labels_day,
        fines_data_day=fines_data_day,
        fines_labels_week=fines_labels_week,
        fines_data_week=fines_data_week,
        fines_labels_month=fines_labels_month,
        fines_data_month=fines_data_month,
        fines_labels_year=fines_labels_year,
        fines_data_year=fines_data_year
    )

@app.route('/admin/save-fine-rules', methods=['POST'])
def save_fine_rules():
    data = request.form
    # Ensure all fields are present and not empty
    try:
        late_return_fee = float(data.get('late_return_fee', 0))
        lost_book_penalty = float(data.get('lost_book_penalty', 0))
        max_fine_amount = float(data.get('max_fine_amount', 0))
        grace_period = int(data.get('grace_period', 0))
    except (TypeError, ValueError):
        return jsonify({'success': False, 'message': 'Invalid input values.'}), 400

    fine_rules = FineRules.query.order_by(FineRules.id.desc()).first()
    if not fine_rules:
        fine_rules = FineRules(
            late_return_fee=late_return_fee,
            lost_book_penalty=lost_book_penalty,
            max_fine_amount=max_fine_amount,
            grace_period=grace_period
        )
        db.session.add(fine_rules)
    else:
        fine_rules.late_return_fee = late_return_fee
        fine_rules.lost_book_penalty = lost_book_penalty
        fine_rules.max_fine_amount = max_fine_amount
        fine_rules.grace_period = grace_period
    db.session.commit()
    return jsonify({'success': True, 'message': 'Fine rules updated successfully.'})

@app.route('/reports')
def reports():
    from datetime import date, datetime, timedelta
    # Cards
    total_books = Book.query.count()
    active_loans = Loan.query.filter_by(status='active').count()
    overdue_books = Loan.query.filter(Loan.due_date < date.today(), Loan.status != 'returned').count()
    total_users = User.query.count()

    # Most Borrowed Books (top 5)
    most_borrowed = (
        db.session.query(Book.title, func.count(Loan.loan_id).label('borrow_count'))
        .join(BookCopy, BookCopy.copy_id == Loan.copy_id)
        .join(Book, Book.book_id == BookCopy.book_id)
        .group_by(Book.book_id)
        .order_by(func.count(Loan.loan_id).desc())
        .limit(5)
        .all()
    )
    most_borrowed_labels = [row[0] for row in most_borrowed]
    most_borrowed_data = [row[1] for row in most_borrowed]

    # Books by Category (genre)
    books_by_category = (
        db.session.query(Genre.name, func.count(Book.book_id))
        .join(Book, Book.genre_id == Genre.genre_id)
        .group_by(Genre.genre_id)
        .all()
    )
    category_labels = [row[0] for row in books_by_category]
    category_data = [row[1] for row in books_by_category]

    # Add default values to prevent None/Undefined issues
    total_books = total_books or 0
    active_loans = active_loans or 0
    overdue_books = overdue_books or 0
    total_users = total_users or 0
    most_borrowed_labels = most_borrowed_labels or []
    most_borrowed_data = most_borrowed_data or []
    category_labels = category_labels or []
    category_data = category_data or []

    # --- Dynamic Borrowing Trends by granularity ---
    now = datetime.now()
    today = now.date()
    
    # Hourly borrowing trends (last 48 hours)
    start_hour = now - timedelta(hours=47)
    hourly_borrowing = db.session.query(
        db.func.date_format(Loan.checkout_date, '%Y-%m-%d %H').label('hour'),
        db.func.count(Loan.loan_id).label('total')
    ).filter(
        Loan.checkout_date >= start_hour
    ).group_by('hour').order_by('hour').all()
    borrowing_trends_labels_hour = [h[0] for h in hourly_borrowing]
    borrowing_trends_data_hour = [h[1] for h in hourly_borrowing]

    # Daily borrowing trends (last 30 days)
    start_day = today - timedelta(days=29)
    daily_borrowing = db.session.query(
        db.func.date_format(Loan.checkout_date, '%Y-%m-%d').label('day'),
        db.func.count(Loan.loan_id).label('total')
    ).filter(
        Loan.checkout_date >= start_day
    ).group_by('day').order_by('day').all()
    borrowing_trends_labels_day = [d[0] for d in daily_borrowing]
    borrowing_trends_data_day = [d[1] for d in daily_borrowing]

    # Weekly borrowing trends (last 12 weeks)
    start_week = today - timedelta(weeks=11)
    weekly_borrowing = db.session.query(
        db.func.year(Loan.checkout_date).label('year'),
        db.func.week(Loan.checkout_date, 1).label('week'),
        db.func.count(Loan.loan_id).label('total')
    ).filter(
        Loan.checkout_date >= start_week
    ).group_by('year', 'week').order_by('year', 'week').all()
    borrowing_trends_labels_week = [f"{w[0]}-W{w[1]:02d}" for w in weekly_borrowing]
    borrowing_trends_data_week = [w[2] for w in weekly_borrowing]

    # Monthly borrowing trends (last 12 months)
    start_month = (today.replace(day=1) - timedelta(days=365))
    monthly_borrowing = db.session.query(
        db.func.date_format(Loan.checkout_date, '%Y-%m').label('month'),
        db.func.count(Loan.loan_id).label('total')
    ).filter(
        Loan.checkout_date >= start_month
    ).group_by('month').order_by('month').all()
    borrowing_trends_labels_month = [m[0] for m in monthly_borrowing]
    borrowing_trends_data_month = [m[1] for m in monthly_borrowing]

    # Yearly borrowing trends (last 5 years)
    start_year = today.replace(month=1, day=1) - timedelta(days=5*365)
    yearly_borrowing = db.session.query(
        db.func.year(Loan.checkout_date).label('year'),
        db.func.count(Loan.loan_id).label('total')
    ).filter(
        Loan.checkout_date >= start_year
    ).group_by('year').order_by('year').all()
    borrowing_trends_labels_year = [str(y[0]) for y in yearly_borrowing]
    borrowing_trends_data_year = [y[1] for y in yearly_borrowing]

    # --- Dynamic Fine Collection by granularity ---
    # Hourly fine collection (last 48 hours)
    hourly_fines = db.session.query(
        db.func.date_format(Payment.payment_date, '%Y-%m-%d %H').label('hour'),
        db.func.sum(Payment.amount).label('total')
    ).filter(
        Payment.payment_date >= start_hour
    ).group_by('hour').order_by('hour').all()
    fine_collection_labels_hour = [h[0] for h in hourly_fines]
    fine_collection_data_hour = [float(h[1]) if h[1] else 0 for h in hourly_fines]

    # Daily fine collection (last 30 days)
    daily_fines = db.session.query(
        db.func.date_format(Payment.payment_date, '%Y-%m-%d').label('day'),
        db.func.sum(Payment.amount).label('total')
    ).filter(
        Payment.payment_date >= start_day
    ).group_by('day').order_by('day').all()
    fine_collection_labels_day = [d[0] for d in daily_fines]
    fine_collection_data_day = [float(d[1]) if d[1] else 0 for d in daily_fines]

    # Weekly fine collection (last 12 weeks)
    weekly_fines = db.session.query(
        db.func.year(Payment.payment_date).label('year'),
        db.func.week(Payment.payment_date, 1).label('week'),
        db.func.sum(Payment.amount).label('total')
    ).filter(
        Payment.payment_date >= start_week
    ).group_by('year', 'week').order_by('year', 'week').all()
    fine_collection_labels_week = [f"{w[0]}-W{w[1]:02d}" for w in weekly_fines]
    fine_collection_data_week = [float(w[2]) if w[2] else 0 for w in weekly_fines]

    # Monthly fine collection (last 12 months)
    monthly_fines = db.session.query(
        db.func.date_format(Payment.payment_date, '%Y-%m').label('month'),
        db.func.sum(Payment.amount).label('total')
    ).filter(
        Payment.payment_date >= start_month
    ).group_by('month').order_by('month').all()
    fine_collection_labels_month = [m[0] for m in monthly_fines]
    fine_collection_data_month = [float(m[1]) if m[1] else 0 for m in monthly_fines]

    # Yearly fine collection (last 5 years)
    yearly_fines = db.session.query(
        db.func.year(Payment.payment_date).label('year'),
        db.func.sum(Payment.amount).label('total')
    ).filter(
        Payment.payment_date >= start_year
    ).group_by('year').order_by('year').all()
    fine_collection_labels_year = [str(y[0]) for y in yearly_fines]
    fine_collection_data_year = [float(y[1]) if y[1] else 0 for y in yearly_fines]

    category_stats = []

    return render_template(
        'admin/reports.html',
        total_books=total_books,
        active_loans=active_loans,
        overdue_books=overdue_books,
        total_users=total_users,
        most_borrowed_labels=most_borrowed_labels,
        most_borrowed_data=most_borrowed_data,
        category_labels=category_labels,
        category_data=category_data,
        borrowing_trends_labels_hour=borrowing_trends_labels_hour,
        borrowing_trends_data_hour=borrowing_trends_data_hour,
        borrowing_trends_labels_day=borrowing_trends_labels_day,
        borrowing_trends_data_day=borrowing_trends_data_day,
        borrowing_trends_labels_week=borrowing_trends_labels_week,
        borrowing_trends_data_week=borrowing_trends_data_week,
        borrowing_trends_labels_month=borrowing_trends_labels_month,
        borrowing_trends_data_month=borrowing_trends_data_month,
        borrowing_trends_labels_year=borrowing_trends_labels_year,
        borrowing_trends_data_year=borrowing_trends_data_year,
        fine_collection_labels_hour=fine_collection_labels_hour,
        fine_collection_data_hour=fine_collection_data_hour,
        fine_collection_labels_day=fine_collection_labels_day,
        fine_collection_data_day=fine_collection_data_day,
        fine_collection_labels_week=fine_collection_labels_week,
        fine_collection_data_week=fine_collection_data_week,
        fine_collection_labels_month=fine_collection_labels_month,
        fine_collection_data_month=fine_collection_data_month,
        fine_collection_labels_year=fine_collection_labels_year,
        fine_collection_data_year=fine_collection_data_year,
        category_stats=category_stats
    )

@app.route('/settings')
def settings():
    return render_template(
        'admin/settings.html',
        settings={
            'email_due_date': True,
            'email_overdue': True,
            'email_fine': True,
            'sms_due_date': False,
            'sms_overdue': True,
            'notification_time': '09:00'
        },
        last_backup_date='2024-03-15',
        system_info={
            'version': '1.0.0',
            'db_version': 'PostgreSQL 15.0',
            'last_update': '2024-03-15',
            'storage_usage': 45
        }
    )

@app.route('/profile')
def profile():
    return render_template(
        'admin/profile.html',
        user={
            'name': 'Admin User',
            'email': 'admin@example.com',
            'role': 'Administrator',
            'joined': '2023-01-01',
            'avatar_url': 'https://ui-avatars.com/api/?name=Admin+User&background=0D8ABC&color=fff'
        }
    )

@app.route('/profile/edit', methods=['POST'])
def edit_profile():
    # Simulate updating user profile (in a real app, update the database)
    name = request.form.get('name')
    email = request.form.get('email')
    password = request.form.get('password')
    # You could add logic to update the user info here
    flash('Profile updated successfully!', 'success')
    return redirect(url_for('profile'))

@app.route('/staff')
def staff_dashboard():
    from datetime import datetime
    today = datetime.now().date()
    staff_id = session.get('user_id')
    print('Current staff_id in session:', staff_id)  # DEBUG PRINT
    # Books issued today
    books_issued_today = Loan.query.filter(Loan.checkout_date == today).count()
    # Overdue books
    overdue_books = Loan.query.filter(Loan.status == 'active', Loan.due_date < today).count()
    # Pending reservations
    pending_reservations = Reservation.query.filter_by(status='pending').count()
    # Unpaid fines
    unpaid_fines_total = db.session.query(db.func.sum(Fine.amount)).filter(Fine.status == 'unpaid').scalar() or 0

    # Query recent activities for this staff member
    recent_activities = (
        AuditLog.query
        .filter_by(user_id=staff_id)
        .order_by(AuditLog.action_time.desc())
        .limit(10)
        .all()
    )

    # Format for template
    activities = []
    for activity in recent_activities:
        activities.append({
            'type': 'primary',  # You can customize this based on action/table_affected
            'icon': 'history',  # You can customize this based on action/table_affected
            'message': activity.action,
            'timestamp': activity.action_time.strftime('%Y-%m-%d %H:%M') if activity.action_time else ''
        })

    return render_template(
        'staff/dashboard.html',
        books_issued_today=books_issued_today,
        overdue_books=overdue_books,
        pending_reservations=pending_reservations,
        unpaid_fines_total=unpaid_fines_total,
        recent_activities=activities
    )

@app.route('/staff/issue-return')
def staff_issue_return():
    from datetime import datetime
    today = datetime.now().date()
    # Books issued today
    books_issued_today = Loan.query.filter(Loan.checkout_date == today).all()
    # Overdue books
    overdue_books = Loan.query.filter(Loan.status == 'active', Loan.due_date < today).all()
    return render_template('staff/issue_return.html', books_issued_today=books_issued_today, overdue_books=overdue_books, today=today)

@app.route('/staff/reservations')
def staff_reservations():
    # Fetch pending and approved reservations
    pending_reservations = Reservation.query.filter_by(status='pending').all()
    approved_reservations = Reservation.query.filter(Reservation.status.in_(['fulfilled', 'picked_up'])).all()
    return render_template('staff/reservations.html',
        pending_reservations=pending_reservations,
        approved_reservations=approved_reservations)

@app.route('/staff/reservation/<int:reservation_id>/approve', methods=['POST'])
def staff_approve_reservation(reservation_id):
    reservation = Reservation.query.get_or_404(reservation_id)
    reservation.status = 'fulfilled'
    db.session.commit()
    # Log action (staff)
    staff_id = session.get('user_id')
    if staff_id:
        log_action(staff_id, f"Approved reservation ID {reservation_id}", table_affected='reservations', record_id=reservation_id)
    # Return reservation data for frontend update
    return {
        'success': True,
        'message': 'Reservation approved.',
        'reservation': {
            'reservation_id': reservation.reservation_id,
            'user_name': (reservation.user.first_name or '') + ' ' + (reservation.user.last_name or ''),
            'user_email': reservation.user.email,
            'book_title': reservation.book.title,
            'book_author': reservation.book.author,
            'approval_date': str(reservation.reservation_date),
            'expiry_date': str(reservation.expiry_date),
            'status': reservation.status
        }
    }

@app.route('/staff/reservation/<int:reservation_id>/deny', methods=['POST'])
def staff_deny_reservation(reservation_id):
    reservation = Reservation.query.get_or_404(reservation_id)
    reservation.status = 'cancelled'
    db.session.commit()
    # Log action (staff)
    staff_id = session.get('user_id')
    if staff_id:
        log_action(staff_id, f"Denied reservation ID {reservation_id}", table_affected='reservations', record_id=reservation_id)
    return {'success': True, 'message': 'Reservation denied.'}

@app.route('/staff/reservation/<int:reservation_id>/pickup', methods=['POST'])
def staff_pickup_reservation(reservation_id):
    reservation = Reservation.query.get_or_404(reservation_id)
    reservation.status = 'picked_up'
    db.session.commit()
    # Log action (staff)
    staff_id = session.get('user_id')
    if staff_id:
        log_action(staff_id, f"Marked reservation ID {reservation_id} as picked up", table_affected='reservations', record_id=reservation_id)
    return {'success': True, 'message': 'Reservation marked as picked up.'}

@app.route('/staff/reservation/<int:reservation_id>/cancel', methods=['POST'])
def staff_cancel_reservation(reservation_id):
    reservation = Reservation.query.get_or_404(reservation_id)
    reservation.status = 'cancelled'
    db.session.commit()
    # Log action (staff)
    staff_id = session.get('user_id')
    if staff_id:
        log_action(staff_id, f"Cancelled reservation ID {reservation_id}", table_affected='reservations', record_id=reservation_id)
    return {'success': True, 'message': 'Reservation cancelled.'}

@app.route('/staff/fines')
def staff_fines():
    from datetime import datetime
    today = datetime.now().date()
    # Total unpaid fines
    total_unpaid_fines = db.session.query(db.func.sum(Fine.amount)).filter(Fine.status == 'unpaid').scalar() or 0
    # Collected today
    collected_today = db.session.query(db.func.sum(Payment.amount)).filter(Payment.payment_date == today).scalar() or 0
    # Pending waivers (assuming status 'waived' but not yet approved, or add a 'pending' status if you have it)
    pending_waivers = Fine.query.filter_by(status='waived').count()
    # Overdue books with pending fines
    overdue_books = Loan.query.filter(Loan.status == 'active', Loan.due_date < today).count()
    # Fetch all unpaid fines with user and book info
    unpaid_fines = Fine.query.filter_by(status='unpaid').all()
    fines = []
    for fine in unpaid_fines:
        user = User.query.get(fine.user_id)
        book_title = None
        book_author = None
        cover_url = None
        if fine.loan and fine.loan.copy and fine.loan.copy.book:
            book = fine.loan.copy.book
            book_title = book.title
            book_author = book.author
            cover_url = (book.cover_image if book.cover_image else '/static/uploads/covers/default.jpg')
        fines.append({
            'id': fine.fine_id,
            'user': {
                'name': (user.first_name or '') + ' ' + (user.last_name or ''),
                'email': user.email,
                'photo_url': (user.avatar or 'default.png') if hasattr(user, 'avatar') else '/static/uploads/avatars/default.png'
            },
            'book': {
                'title': book_title or 'Unknown',
                'author': book_author or '',
                'cover_url': cover_url or '/static/uploads/covers/default.jpg'
            },
            'type': getattr(fine, 'reason', 'overdue').lower(),
            'type_color': 'danger' if getattr(fine, 'reason', 'overdue').lower() == 'overdue' else 'warning',
            'amount': fine.amount,
            'due_date': fine.due_date.strftime('%Y-%m-%d') if fine.due_date else '',
            'status': fine.status.capitalize(),
            'status_color': 'danger' if fine.status == 'unpaid' else 'success',
        })
    return render_template(
        'staff/fines.html',
        total_unpaid_fines=total_unpaid_fines,
        collected_today=collected_today,
        pending_waivers=pending_waivers,
        overdue_books=overdue_books,
        fines=fines
    )

@app.route('/staff/inventory')
def staff_inventory():
    return render_template('staff/inventory.html')

@app.route('/staff/profile')
def staff_profile():
    return render_template(
        'staff/profile.html',
        user={
            'name': 'Staff User',
            'email': 'staff@example.com',
            'role': 'Staff',
            'joined': '2023-02-01',
            'avatar_url': 'https://ui-avatars.com/api/?name=Staff+User&background=0D8ABC&color=fff'
        }
    )

@app.route('/staff/profile/edit', methods=['POST'])
def staff_edit_profile():
    name = request.form.get('name')
    email = request.form.get('email')
    password = request.form.get('password')
    # Simulate update
    flash('Profile updated successfully!', 'success')
    return redirect(url_for('staff_profile'))

@app.route('/user/dashboard')
def user_dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user_id = session['user_id']
    user = User.query.get(user_id)
    # Active loans
    active_loans = Loan.query.filter_by(user_id=user_id, status='active').all()
    num_active_loans = len(active_loans)
    # Pending reservations (fix: use status='pending')
    pending_reservations = Reservation.query.filter_by(user_id=user_id, status='pending').all()
    num_pending_reservations = len(pending_reservations)
    # Overdue books
    from datetime import datetime
    today = datetime.now().date()
    overdue_loans = [loan for loan in active_loans if loan.due_date and (loan.due_date.date() if hasattr(loan.due_date, 'date') else loan.due_date) < today]
    num_overdue = len(overdue_loans)
    # Total fines
    total_fines = sum(fine.amount for loan in Loan.query.filter_by(user_id=user_id).all() for fine in loan.fines if fine.status == 'unpaid')
    # Recent activity: show last 10 actions (returns and borrows)
    recent_loans = Loan.query.filter_by(user_id=user_id).order_by(Loan.checkout_date.desc()).limit(10).all()
    recent_actions = []
    for loan in recent_loans:
        if loan.return_date:
            recent_actions.append(f"You returned '{loan.copy.book.title if loan.copy and loan.copy.book else 'Unknown Book'}' on {loan.return_date.strftime('%#d %B') if loan.return_date else ''}.")
        else:
            recent_actions.append(f"You borrowed '{loan.copy.book.title if loan.copy and loan.copy.book else 'Unknown Book'}' on {loan.checkout_date.strftime('%#d %B') if loan.checkout_date else ''}.")
    # Build user profile for recommendation
    user_loans = Loan.query.filter_by(user_id=user_id).all()
    borrowed_titles = ', '.join([loan.copy.book.title for loan in user_loans if loan.copy and loan.copy.book])
    user_profile = {
        'User_ID': user_id,
        'Academic_Level': getattr(user, 'academic_level', ''),
        'Department': getattr(user, 'department', ''),
        'Year_of_Study': getattr(user, 'year_of_study', ''),
        'User_Type': getattr(user, 'user_type', ''),
        'Reading_Frequency': '',  # Add if available
        'Borrowed_Books': borrowed_titles
    }
    # Get live dataframes from DB
    users_df, books_df = get_dataframes_from_db(db, User, Book, Loan, Genre)
    # Get recommendations (you may need to refactor quick_recommend to accept dataframes)
    try:
        recommended_books = quick_recommend(user_profile, users_df=users_df, books_df=books_df)
    except Exception as e:
        recommended_books = []
    return render_template('user/dashboard.html',
        user=user,
        num_active_loans=num_active_loans,
        num_pending_reservations=num_pending_reservations,
        num_overdue=num_overdue,
        total_fines=total_fines,
        recent_actions=recent_actions,
        recommended_books=recommended_books
    )

@app.route('/user/search')
def user_search():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user_id = session['user_id']
    user = User.query.get(user_id)
    books_query = Book.query
    genres = Genre.query.all()

    # Get filters from query params
    category = request.args.get('category', type=int)
    status = request.args.get('status')
    q = request.args.get('q', '').strip()

    if category:
        books_query = books_query.filter_by(genre_id=category)
    if q:
        books_query = books_query.filter(
            (Book.title.ilike(f'%{q}%')) |
            (Book.author.ilike(f'%{q}%')) |
            (Book.isbn.ilike(f'%{q}%'))
        )

    books = []
    for book in books_query.all():
        available_copies = BookCopy.query.filter_by(book_id=book.book_id, status='available').count()
        total_copies = BookCopy.query.filter_by(book_id=book.book_id).count()
        # Status filter
        if status == 'available' and available_copies == 0:
            continue
        if status == 'unavailable' and available_copies > 0:
            continue
        books.append({
            'book': book,
            'available_copies': available_copies,
            'total_copies': total_copies
        })

    return render_template('user/search.html', books=books, genres=genres, user=user)

@app.route('/user/loans')
def user_loans():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user_id = session['user_id']
    user = User.query.get(user_id)
    loans = Loan.query.filter_by(user_id=user_id).order_by(Loan.checkout_date.desc()).all()
    return render_template('user/loans.html', loans=loans, user=user)

@app.route('/user/reservations')
def user_reservations():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user_id = session['user_id']
    user = User.query.get(user_id)
    reservations = Reservation.query.filter_by(user_id=user_id).order_by(Reservation.reservation_date.desc()).all()
    return render_template('user/reservations.html', reservations=reservations, user=user)

@app.route('/user/fines')
def user_fines():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user_id = session['user_id']
    user = User.query.get(user_id)
    # Fetch all fines for this user
    fines = Fine.query.filter_by(user_id=user_id).all()
    # Prepare fines for display
    fines_data = []
    for fine in fines:
        # Get book title from loan
        book_title = None
        due_date = ''
        if fine.loan and fine.loan.copy and fine.loan.copy.book:
            book_title = fine.loan.copy.book.title
        if fine.due_date:
            due_date = fine.due_date.strftime('%Y-%m-%d')
        fines_data.append({
            'fine_id': fine.fine_id,  # Add this line
            'book_title': book_title or 'Unknown',
            'amount': fine.amount,
            'due_date': due_date,
            'status': fine.status.capitalize()
        })
    return render_template('user/fines.html', user=user, fines=fines_data)

@app.route('/user/profile')
def user_profile():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user_id = session['user_id']
    user = User.query.get(user_id)
    wishlist_items = Wishlist.query.filter_by(user_id=user_id).all()
    return render_template('user/profile.html', user=user, wishlist_items=wishlist_items)

@app.route('/user/profile/edit', methods=['POST'])
def user_edit_profile():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user_id = session['user_id']
    user = User.query.get(user_id)
    name = request.form.get('name', '').strip()
    email = request.form.get('email', '').strip()
    phone = request.form.get('phone', '').strip()
    avatar_file = request.files.get('avatar')
    # Update name (split into first and last if possible)
    if name:
        parts = name.split()
        user.first_name = parts[0]
        user.last_name = ' '.join(parts[1:]) if len(parts) > 1 else ''
    if email:
        user.email = email
    user.phone = phone
    # Handle avatar upload
    if avatar_file and avatar_file.filename:
        avatar_dir = os.path.join('static', 'uploads', 'avatars')
        os.makedirs(avatar_dir, exist_ok=True)
        filename = secure_filename(f'user_{user_id}_avatar{os.path.splitext(avatar_file.filename)[1]}')
        avatar_path = os.path.join(avatar_dir, filename)
        avatar_file.save(avatar_path)
        user.avatar_url = f'/static/uploads/avatars/{filename}'
    db.session.commit()
    return redirect(url_for('user_profile'))

@app.route('/user/change-password', methods=['GET'])
def user_change_password_page():
    return render_template('user/change_password.html')

@app.route('/user/change-password', methods=['POST'])
def user_change_password_action():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user_id = session['user_id']
    user = User.query.get(user_id)
    current_password = request.form.get('current_password')
    new_password = request.form.get('new_password')
    confirm_password = request.form.get('confirm_password')
    from werkzeug.security import check_password_hash, generate_password_hash
    # Check current password
    if not check_password_hash(user.password_hash, current_password):
        return render_template('user/change_password.html', error='Current password is incorrect.')
    # Check new password match
    if new_password != confirm_password:
        return render_template('user/change_password.html', error='New passwords do not match.')
    # Optionally: check password strength here
    user.password_hash = generate_password_hash(new_password)
    db.session.commit()
    return render_template('user/change_password.html', success='Password updated successfully.')

@app.route('/user/book/<int:book_id>')
def user_book_details(book_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user_id = session['user_id']
    user = User.query.get(user_id)
    book = Book.query.get_or_404(book_id)
    available_copies = BookCopy.query.filter_by(book_id=book_id, status='available').count()
    total_copies = BookCopy.query.filter_by(book_id=book_id).count()
    return render_template('user/book_details.html', book=book, available_copies=available_copies, total_copies=total_copies, user=user)

@app.route('/user/loan/<int:loan_id>')
def user_loan_details(loan_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user_id = session['user_id']
    user = User.query.get(user_id)
    loan = Loan.query.get_or_404(loan_id)
    # Security: Only allow the user who owns the loan to view it
    if loan.user_id != session['user_id']:
        return redirect(url_for('user_loans'))
    book = loan.copy.book if loan.copy else None
    return render_template('user/loan_details.html', loan=loan, book=book, user=user)

@app.route('/user/reservation/<int:reservation_id>')
def user_reservation_details(reservation_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user_id = session['user_id']
    user = User.query.get(user_id)
    return render_template('user/reservation_details.html', user=user)

@app.route('/user/wishlist')
def user_wishlist():
    return render_template('user/profile.html', user={'email': 'user@example.com', 'phone': '+1234567890'})

@app.route('/logout')
def logout():
    # Here you would clear the session or perform logout logic
    # For now, just redirect to login
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        email_or_username = request.form.get('email')
        password = request.form.get('password')
        # Find user by email or username
        user = User.query.filter(
            (User.email == email_or_username) | (User.username == email_or_username)
        ).first()
        if user and check_password_hash(user.password_hash, password):
            session['user_id'] = user.user_id
            session['role'] = user.role.role_name  # Assumes relationship is set up
            # Redirect based on role
            if user.role.role_name == 'admin':
                return redirect(url_for('index'))
            elif user.role.role_name == 'staff':
                return redirect(url_for('staff_dashboard'))
            elif user.role.role_name == 'user':
                return redirect(url_for('user_dashboard'))
            else:
                error = 'Unknown role.'
        else:
            error = 'Invalid credentials.'
    return render_template('login.html', error=error)

@app.route('/test-db')
def test_db():
    users = User.query.all()
    return '<br>'.join([u.email for u in users])

def hash_all_existing_passwords():
    """
    Hash all existing plain text passwords in the database.
    Only hashes those that are not already hashed (i.e., not starting with 'pbkdf2:').
    """
    users = User.query.all()
    updated = 0
    for user in users:
        if user.password_hash and not user.password_hash.startswith('pbkdf2:'):
            user.password_hash = generate_password_hash(user.password_hash)
            updated += 1
    if updated > 0:
        db.session.commit()
    return updated

# Example usage: hash_all_existing_passwords() can be called from a route or shell

# Helper function for creating a new user with hashed password

def create_user(username, email, password, **kwargs):
    hashed_pw = generate_password_hash(password)
    user = User(username=username, email=email, password_hash=hashed_pw, **kwargs)
    db.session.add(user)
    db.session.commit()
    return user

# Helper function for changing a user's password

def change_user_password(user, new_password):
    user.password_hash = generate_password_hash(new_password)
    db.session.commit()
    return True

@app.route('/register', methods=['GET', 'POST'])
def register():
    error = None
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')
        phone = request.form.get('phone')
        # Check if user/email already exists
        if User.query.filter_by(email=email).first():
            error = 'Email already registered.'
        elif User.query.filter_by(username=username).first():
            error = 'Username already taken.'
        else:
            # Default role: user (change as needed)
            user_role = UserRole.query.filter_by(role_name='user').first()
            if not user_role:
                error = 'User role not found. Please contact admin.'
            else:
                create_user(
                    username=username,
                    email=email,
                    password=password,
                    first_name=first_name,
                    last_name=last_name,
                    phone=phone,
                    role_id=user_role.role_id,
                    account_status='active'
                )
                return redirect(url_for('login'))
    return render_template('register.html', error=error)

@app.route('/admin/add-user', methods=['POST'])
def admin_add_user():
    data = request.form
    username = data.get('username')
    name = data.get('name')
    email = data.get('email')
    role_name = data.get('role')
    password = data.get('password')
    confirm_password = data.get('confirmPassword')

    # Validation
    if not all([username, name, email, role_name, password, confirm_password]):
        return jsonify({'success': False, 'message': 'All fields are required.'}), 400
    if password != confirm_password:
        return jsonify({'success': False, 'message': 'Passwords do not match.'}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({'success': False, 'message': 'Email already exists.'}), 400
    if User.query.filter_by(username=username).first():
        return jsonify({'success': False, 'message': 'Username already exists.'}), 400

    # Get role
    role = UserRole.query.filter_by(role_name=role_name.lower()).first()
    if not role:
        return jsonify({'success': False, 'message': 'Invalid role.'}), 400

    # Split name into first and last (optional)
    parts = name.strip().split(' ', 1)
    first_name = parts[0]
    last_name = parts[1] if len(parts) > 1 else ''

    # Create user
    user = create_user(
        username=username,
        email=email,
        password=password,
        first_name=first_name,
        last_name=last_name,
        role_id=role.role_id,
        account_status='active'
    )
    return jsonify({'success': True, 'message': 'User added successfully.', 'user': {
        'id': user.user_id,
        'name': name,
        'username': username,
        'email': email,
        'role': role.role_name.title(),
        'status': 'Active',
    }})

@app.route('/admin/add-book', methods=['POST'])
def admin_add_book():
    data = request.form
    files = request.files
    title = data.get('title')
    author = data.get('author')
    isbn = data.get('isbn')
    publisher = data.get('publisher')
    publication_year = data.get('publication_year')
    genre_id = data.get('genre_id')
    description = data.get('description')
    quantity = int(data.get('quantity', 1))
    location = data.get('location')
    status = 'available'
    created_at = datetime.now()
    cover_image = None

    if not all([title, author, isbn, genre_id]):
        return jsonify({'success': False, 'message': 'Title, author, ISBN, and genre are required.'}), 400
    if Book.query.filter_by(isbn=isbn).first():
        return jsonify({'success': False, 'message': 'ISBN already exists.'}), 400

    # Handle cover image upload
    cover_file = request.files.get('cover')
    cover_image = None
    if cover_file and cover_file.filename:
        filename = secure_filename(cover_file.filename)
        upload_folder = os.path.join('static', 'uploads', 'covers')
        os.makedirs(upload_folder, exist_ok=True)
        filepath = os.path.join(upload_folder, filename)
        cover_file.save(filepath)
        # Store the relative path with forward slashes
        cover_image = 'static/uploads/covers/' + filename

    book = Book(
        title=title,
        author=author,
        isbn=isbn,
        publisher=publisher,
        publication_year=publication_year,
        genre_id=int(genre_id),
        description=description,
        cover_image=cover_image,
        total_copies=quantity,
        available_copies=quantity,
        location=location,
        created_at=created_at,
        status=status,
        quantity=quantity
    )
    db.session.add(book)
    db.session.commit()

    # Create BookCopy records
    for i in range(1, quantity + 1):
        barcode = f"{isbn}-{i:03d}"
        copy = BookCopy(book_id=book.book_id, barcode=barcode, status='available', location=location)
        db.session.add(copy)
    db.session.commit()

    return jsonify({'success': True, 'message': 'Book added successfully.', 'book': {
        'book_id': book.book_id,
        'title': book.title,
        'author': book.author,
        'isbn': book.isbn,
        'genre': book.genre.name if book.genre else '',
        'quantity': book.quantity,
        'cover_image': book.cover_image,
        'location': book.location,
        'status': book.status
    }})

@app.route('/admin/delete-book/<int:book_id>', methods=['POST'])
def admin_delete_book(book_id):
    book = Book.query.get_or_404(book_id)
    # Delete all book copies
    BookCopy.query.filter_by(book_id=book_id).delete()
    db.session.delete(book)
    db.session.commit()
    return jsonify({'success': True})

@app.route('/admin/edit-book/<int:book_id>', methods=['POST'])
def admin_edit_book(book_id):
    book = Book.query.get_or_404(book_id)
    data = request.form
    book.title = data.get('title')
    book.author = data.get('author')
    book.isbn = data.get('isbn')
    book.publisher = data.get('publisher')
    book.publication_year = data.get('publication_year')
    genre_id = data.get('genre_id')
    genre = Genre.query.get(genre_id)
    if not genre:
        return jsonify({'success': False, 'message': 'Invalid genre selected.'}), 400
    book.genre_id = genre.genre_id
    book.description = data.get('description')
    book.quantity = int(data.get('quantity', 1))
    book.location = data.get('location')

        # Handle cover image upload
    cover_file = request.files.get('cover')
    cover_image = None
    if cover_file and cover_file.filename:
        filename = secure_filename(cover_file.filename)
        upload_folder = os.path.join('static', 'uploads', 'covers')
        os.makedirs(upload_folder, exist_ok=True)
        filepath = os.path.join(upload_folder, filename)
        cover_file.save(filepath)
        # Store the relative path with forward slashes
        cover_image = 'static/uploads/covers/' + filename
    book.cover_image=cover_image

    db.session.commit()
    db.session.refresh(book)
    return jsonify({'success': True, 'book': {
        'book_id': book.book_id,
        'title': book.title,
        'author': book.author,
        'isbn': book.isbn,
        'genre': book.genre.name if book.genre else '',
        'publisher': book.publisher,
        'publication_year': book.publication_year,
        'quantity': book.quantity,
        'location': book.location,
        'status': book.status
    }})

@app.route('/admin/add-genre', methods=['POST'])
def add_genre():
    name = request.form.get('name')
    description = request.form.get('description')
    if not name:
        return jsonify({'success': False, 'message': 'Name is required.'}), 400
    if Genre.query.filter_by(name=name).first():
        return jsonify({'success': False, 'message': 'Genre already exists.'}), 400
    genre = Genre(name=name, description=description)
    db.session.add(genre)
    db.session.commit()
    return jsonify({'success': True, 'genre': {
        'genre_id': genre.genre_id,
        'name': genre.name,
        'description': genre.description,
        'num_books': 0
    }})

@app.route('/admin/genres')
def get_genres():
    genres = Genre.query.all()
    return jsonify([{'genre_id': g.genre_id, 'name': g.name} for g in genres])

@app.route('/admin/delete-genre/<int:genre_id>', methods=['POST'])
def delete_genre(genre_id):
    genre = Genre.query.get_or_404(genre_id)
    db.session.delete(genre)
    db.session.commit()
    return jsonify({'success': True})

@app.route('/admin/edit-genre/<int:genre_id>', methods=['POST'])
def edit_genre(genre_id):
    genre = Genre.query.get_or_404(genre_id)
    name = request.form.get('name')
    description = request.form.get('description')
    if not name:
        return jsonify({'success': False, 'message': 'Name is required.'}), 400
    # Check for duplicate name (excluding current genre)
    existing = Genre.query.filter(Genre.name == name, Genre.genre_id != genre_id).first()
    if existing:
        return jsonify({'success': False, 'message': 'Genre name already exists.'}), 400
    genre.name = name
    genre.description = description
    db.session.commit()
    return jsonify({'success': True, 'genre': {
        'id': genre.genre_id,
        'name': genre.name,
        'description': genre.description
    }})

# Notification logic

def send_notifications():
    notif_setting = SystemSettings.query.filter_by(setting_name='notification_time').first()
    notif_time = notif_setting.setting_value if notif_setting else '09:00'
    print(f"Sending notifications at {notif_time}")
    # Add your notification logic here

def schedule_daily_notification():
    notif_setting = SystemSettings.query.filter_by(setting_name='notification_time').first()
    notif_time = notif_setting.setting_value if notif_setting else '09:00'
    hour, minute = map(int, notif_time.split(':'))
    scheduler.remove_all_jobs()
    scheduler.add_job(
        id='daily_notification',
        func=send_notifications,
        trigger='cron',
        hour=hour,
        minute=minute
    )

@app.route('/admin/save-notification-settings', methods=['POST'])
def save_notification_settings():
    notif_time = request.form.get('notification_time')
    if not notif_time:
        return jsonify({'success': False, 'message': 'No time provided'}), 400
    setting = SystemSettings.query.filter_by(setting_name='notification_time').first()
    if setting:
        setting.setting_value = notif_time
        setting.last_updated = datetime.utcnow()
    else:
        setting = SystemSettings(
            setting_name='notification_time',
            setting_value=notif_time,
            description='Time of day to send notifications',
            last_updated=datetime.utcnow()
        )
        db.session.add(setting)
    db.session.commit()
    schedule_daily_notification()
    return jsonify({'success': True, 'message': 'Notification time saved.'})

@app.route('/admin/notification-settings')
def notification_settings():
    notif_setting = SystemSettings.query.filter_by(setting_name='notification_time').first()
    notif_time = notif_setting.setting_value if notif_setting else ''
    return render_template('admin/notification_settings.html', notification_time=notif_time)

@app.route('/admin/logs')
def admin_logs():
    logs = AuditLog.query.order_by(AuditLog.action_time.desc()).all()
    return render_template('admin/logs.html', logs=logs)

@app.route('/admin/clear-logs', methods=['POST'])
def clear_logs():
    AuditLog.query.delete()
    db.session.commit()
    return jsonify({'success': True, 'message': 'All logs cleared.'})

@app.route('/admin/download-logs')
def download_logs():
    logs = AuditLog.query.order_by(AuditLog.action_time.desc()).all()
    si = StringIO()
    writer = csv.writer(si)
    writer.writerow(['Username', 'Role', 'Action', 'Timestamp'])
    for log in logs:
        writer.writerow([
            log.user.username if log.user else '',
            log.user.role.role_name if log.user and log.user.role else '',
            log.action,
            log.action_time.strftime('%Y-%m-%d %H:%M:%S') if log.action_time else ''
        ])
    output = make_response(si.getvalue())
    output.headers["Content-Disposition"] = "attachment; filename=audit_logs.csv"
    output.headers["Content-type"] = "text/csv"
    return output

@app.route('/admin/export-report')
def export_report():
    report_type = request.args.get('type', 'daily')
    today = date.today()

    # Determine start_date based on report_type
    if report_type == 'daily':
        start_date = today
    elif report_type == 'weekly':
        start_date = today - timedelta(days=7)
    elif report_type == 'monthly':
        start_date = today.replace(day=1)
    elif report_type == 'yearly':
        start_date = today.replace(month=1, day=1)
    else:
        start_date = today

    # Query real data using correct column names
    total_books = Book.query.count()
    total_users = User.query.count()
    total_loans = Loan.query.filter(Loan.checkout_date >= start_date, Loan.checkout_date <= today).count()
    overdue_books = Loan.query.filter(
        Loan.due_date < today,
        Loan.status != 'returned',
        Loan.checkout_date >= start_date
    ).count()

    # Prepare CSV data
    data = [
        ['Date Range', 'Total Books', 'Total Users', 'Total Loans', 'Overdue Books'],
        [f"{start_date} to {today}", total_books, total_users, total_loans, overdue_books]
    ]

    # Generate CSV
    si = StringIO()
    writer = csv.writer(si)
    for row in data:
        writer.writerow(row)
    output = make_response(si.getvalue())
    output.headers["Content-Disposition"] = f"attachment; filename=report_{report_type}_{today}.csv"
    output.headers["Content-type"] = "text/csv"
    return output

@app.route('/staff/issue-book', methods=['POST'])
def staff_issue_book():
    data = request.get_json()
    user_id = data.get('user_id')
    user_email = data.get('user_email')
    book_id = data.get('book_id')
    book_title = data.get('book_title')
    book_isbn = data.get('book_isbn')
    due_date = data.get('due_date')
    from datetime import datetime

    # User lookup by ID or email
    user = None
    if user_id:
        user = User.query.get(user_id)
    elif user_email:
        user = User.query.filter_by(email=user_email).first()
    if not user:
        return jsonify({'success': False, 'message': 'User not found.'}), 400

    # Book lookup by ID, title, or ISBN
    book = None
    if book_id:
        book = Book.query.get(book_id)
    elif book_isbn:
        book = Book.query.filter_by(isbn=book_isbn).first()
    elif book_title:
        book = Book.query.filter_by(title=book_title).first()
    if not book:
        return jsonify({'success': False, 'message': 'Book not found.'}), 400

    # Find available copy
    available_copy = BookCopy.query.filter_by(book_id=book.book_id, status='available').first()
    if not available_copy:
        return jsonify({'success': False, 'message': 'No available copies.'}), 400

    # Parse and validate due date
    try:
        due_date_obj = datetime.strptime(due_date, '%Y-%m-%d')
    except Exception:
        return jsonify({'success': False, 'message': 'Invalid due date.'}), 400

    # Create loan
    loan = Loan(
        copy_id=available_copy.copy_id,
        user_id=user.user_id,
        checkout_date=datetime.now(),
        due_date=due_date_obj,
        status='active'
    )
    available_copy.status = 'borrowed'
    db.session.add(loan)
    db.session.commit()
    # Log action (staff)
    staff_id = session.get('user_id')
    if staff_id:
        log_action(staff_id, f"Issued book '{book.title}' to user {user.username}", table_affected='loans', record_id=loan.loan_id)
    return jsonify({'success': True, 'message': f'Book "{book.title}" issued to {user.first_name or user.username} (ID: {user.user_id}) successfully!'})

@app.route('/staff/return-book', methods=['POST'])
def staff_return_book():
    data = request.get_json()
    loan_id = data.get('loan_id')
    from datetime import datetime
    loan = Loan.query.get(loan_id)
    if not loan or loan.status != 'active':
        return jsonify({'success': False, 'message': 'Invalid loan.'})
    now = datetime.now().date()
    fine_amount = 0
    # Get fine rules from DB
    fine_rules = FineRules.query.order_by(FineRules.id.desc()).first()
    late_return_fee = float(fine_rules.late_return_fee) if fine_rules else 1.0
    max_fine_amount = float(fine_rules.max_fine_amount) if fine_rules else None
    # Ensure both are date objects for comparison
    due_date = loan.due_date.date() if hasattr(loan.due_date, 'date') else loan.due_date
    if loan.due_date and now > due_date:
        days_overdue = (now - due_date).days
        fine_amount = days_overdue * late_return_fee
        if max_fine_amount is not None and fine_amount > max_fine_amount:
            fine_amount = max_fine_amount
        fine = Fine(
            user_id=loan.user_id,
            loan_id=loan.loan_id,
            amount=fine_amount,
            status='unpaid'
        )
        db.session.add(fine)
    loan.return_date = now
    loan.status = 'returned'
    loan.copy.status = 'available'
    db.session.commit()
    # Log action (staff)
    staff_id = session.get('user_id')
    if staff_id:
        log_action(staff_id, f"Processed return for loan ID {loan_id}", table_affected='loans', record_id=loan_id)
    return jsonify({'success': True, 'message': 'Book returned successfully.', 'fine': fine_amount})

@app.route('/api/staff/reservations')
def api_staff_reservations():
    pending = Reservation.query.filter_by(status='pending').all()
    approved = Reservation.query.filter(Reservation.status.in_(['fulfilled', 'picked_up'])).all()
    def serialize(res):
        return {
            'reservation_id': res.reservation_id,
            'user_name': (res.user.first_name or '') + ' ' + (res.user.last_name or ''),
            'user_email': res.user.email,
            'book_title': res.book.title,
            'book_author': res.book.author,
            'book_cover_url': res.book.cover_image,
            'reservation_date': str(res.reservation_date),
            'approval_date': str(res.reservation_date),
            'expiry_date': str(res.expiry_date),
            'status': res.status
        }
    return jsonify({
        'pending': [serialize(r) for r in pending],
        'approved': [serialize(r) for r in approved]
    })

@app.route('/staff/export/pending_reservations')
def export_pending_reservations():
    pending = Reservation.query.filter_by(status='pending').all()
    si = StringIO()
    cw = csv.writer(si)
    cw.writerow(['User', 'Email', 'Book', 'Author', 'Request Date', 'Status'])
    for r in pending:
        cw.writerow([
            (r.user.first_name or '') + ' ' + (r.user.last_name or ''),
            r.user.email,
            r.book.title,
            r.book.author,
            r.reservation_date,
            r.status
        ])
    output = si.getvalue()
    return Response(
        output,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment;filename=pending_reservations.csv"}
    )

@app.route('/staff/export/approved_reservations')
def export_approved_reservations():
    approved = Reservation.query.filter(Reservation.status.in_(['fulfilled', 'picked_up'])).all()
    si = StringIO()
    cw = csv.writer(si)
    cw.writerow(['User', 'Email', 'Book', 'Author', 'Approval Date', 'Expiry', 'Status'])
    for r in approved:
        cw.writerow([
            (r.user.first_name or '') + ' ' + (r.user.last_name or ''),
            r.user.email,
            r.book.title,
            r.book.author,
            r.reservation_date,
            r.expiry_date,
            r.status
        ])
    output = si.getvalue()
    return Response(
        output,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment;filename=approved_reservations.csv"}
    )

@app.route('/api/search_user')
def api_search_user():
    q = request.args.get('q', '').strip()
    if not q:
        return jsonify([])
    users = User.query.filter(
        (User.username.ilike(f'%{q}%')) |
        (User.email.ilike(f'%{q}%')) |
        (User.first_name.ilike(f'%{q}%')) |
        (User.last_name.ilike(f'%{q}%'))
    ).all()
    return jsonify([
        {
            'user_id': u.user_id,
            'email': u.email,
            'name': f"{u.first_name or ''} {u.last_name or ''}".strip() or u.username
        } for u in users
    ])

@app.route('/api/search_book')
def api_search_book():
    q = request.args.get('q', '').strip()
    if not q:
        return jsonify([])
    books = Book.query.filter(
        (Book.title.ilike(f'%{q}%')) |
        (Book.isbn.ilike(f'%{q}%'))
    ).all()
    return jsonify([
        {
            'book_id': b.book_id,
            'title': b.title,
            'isbn': b.isbn
        } for b in books
    ])

@app.route('/api/user_active_loans')
def api_user_active_loans():
    user_id = request.args.get('user_id')
    if not user_id:
        return jsonify([])
    loans = Loan.query.filter_by(user_id=user_id, status='active').all()
    result = []
    for loan in loans:
        book_title = loan.copy.book.title if loan.copy and loan.copy.book else 'Unknown Book'
        due_date = loan.due_date.strftime('%Y-%m-%d') if loan.due_date else ''
        result.append({
            'loan_id': loan.loan_id,
            'book_title': book_title,
            'due_date': due_date
        })
    return jsonify(result)

@app.route('/api/staff/fines')
def api_staff_fines():
    status = request.args.get('status')
    fine_type = request.args.get('type')
    user_id = request.args.get('user_id')
    query = Fine.query
    if status:
        query = query.filter_by(status=status)
    if fine_type:
        query = query.filter_by(type=fine_type)
    # Allow searching by user email or username as well as user_id
    if user_id:
        try:
            # Try to interpret as integer user_id
            int_user_id = int(user_id)
            query = query.filter_by(user_id=int_user_id)
        except ValueError:
            # Not an int, treat as email or username
            from sqlalchemy import or_
            user = User.query.filter(or_(User.email == user_id, User.username == user_id)).first()
            if user:
                query = query.filter_by(user_id=user.user_id)
            else:
                return jsonify([])
    fines = query.all()
    result = []
    for fine in fines:
        # Try to get book title
        book_title = None
        if fine.loan and fine.loan.copy and fine.loan.copy.book:
            book_title = fine.loan.copy.book.title
        result.append({
            'fine_id': fine.fine_id,
            'user_id': fine.user_id,
            'loan_id': fine.loan_id,
            'amount': fine.amount,
            'status': fine.status,
            'due_date': fine.due_date.strftime('%Y-%m-%d') if fine.due_date else '',
            'notes': getattr(fine, 'notes', ''),
            'book_title': book_title
        })
    return jsonify(result)

@app.route('/api/staff/payments')
def api_staff_payments():
    user_id = request.args.get('user_id')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    query = Payment.query
    if user_id:
        query = query.filter_by(user_id=user_id)
    if start_date:
        query = query.filter(Payment.payment_date >= start_date)
    if end_date:
        query = query.filter(Payment.payment_date <= end_date)
    payments = query.all()
    result = []
    for p in payments:
        result.append({
            'id': p.id,
            'user_id': p.user_id,
            'fine_id': p.fine_id,
            'amount': p.amount,
            'payment_date': p.payment_date.strftime('%Y-%m-%d'),
            'method': p.method,
            'notes': p.notes,
        })
    return jsonify(result)

@app.route('/api/staff/record_payment', methods=['POST'])
def api_staff_record_payment():
    data = request.get_json()
    user_identifier = data.get('user_id')  # can be email or username
    fine_id = data.get('fine_id')
    amount = data.get('amount')
    method = data.get('method')
    notes = data.get('notes')
    from datetime import datetime
    # Look up user by email or username
    user = None
    if user_identifier:
        from sqlalchemy import or_
        user = User.query.filter(or_(User.email == user_identifier, User.username == user_identifier)).first()
    if not user:
        return jsonify({'success': False, 'message': 'User not found.'}), 400
    # Look up fine
    fine = Fine.query.get(fine_id)
    if not fine:
        return jsonify({'success': False, 'message': 'Fine not found.'}), 400
    # Create payment
    try:
        payment = Payment(
            user_id=user.user_id,
            fine_id=fine_id,
            amount=float(amount),
            payment_date=datetime.now().date(),
            method=method,
            notes=notes
        )
        db.session.add(payment)
        # Update fine status
        fine.status = 'paid'
        db.session.commit()
        return jsonify({'success': True, 'message': 'Payment recorded successfully!'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Error recording payment: {str(e)}'}), 500

@app.route('/api/staff/waive_fine', methods=['POST'])
def api_staff_waive_fine():
    data = request.get_json()
    fine_id = data.get('fine_id')
    reason = data.get('reason')
    notes = data.get('notes')
    fine = Fine.query.get(fine_id)
    if not fine:
        return jsonify({'success': False, 'message': 'Fine not found.'}), 404
    fine.status = 'waived'
    if hasattr(fine, 'notes'):
        fine.notes = notes or reason
    db.session.commit()
    return jsonify({'success': True, 'message': 'Fine waived successfully!'})

@app.route('/api/staff/export_fines')
def api_staff_export_fines():
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['Fine ID', 'User ID', 'Loan ID', 'Amount', 'Status', 'Due Date', 'Notes'])
    for fine in Fine.query.all():
        writer.writerow([
            fine.fine_id,
            fine.user_id,
            fine.loan_id,
            fine.amount,
            fine.status,
            fine.due_date.strftime('%Y-%m-%d') if fine.due_date else '',
            getattr(fine, 'notes', '')
        ])
    output.seek(0)
    return Response(output, mimetype='text/csv', headers={"Content-Disposition": "attachment;filename=fines.csv"})

# Add after models, before routes
def log_action(user_id, action, table_affected=None, record_id=None, old_values=None, new_values=None):
    # Truncate action if it's too long
    if len(action) > 500:
        action = action[:497] + "..."
    
    log = AuditLog(
        user_id=user_id,
        action=action,
        table_affected=table_affected,
        record_id=record_id,
        old_values=old_values,
        new_values=new_values,
        action_time=datetime.utcnow(),
        ip_address=request.remote_addr
    )
    db.session.add(log)
    db.session.commit()

# Add user borrow endpoint
@app.route('/user/borrow/<int:book_id>', methods=['POST'])
def user_borrow_book(book_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in.'}), 401
    user_id = session['user_id']
    user = User.query.get(user_id)
    book = Book.query.get(book_id)
    if not book:
        return jsonify({'success': False, 'message': 'Book not found.'}), 404
    available_copy = BookCopy.query.filter_by(book_id=book_id, status='available').first()
    if not available_copy:
        return jsonify({'success': False, 'message': 'No available copies.'}), 400
    from datetime import datetime, timedelta
    due_date = datetime.now() + timedelta(days=14)
    loan = Loan(
        copy_id=available_copy.copy_id,
        user_id=user_id,
        checkout_date=datetime.now(),
        due_date=due_date,
        status='active'
    )
    available_copy.status = 'borrowed'
    db.session.add(loan)
    db.session.commit()
    log_action(user_id, f"Borrowed book '{book.title}'", table_affected='loans', record_id=loan.loan_id)
    return jsonify({'success': True, 'message': 'Book borrowed successfully!', 'available_copies': BookCopy.query.filter_by(book_id=book_id, status='available').count()})

# Add user reserve endpoint
@app.route('/user/reserve/<int:book_id>', methods=['POST'])
def user_reserve_book(book_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in.'}), 401
    user_id = session['user_id']
    user = User.query.get(user_id)
    book = Book.query.get(book_id)
    if not book:
        return jsonify({'success': False, 'message': 'Book not found.'}), 404
    from datetime import datetime, timedelta
    reservation = Reservation(
        user_id=user_id,
        book_id=book_id,
        reservation_date=datetime.now(),
        expiry_date=datetime.now() + timedelta(days=7),
        status='pending'
    )
    db.session.add(reservation)
    db.session.commit()
    log_action(user_id, f"Reserved book '{book.title}'", table_affected='reservations', record_id=reservation.reservation_id)
    return jsonify({'success': True, 'message': 'Book reserved successfully!'})

@app.route('/user/loan/<int:loan_id>/renew', methods=['POST'])
def user_renew_loan(loan_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in.'}), 401
    user_id = session['user_id']
    loan = Loan.query.get(loan_id)
    if not loan or loan.user_id != user_id:
        return jsonify({'success': False, 'message': 'Loan not found.'}), 404
    # Allow up to 2 renewals, extend due date by 14 days
    if not hasattr(loan, 'renewals_used') or loan.renewals_used is None:
        loan.renewals_used = 0
    if loan.renewals_used >= 2:
        return jsonify({'success': False, 'message': 'Renewal limit reached.'}), 400
    from datetime import timedelta
    loan.due_date = loan.due_date + timedelta(days=14)
    loan.renewals_used += 1
    db.session.commit()
    log_action(user_id, f'Renewed loan ID {loan_id}', table_affected='loans', record_id=loan_id)
    return jsonify({'success': True, 'new_due_date': loan.due_date.strftime('%Y-%m-%d')})

@app.route('/user/loan/<int:loan_id>/report-issue', methods=['POST'])
def user_report_issue(loan_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in.'}), 401
    user_id = session['user_id']
    loan = Loan.query.get(loan_id)
    if not loan or loan.user_id != user_id:
        return jsonify({'success': False, 'message': 'Loan not found.'}), 404

    data = request.get_json()
    issue_type = data.get('issue_type')
    notes = data.get('notes', '')

    from datetime import datetime
    issue = Issue(
        loan_id=loan_id,
        user_id=user_id,
        issue_type=issue_type,
        notes=notes,
        reported_at=datetime.now(),
        status='open'
    )
    db.session.add(issue)
    db.session.commit()

    log_action(user_id, f"Reported issue '{issue_type}' for loan ID {loan_id}", table_affected='issues', record_id=issue.issue_id)

    return jsonify({'success': True, 'message': 'Issue reported successfully!'})

@app.route('/user/cancel-reservation/<int:reservation_id>', methods=['POST'])
def user_cancel_reservation(reservation_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in.'}), 401
    user_id = session['user_id']
    reservation = Reservation.query.get(reservation_id)
    if not reservation or reservation.user_id != user_id:
        return jsonify({'success': False, 'message': 'Reservation not found.'}), 404
    reservation.status = 'cancelled'
    db.session.commit()
    log_action(user_id, f"Cancelled reservation ID {reservation_id}", table_affected='reservations', record_id=reservation_id)
    return jsonify({'success': True, 'message': 'Reservation cancelled successfully!'})

@app.route('/user/wishlist/add/<int:book_id>', methods=['POST'])
def user_add_to_wishlist(book_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in.'}), 401
    user_id = session['user_id']
    # Prevent duplicate wishlist entries
    existing = Wishlist.query.filter_by(user_id=user_id, book_id=book_id).first()
    if existing:
        return jsonify({'success': False, 'message': 'Book already in wishlist.'}), 400
    wishlist_item = Wishlist(user_id=user_id, book_id=book_id)
    db.session.add(wishlist_item)
    db.session.commit()
    log_action(user_id, f"Added book ID {book_id} to wishlist", table_affected='wishlist', record_id=wishlist_item.wishlist_id)
    return jsonify({'success': True, 'message': 'Book added to wishlist!'})

@app.route('/user/wishlist/remove/<int:wishlist_id>', methods=['POST'])
def user_remove_from_wishlist(wishlist_id):
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in.'}), 401
    user_id = session['user_id']
    wishlist_item = Wishlist.query.get(wishlist_id)
    if not wishlist_item or wishlist_item.user_id != user_id:
        return jsonify({'success': False, 'message': 'Wishlist item not found.'}), 404
    db.session.delete(wishlist_item)
    db.session.commit()
    log_action(user_id, f"Removed wishlist item ID {wishlist_id}", table_affected='wishlist', record_id=wishlist_id)
    return jsonify({'success': True, 'message': 'Removed from wishlist!'})

@app.route('/api/user/dashboard_stats')
def api_user_dashboard_stats():
    if 'user_id' not in session:
        return {'error': 'Not logged in'}, 401
    user_id = session['user_id']
    # Active loans
    active_loans = Loan.query.filter_by(user_id=user_id, status='active').all()
    num_active_loans = len(active_loans)
    # Pending reservations (fix: use status='pending')
    pending_reservations = Reservation.query.filter_by(user_id=user_id, status='pending').all()
    num_pending_reservations = len(pending_reservations)
    # Overdue books
    from datetime import datetime
    today = datetime.now().date()
    overdue_loans = [loan for loan in active_loans if loan.due_date and (loan.due_date.date() if hasattr(loan.due_date, 'date') else loan.due_date) < today]
    num_overdue = len(overdue_loans)
    # Total fines
    total_fines = sum(fine.amount for loan in Loan.query.filter_by(user_id=user_id).all() for fine in loan.fines if fine.status == 'unpaid')
    return {
        'num_active_loans': num_active_loans,
        'num_pending_reservations': num_pending_reservations,
        'num_overdue': num_overdue,
        'total_fines': total_fines
    }

@app.route('/api/fine_rules')
def api_fine_rules():
    fine_rules = FineRules.query.order_by(FineRules.id.desc()).first()
    if not fine_rules:
        return jsonify({
            'late_return_fee': 1.0,
            'max_fine_amount': 100.0,  # default fallback
            'grace_period': 0,
            'lost_book_penalty': 50.0
        })
    return jsonify({
        'late_return_fee': float(fine_rules.late_return_fee),
        'max_fine_amount': float(fine_rules.max_fine_amount),
        'grace_period': fine_rules.grace_period,
        'lost_book_penalty': float(fine_rules.lost_book_penalty)
    })

@app.route('/user/pay-fines', methods=['POST'])
def user_pay_fines():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Not logged in.'}), 401
    user_id = session['user_id']
    data = request.get_json()
    fine_ids = data.get('fine_ids', [])
    if not fine_ids:
        return jsonify({'success': False, 'message': 'No fines selected.'}), 400
    # Fetch fines and verify ownership
    fines = Fine.query.filter(Fine.fine_id.in_(fine_ids), Fine.user_id == user_id, Fine.status == 'unpaid').all()
    if not fines:
        return jsonify({'success': False, 'message': 'No valid unpaid fines found.'}), 400
    for fine in fines:
        fine.status = 'paid'
    db.session.commit()
    return jsonify({'success': True, 'message': 'Fines paid successfully.'})

@app.route('/api/staff/payment_history', methods=['GET'])
def api_staff_payment_history():
    user_identifier = request.args.get('user_id')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    query = Payment.query.join(User).join(Fine)
    
    if user_identifier:
        query = query.filter(or_(User.email == user_identifier, User.username == user_identifier))
    
    if start_date:
        query = query.filter(Payment.payment_date >= datetime.strptime(start_date, '%Y-%m-%d').date())
    
    if end_date:
        query = query.filter(Payment.payment_date <= datetime.strptime(end_date, '%Y-%m-%d').date())
    
    payments = query.order_by(Payment.payment_date.desc()).all()
    
    payment_history = []
    for payment in payments:
        payment_history.append({
            'date': payment.payment_date.strftime('%Y-%m-%d'),
            'user': f"{payment.user.first_name or ''} {payment.user.last_name or ''}".strip() or payment.user.username,
            'fine': (
                payment.fine.loan.copy.book.title
                if payment.fine and payment.fine.loan and payment.fine.loan.copy and payment.fine.loan.copy.book
                else 'N/A'
            ),
            'amount': payment.amount,
            'method': payment.method,
            'notes': payment.notes
        })
    
    return jsonify(payment_history)

if __name__ == '__main__':
    app.run(debug=True) 