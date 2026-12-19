from flask import Flask, render_template, request, redirect, session, url_for, jsonify, make_response
from datetime import date, datetime, timedelta
import mysql.connector
import traceback
from db_connection import get_connection
import pytz
from zoneinfo import ZoneInfo
import calendar
import re
from datetime import datetime,date

app = Flask(__name__)
app.secret_key = 'your_secret_key'


@app.after_request
def add_header(response):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

# Function to get today's date in a specific timezone
def get_today_in_timezone(timezone_name='Asia/Kolkata'):
    """Get today's date in the specified timezone"""
    try:
        tz = pytz.timezone(timezone_name)
        now = datetime.now(tz)
        today = now.date()
        return today
    except Exception as e:
        print(f"Error getting timezone date: {e}")
        # Fallback to system date if timezone fails
        return date.today()


def check_and_unlock_badges(user_id):
    con = get_connection()
    cur = con.cursor(dictionary=True)
    
    # 1. Get streak
    cur.execute("SELECT current_streak FROM users WHERE user_id = %s", (user_id,))
    user_row = cur.fetchone()
    streak = user_row['current_streak'] if user_row else 0
    
    # 2. Get completed subjects count
    cur.execute("SELECT COUNT(*) AS count FROM subjects WHERE user_id = %s AND completed_percent >= 100", (user_id,))
    completed_subjects = cur.fetchone()['count']
    
    # 3. Get total study sessions count
    cur.execute("SELECT COUNT(*) AS count FROM study_tracker WHERE user_id = %s", (user_id,))
    study_sessions = cur.fetchone()['count']
    
    # 4. Get completed tasks count
    cur.execute("SELECT COUNT(*) AS count FROM study_tasks WHERE user_id = %s AND status = 'Completed'", (user_id,))
    completed_tasks = cur.fetchone()['count']
    
    # Define badges and eligibility criteria
    badges_to_check = [
        {"name": "3 Day Streak", "eligible": streak >= 3, "icon": "🥉"},
        {"name": "7 Day Streak", "eligible": streak >= 7, "icon": "🥈"},
        {"name": "30 Day Streak", "eligible": streak >= 30, "icon": "🥇"},
        {"name": "Subject Completed", "eligible": completed_subjects >= 1, "icon": "🏆"},
        {"name": "50 Study Sessions", "eligible": study_sessions >= 50, "icon": "📚"},
        {"name": "100 Study Sessions", "eligible": study_sessions >= 100, "icon": "🚀"},
        {"name": "10 Completed Tasks", "eligible": completed_tasks >= 10, "icon": "🎯"},
        {"name": "50 Completed Tasks", "eligible": completed_tasks >= 50, "icon": "⭐"},
    ]
    
    # Get already earned badges
    cur.execute("SELECT badge_name FROM user_badges WHERE user_id = %s", (user_id,))
    earned_badge_names = {row['badge_name'] for row in cur.fetchall()}
    
    # Insert new badges
    new_badges_earned = []
    today = date.today().isoformat()
    for b in badges_to_check:
        if b["eligible"] and b["name"] not in earned_badge_names:
            try:
                cur.execute(
                    "INSERT INTO user_badges (user_id, badge_name, earned_date) VALUES (%s, %s, %s)",
                    (user_id, b["name"], today)
                )
                new_badges_earned.append(b)
            except Exception as e:
                print(f"Error inserting badge {b['name']}: {e}")
            
    if new_badges_earned:
        con.commit()
    
    # Return all earned badges
    cur.execute("SELECT badge_name, earned_date FROM user_badges WHERE user_id = %s ORDER BY earned_date DESC", (user_id,))
    all_earned = cur.fetchall()
    
    badge_icons = {
        "3 Day Streak": "🥉",
        "7 Day Streak": "🥈",
        "30 Day Streak": "🥇",
        "Subject Completed": "🏆",
        "50 Study Sessions": "📚",
        "100 Study Sessions": "🚀",
        "10 Completed Tasks": "🎯",
        "50 Completed Tasks": "⭐"
    }
    
    result = []
    for b in all_earned:
        result.append({
            "name": b["badge_name"],
            "earned_date": b["earned_date"].strftime('%Y-%m-%d') if hasattr(b["earned_date"], 'strftime') else str(b["earned_date"]),
            "icon": badge_icons.get(b["badge_name"], "🏅")
        })
        
    cur.close()
    con.close()
    return result, new_badges_earned

def get_study_recommendations(user_id):
    con = get_connection()
    cur = con.cursor(dictionary=True)
    
    recommendations = []
    
    # 1. Check streak
    cur.execute("SELECT current_streak FROM users WHERE user_id = %s", (user_id,))
    user = cur.fetchone()
    streak = user['current_streak'] if user else 0
    if streak == 0:
        recommendations.append({
            "title": "Rebuild Your Streak",
            "text": "Study for at least 15 minutes today to restart your daily streak and build consistency!",
            "icon": "🔥"
        })
        
    # 2. Check subject progress
    cur.execute("SELECT subject_name, completed_percent FROM subjects WHERE user_id = %s", (user_id,))
    subjects = cur.fetchall()
    
    low_progress_subjects = [s for s in subjects if s['completed_percent'] < 50]
    if low_progress_subjects:
        target = min(low_progress_subjects, key=lambda x: x['completed_percent'])
        recommendations.append({
            "title": f"Focus on {target['subject_name']}",
            "text": f"Your progress in {target['subject_name']} is currently at {target['completed_percent']}%. Dedicate your next study session to it!",
            "icon": "📚"
        })
    elif subjects:
        target = min(subjects, key=lambda x: x['completed_percent'])
        if target['completed_percent'] < 100:
            recommendations.append({
                "title": f"Advance {target['subject_name']}",
                "text": f"Keep going! Your progress in {target['subject_name']} is {target['completed_percent']}%. Let's get it to 100%!",
                "icon": "🚀"
            })
            
    # 3. Check overdue tasks
    today_str = date.today().isoformat()
    cur.execute(
        "SELECT COUNT(*) AS count FROM study_tasks WHERE user_id = %s AND task_date < %s AND status != 'Completed'",
        (user_id, today_str)
    )
    overdue_count = cur.fetchone()['count']
    if overdue_count > 0:
        recommendations.append({
            "title": "Pending Tasks Alert",
            "text": f"You have {overdue_count} overdue study task(s). Focus on clearing pending items first!",
            "icon": "⚠️"
        })
        
    # 4. Check mood stress
    cur.execute("SELECT mood FROM mood_tracker WHERE user_id = %s ORDER BY mood_date DESC LIMIT 1", (user_id,))
    last_mood_row = cur.fetchone()
    if last_mood_row:
        last_mood = last_mood_row['mood']
        stressed_moods = ["😤", "🤯", "😴", "😟"]
        if last_mood in stressed_moods:
            recommendations.append({
                "title": "Take a Short Break",
                "text": "Your latest mood indicates you might be stressed, overwhelmed, or tired. Take a 10-minute walk or a break before your next focus session.",
                "icon": "😌"
            })
            
    if not recommendations:
        recommendations.append({
            "title": "Superb Consistency!",
            "text": "All tasks are up to date and subjects are progressing nicely. Keep up the brilliant study habit!",
            "icon": "⭐"
        })
        
    cur.close()
    con.close()
    return recommendations[:3]

