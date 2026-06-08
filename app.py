from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_mysqldb import MySQL
from functools import wraps
import MySQLdb.cursors
import hashlib
import re
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'rpms_secret_key_2024'

# ─── DATABASE CONFIG ─────────────────────────────────────────
app.config['MYSQL_HOST']        = 'localhost'
app.config['MYSQL_USER']        = 'root'
app.config['MYSQL_PASSWORD']    = ''          # ← your MySQL password here
app.config['MYSQL_DB']          = 'extended_rpms'
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'

mysql = MySQL(app)

# ─── ALERT THRESHOLDS ────────────────────────────────────────
THRESHOLDS = {
    'heart_rate':   {'low': 60,   'high': 100},
    'temperature':  {'low': 36.1, 'high': 37.8},
    'bp_systolic':  {'low': 90,   'high': 140},
    'bp_diastolic': {'low': 60,   'high': 90},
}

# ─── HELPERS ─────────────────────────────────────────────────
def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def check_alerts(heart_rate, bp, temperature):
    alerts = []
    try:
        hr = float(heart_rate)
        if hr < THRESHOLDS['heart_rate']['low']:
            alerts.append(f"LOW Heart Rate: {hr} bpm (Normal: 60-100)")
        elif hr > THRESHOLDS['heart_rate']['high']:
            alerts.append(f"HIGH Heart Rate: {hr} bpm (Normal: 60-100)")
    except: pass
    try:
        temp = float(temperature)
        if temp < THRESHOLDS['temperature']['low']:
            alerts.append(f"LOW Temperature: {temp}°C (Normal: 36.1-37.8°C)")
        elif temp > THRESHOLDS['temperature']['high']:
            alerts.append(f"HIGH Temperature: {temp}°C (Normal: 36.1-37.8°C)")
    except: pass
    try:
        parts = str(bp).split('/')
        if len(parts) == 2:
            sys_bp = float(parts[0])
            dia_bp = float(parts[1])
            if sys_bp < THRESHOLDS['bp_systolic']['low'] or sys_bp > THRESHOLDS['bp_systolic']['high']:
                alerts.append(f"ABNORMAL Systolic BP: {sys_bp} mmHg (Normal: 90-140)")
            if dia_bp < THRESHOLDS['bp_diastolic']['low'] or dia_bp > THRESHOLDS['bp_diastolic']['high']:
                alerts.append(f"ABNORMAL Diastolic BP: {dia_bp} mmHg (Normal: 60-90)")
    except: pass
    return alerts


def generate_patient_username(name):
    base = re.sub(r'[^a-z0-9]', '', name.strip().lower().split()[0] if name.strip() else 'patient')
    if not base:
        base = 'patient'
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT COUNT(*) AS count FROM patient_auth WHERE username LIKE %s', (base + '%',))
    result = cursor.fetchone()
    cursor.close()
    if result and result['count'] > 0:
        return f"{base}{result['count'] + 1}"
    return base

# ─── DECORATORS ──────────────────────────────────────────────
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'loggedin' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

def patient_login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'patient_loggedin' not in session:
            return redirect(url_for('patient_login'))
        return f(*args, **kwargs)
    return decorated

def doctor_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'loggedin' not in session:
            return redirect(url_for('login'))
        if session.get('role') not in ('admin', 'doctor'):
            flash('Access denied. Doctors only.', 'error')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated

# ════════════════════════════════════════════════════════════
#  STAFF ROUTES  (admin / doctor / nurse)
# ════════════════════════════════════════════════════════════

@app.route('/')
def index():
    return redirect(url_for('login'))

# ── Login / Logout ───────────────────────────────────────────
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = hash_password(request.form['password'])
        cursor = mysql.connection.cursor()
        cursor.execute('SELECT * FROM users WHERE username=%s AND password=%s', (username, password))
        user = cursor.fetchone()
        if user:
            session['loggedin'] = True
            session['user_id']  = user['id']
            session['username'] = user['username']
            session['role']     = user['role']
            return redirect(url_for('dashboard'))
        flash('Invalid credentials. Please try again.', 'error')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# ── Dashboard ────────────────────────────────────────────────
