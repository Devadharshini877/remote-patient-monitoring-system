# Remote Patient Monitoring System (RPMS) — Extended
## Flask + MySQL | Patient Portal + Doctor Consultation System

---

## WHAT'S NEW IN THIS VERSION

| Feature | Description |
|---|---|
| 🔐 Patient Login Portal | Separate login at `/patient/login` |
| 🧑‍⚕️ Patient Dashboard | View profile, vitals, alerts |
| 📝 Patient Vitals Entry | Patients enter their own readings |
| 💬 Consultation Requests | Patient → Doctor messaging |
| 🩺 Doctor Reply System | Doctor sees requests and replies |
| 🔔 Notification Badges | Unread reply count shown in sidebar |
| 🔑 Admin Credential Setup | Admin creates patient portal logins |

---

## TECH STACK
- **Frontend**: HTML5, CSS3 (dark medical theme)
- **Backend**: Python 3, Flask
- **Database**: MySQL (local, no cloud)

---

## SETUP — STEP BY STEP

### Step 1 — Install Python packages
```bash
pip install -r requirements.txt
```
> **Windows error with mysqlclient?** Use this instead:
> ```bash
> pip install PyMySQL
> ```
> Then add these 2 lines at the top of `app.py`:
> ```python
> import pymysql
> pymysql.install_as_MySQLdb()
> ```

---

### Step 2 — Set up MySQL database
Open **MySQL Workbench**, **phpMyAdmin**, or the MySQL command line and run:
```sql
source /full/path/to/database_setup.sql
```
Or open the file and paste its entire contents into your MySQL client.

This creates:
- `rpms_db` database
- `users` table (staff logins)
- `patients` table
- `patient_auth` table ← **NEW** (patient portal logins)
- `vitals` table
- `consultations` table ← **NEW** (doctor-patient messaging)
- Sample data with 5 patients and their portal credentials

---

### Step 3 — Configure database connection in app.py
Open `app.py` and update lines 12–15:
```python
app.config['MYSQL_HOST']     = 'localhost'
app.config['MYSQL_USER']     = 'root'
app.config['MYSQL_PASSWORD'] = ''        # ← your MySQL password here
app.config['MYSQL_DB']       = 'rpms_db'
```

---

### Step 4 — Run the application
```bash
python app.py
```

---

### Step 5 — Open in browser

| Portal | URL |
|---|---|
| Staff Login (admin/doctor/nurse) | http://localhost:5000/login |
| Patient Portal | http://localhost:5000/patient/login |

---

## LOGIN CREDENTIALS

### Staff Accounts
| Username | Password | Role |
|---|---|---|
| admin | admin123 | Admin |
| doctor1 | doctor123 | Doctor |
| nurse1 | nurse123 | Nurse |

### Patient Portal Accounts (sample data)
| Username | Password | Patient |
|---|---|---|
| arjun | patient123 | Arjun Sharma |
| priya | patient123 | Priya Ramesh |
| karthik | patient123 | Karthik Nair |
| sneha | patient123 | Sneha Iyer |
| ravi | patient123 | Ravi Kumar |

---

## HOW THE CONSULTATION SYSTEM WORKS

```
Patient logs in → Patient Portal → "Ask Doctor" button
        ↓
Patient types symptoms + message → submitted to consultations table (status=pending)
        ↓
Doctor logs in → Consultations menu → sees pending requests with badge count
        ↓
Doctor opens request → sees patient details + recent vitals + message
        ↓
Doctor types reply → saved to consultations.reply, status → 'replied'
        ↓
Patient logs in → notification badge on sidebar → reads doctor's reply
        ↓
consultation.patient_seen = 1 (badge clears)
```

---

## HOW TO CREATE PATIENT PORTAL LOGIN (Admin)

1. Log in as **admin**
2. Go to **Patients** page
3. Click the **🔑 Portal** button next to any patient
4. Set a username and password for that patient
5. The patient can now log in at `/patient/login`

---

## DATABASE SCHEMA

### patient_auth (NEW)
| Column | Type | Notes |
|---|---|---|
| id | INT PK AUTO | |
| patient_id | INT FK UNIQUE | One login per patient |
| username | VARCHAR(50) UNIQUE | Portal username |
| password | VARCHAR(256) | SHA-256 hashed |
| created_at | DATETIME | |

### consultations (NEW)
| Column | Type | Notes |
|---|---|---|
| id | INT PK AUTO | |
| patient_id | INT FK | → patients.patient_id |
| doctor_id | INT FK | → users.id (set on reply) |
| message | TEXT | Patient's message |
| reply | TEXT | Doctor's reply |
| status | ENUM | pending / replied |
| patient_seen | TINYINT | 0=unseen, 1=seen |
| created_at | DATETIME | |
| replied_at | DATETIME | |

---

## PROJECT STRUCTURE
```
rpms/
├── app.py                        # All routes (staff + patient portal)
├── requirements.txt
├── database_setup.sql            # Full schema with new tables
├── README.md
├── static/
│   ├── css/
│   │   ├── style.css             # Dark medical theme
│   │   └── patient.css           # Patient portal overrides (blue)
│   └── js/
│       └── main.js               # Clock, auto-dismiss
└── templates/
    ├── base.html                 # Staff layout
    ├── patient_base.html         # Patient portal layout (NEW)
    ├── login.html                # Staff login
    ├── dashboard.html            # Staff dashboard
    ├── patients.html             # Patient list (with Portal button)
    ├── add_patient.html
    ├── edit_patient.html
    ├── view_patient.html
    ├── vitals.html
    ├── add_vitals.html
    ├── alerts.html
    ├── reports.html
    ├── patient_report.html
    ├── users.html
    ├── add_user.html
    ├── consultations.html        # Doctor's consultation inbox (NEW)
    ├── reply_consultation.html   # Doctor reply form (NEW)
    ├── view_consultation.html    # Read-only thread view (NEW)
    ├── set_patient_credentials.html  # Admin sets patient login (NEW)
    ├── patient_login.html        # Patient portal login (NEW)
    ├── patient_dashboard.html    # Patient home (NEW)
    ├── patient_profile.html      # Patient views own info (NEW)
    ├── patient_vitals.html       # Patient vitals entry + history (NEW)
    ├── patient_consultations.html # Patient message inbox (NEW)
    └── new_consultation.html     # Patient sends message (NEW)
```

---

## ALERT THRESHOLDS
| Vital | Low Alert | High Alert |
|---|---|---|
| Heart Rate | < 60 bpm | > 100 bpm |
| Temperature | < 36.1°C | > 37.8°C |
| Systolic BP | < 90 mmHg | > 140 mmHg |
| Diastolic BP | < 60 mmHg | > 90 mmHg |

---

## TROUBLESHOOTING

**MySQL connection error**: Make sure MySQL service is running. Verify credentials in `app.py`.

**mysqlclient won't install on Windows**:
```bash
pip install PyMySQL
```
Add to top of `app.py`:
```python
import pymysql
pymysql.install_as_MySQLdb()
```

**Port already in use**: Change the last line in `app.py`:
```python
app.run(debug=True, port=5001)
```

**Patient can't log in**: Make sure admin has set credentials via the 🔑 Portal button on the Patients page, OR the sample SQL data was loaded (`INSERT IGNORE INTO patient_auth ...`).