@app.route('/')
def landing():
    return render_template('landing.html')
@app.route('/login', methods=['GET', 'POST'])
def login():
    return redirect('/auth?tab=login')

@app.route('/register', methods=['GET', 'POST'])
def register():
    return redirect('/auth?tab=register')

@app.route('/auth', methods=['GET', 'POST'])
def auth():
    if 'user_id' in session:
        return redirect('/dashboard')
        
    error = None
    default_tab = request.args.get('tab', 'login')

    if request.method == 'POST':
        action = request.form.get('action')
        
        if action == 'register':
            default_tab = 'register'
            username = request.form['username']
            email = request.form['email']
            password = request.form['password']
            confirm_password = request.form.get('confirm_password')

            if password != confirm_password:
                error = 'Passwords do not match!'
            elif len(password) < 8:
                error = 'Password must be at least 8 characters long!'
            elif not re.search(r'[A-Z]', password):
                error = 'Password must contain at least one uppercase letter!'
            elif not re.search(r'\d', password):
                error = 'Password must contain at least one number!'
            else:
                con = get_connection()
                cur = con.cursor(dictionary=True)
                
                # Check username
                cur.execute("SELECT * FROM users WHERE username=%s", (username,))
                if cur.fetchone():
                    error = 'Username already exists!'
                else:
                    # Check email
                    cur.execute("SELECT * FROM users WHERE email=%s", (email,))
                    if cur.fetchone():
                        error = 'Email already registered!'
                    else:
                        # Insert new user
                        cur.execute(
                            "INSERT INTO users (username, email, password) VALUES (%s, %s, %s)",
                            (username, email, password)
                        )
                        con.commit()
                        default_tab = 'login'
                        error = 'Registration successful! Please sign in below.'
                cur.close()
                con.close()

        elif action == 'login':
            default_tab = 'login'
            email = request.form['email']
            password = request.form['password']
            con = get_connection()
            cur = con.cursor(dictionary=True)
            cur.execute("SELECT * FROM users WHERE email = %s AND password = %s", (email, password))
            user = cur.fetchone()
            cur.close()
            con.close()
            if user:
                session['user_id'] = user['user_id']
                session['username'] = user['username']
                return redirect('/dashboard')
            else:
                error = 'Invalid email or password!'

    return render_template('auth.html', error=error, default_tab=default_tab)

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect('/login')

    user_id = session['user_id']

    con = get_connection()
    cur = con.cursor(dictionary=True)

    # Subjects
    cur.execute(
        "SELECT * FROM subjects WHERE user_id=%s",
        (user_id,)
    )

    subjects = cur.fetchall()

    progress = []

    for subj in subjects:
        cur.execute(
            "SELECT COUNT(*) AS study_days FROM study_tracker WHERE subject_id=%s",
            (subj['subject_id'],)
        )

        study_days = cur.fetchone()['study_days']

        progress.append({
            'subject': subj['subject_name'],
            'goal': subj['goal_days'],
            'done': study_days,
            'percent': subj['completed_percent'],
            'subject_id': subj['subject_id']
        })

    # Overall Progress
    total_percent = 0

    for p in progress:
        total_percent += p['percent']

    if len(progress) > 0:
        overall_progress = total_percent // len(progress)
    else:
        overall_progress = 0

    # Tasks
    cur.execute(
        """
        SELECT *
        FROM study_tasks
        WHERE user_id=%s
        ORDER BY task_date
        """,
        (user_id,)
    )

    tasks = cur.fetchall()

    from datetime import date

    for task in tasks:
        task['days_left'] = (task['task_date'] - date.today()).days

    # Completed tasks
    cur.execute(
        """
        SELECT COUNT(*) AS completed_tasks
        FROM study_tasks
        WHERE user_id=%s
        AND status='Completed'
        """,
        (user_id,)
    )

    completed_tasks = cur.fetchone()['completed_tasks']

    # Total tasks
    cur.execute(
        """
        SELECT COUNT(*) AS total_tasks
        FROM study_tasks
        WHERE user_id=%s
        """,
        (user_id,)
    )

    total_tasks = cur.fetchone()['total_tasks']

    # Current streak
    cur.execute(
        """
        SELECT current_streak
        FROM users
        WHERE user_id=%s
        """,
        (user_id,)
    )

    current_streak = cur.fetchone()['current_streak']

    # Earned badges and AI recommendations
    badges, new_badges = check_and_unlock_badges(user_id)
    recommendations = get_study_recommendations(user_id)

    # Dynamic notifications
    today_str = date.today().isoformat()
    notifications = []
    
    # 1. Due Today Tasks
    cur.execute("SELECT COUNT(*) AS count FROM study_tasks WHERE user_id = %s AND task_date = %s AND status != 'Completed'", (user_id, today_str))
    due_today_count = cur.fetchone()['count']
    if due_today_count > 0:
        notifications.append({
            "type": "due_today",
            "text": f"🔥 You have {due_today_count} task(s) due today!"
        })
        
    # 2. Overdue Tasks
    cur.execute("SELECT COUNT(*) AS count FROM study_tasks WHERE user_id = %s AND task_date < %s AND status != 'Completed'", (user_id, today_str))
    overdue_count = cur.fetchone()['count']
    if overdue_count > 0:
        notifications.append({
            "type": "overdue",
            "text": f"⚠️ You have {overdue_count} overdue task(s)!"
        })
        
    # 3. Streak Milestones
    if current_streak in [3, 7, 30]:
        notifications.append({
            "type": "streak",
            "text": f"🎉 Milestone! You reached a {current_streak}-day study streak!"
        })
        
    # 4. Badge Earned today
    for b in badges:
        if b['earned_date'] == today_str:
            notifications.append({
                "type": "badge",
                "text": f"🏆 Unlocked: '{b['name']}' badge today!"
            })

    from datetime import date
    today = date.today()

    return render_template(
        'dashboard.html',
        username=session['username'],
        progress=progress,
        tasks=tasks,
        completed_tasks=completed_tasks,
        total_tasks=total_tasks,
        current_streak=current_streak,
        overall_progress=overall_progress,
        today=today,
        badges=badges,
        recommendations=recommendations,
        notifications=notifications
    )