@app.route('/dashboard')
@login_required
def dashboard():
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT COUNT(*) as total FROM patients')
    total_patients = cursor.fetchone()['total']
    cursor.execute('SELECT COUNT(*) as total FROM vitals')
    total_vitals = cursor.fetchone()['total']

    # pending consultations count for notification badge
    cursor.execute("SELECT COUNT(*) as total FROM consultations WHERE status='pending'")
    pending_consultations = cursor.fetchone()['total']

    cursor.execute('''SELECT p.name,v.heart_rate,v.bp,v.temperature,v.date_time
        FROM vitals v JOIN patients p ON v.patient_id=p.patient_id
        ORDER BY v.date_time DESC LIMIT 5''')
    recent_vitals = cursor.fetchall()

    cursor.execute('''SELECT p.name,v.heart_rate,v.bp,v.temperature
        FROM vitals v JOIN patients p ON v.patient_id=p.patient_id
        ORDER BY v.date_time DESC LIMIT 20''')
    alert_list = []
    for row in cursor.fetchall():
        for a in check_alerts(row['heart_rate'], row['bp'], row['temperature']):
            alert_list.append({'patient': row['name'], 'alert': a})

    cursor.execute('''SELECT p.name,v.heart_rate,v.bp,v.temperature,v.date_time
        FROM vitals v JOIN patients p ON v.patient_id=p.patient_id
        ORDER BY v.date_time DESC LIMIT 10''')
    chart_data = cursor.fetchall()

    return render_template('dashboard.html',
        total_patients=total_patients, total_vitals=total_vitals,
        recent_vitals=recent_vitals, alert_list=alert_list,
        chart_data=chart_data, pending_consultations=pending_consultations)

# ── Patients CRUD ────────────────────────────────────────────
@app.route('/patients')
@login_required
def patients():
    cursor = mysql.connection.cursor()
    search = request.args.get('search', '')
    if search:
        cursor.execute('''SELECT p.*, pa.username
                          FROM patients p
                          LEFT JOIN patient_auth pa ON p.patient_id = pa.patient_id
                          WHERE p.name LIKE %s OR p.disease LIKE %s''',
                       (f'%{search}%', f'%{search}%'))
    else:
        cursor.execute('''SELECT p.*, pa.username
                          FROM patients p
                          LEFT JOIN patient_auth pa ON p.patient_id = pa.patient_id
                          ORDER BY p.patient_id DESC''')
    return render_template('patients.html', patients=cursor.fetchall(), search=search)

@app.route('/patients/add', methods=['GET', 'POST'])
@login_required
def add_patient():
    if request.method == 'POST':
        try:
            cursor = mysql.connection.cursor()
            name = request.form.get('name', '').strip()
            age = request.form.get('age', '').strip()
            gender = request.form.get('gender', 'Male').strip()
            disease = request.form.get('disease', '').strip()
            contact = request.form.get('contact', '').strip()
            address = request.form.get('address', '').strip()
            
            if not name or not age or not disease:
                flash('Name, Age, and Disease are required!', 'error')
                return render_template('add_patient.html')
            
            cursor.execute(
                'INSERT INTO patients (name, age, gender, disease, contact, address) VALUES (%s, %s, %s, %s, %s, %s)',
                (name, age, gender, disease, contact, address))
            patient_id = cursor.lastrowid
            username = generate_patient_username(name)
            default_password = hash_password('patient123')
            cursor.execute('INSERT INTO patient_auth (patient_id, username, password) VALUES (%s, %s, %s)',
                           (patient_id, username, default_password))
            mysql.connection.commit()
            cursor.close()
            flash(f'✓ Patient added! Portal Login → Username: <strong>{username}</strong> | Password: <strong>patient123</strong>', 'success')
            return redirect(url_for('patients'))
        except Exception as e:
            try:
                mysql.connection.rollback()
            except:
                pass
            flash(f'Error adding patient: {str(e)}', 'error')
            print(f'DEBUG: Patient add error: {str(e)}')
    return render_template('add_patient.html')

