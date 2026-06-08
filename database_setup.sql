-- ============================================================
--  REMOTE PATIENT MONITORING SYSTEM — Full Database Setup
--  Includes: Patient Login + Doctor Consultation System
--  Run this script ONCE in MySQL before starting the app
-- ============================================================

CREATE DATABASE IF NOT EXISTS extended_rpms CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE extended_rpms;

-- ── USERS TABLE (Staff: admin / doctor / nurse) ──────────────
CREATE TABLE IF NOT EXISTS users (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    username    VARCHAR(50) UNIQUE NOT NULL,
    password    VARCHAR(256) NOT NULL,
    role        ENUM('admin', 'doctor', 'nurse') DEFAULT 'doctor',
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Default staff accounts
-- admin    → password: admin123
-- doctor1  → password: doctor123
INSERT IGNORE INTO users (username, password, role) VALUES
('admin',   SHA2('admin123',  256), 'admin'),
('doctor1', SHA2('doctor123', 256), 'doctor'),
('nurse1',  SHA2('nurse123',  256), 'nurse');

-- ── PATIENTS TABLE ───────────────────────────────────────────
CREATE TABLE IF NOT EXISTS patients (
    patient_id  INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    age         INT NOT NULL,
    gender      ENUM('Male','Female','Other') DEFAULT 'Male',
    disease     VARCHAR(200) NOT NULL,
    contact     VARCHAR(20),
    address     TEXT,
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ── PATIENT AUTH TABLE (Portal login for patients) ───────────
-- Each patient gets ONE login credential created by the admin.
-- Separate from users table to keep portal isolated from staff.
CREATE TABLE IF NOT EXISTS patient_auth (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    patient_id  INT NOT NULL UNIQUE,               -- one login per patient
    username    VARCHAR(50) UNIQUE NOT NULL,
    password    VARCHAR(256) NOT NULL,
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE
);

-- ── VITALS TABLE ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS vitals (
    record_id   INT AUTO_INCREMENT PRIMARY KEY,
    patient_id  INT NOT NULL,
    heart_rate  FLOAT NOT NULL,
    bp          VARCHAR(20) NOT NULL,
    temperature FLOAT NOT NULL,
    date_time   DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE
);

-- ── CONSULTATIONS TABLE ──────────────────────────────────────
-- patient sends message → doctor replies
CREATE TABLE IF NOT EXISTS consultations (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    patient_id   INT NOT NULL,
    doctor_id    INT,                              -- set when doctor replies
    message      TEXT NOT NULL,                   -- patient's message/symptoms
    reply        TEXT,                             -- doctor's reply
    status       ENUM('pending','replied') DEFAULT 'pending',
    patient_seen TINYINT(1) DEFAULT 0,             -- 1 = patient has seen the reply
    created_at   DATETIME DEFAULT CURRENT_TIMESTAMP,
    replied_at   DATETIME,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
    FOREIGN KEY (doctor_id)  REFERENCES users(id) ON DELETE SET NULL
);

-- ── SAMPLE PATIENTS ──────────────────────────────────────────
DELETE FROM patients WHERE patient_id IN (1,2,3,4,5);
INSERT INTO patients (patient_id, name, age, gender, disease, contact, address) VALUES
(1, 'Arjun Sharma',     45, 'Male',   'Hypertension',           '9876543210', 'Chennai, Tamil Nadu'),
(2, 'Priya Ramesh',     32, 'Female', 'Type 2 Diabetes',        '9123456780', 'Coimbatore, Tamil Nadu'),
(3, 'Karthik Nair',     60, 'Male',   'Coronary Artery Disease', '9345678901', 'Madurai, Tamil Nadu'),
(4, 'Sneha Iyer',       28, 'Female', 'Asthma',                 '9567890123', 'Trichy, Tamil Nadu'),
(5, 'Ravi Kumar',       55, 'Male',   'Chronic Kidney Disease',  '9789012345', 'Salem, Tamil Nadu');

-- Reset AUTO_INCREMENT for new patients
ALTER TABLE patients AUTO_INCREMENT = 6;

-- ── SAMPLE PATIENT PORTAL LOGINS ─────────────────────────────
-- password for all sample patients = "patient123"
DELETE FROM patient_auth WHERE patient_id IN (1,2,3,4,5);
INSERT INTO patient_auth (patient_id, username, password) VALUES
(1, 'arjun',   SHA2('patient123', 256)),
(2, 'priya',   SHA2('patient123', 256)),
(3, 'karthik', SHA2('patient123', 256)),
(4, 'sneha',   SHA2('patient123', 256)),
(5, 'ravi',    SHA2('patient123', 256));

-- Reset AUTO_INCREMENT for patient_auth
ALTER TABLE patient_auth AUTO_INCREMENT = 6;

-- ── SAMPLE VITALS ────────────────────────────────────────────
INSERT IGNORE INTO vitals (patient_id, heart_rate, bp, temperature, date_time) VALUES
(1,  88,  '138/88',  37.2, '2024-06-01 08:00:00'),
(1,  92,  '145/92',  37.5, '2024-06-01 20:00:00'),
(1, 105,  '150/95',  38.1, '2024-06-02 08:00:00'),
(2,  76,  '118/76',  36.8, '2024-06-01 09:00:00'),
(2,  80,  '122/80',  37.0, '2024-06-02 09:00:00'),
(3,  55,  '90/60',   36.5, '2024-06-01 07:30:00'),
(3, 110,  '155/100', 38.5, '2024-06-02 07:30:00'),
(4,  95,  '115/75',  37.8, '2024-06-01 10:00:00'),
(5,  72,  '130/85',  37.1, '2024-06-01 11:00:00'),
(5,  68,  '125/82',  36.9, '2024-06-02 11:00:00');

-- ── SAMPLE CONSULTATIONS ─────────────────────────────────────
INSERT IGNORE INTO consultations (id, patient_id, doctor_id, message, reply, status, patient_seen, created_at, replied_at) VALUES
(1, 1, 2,
 'SYMPTOMS: Headache and dizziness\n\nI have been experiencing frequent headaches and dizziness for the past 3 days. My BP readings have been higher than usual. Please advise.',
 'Based on your symptoms and recent BP readings, it appears your hypertension may need medication adjustment. Please reduce salt intake, avoid stress, and visit the clinic within 2 days. Take your medication regularly.',
 'replied', 1, '2024-06-02 09:00:00', '2024-06-02 11:00:00'),
(2, 2, NULL,
 'SYMPTOMS: Excessive thirst and fatigue\n\nI have been feeling very tired and thirsty since yesterday. My sugar levels might be high. Need guidance on diet and insulin adjustment.',
 NULL, 'pending', 0, '2024-06-02 10:30:00', NULL),
(3, 4, NULL,
 'SYMPTOMS: Wheezing and chest tightness\n\nI had a mild asthma attack last night. Used my inhaler and it helped but I am still having slight difficulty breathing this morning.',
 NULL, 'pending', 0, '2024-06-02 08:45:00', NULL);