@app.route('/add_subject', methods=['GET', 'POST'])
def add_subject():
    if 'user_id' not in session:
        return redirect('/login')

    if request.method == 'POST':
        subject_name = request.form['subject_name']
        goal_days = int(request.form['goal_days'])

        # Validation
        if goal_days <= 0:
            return render_template(
                'add_subject.html',
                error='Goal days must be greater than 0'
            )

        user_id = session['user_id']
        con = get_connection()
        cur = con.cursor()

        cur.execute(
            "INSERT INTO subjects (user_id, subject_name, goal_days) VALUES (%s, %s, %s)",
            (user_id, subject_name, goal_days)
        )

        con.commit()
        return redirect('/dashboard')

    return render_template('add_subject.html')

@app.route('/mark_study/<int:subject_id>', methods=['GET', 'POST'])
def mark_study(subject_id):
    if 'user_id' not in session:
        return redirect('/login')

    user_id = session['user_id']

    if request.method == 'POST':
        entered_percent = int(request.form['percent'])

        con = get_connection()
        cur = con.cursor()

        # Get current percentage
        cur.execute(
            "SELECT completed_percent FROM subjects WHERE subject_id=%s",
            (subject_id,)
        )

        current_percent = cur.fetchone()[0]

        new_percent = current_percent + entered_percent

        if new_percent > 100:
            new_percent = 100

        # Update percentage
        cur.execute(
            """
            UPDATE subjects
            SET completed_percent=%s
            WHERE subject_id=%s
            """,
            (new_percent, subject_id)
        )

        today = get_today_in_timezone()

        cur.execute(
            """
            SELECT * FROM study_tracker
            WHERE user_id=%s
            AND subject_id=%s
            AND study_date=%s
            """,
            (user_id, subject_id, today)
        )

        if not cur.fetchone():
            cur.execute(
                """
                INSERT INTO study_tracker
                (user_id, subject_id, study_date)
                VALUES (%s, %s, %s)
                """,
                (user_id, subject_id, today)
            )

        con.commit()

        calculate_and_store_streak(user_id)

        return redirect('/dashboard')

    return render_template(
        'mark_study.html',
        subject_id=subject_id
    )
def calculate_and_store_streak(user_id):
    """Calculate the current streak and store it for the user"""
    con = get_connection()
    cur = con.cursor()
    from datetime import timedelta
    today = get_today_in_timezone()  # Use timezone-aware today

    # Get all study dates for the user, sorted descending
    cur.execute("""
        SELECT DISTINCT study_date 
        FROM study_tracker 
        WHERE user_id=%s AND study_date <= %s 
        ORDER BY study_date DESC
    """, (user_id, today))
    streak_dates = [row[0] for row in cur.fetchall()]

    if not streak_dates:
        # No valid study dates found
        cur.execute("UPDATE users SET current_streak = %s WHERE user_id = %s", (0, user_id))
        con.commit()
        return

    streak = 1  # Start with 1 for the first valid date
    prev_date = streak_dates[0]
    
    # Count consecutive days
    for i in range(1, len(streak_dates)):
        current_date = streak_dates[i]
        expected_date = prev_date - timedelta(days=1)
        
        if current_date == expected_date:
            streak += 1
            prev_date = current_date
        else:
            break

    # Store the calculated streak in the database
    cur.execute("UPDATE users SET current_streak = %s WHERE user_id = %s", (streak, user_id))
    con.commit()
@app.route('/reset_progress/<int:subject_id>', methods=['GET', 'POST'])
def reset_progress(subject_id):
    if 'user_id' not in session:
        return redirect('/login')

    if request.method == 'POST':
        con = get_connection()
        cur = con.cursor()

        user_id = session['user_id']

        # Delete study history
        cur.execute(
            "DELETE FROM study_tracker WHERE user_id=%s AND subject_id=%s",
            (user_id, subject_id)
        )

        # Reset completion percentage
        cur.execute(
            "UPDATE subjects SET completed_percent = 0 WHERE subject_id=%s",
            (subject_id,)
        )

        con.commit()

        calculate_and_store_streak(user_id)

        return redirect('/dashboard')

    return render_template(
        'confirm_reset.html',
        subject_id=subject_id
    )

@app.route('/delete_subject/<int:subject_id>', methods=['GET', 'POST'])
def delete_subject(subject_id):
    if 'user_id' not in session:
        return redirect('/login')
    if request.method == 'POST':
        con = get_connection()
        cur = con.cursor()
        user_id = session['user_id']
        cur.execute("DELETE FROM study_tracker WHERE user_id=%s AND subject_id=%s", (user_id, subject_id))
        cur.execute("DELETE FROM subjects WHERE user_id=%s AND subject_id=%s", (user_id, subject_id))
        con.commit()
        # Recalculate streak after deleting subject
        calculate_and_store_streak(user_id)
        return redirect('/dashboard')
    # GET: show confirmation
    return render_template('confirm_delete.html', subject_id=subject_id)

def get_today_in_timezone():
    """Get today's date in UTC"""
    return datetime.now(ZoneInfo("UTC")).date()

@app.route('/streaks')
def streaks():
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Not logged in'}), 401
            
        user_id = session['user_id']
        con = get_connection()
        cur = con.cursor(dictionary=True)
        
        # Get current date and calculate month bounds
        today = get_today_in_timezone()
        first_day = today.replace(day=1)
        # Safely get last day of month
        _, last_day_of_month = calendar.monthrange(today.year, today.month)
        last_day = today.replace(day=last_day_of_month)

        # Get user's streak
        cur.execute("SELECT current_streak FROM users WHERE user_id = %s", (user_id,))
        result = cur.fetchone()
        streak = result['current_streak'] if result else 0

        # Get study dates for current month
        cur.execute("""
            SELECT DISTINCT DATE(study_date) as study_date 
            FROM study_tracker 
            WHERE user_id = %s 
            AND study_date BETWEEN %s AND %s 
            ORDER BY study_date
        """, (user_id, first_day, last_day))
        
        month_dates = [row['study_date'].isoformat() for row in cur.fetchall()]

        # Get all study dates
        cur.execute("""
            SELECT DISTINCT DATE(study_date) as study_date 
            FROM study_tracker 
            WHERE user_id = %s 
            ORDER BY study_date
        """, (user_id,))
        
        all_dates = [row['study_date'].isoformat() for row in cur.fetchall()]

        response_data = {
            'streak': streak,
            'month_dates': month_dates,
            'today': today.isoformat(),
            'all_dates': all_dates
        }

        cur.close()
        con.close()
        return jsonify(response_data)

    except Exception as e:
        import traceback
        print(f'Error in /streaks: {str(e)}')
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/mark_mood', methods=['POST'])
def mark_mood():
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    
    try:
        data = request.get_json()
        mood = data.get('mood')
        mood_date = data.get('date', get_today_in_timezone().isoformat())
        
        # Debug: Print what we're receiving
        print(f"DEBUG: Received mood={mood}, date={mood_date}")
        print(f"DEBUG: Date type = {type(mood_date)}")
        
        if not mood:
            return jsonify({'error': 'Mood is required'}), 400
        
        user_id = session['user_id']
        con = get_connection()
        cur = con.cursor()
        
        # Check if mood already exists for this date
        cur.execute("SELECT * FROM mood_tracker WHERE user_id = %s AND mood_date = %s", (user_id, mood_date))
        existing_mood = cur.fetchone()
        
        print(f"DEBUG: Existing mood found: {existing_mood is not None}")
        
        if existing_mood:
            # Update existing mood
            cur.execute("UPDATE mood_tracker SET mood = %s WHERE user_id = %s AND mood_date = %s", 
                       (mood, user_id, mood_date))
        else:
            # Insert new mood
            cur.execute("INSERT INTO mood_tracker (user_id, mood, mood_date) VALUES (%s, %s, %s)", 
                       (user_id, mood, mood_date))
        
        con.commit()
        print(f"DEBUG: Mood saved successfully for date {mood_date}")
        return jsonify({'success': True, 'message': 'Mood saved successfully'})
        
    except Exception as e:
        print('Error saving mood:', e)
        return jsonify({'error': 'Failed to save mood'}), 500