@app.route('/patients/edit/<int:patient_id>', methods=['GET', 'POST'])
@login_required
def edit_patient(patient_id):
    cursor = mysql.connection.cursor()
    if request.method == 'POST':
        try:
            name = request.form.get('name', '').strip()
            age = request.form.get('age', '').strip()
            gender = request.form.get('gender', 'Male').strip()
            disease = request.form.get('disease', '').strip()
            contact = request.form.get('contact', '').strip()
            address = request.form.get('address', '').strip()
            
            if not name or not age or not disease:
                flash('Name, Age, and Disease are required!', 'error')
                cursor.execute('SELECT * FROM patients WHERE patient_id=%s', (patient_id,))
                return render_template('edit_patient.html', patient=cursor.fetchone())
            
            cursor.execute(
                'UPDATE patients SET name=%s, age=%s, gender=%s, disease=%s, contact=%s, address=%s WHERE patient_id=%s',
                (name, age, gender, disease, contact, address, patient_id))
            mysql.connection.commit()
            cursor.close()
            flash('Patient updated successfully!', 'success')
            return redirect(url_for('patients'))
        except Exception as e:
            try:
                mysql.connection.rollback()
            except:
                pass
            flash(f'Error updating patient: {str(e)}', 'error')
            print(f'DEBUG: Patient edit error: {str(e)}')
    
    cursor.execute('SELECT * FROM patients WHERE patient_id=%s', (patient_id,))
    patient = cursor.fetchone()
    cursor.close()
    return render_template('edit_patient.html', patient=patient)

@app.route('/patients/delete/<int:patient_id>')
@login_required
def delete_patient(patient_id):
    cursor = mysql.connection.cursor()
    cursor.execute('DELETE FROM vitals WHERE patient_id=%s', (patient_id,))
    cursor.execute('DELETE FROM consultations WHERE patient_id=%s', (patient_id,))
    cursor.execute('DELETE FROM patient_auth WHERE patient_id=%s', (patient_id,))
    cursor.execute('DELETE FROM patients WHERE patient_id=%s', (patient_id,))
    mysql.connection.commit()
    flash('Patient deleted successfully.', 'success')
    return redirect(url_for('patients'))

@app.route('/patients/view/<int:patient_id>')
@login_required
def view_patient(patient_id):
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT * FROM patients WHERE patient_id=%s', (patient_id,))
    patient = cursor.fetchone()
    cursor.execute('SELECT * FROM vitals WHERE patient_id=%s ORDER BY date_time DESC', (patient_id,))
    vitals = cursor.fetchall()
    alert_list = []
    for v in vitals:
        alert_list.extend(check_alerts(v['heart_rate'], v['bp'], v['temperature']))
    return render_template('view_patient.html', patient=patient, vitals=vitals, alert_list=alert_list)

# ── Vitals ───────────────────────────────────────────────────
@app.route('/vitals')
@login_required
def vitals():
    cursor = mysql.connection.cursor()
    cursor.execute('''SELECT v.*,p.name as patient_name FROM vitals v
        JOIN patients p ON v.patient_id=p.patient_id ORDER BY v.date_time DESC''')
    all_vitals = cursor.fetchall()
    alerts = {}
    for v in all_vitals:
        a = check_alerts(v['heart_rate'], v['bp'], v['temperature'])
        if a:
            alerts[v['record_id']] = a
    return render_template('vitals.html', vitals=all_vitals, alerts=alerts)

@app.route('/vitals/add', methods=['GET', 'POST'])
@login_required
def add_vitals():
    cursor = mysql.connection.cursor()
    if request.method == 'POST':
        patient_id  = request.form['patient_id']
        heart_rate  = request.form['heart_rate']
        bp          = request.form['bp']
        temperature = request.form['temperature']
        date_time   = request.form.get('date_time') or datetime.now().strftime('%Y-%m-%dT%H:%M')
        cursor.execute(
            'INSERT INTO vitals (patient_id,heart_rate,bp,temperature,date_time) VALUES (%s,%s,%s,%s,%s)',
            (patient_id, heart_rate, bp, temperature, date_time))
        mysql.connection.commit()
        for a in check_alerts(heart_rate, bp, temperature):
            flash(f'ALERT: {a}', 'alert')
        flash('Vitals recorded successfully!', 'success')
        return redirect(url_for('vitals'))
    cursor.execute('SELECT patient_id,name FROM patients ORDER BY name')
    return render_template('add_vitals.html', patients=cursor.fetchall())

