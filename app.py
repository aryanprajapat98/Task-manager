from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.secret_key = 'super_secret_key_for_session'
db = SQLAlchemy(app)

# Database Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    phone = db.Column(db.String(15), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    xp = db.Column(db.Integer, default=0)
    coins = db.Column(db.Integer, default=0)
    streak = db.Column(db.Integer, default=0)
    last_action_date = db.Column(db.String(20), default="")

class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(200))
    day_of_week = db.Column(db.String(20), nullable=False)
    time = db.Column(db.String(20), nullable=False)
    status = db.Column(db.String(20), default='Pending')
    last_completed_date = db.Column(db.String(20), default="")

@app.route('/')
def index():
    if 'user_id' not in session:
        return render_template('index.html', show_auth='login')
        
    user_id = session['user_id']
    user = User.query.get(user_id)
    
    # Session fix check
    if user is None:
        session.clear()
        return render_template('index.html', show_auth='login')
        
    today_str = datetime.now().strftime('%Y-%m-%d')
    today_day_name = datetime.now().strftime('%A')

    # Streak Reset Logic/////XP Penalty
    if user.last_action_date and user.last_action_date != today_str:
        time_diff = datetime.strptime(today_str, '%Y-%m-%d') - datetime.strptime(user.last_action_date, '%Y-%m-%d')
        if time_diff.days > 1:
            user.streak = 0
            user.xp = max(0, user.xp - 50)
            db.session.commit()

    # Weekly Tasks Sync
    tasks = Task.query.filter_by(user_id=user_id, day_of_week=today_day_name).all()
    for task in tasks:
        if task.last_completed_date != today_str:
            task.status = 'Pending'
    db.session.commit()

    # Level System
    current_level = (user.xp // 150) + 1
    display_level = "MAX (99)" if current_level >= 99 else str(current_level)

    completed_count = len([t for t in tasks if t.status == 'Completed'])
    pending_count = len([t for t in tasks if t.status == 'Pending'])
    total_tasks = len(tasks)
    progress = int((completed_count / total_tasks) * 100) if total_tasks > 0 else 0

    return render_template('index.html', show_auth='dashboard', tasks=tasks, stats=user, progress=progress, 
                           completed_count=completed_count, pending_count=pending_count, display_level=display_level,
                           today_day_name=today_day_name)

@app.route('/go_signup')
def go_signup():
    return render_template('index.html', show_auth='signup')

@app.route('/go_login')
def go_login():
    return render_template('index.html', show_auth='login')

@app.route('/signup', methods=['POST'])
def signup():
    username = request.form.get('username')
    email = request.form.get('email')
    phone = request.form.get('phone')
    password = request.form.get('password')
    
    existing_user = User.query.filter((User.username == username) | (User.email == email) | (User.phone == phone)).first()
    if existing_user:
        flash('Username, Email, or Phone already exists!')
        return render_template('index.html', show_auth='signup')
        
    hashed_password = generate_password_hash(password)
    new_user = User(username=username, email=email, phone=phone, password=hashed_password, last_action_date=datetime.now().strftime('%Y-%m-%d'))
    db.session.add(new_user)
    db.session.commit()
    
    flash('Account created successfully! Please login.')
    return render_template('index.html', show_auth='login')

@app.route('/login', methods=['POST'])
def login():
    login_input = request.form.get('login_input')
    password = request.form.get('password')
    
    user = User.query.filter(
        (User.username == login_input) | 
        (User.email == login_input) | 
        (User.phone == login_input)
    ).first()
    
    if user and check_password_hash(user.password, password):
        session['user_id'] = user.id
        session['username'] = user.username
        return redirect(url_for('index'))
    else:
        flash('Invalid login credentials!')
        return render_template('index.html', show_auth='login')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/add_task', methods=['POST'])
def add_task():
    if 'user_id' not in session: 
        return redirect(url_for('index'))
        
    title = request.form.get('title')
    description = request.form.get('description')
    date_input = request.form.get('date')
    time = request.form.get('time')
    
    try:
        day_of_week = datetime.strptime(date_input, '%Y-%m-%d').strftime('%A')
    except Exception as e:
        flash("Invalid Date Format!")
        return redirect(url_for('index'))
    
    new_task = Task(
        user_id=session['user_id'], 
        title=title, 
        description=description, 
        day_of_week=day_of_week, 
        time=time,
        status='Pending'
    )
    db.session.add(new_task)
    db.session.commit()
    
    flash(f"Task '{title}' added successfully!")
    return redirect(url_for('index'))

@app.route('/complete_task/<int:id>/<string:action>')
def complete_task(id, action):
    if 'user_id' not in session: return redirect(url_for('index'))
    task = Task.query.get(id)
    user = User.query.get(session['user_id'])
    today_str = datetime.now().strftime('%Y-%m-%d')
    
    if action == 'right':
        task.status = 'Completed'
        task.last_completed_date = today_str
        user.xp += 15
        user.coins += 10
        if user.last_action_date != today_str:
            user.streak += 1
            user.last_action_date = today_str
    else:
        task.status = 'Failed'
        user.streak = 0
        user.xp = max(0, user.xp - 30)
        user.last_action_date = today_str
        
    db.session.commit()
    return redirect(url_for('index'))

@app.route('/delete_task/<int:id>')
def delete_task(id):
    if 'user_id' not in session: return redirect(url_for('index'))
    task = Task.query.get(id)
    db.session.delete(task)
    db.session.commit()
    return redirect(url_for('index'))

# app.py ke sabse neeche ka code isse replace karein
import webview
import threading

def start_flask():
    # Flask server ko background mein chalane ke liye
    app.run(host='127.0.0.1', port=5000, debug=False, use_reloader=False)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        
    # 1. Flask server ko alag thread mein shuru karein
    t = threading.Thread(target=start_flask)
    t.daemon = True
    t.start()
    
    # 2. Chrome/Edge ke bina ek asli Software Window kholein
    # Aap window ka size aur title yahan set kar sakte hain
    webview.create_window("Task RPG Developer App", "http://127.0.0.1:5000", width=450, height=800, resizable=True)
    webview.start()