@app.route('/get_moods')
def get_moods():
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    
    try:
        user_id = session['user_id']
        con = get_connection()
        cur = con.cursor(dictionary=True)
        
        # Get moods for the last 30 days
        thirty_days_ago = (get_today_in_timezone() - timedelta(days=30)).isoformat()
        today = get_today_in_timezone().isoformat()
        
        print(f"DEBUG: Getting moods from {thirty_days_ago} to {today}")
        
        cur.execute("SELECT mood, mood_date FROM mood_tracker WHERE user_id = %s AND mood_date >= %s ORDER BY mood_date DESC", 
                   (user_id, thirty_days_ago))
        moods = cur.fetchall()
        
        print(f"DEBUG: Found {len(moods)} mood entries: {moods}")
        
        # Get today's mood
        cur.execute("SELECT mood FROM mood_tracker WHERE user_id = %s AND mood_date = %s", (user_id, today))
        today_mood = cur.fetchone()
        
        print(f"DEBUG: Today's mood query for date {today}: {today_mood}")
        
        return jsonify({
            'moods': moods,
            'today_mood': today_mood['mood'] if today_mood else None,
            'today': today
        })
        
    except Exception as e:
        print('Error getting moods:', e)
        return jsonify({'error': 'Failed to get moods'}), 500

@app.route('/analytics')
def analytics():
    if 'user_id' not in session:
        return redirect('/login')
    return render_template('analytics.html', username=session['username'])