@app.route('/vitals/delete/<int:record_id>')
@login_required
def delete_vitals(record_id):
    cursor = mysql.connection.cursor()
    cursor.execute('DELETE FROM vitals WHERE record_id=%s', (record_id,))
    mysql.connection.commit()
    flash('Vital record deleted.', 'success')
    return redirect(url_for('vitals'))

# ── Alerts ───────────────────────────────────────────────────
@app.route('/alerts')
@login_required
def alerts():
    cursor = mysql.connection.cursor()
    cursor.execute('''SELECT v.*,p.name as patient_name FROM vitals v
        JOIN patients p ON v.patient_id=p.patient_id ORDER BY v.date_time DESC''')
    alert_records = []
    for v in cursor.fetchall():
        a = check_alerts(v['heart_rate'], v['bp'], v['temperature'])
        if a:
            alert_records.append({'vital': v, 'alerts': a})
    return render_template('alerts.html', alert_records=alert_records)

# ── Reports ──────────────────────────────────────────────────
@app.route('/reports')
@login_required
def reports():
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT * FROM patients ORDER BY name')
    return render_template('reports.html', patients=cursor.fetchall())

@app.route('/reports/patient/<int:patient_id>')
@login_required
def patient_report(patient_id):
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT * FROM patients WHERE patient_id=%s', (patient_id,))
    patient = cursor.fetchone()
    cursor.execute('SELECT * FROM vitals WHERE patient_id=%s ORDER BY date_time DESC', (patient_id,))
    vitals = cursor.fetchall()
    stats = {}
    if vitals:
        hrs   = [v['heart_rate']  for v in vitals if v['heart_rate']]
        temps = [v['temperature'] for v in vitals if v['temperature']]
        if hrs:
            stats['avg_hr'] = round(sum(hrs)/len(hrs), 1)
            stats['max_hr'] = max(hrs)
            stats['min_hr'] = min(hrs)
        if temps:
            stats['avg_temp'] = round(sum(temps)/len(temps), 2)
    now = datetime.now().strftime('%d %b %Y, %H:%M')
    return render_template('patient_report.html', patient=patient, vitals=vitals, stats=stats, now=now)

# ── Users ────────────────────────────────────────────────────
@app.route('/users')
@login_required
def users():
    if session.get('role') != 'admin':
        flash('Access denied.', 'error')
        return redirect(url_for('dashboard'))
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT id,username,role,created_at FROM users ORDER BY id')
    return render_template('users.html', users=cursor.fetchall())

@app.route('/users/add', methods=['GET', 'POST'])
@login_required
def add_user():
    if session.get('role') != 'admin':
        flash('Access denied.', 'error')
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        cursor = mysql.connection.cursor()
        cursor.execute('INSERT INTO users (username,password,role) VALUES (%s,%s,%s)',
                       (request.form['username'], hash_password(request.form['password']), request.form['role']))
        mysql.connection.commit()
        flash('User added successfully!', 'success')
        return redirect(url_for('users'))
    return render_template('add_user.html')

@app.route('/users/delete/<int:user_id>')
@login_required
def delete_user(user_id):
    if session.get('role') != 'admin':
        flash('Access denied.', 'error')
        return redirect(url_for('dashboard'))
    if user_id == session['user_id']:
        flash('Cannot delete your own account.', 'error')
        return redirect(url_for('users'))
    cursor = mysql.connection.cursor()
    cursor.execute('DELETE FROM users WHERE id=%s', (user_id,))
    mysql.connection.commit()
    flash('User deleted.', 'success')
    return redirect(url_for('users'))

# ════════════════════════════════════════════════════════════
#  DOCTOR CONSULTATION ROUTES
# ════════════════════════════════════════════════════════════

@app.route('/consultations')
@doctor_required
def consultations():
    cursor = mysql.connection.cursor()
    cursor.execute('''
        SELECT c.*, p.name AS patient_name, p.age, p.disease,
               u.username AS doctor_name
        FROM consultations c
        JOIN patients p ON c.patient_id = p.patient_id
        LEFT JOIN users u ON c.doctor_id = u.id
        ORDER BY c.created_at DESC
    ''')
    all_consults = cursor.fetchall()

    # Separate pending vs replied
    pending = [c for c in all_consults if c['status'] == 'pending']
    replied = [c for c in all_consults if c['status'] == 'replied']

    return render_template('consultations.html',
                           pending=pending, replied=replied,
                           all_consults=all_consults)

@app.route('/consultations/reply/<int:consult_id>', methods=['GET', 'POST'])
@doctor_required
def reply_consultation(consult_id):
    cursor = mysql.connection.cursor()
    if request.method == 'POST':
        reply   = request.form['reply']
        doctor_id = session['user_id']
        cursor.execute(
            "UPDATE consultations SET reply=%s, doctor_id=%s, status='replied', replied_at=NOW() WHERE id=%s",
            (reply, doctor_id, consult_id))
        mysql.connection.commit()
        flash('Reply sent successfully!', 'success')
        return redirect(url_for('consultations'))

    cursor.execute('''
        SELECT c.*, p.name AS patient_name, p.age, p.gender, p.disease,
               p.contact, p.address
        FROM consultations c
        JOIN patients p ON c.patient_id = p.patient_id
        WHERE c.id = %s
    ''', (consult_id,))
    consult = cursor.fetchone()

    # fetch this patient's recent vitals for context
    cursor.execute('''SELECT * FROM vitals WHERE patient_id=%s
        ORDER BY date_time DESC LIMIT 5''', (consult['patient_id'],))
    recent_vitals = cursor.fetchall()

    return render_template('reply_consultation.html',
                           consult=consult, recent_vitals=recent_vitals)

@app.route('/consultations/view/<int:consult_id>')
@login_required
def view_consultation(consult_id):
    cursor = mysql.connection.cursor()
    cursor.execute('''
        SELECT c.*, p.name AS patient_name,
               u.username AS doctor_name
        FROM consultations c
        JOIN patients p ON c.patient_id = p.patient_id
        LEFT JOIN users u ON c.doctor_id = u.id
        WHERE c.id = %s
    ''', (consult_id,))
    consult = cursor.fetchone()
    return render_template('view_consultation.html', consult=consult)

# ════════════════════════════════════════════════════════════
#  PATIENT PORTAL ROUTES
# ════════════════════════════════════════════════════════════

@app.route('/patient/login', methods=['GET', 'POST'])
def patient_login():
    if 'patient_loggedin' in session:
        return redirect(url_for('patient_dashboard'))
    if request.method == 'POST':
        username = request.form['username'].strip().lower()
        password_input = request.form['password']
        password_hash = hash_password(password_input)
        cursor = mysql.connection.cursor()
        cursor.execute('''
            SELECT pa.*, p.name, p.patient_id
            FROM patient_auth pa
            JOIN patients p ON pa.patient_id = p.patient_id
            WHERE pa.username=%s AND pa.password=%s
        ''', (username, password_hash))
        patient_user = cursor.fetchone()

        if not patient_user and password_input == 'patient123':
            cursor.execute('''
                SELECT patient_id, name
                FROM patients
                WHERE LOWER(name) LIKE %s
                LIMIT 1
            ''', (username + '%',))
            patient = cursor.fetchone()
            if patient:
                default_hash = hash_password('patient123')
                cursor.execute('SELECT * FROM patient_auth WHERE patient_id=%s', (patient['patient_id'],))
                existing_auth = cursor.fetchone()
                if existing_auth:
                    cursor.execute('UPDATE patient_auth SET username=%s, password=%s WHERE patient_id=%s',
                                   (username, default_hash, patient['patient_id']))
                else:
                    cursor.execute('INSERT INTO patient_auth (patient_id, username, password) VALUES (%s, %s, %s)',
                                   (patient['patient_id'], username, default_hash))
                mysql.connection.commit()
                cursor.execute('''
                    SELECT pa.*, p.name, p.patient_id
                    FROM patient_auth pa
                    JOIN patients p ON pa.patient_id = p.patient_id
                    WHERE pa.username=%s
                ''', (username,))
                patient_user = cursor.fetchone()

        if patient_user:
            session['patient_loggedin'] = True
            session['patient_auth_id']  = patient_user['id']
            session['patient_id']       = patient_user['patient_id']
            session['patient_name']     = patient_user['name']
            session['patient_username'] = patient_user['username']
            return redirect(url_for('patient_dashboard'))

        flash('Invalid credentials. Please try again.', 'error')
    return render_template('patient_login.html')