@app.route('/api/study_analytics')
def study_analytics():
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    
    try:
        user_id = session['user_id']
        con = get_connection()
        cur = con.cursor(dictionary=True)
        
        # Get subject-wise study days
        cur.execute("""
            SELECT s.subject_name, COUNT(st.study_date) as study_days
            FROM subjects s
            LEFT JOIN study_tracker st ON s.subject_id = st.subject_id
            WHERE s.user_id = %s
            GROUP BY s.subject_id, s.subject_name
        """, (user_id,))
        subject_distribution = cur.fetchall()
        
        # Get weekly progress (last 7 days)
        today = get_today_in_timezone()
        week_ago = today - timedelta(days=7)
        cur.execute("""
            SELECT DATE(st.study_date) as date, COUNT(DISTINCT st.subject_id) as subjects_studied
            FROM study_tracker st
            WHERE st.user_id = %s AND st.study_date BETWEEN %s AND %s
            GROUP BY DATE(st.study_date)
            ORDER BY date
        """, (user_id, week_ago, today))
        weekly_progress = cur.fetchall()
        
        # Format dates for JSON
        weekly_progress_formatted = [
            {
                'date': row['date'].isoformat(),
                'subjects_studied': row['subjects_studied']
            } for row in weekly_progress
        ]
        
        return jsonify({
            'subject_distribution': subject_distribution,
            'weekly_progress': weekly_progress_formatted
        })
        
    except Exception as e:
        print(f"Error in study analytics: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/mood_vs_study')
def mood_vs_study():
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    
    try:
        user_id = session['user_id']
        con = get_connection()
        cur = con.cursor(dictionary=True)
        
        # Get mood and study data for the last 30 days
        thirty_days_ago = (get_today_in_timezone() - timedelta(days=30))
        cur.execute("""
            SELECT 
                DATE(mt.mood_date) as date,
                mt.mood,
                COUNT(DISTINCT st.subject_id) as subjects_studied
            FROM mood_tracker mt
            LEFT JOIN study_tracker st 
                ON DATE(mt.mood_date) = DATE(st.study_date) 
                AND mt.user_id = st.user_id
            WHERE mt.user_id = %s 
                AND mt.mood_date >= %s
            GROUP BY DATE(mt.mood_date), mt.mood
            ORDER BY date
        """, (user_id, thirty_days_ago))
        mood_study_data = cur.fetchall()
        
        # Format dates for JSON
        formatted_data = [
            {
                'date': row['date'].isoformat(),
                'mood': row['mood'],
                'subjects_studied': row['subjects_studied']
            } for row in mood_study_data
        ]
        
        return jsonify(formatted_data)
        
    except Exception as e:
        print(f"Error in mood vs study analytics: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/mood_analytics')
def mood_analytics():
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    
    try:
        user_id = session['user_id']
        con = get_connection()
        cur = con.cursor(dictionary=True)
        
        # Get mood statistics for the last 30 days
        thirty_days_ago = (get_today_in_timezone() - timedelta(days=30)).isoformat()
        cur.execute("""
            SELECT mood, COUNT(*) as count 
            FROM mood_tracker 
            WHERE user_id = %s AND mood_date >= %s 
            GROUP BY mood 
            ORDER BY count DESC
        """, (user_id, thirty_days_ago))
        mood_stats = cur.fetchall()
        
        # Get daily moods for chart
        today = get_today_in_timezone()
        cur.execute("""
            SELECT mood, mood_date 
            FROM mood_tracker 
            WHERE user_id = %s AND mood_date >= %s AND mood_date <= %s
            ORDER BY mood_date ASC
        """, (user_id, thirty_days_ago, today))
        daily_moods = cur.fetchall()
        
        # Convert date objects to ISO format strings for JSON serialization
        formatted_daily_moods = []
        for mood in daily_moods:
            formatted_daily_moods.append({
                'mood': mood['mood'],
                'mood_date': mood['mood_date'].isoformat() if mood['mood_date'] else None
            })
        
        # Debug logging
        print("DEBUG: Mood Analytics - Today's date:", today)
        print("DEBUG: Mood Analytics - Found moods:", formatted_daily_moods)
        
        return jsonify({
            'mood_stats': mood_stats,
            'daily_moods': formatted_daily_moods
        })
        
    except Exception as e:
        print('Error getting mood analytics:', e)
        return jsonify({'error': 'Failed to get mood analytics'}), 500
    

@app.route('/add_task', methods=['GET', 'POST'])
def add_task():
    if 'user_id' not in session:
        return redirect('/login')

    con = get_connection()
    cur = con.cursor(dictionary=True)

    if request.method == 'POST':
        task_title = request.form['task_title']
        task_date = request.form['task_date']
        priority = request.form['priority']
        subject_id = request.form.get('subject_id')
        if not subject_id or subject_id == "":
            subject_id = None

        cur.execute(
            """
            INSERT INTO study_tasks
            (user_id, task_title, task_date, priority, subject_id)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (session['user_id'], task_title, task_date, priority, subject_id)
        )

        con.commit()
        cur.close()
        con.close()
        return redirect('/dashboard')

    cur.execute("SELECT * FROM subjects WHERE user_id = %s", (session['user_id'],))
    subjects = cur.fetchall()
    cur.close()
    con.close()
    return render_template('add_task.html', subjects=subjects)
@app.route('/complete_task/<int:task_id>')
def complete_task(task_id):
    if 'user_id' not in session:
        return redirect('/login')

    con = get_connection()
    cur = con.cursor()

    cur.execute(
        """
        UPDATE study_tasks
        SET status='Completed'
        WHERE task_id=%s
        """,
        (task_id,)
    )

    con.commit()

    return redirect('/dashboard')

@app.route('/edit_task/<int:task_id>', methods=['GET', 'POST'])
def edit_task(task_id):

    if 'user_id' not in session:
        return redirect('/login')

    con = get_connection()
    cur = con.cursor(dictionary=True)

    if request.method == 'POST':

        task_title = request.form['task_title']
        task_date = request.form['task_date']
        priority = request.form['priority']
        subject_id = request.form.get('subject_id')
        if not subject_id or subject_id == "":
            subject_id = None

        cur.execute(
            """
            UPDATE study_tasks
            SET task_title=%s,
                task_date=%s,
                priority=%s,
                subject_id=%s
            WHERE task_id=%s
            """,
            (task_title, task_date, priority, subject_id, task_id)
        )

        con.commit()
        cur.close()
        con.close()
        return redirect('/dashboard')

    cur.execute(
        "SELECT * FROM study_tasks WHERE task_id=%s",
        (task_id,)
    )
    task = cur.fetchone()

    cur.execute("SELECT * FROM subjects WHERE user_id = %s", (session['user_id'],))
    subjects = cur.fetchall()
    
    cur.close()
    con.close()

    return render_template(
        'edit_task.html',
        task=task,
        subjects=subjects
    )


@app.route('/delete_task/<int:task_id>')
def delete_task(task_id):

    if 'user_id' not in session:
          return redirect('/login')

    con = get_connection()
    cur = con.cursor(dictionary=True)

    cur.execute(
        "SELECT status FROM study_tasks WHERE task_id=%s",
        (task_id,)
    )

    task = cur.fetchone()

    if task and task['status'] == 'Completed':
        cur.execute(
            "DELETE FROM study_tasks WHERE task_id=%s",
            (task_id,)
        )
        con.commit()

    return redirect('/dashboard')

@app.route('/api/dashboard_analytics')
def api_dashboard_analytics():
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
        
    user_id = session['user_id']
    con = get_connection()
    cur = con.cursor(dictionary=True)
    
    try:
        # 1. Subject Progress: percentage completion
        cur.execute("SELECT subject_name, completed_percent FROM subjects WHERE user_id = %s", (user_id,))
        subjects = cur.fetchall()
        subject_progress = [
            {"subject_name": row['subject_name'], "percent": row['completed_percent']}
            for row in subjects
        ]
        
        # 2. Mood Distribution: counts in last 30 days
        thirty_days_ago = (date.today() - timedelta(days=30)).isoformat()
        cur.execute(
            "SELECT mood, COUNT(*) as count FROM mood_tracker WHERE user_id = %s AND mood_date >= %s GROUP BY mood",
            (user_id, thirty_days_ago)
        )
        moods = cur.fetchall()
        mood_distribution = [
            {"mood": row['mood'], "count": row['count']}
            for row in moods
        ]
        
        # 3. Task Completion: completed vs pending
        cur.execute("SELECT COUNT(*) AS count FROM study_tasks WHERE user_id = %s AND status = 'Completed'", (user_id,))
        completed = cur.fetchone()['count']
        
        cur.execute("SELECT COUNT(*) AS count FROM study_tasks WHERE user_id = %s AND status != 'Completed'", (user_id,))
        pending = cur.fetchone()['count']
        task_completion = {"completed": completed, "pending": pending}
        
        # 4. Weekly Study Activity: study session counts per day in last 7 days
        seven_days_ago = (date.today() - timedelta(days=7)).isoformat()
        cur.execute("""
            SELECT DATE(study_date) as date, COUNT(*) as count 
            FROM study_tracker 
            WHERE user_id = %s AND study_date >= %s 
            GROUP BY DATE(study_date) 
            ORDER BY date ASC
        """, (user_id, seven_days_ago))
        weekly_activity_raw = cur.fetchall()
        
        weekly_activity = []
        date_map = {row['date'].isoformat() if hasattr(row['date'], 'isoformat') else str(row['date']): row['count'] for row in weekly_activity_raw}
        for d in range(7):
            curr_date = (date.today() - timedelta(days=6-d)).isoformat()
            weekly_activity.append({
                "date": curr_date,
                "count": date_map.get(curr_date, 0)
            })
            
        return jsonify({
            "subject_progress": subject_progress,
            "mood_distribution": mood_distribution,
            "task_completion": task_completion,
            "weekly_activity": weekly_activity
        })
        
    except Exception as e:
        print(f"Error in dashboard analytics: {e}")
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()
        con.close()

@app.route('/generate_report')
def generate_report():
    if 'user_id' not in session:
        return redirect('/login')
        
    user_id = session['user_id']
    username = session['username']
    
    con = get_connection()
    cur = con.cursor(dictionary=True)
    
    # 1. Fetch user info
    cur.execute("SELECT current_streak FROM users WHERE user_id = %s", (user_id,))
    user_row = cur.fetchone()
    current_streak = user_row['current_streak'] if user_row else 0
    
    # 2. Fetch subjects and progress
    cur.execute("SELECT * FROM subjects WHERE user_id = %s", (user_id,))
    subjects = cur.fetchall()
    
    total_percent = 0
    subjects_data = []
    for s in subjects:
        cur.execute("SELECT COUNT(*) AS count FROM study_tracker WHERE subject_id = %s", (s['subject_id'],))
        study_days = cur.fetchone()['count']
        total_percent += s['completed_percent']
        subjects_data.append({
            "name": s['subject_name'],
            "goal": s['goal_days'],
            "done": study_days,
            "percent": s['completed_percent']
        })
        
    overall_progress = total_percent // len(subjects) if subjects else 0
    
    # 3. Fetch task summary
    cur.execute("SELECT COUNT(*) AS count FROM study_tasks WHERE user_id = %s", (user_id,))
    total_tasks = cur.fetchone()['count']
    
    cur.execute("SELECT COUNT(*) AS count FROM study_tasks WHERE user_id = %s AND status = 'Completed'", (user_id,))
    completed_tasks = cur.fetchone()['count']
    
    # 4. Fetch mood summary (last 30 days)
    thirty_days_ago = (date.today() - timedelta(days=30)).isoformat()
    cur.execute(
        "SELECT mood, COUNT(*) as count FROM mood_tracker WHERE user_id = %s AND mood_date >= %s GROUP BY mood ORDER BY count DESC",
        (user_id, thirty_days_ago)
    )
    mood_summary = cur.fetchall()
    mood_str = ", ".join([f"{row['mood']}: {row['count']} time(s)" for row in mood_summary]) if mood_summary else "No mood tracked yet."
    
    # 5. Fetch badges
    cur.execute("SELECT badge_name, earned_date FROM user_badges WHERE user_id = %s ORDER BY earned_date DESC", (user_id,))
    badges_rows = cur.fetchall()
    badges_str = ", ".join([f"{row['badge_name']} ({row['earned_date']})" for row in badges_rows]) if badges_rows else "No badges earned yet."
    
    # Total distinct study days
    cur.execute("SELECT COUNT(DISTINCT study_date) as count FROM study_tracker WHERE user_id = %s", (user_id,))
    total_study_days = cur.fetchone()['count']
    
    cur.close()
    con.close()
    
    # Generate ReportLab PDF
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors
    import io
    from flask import send_file
    
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=54, leftMargin=54, topMargin=54, bottomMargin=54)
    story = []
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=24,
        leading=28,
        textColor=colors.HexColor('#667eea'),
        spaceAfter=15,
        alignment=1 # Center
    )
    section_title_style = ParagraphStyle(
        'SecTitle',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=14,
        leading=18,
        textColor=colors.HexColor('#764ba2'),
        spaceBefore=12,
        spaceAfter=8
    )
    normal_style = ParagraphStyle(
        'Norm',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        leading=14,
        textColor=colors.HexColor('#1e293b')
    )
    
    # Header
    story.append(Paragraph("STUDY PLANNER - PERFORMANCE REPORT", title_style))
    story.append(Paragraph(f"Generated on: {date.today().strftime('%B %d, %Y')}", normal_style))
    story.append(Paragraph(f"Username: <b>{username}</b>", normal_style))
    story.append(Spacer(1, 15))
    
    # Overall Metrics Table
    metrics_data = [
        ["Key Metric", "Value"],
        ["Overall Subject Progress", f"{overall_progress}%"],
        ["Total Study Days", str(total_study_days)],
        ["Current Daily Streak", f"{current_streak} Day(s)"],
        ["Completed Tasks", f"{completed_tasks} / {total_tasks}"]
    ]
    t_metrics = Table(metrics_data, colWidths=[200, 280])
    t_metrics.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#667eea')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
        ('FONTNAME', (0,1), (-1,-1), 'Helvetica'),
        ('FONTSIZE', (0,0), (-1,-1), 10),
        ('PADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(t_metrics)
    story.append(Spacer(1, 15))
    
    # Subjects Section
    story.append(Paragraph("Subjects & Course Progress", section_title_style))
    if subjects_data:
        subj_table_data = [["Subject Name", "Goal Days", "Days Logged", "Completion %"]]
        for s in subjects_data:
            subj_table_data.append([s['name'], str(s['goal']), str(s['done']), f"{s['percent']}%"])
        t_subj = Table(subj_table_data, colWidths=[200, 90, 90, 100])
        t_subj.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#f1f5f9')),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
            ('FONTSIZE', (0,0), (-1,-1), 9),
            ('PADDING', (0,0), (-1,-1), 6),
            ('ALIGN', (1,0), (-1,-1), 'CENTER'),
        ]))
        story.append(t_subj)
    else:
        story.append(Paragraph("No subjects added yet.", normal_style))
        
    story.append(Spacer(1, 15))
    
    # Mood Analytics
    story.append(Paragraph("Study Mood Analytics (Last 30 Days)", section_title_style))
    story.append(Paragraph(mood_str, normal_style))
    story.append(Spacer(1, 15))
    
    # Badges
    story.append(Paragraph("Earned Achievement Badges", section_title_style))
    story.append(Paragraph(badges_str, normal_style))
    
    doc.build(story)
    buffer.seek(0)
    
    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"Study_Report_{username}_{date.today().strftime('%Y%m%d')}.pdf",
        mimetype='application/pdf'
    )

@app.route('/subject/<int:subject_id>')
def subject_details(subject_id):
    if 'user_id' not in session:
        return redirect('/login')
        
    user_id = session['user_id']
    con = get_connection()
    cur = con.cursor(dictionary=True)
    
    # Get subject info
    cur.execute("SELECT * FROM subjects WHERE subject_id = %s AND user_id = %s", (subject_id, user_id))
    subject = cur.fetchone()
    
    if not subject:
        cur.close()
        con.close()
        return "Subject not found or access denied.", 404
        
    # Study Tracker Days count
    cur.execute("SELECT COUNT(*) AS count FROM study_tracker WHERE subject_id = %s", (subject_id,))
    study_days = cur.fetchone()['count']
    
    # Tasks related
    cur.execute("SELECT * FROM study_tasks WHERE subject_id = %s ORDER BY task_date ASC", (subject_id,))
    tasks = cur.fetchall()
    
    # Progress history (dates of study sessions)
    cur.execute("SELECT study_date FROM study_tracker WHERE subject_id = %s ORDER BY study_date ASC", (subject_id,))
    study_history = cur.fetchall()
    history_dates = [row['study_date'].isoformat() for row in study_history]
    
    cur.close()
    con.close()
    
    return render_template(
        'subject_analytics.html',
        subject=subject,
        study_days=study_days,
        tasks=tasks,
        history_dates=history_dates
    )

@app.route('/export/csv')
def export_csv():
    if 'user_id' not in session:
        return redirect('/login')
        
    user_id = session['user_id']
    
    con = get_connection()
    cur = con.cursor(dictionary=True)
    
    cur.execute("SELECT subject_name, goal_days, completed_percent, exam_date FROM subjects WHERE user_id = %s", (user_id,))
    subjects = cur.fetchall()
    
    cur.execute("""
        SELECT t.task_title, t.task_date, t.priority, t.status, s.subject_name 
        FROM study_tasks t 
        LEFT JOIN subjects s ON t.subject_id = s.subject_id 
        WHERE t.user_id = %s
    """, (user_id,))
    tasks = cur.fetchall()
    
    cur.execute("""
        SELECT s.subject_name, st.study_date 
        FROM study_tracker st 
        JOIN subjects s ON st.subject_id = s.subject_id 
        WHERE st.user_id = %s 
        ORDER BY st.study_date DESC
    """, (user_id,))
    progress = cur.fetchall()
    
    cur.execute("SELECT mood_date, mood FROM mood_tracker WHERE user_id = %s ORDER BY mood_date DESC", (user_id,))
    moods = cur.fetchall()
    
    cur.close()
    con.close()
    
    import csv
    import zipfile
    import io
    from flask import send_file
    
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        # 1. Subjects CSV
        sub_csv = io.StringIO()
        writer = csv.writer(sub_csv)
        writer.writerow(["Subject Name", "Goal Days", "Completed Percent", "Exam Date"])
        for s in subjects:
            writer.writerow([s['subject_name'], s['goal_days'], f"{s['completed_percent']}%", str(s['exam_date']) if s['exam_date'] else "N/A"])
        zip_file.writestr("subjects.csv", sub_csv.getvalue())
        
        # 2. Tasks CSV
        task_csv = io.StringIO()
        writer = csv.writer(task_csv)
        writer.writerow(["Task Title", "Due Date", "Priority", "Status", "Linked Subject"])
        for t in tasks:
            writer.writerow([t['task_title'], str(t['task_date']), t['priority'], t['status'], t['subject_name'] or "None"])
        zip_file.writestr("tasks.csv", task_csv.getvalue())
        
        # 3. Study Log CSV
        prog_csv = io.StringIO()
        writer = csv.writer(prog_csv)
        writer.writerow(["Subject Name", "Study Date"])
        for p in progress:
            writer.writerow([p['subject_name'], str(p['study_date'])])
        zip_file.writestr("study_log.csv", prog_csv.getvalue())
        
        # 4. Mood Log CSV
        mood_csv = io.StringIO()
        writer = csv.writer(mood_csv)
        writer.writerow(["Date", "Mood"])
        for m in moods:
            writer.writerow([str(m['mood_date']), m['mood']])
        zip_file.writestr("mood_log.csv", mood_csv.getvalue())
        
    zip_buffer.seek(0)
    return send_file(
        zip_buffer,
        as_attachment=True,
        download_name=f"Study_Planner_CSV_Data_{session['username']}.zip",
        mimetype='application/zip'
    )

@app.route('/export/excel')
def export_excel():
    if 'user_id' not in session:
        return redirect('/login')
        
    user_id = session['user_id']
    
    con = get_connection()
    cur = con.cursor(dictionary=True)
    
    cur.execute("SELECT subject_name, goal_days, completed_percent, exam_date FROM subjects WHERE user_id = %s", (user_id,))
    subjects = cur.fetchall()
    
    cur.execute("""
        SELECT t.task_title, t.task_date, t.priority, t.status, s.subject_name 
        FROM study_tasks t 
        LEFT JOIN subjects s ON t.subject_id = s.subject_id 
        WHERE t.user_id = %s
    """, (user_id,))
    tasks = cur.fetchall()
    
    cur.execute("""
        SELECT s.subject_name, st.study_date 
        FROM study_tracker st 
        JOIN subjects s ON st.subject_id = s.subject_id 
        WHERE st.user_id = %s 
        ORDER BY st.study_date DESC
    """, (user_id,))
    progress = cur.fetchall()
    
    cur.execute("SELECT mood_date, mood FROM mood_tracker WHERE user_id = %s ORDER BY mood_date DESC", (user_id,))
    moods = cur.fetchall()
    
    cur.close()
    con.close()
    
    import openpyxl
    import io
    from flask import send_file
    
    wb = openpyxl.Workbook()
    
    ws_sub = wb.active
    ws_sub.title = "Subjects"
    ws_sub.append(["Subject Name", "Goal Days", "Completed Percent", "Exam Date"])
    for s in subjects:
        ws_sub.append([s['subject_name'], s['goal_days'], f"{s['completed_percent']}%", str(s['exam_date']) if s['exam_date'] else "N/A"])
        
    ws_task = wb.create_sheet(title="Tasks")
    ws_task.append(["Task Title", "Due Date", "Priority", "Status", "Linked Subject"])
    for t in tasks:
        ws_task.append([t['task_title'], str(t['task_date']), t['priority'], t['status'], t['subject_name'] or "None"])
        
    ws_prog = wb.create_sheet(title="Study Log")
    ws_prog.append(["Subject Name", "Study Date"])
    for p in progress:
        ws_prog.append([p['subject_name'], str(p['study_date'])])
        
    ws_mood = wb.create_sheet(title="Mood Log")
    ws_mood.append(["Date", "Mood"])
    for m in moods:
        ws_mood.append([str(m['mood_date']), m['mood']])
        
    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    
    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"Study_Planner_Data_{session['username']}.xlsx",
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )

@app.route('/export/pdf')
def export_pdf():
    return generate_report()

@app.route('/settings', methods=['GET', 'POST'])
def settings():
    if 'user_id' not in session:
        return redirect('/login')

    user_id = session['user_id']
    con = get_connection()
    cur = con.cursor(dictionary=True)
    message = None
    success = False

    try:
        if request.method == 'POST':
            action = request.form.get('action')
            if action == 'profile':
                username = request.form.get('username')
                email = request.form.get('email')

                # Update database
                cur.execute(
                    "UPDATE users SET username=%s, email=%s WHERE user_id=%s",
                    (username, email, user_id)
                )
                con.commit()
                session['username'] = username
                message = "Profile updated successfully!"
                success = True
            elif action == 'password':
                current_pw = request.form.get('current_password')
                new_pw = request.form.get('new_password')
                confirm_pw = request.form.get('confirm_password')

                # Get stored password
                cur.execute("SELECT password FROM users WHERE user_id=%s", (user_id,))
                user_record = cur.fetchone()
                stored_pw = user_record['password'] if user_record else None

                if current_pw != stored_pw:
                    message = "Incorrect current password!"
                elif new_pw != confirm_pw:
                    message = "New passwords do not match!"
                elif len(new_pw) < 8:
                    message = "Password must be at least 8 characters long!"
                elif not re.search(r'[A-Z]', new_pw):
                    message = "Password must contain at least one uppercase letter!"
                elif not re.search(r'[a-z]', new_pw):
                    message = "Password must contain at least one lowercase letter!"
                elif not re.search(r'\d', new_pw):
                    message = "Password must contain at least one digit!"
                elif not re.search(r'[@$!%*?&]', new_pw):
                    message = "Password must contain at least one special character!"
                else:
                    cur.execute("UPDATE users SET password=%s WHERE user_id=%s", (new_pw, user_id))
                    con.commit()
                    message = "Password updated successfully!"
                    success = True

        # Fetch current info
        cur.execute("SELECT username, email FROM users WHERE user_id=%s", (user_id,))
        user_info = cur.fetchone()
    finally:
        cur.close()
        con.close()

    return render_template('settings.html', user_info=user_info, message=message, success=success)

@app.route('/subjects')
def subjects_list():
    if 'user_id' not in session:
        return redirect('/login')

    user_id = session['user_id']
    con = get_connection()
    cur = con.cursor(dictionary=True)

    try:
        cur.execute(
            """
            SELECT * FROM subjects
            WHERE user_id=%s
            """,
            (user_id,)
        )
        subjects = cur.fetchall()
        
        # Calculate study days completed for each subject
        for s in subjects:
            cur.execute(
                "SELECT COUNT(*) AS count FROM study_tracker WHERE user_id=%s AND subject_id=%s",
                (user_id, s['subject_id'])
            )
            s['study_days'] = cur.fetchone()['count']
            s['status'] = "Completed" if s['completed_percent'] == 100 else "In Progress"
    finally:
        cur.close()
        con.close()

    return render_template('subjects.html', subjects=subjects)

@app.route('/tasks')
def tasks_list():
    if 'user_id' not in session:
        return redirect('/login')

    user_id = session['user_id']
    search = request.args.get('search', '')
    priority = request.args.get('priority', '')
    status = request.args.get('status', '')
    sort_by = request.args.get('sort_by', 'task_date') # Sort by due date default

    con = get_connection()
    cur = con.cursor(dictionary=True)

    query = "SELECT * FROM study_tasks WHERE user_id=%s"
    params = [user_id]

    if search:
        query += " AND task_title LIKE %s"
        params.append(f"%{search}%")

    if priority:
        query += " AND priority = %s"
        params.append(priority)

    if status:
        query += " AND status = %s"
        params.append(status)

    if sort_by in ['task_date', 'priority', 'status', 'task_title']:
        query += f" ORDER BY {sort_by}"

    try:
        cur.execute(query, tuple(params))
        tasks = cur.fetchall()
        
        from datetime import date
        for task in tasks:
            task['days_left'] = (task['task_date'] - date.today()).days
    finally:
        cur.close()
        con.close()

    return render_template(
        'tasks.html',
        tasks=tasks,
        search=search,
        priority=priority,
        status=status,
        sort_by=sort_by
    )

@app.route('/achievements')
def achievements():
    if 'user_id' not in session:
        return redirect('/login')

    user_id = session['user_id']
    con = get_connection()
    cur = con.cursor(dictionary=True)

    try:
        # Get count of subjects completed (percent = 100)
        cur.execute("SELECT COUNT(*) AS count FROM subjects WHERE user_id=%s AND completed_percent=100", (user_id,))
        completed_subjects = cur.fetchone()['count']

        # Get count of completed tasks
        cur.execute("SELECT COUNT(*) AS count FROM study_tasks WHERE user_id=%s AND status='Completed'", (user_id,))
        completed_tasks = cur.fetchone()['count']

        # Get user streak
        cur.execute("SELECT current_streak FROM users WHERE user_id=%s", (user_id,))
        result = cur.fetchone()
        streak = result['current_streak'] if result else 0

        # Define milestone badges
        badges = [
            {
                'name': 'Novice Learner',
                'description': 'Register and start your academic tracker journey.',
                'icon': '🎓',
                'unlocked': True
            },
            {
                'name': 'Course Finisher',
                'description': 'Reach 100% progress on at least 1 subject.',
                'icon': '🏆',
                'unlocked': completed_subjects >= 1
            },
            {
                'name': 'Academic Scholar',
                'description': 'Reach 100% progress on 3 or more subjects.',
                'icon': '👑',
                'unlocked': completed_subjects >= 3
            },
            {
                'name': 'Task Completer',
                'description': 'Mark at least 5 study tasks as completed.',
                'icon': '✅',
                'unlocked': completed_tasks >= 5
            },
            {
                'name': 'Daily Warrior',
                'description': 'Keep a continuous study streak of 3 days.',
                'icon': '🔥',
                'unlocked': streak >= 3
            },
            {
                'name': 'Consistency Master',
                'description': 'Keep a continuous study streak of 7 days.',
                'icon': '⚡',
                'unlocked': streak >= 7
            }
        ]
    finally:
        cur.close()
        con.close()

    return render_template('achievements.html', badges=badges)

@app.route('/recommendations')
def recommendations():
    if 'user_id' not in session:
        return redirect('/login')

    user_id = session['user_id']
    con = get_connection()
    cur = con.cursor(dictionary=True)

    try:
        # Get user's subjects with completed_percent < 100
        cur.execute("SELECT * FROM subjects WHERE user_id=%s AND completed_percent < 100 ORDER BY completed_percent ASC", (user_id,))
        weak_subjects = cur.fetchall()

        # Get task deadlines for today or overdue
        from datetime import date
        today_date = date.today()
        cur.execute("SELECT * FROM study_tasks WHERE user_id=%s AND status != 'Completed' AND task_date <= %s ORDER BY task_date", (user_id, today_date))
        priority_tasks = cur.fetchall()

        # Get mood stats
        cur.execute("SELECT mood, COUNT(*) as count FROM mood_tracker WHERE user_id=%s GROUP BY mood ORDER BY count DESC LIMIT 1", (user_id,))
        common_mood = cur.fetchone()
        mood_str = common_mood['mood'] if common_mood else 'neutral'

        # Generate intelligent suggestions
        suggestions = []
        if weak_subjects:
            suggestions.append(f"Focus on **{weak_subjects[0]['subject_name']}**! It has the lowest completion progress ({weak_subjects[0]['completed_percent']}%). Log study hours for it today.")
        else:
            suggestions.append("Outstanding work! You have finished all current subjects. Add new ones to continue.")

        if priority_tasks:
            suggestions.append(f"You have pending tasks like '**{priority_tasks[0]['task_title']}**' that are due today or overdue. Complete them to maintain your streak.")
        else:
            suggestions.append("Your checklist is clean! Review your subject goals or add upcoming goals.")

        if mood_str in ['😟', '😴', '🤯', '😤']:
            suggestions.append("You have logged a stressed or tired mood recently. Take regular 5-minute Pomodoro breaks and prioritize sleep today.")
        else:
            suggestions.append("Your study mood is solid. Maximize this high-focus period for complex topics like Data Structures or Machine Learning.")
            
    finally:
        cur.close()
        con.close()

    return render_template('ai_recommendations.html', suggestions=suggestions, weak_subjects=weak_subjects, priority_tasks=priority_tasks)

@app.route('/reports')
def reports():
    if 'user_id' not in session:
        return redirect('/login')
    return render_template('reports.html')

if __name__ == '__main__':
    app.run(debug=True, port=5001)