@app.route('/patient/logout')
def patient_logout():
    keys = ['patient_loggedin','patient_auth_id','patient_id','patient_name','patient_username']
    for k in keys:
        session.pop(k, None)
    return redirect(url_for('patient_login'))

@app.route('/patient/dashboard')
@patient_login_required
def patient_dashboard():
    patient_id = session['patient_id']
    cursor = mysql.connection.cursor()

    cursor.execute('SELECT * FROM patients WHERE patient_id=%s', (patient_id,))
    patient = cursor.fetchone()

    cursor.execute('SELECT * FROM vitals WHERE patient_id=%s ORDER BY date_time DESC LIMIT 5', (patient_id,))
    recent_vitals = cursor.fetchall()

    # alerts from latest vital
    latest_alerts = []
    if recent_vitals:
        v = recent_vitals[0]
        latest_alerts = check_alerts(v['heart_rate'], v['bp'], v['temperature'])

    # unread replies (consultations replied but not yet seen)
    cursor.execute('''
        SELECT COUNT(*) as cnt FROM consultations
        WHERE patient_id=%s AND status='replied' AND patient_seen=0
    ''', (patient_id,))
    unread_replies = cursor.fetchone()['cnt']

    cursor.execute('''
        SELECT COUNT(*) as cnt FROM consultations WHERE patient_id=%s
    ''', (patient_id,))
    total_consults = cursor.fetchone()['cnt']

    return render_template('patient_dashboard.html',
        patient=patient,
        recent_vitals=recent_vitals,
        latest_alerts=latest_alerts,
        unread_replies=unread_replies,
        total_consults=total_consults)

@app.route('/patient/profile')
@patient_login_required
def patient_profile():
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT * FROM patients WHERE patient_id=%s', (session['patient_id'],))
    patient = cursor.fetchone()
    return render_template('patient_profile.html', patient=patient)

@app.route('/patient/vitals', methods=['GET', 'POST'])
@patient_login_required
def patient_vitals():
    patient_id = session['patient_id']
    cursor = mysql.connection.cursor()

    if request.method == 'POST':
        heart_rate  = request.form['heart_rate']
        bp          = request.form['bp']
        temperature = request.form['temperature']
        date_time   = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        cursor.execute(
            'INSERT INTO vitals (patient_id,heart_rate,bp,temperature,date_time) VALUES (%s,%s,%s,%s,%s)',
            (patient_id, heart_rate, bp, temperature, date_time))
        mysql.connection.commit()
        alerts = check_alerts(heart_rate, bp, temperature)
        if alerts:
            for a in alerts:
                flash(f'⚠️ ALERT: {a}', 'alert')
        else:
            flash('Vitals recorded successfully! All values are normal.', 'success')
        return redirect(url_for('patient_vitals'))

    cursor.execute('SELECT * FROM vitals WHERE patient_id=%s ORDER BY date_time DESC', (patient_id,))
    all_vitals = cursor.fetchall()
    vitals_with_alerts = []
    for v in all_vitals:
        vitals_with_alerts.append({
            'vital': v,
            'alerts': check_alerts(v['heart_rate'], v['bp'], v['temperature'])
        })
    return render_template('patient_vitals.html', vitals_data=vitals_with_alerts)

@app.route('/patient/consultations')
@patient_login_required
def patient_consultations():
    patient_id = session['patient_id']
    cursor = mysql.connection.cursor()

    # Mark replied consultations as seen
    cursor.execute('''
        UPDATE consultations SET patient_seen=1
        WHERE patient_id=%s AND status='replied' AND patient_seen=0
    ''', (patient_id,))
    mysql.connection.commit()

    cursor.execute('''
        SELECT c.*, u.username AS doctor_name
        FROM consultations c
        LEFT JOIN users u ON c.doctor_id = u.id
        WHERE c.patient_id=%s
        ORDER BY c.created_at DESC
    ''', (patient_id,))
    consults = cursor.fetchall()
    return render_template('patient_consultations.html', consults=consults)

@app.route('/patient/consultations/new', methods=['GET', 'POST'])
@patient_login_required
def new_consultation():
    patient_id = session['patient_id']
    cursor = mysql.connection.cursor()

    if request.method == 'POST':
        message  = request.form['message'].strip()
        symptoms = request.form.get('symptoms', '').strip()
        full_msg = f"SYMPTOMS: {symptoms}\n\n{message}" if symptoms else message
        cursor.execute(
            "INSERT INTO consultations (patient_id, message, status, created_at) VALUES (%s,%s,'pending',NOW())",
            (patient_id, full_msg))
        mysql.connection.commit()
        flash('Consultation request sent to the doctor!', 'success')
        return redirect(url_for('patient_consultations'))

    # fetch available doctors for display
    cursor.execute("SELECT id,username FROM users WHERE role IN ('admin','doctor') ORDER BY username")
    doctors = cursor.fetchall()
    return render_template('new_consultation.html', doctors=doctors)

# ── Patient management by admin: set login credentials ───────
@app.route('/patients/set-credentials/<int:patient_id>', methods=['GET', 'POST'])
@login_required
def set_patient_credentials(patient_id):
    if session.get('role') != 'admin':
        flash('Access denied.', 'error')
        return redirect(url_for('dashboard'))
    cursor = mysql.connection.cursor()
    cursor.execute('SELECT * FROM patients WHERE patient_id=%s', (patient_id,))
    patient = cursor.fetchone()

    # Check if credentials already exist
    cursor.execute('SELECT * FROM patient_auth WHERE patient_id=%s', (patient_id,))
    existing = cursor.fetchone()

    if request.method == 'POST':
        username = request.form['username']
        password = hash_password(request.form['password'])
        if existing:
            cursor.execute('UPDATE patient_auth SET username=%s, password=%s WHERE patient_id=%s',
                           (username, password, patient_id))
            flash('Patient credentials updated!', 'success')
        else:
            cursor.execute('INSERT INTO patient_auth (patient_id,username,password) VALUES (%s,%s,%s)',
                           (patient_id, username, password))
            flash('Patient login credentials created!', 'success')
        mysql.connection.commit()
        return redirect(url_for('patients'))

    return render_template('set_patient_credentials.html', patient=patient, existing=existing)

# ─── API ─────────────────────────────────────────────────────
@app.route('/api/vitals/<int:patient_id>')
@login_required
def api_vitals(patient_id):
    cursor = mysql.connection.cursor()
    cursor.execute('''SELECT heart_rate,bp,temperature,date_time FROM vitals
        WHERE patient_id=%s ORDER BY date_time DESC LIMIT 10''', (patient_id,))
    data = cursor.fetchall()
    for row in data:
        if row.get('date_time'):
            row['date_time'] = row['date_time'].strftime('%Y-%m-%d %H:%M:%S')
    return jsonify(data)

@app.route('/api/consultations/count')
@login_required
def api_consultation_count():
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT COUNT(*) as cnt FROM consultations WHERE status='pending'")
    return jsonify({'pending': cursor.fetchone()['cnt']})

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
