"""
Smart Study & Career Advisor — Backend (Flask)
Ishga tushirish:
  pip install flask flask-cors
  python backend.py

Keyin brauzerda login.html ni oching.
Email uchun Gmail SMTP ishlatiladi.
"""

from flask import Flask, request, jsonify, session
from flask_cors import CORS
import smtplib
import random
import json
import os
import time
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'smart_study_secret_key_2024'
CORS(app, supports_credentials=True)

# ============================================================
# SOZLAMALAR — BU YERGA O'Z GMAIL MA'LUMOTLARINGIZNI KIRITING
# ============================================================
EMAIL_CONFIG = {
    'sender_email': 'sizning@gmail.com',      # <-- O'zgartirig
    'sender_password': 'gmail_app_password',   # <-- Gmail App Password
    'sender_name': 'Smart Study Advisor'
}
# Gmail App Password olish:
# 1. Gmail → Settings → Security → 2-Step Verification yoqing
# 2. Security → App Passwords → "Mail" tanlang → kod oling

# ============================================================
# MA'LUMOTLAR (oddiy JSON fayl — keyinchalik SQLite ga o'tish mumkin)
# ============================================================
DB_FILE = 'users_db.json'

def load_db():
    if not os.path.exists(DB_FILE):
        return {'users': {}, 'codes': {}, 'sessions': {}}
    with open(DB_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_db(db):
    with open(DB_FILE, 'w', encoding='utf-8') as f:
        json.dump(db, f, ensure_ascii=False, indent=2)

# ============================================================
# EMAIL YUBORISH
# ============================================================
def send_email_code(to_email, code, name=''):
    """Gmail orqali tasdiqlash kodi yuborish"""
    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = f'Smart Study — Tasdiqlash kodi: {code}'
        msg['From'] = f"{EMAIL_CONFIG['sender_name']} <{EMAIL_CONFIG['sender_email']}>"
        msg['To'] = to_email

        html = f"""
        <html><body style="font-family:Arial,sans-serif;background:#0a0e1a;margin:0;padding:20px;">
          <div style="max-width:480px;margin:0 auto;background:#1a2236;border-radius:20px;padding:40px;border:1px solid #2a3650;">
            <div style="text-align:center;margin-bottom:30px;">
              <div style="font-size:48px;">🧠</div>
              <h1 style="color:#e2e8f0;font-size:22px;margin:10px 0;">Smart Study Advisor</h1>
            </div>
            <p style="color:#94a3b8;font-size:15px;margin-bottom:10px;">Salom{' ' + name if name else ''}!</p>
            <p style="color:#94a3b8;font-size:15px;margin-bottom:24px;">Tizimga kirish uchun quyidagi kodni kiriting:</p>
            <div style="background:#0a0e1a;border:2px solid #3b82f6;border-radius:14px;padding:24px;text-align:center;margin-bottom:24px;">
              <span style="font-family:monospace;font-size:42px;font-weight:900;color:#3b82f6;letter-spacing:8px;">{code}</span>
            </div>
            <p style="color:#64748b;font-size:12px;text-align:center;">Bu kod 2 daqiqa davomida amal qiladi.</p>
            <p style="color:#64748b;font-size:12px;text-align:center;">Agar siz so'ramagan bo'lsangiz, e'tibor bermang.</p>
            <hr style="border:none;border-top:1px solid #2a3650;margin:24px 0;">
            <p style="color:#475569;font-size:11px;text-align:center;">© 2024 Smart Study & Career Advisor</p>
          </div>
        </body></html>
        """
        msg.attach(MIMEText(html, 'html'))

        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(EMAIL_CONFIG['sender_email'], EMAIL_CONFIG['sender_password'])
            server.sendmail(EMAIL_CONFIG['sender_email'], to_email, msg.as_string())
        return True
    except Exception as e:
        print(f'Email xatosi: {e}')
        return False

# ============================================================
# API ENDPOINTS
# ============================================================

@app.route('/api/send-code', methods=['POST'])
def send_code():
    """Email ga tasdiqlash kodi yuborish"""
    data = request.get_json()
    email = data.get('email', '').strip().lower()
    name  = data.get('name', '')

    if not email or '@' not in email:
        return jsonify({'success': False, 'message': 'Noto\'g\'ri email'}), 400

    # 6 xonali kod yaratish
    code = str(random.randint(100000, 999999))
    expires = time.time() + 120  # 2 daqiqa

    db = load_db()
    db['codes'][email] = {'code': code, 'expires': expires, 'attempts': 0}
    save_db(db)

    # Emailga yuborish
    sent = send_email_code(email, code, name)

    if sent:
        print(f'✅ Kod yuborildi: {email} → {code}')
        return jsonify({'success': True, 'message': 'Kod yuborildi'})
    else:
        # Development rejimida kodni konsolga chiqar
        print(f'📧 DEV rejim — Email: {email}, Kod: {code}')
        return jsonify({'success': True, 'message': 'DEV: Kodni konsolda ko\'ring', 'dev_code': code})


@app.route('/api/verify-code', methods=['POST'])
def verify_code():
    """Kodni tekshirish va tizimga kirish"""
    data = request.get_json()
    email = data.get('email', '').strip().lower()
    code  = data.get('code', '').strip()
    name  = data.get('name', '')
    role  = data.get('role', 'student')

    db = load_db()
    stored = db['codes'].get(email)

    if not stored:
        return jsonify({'success': False, 'message': 'Kod topilmadi. Qayta yuboring'}), 400

    if time.time() > stored['expires']:
        del db['codes'][email]
        save_db(db)
        return jsonify({'success': False, 'message': 'Kod muddati tugagan'}), 400

    stored['attempts'] = stored.get('attempts', 0) + 1
    if stored['attempts'] > 5:
        return jsonify({'success': False, 'message': 'Juda ko\'p urinish. Yangi kod oling'}), 429

    if stored['code'] != code:
        save_db(db)
        return jsonify({'success': False, 'message': 'Noto\'g\'ri kod'}), 400

    # Kod to'g'ri — foydalanuvchini saqlash yoki yangilash
    del db['codes'][email]

    if email not in db['users']:
        db['users'][email] = {
            'email': email,
            'name': name or email.split('@')[0],
            'role': role,
            'created': datetime.now().isoformat(),
            'stats': {'streak': 1, 'tests': 0, 'avgScore': 0, 'mastered': 0, 'subjectProgress': {}}
        }
    else:
        db['users'][email]['role'] = role
        db['users'][email]['last_login'] = datetime.now().isoformat()

    save_db(db)

    user = db['users'][email]
    session['email'] = email

    return jsonify({
        'success': True,
        'user': {
            'email': user['email'],
            'name': user['name'],
            'role': user['role'],
            'stats': user['stats']
        }
    })


@app.route('/api/user/stats', methods=['GET', 'POST'])
def user_stats():
    """Foydalanuvchi statistikasini olish / yangilash"""
    email = request.args.get('email') or request.get_json(silent=True, force=True).get('email', '')
    if not email:
        return jsonify({'success': False}), 400

    db = load_db()
    user = db['users'].get(email)
    if not user:
        return jsonify({'success': False, 'message': 'Foydalanuvchi topilmadi'}), 404

    if request.method == 'POST':
        new_stats = request.get_json().get('stats', {})
        db['users'][email]['stats'].update(new_stats)
        save_db(db)
        return jsonify({'success': True})

    return jsonify({'success': True, 'stats': user['stats']})


@app.route('/api/user/profile', methods=['GET', 'POST'])
def user_profile():
    """Profil olish / yangilash"""
    data = request.get_json(silent=True) or {}
    email = request.args.get('email') or data.get('email', '')

    db = load_db()
    user = db['users'].get(email)
    if not user:
        return jsonify({'success': False}), 404

    if request.method == 'POST':
        allowed = ['name', 'role', 'avatar', 'preferences']
        for key in allowed:
            if key in data:
                db['users'][email][key] = data[key]
        save_db(db)
        return jsonify({'success': True})

    return jsonify({'success': True, 'user': {k: user[k] for k in ['email','name','role','stats'] if k in user}})


@app.route('/api/subjects', methods=['GET'])
def get_subjects():
    """Fanlar ro'yxati"""
    subjects = [
        {'id':'math',        'name':'Matematika',   'emoji':'📐', 'level':'Oliy',    'topics':['Algebra','Geometriya','Trigonometriya','Integral','Differensial','Limit','Matritsa','Kombinatorika','Ehtimollik nazariyasi','Kompleks sonlar']},
        {'id':'physics',     'name':'Fizika',        'emoji':'⚡', 'level':'Oliy',    'topics':['Mexanika','Termodinamika','Elektrostatika','Magnit maydoni','Optika','Kvant fizikasi','Yadro fizikasi']},
        {'id':'chemistry',   'name':'Kimyo',         'emoji':'🧪', 'level':'O\'rta',  'topics':['Organik kimyo','Anorganik kimyo','Kimyoviy reaksiyalar','Davriy jadval','Elektrokimyo','Polimer kimyo']},
        {'id':'biology',     'name':'Biologiya',     'emoji':'🌿', 'level':'O\'rta',  'topics':['Hujayra biologiyasi','Genetika','Anatomiya','Ekologiya','Evolyutsiya','Fiziologiya']},
        {'id':'programming', 'name':'Dasturlash',    'emoji':'💻', 'level':'Oliy',    'topics':['C++ asoslari','Python','Algoritmlar','Ma\'lumotlar tuzilmasi','OOP','Veb dasturlash','Ma\'lumotlar bazasi']},
        {'id':'uzbek',       'name':'Ona tili',      'emoji':'📖', 'level':'O\'rta',  'topics':['Fonetika','Leksika','Grammatika','Morfologiya','Sintaksis','Imlo','Adabiyot']},
        {'id':'english',     'name':'Ingliz tili',   'emoji':'🌍', 'level':'O\'rta',  'topics':['Grammar','Vocabulary','Reading','Writing','Speaking','IELTS tayyorgarlik']},
        {'id':'history',     'name':'Tarix',         'emoji':'📜', 'level':'O\'rta',  'topics':['Qadimgi O\'zbekiston','O\'rta asrlar','Rus mustamlakachiligi','Sovet davri','Mustaqillik']},
        {'id':'informatics', 'name':'Informatika',   'emoji':'🖥', 'level':'Boshlang\'ich', 'topics':['Kompyuter asoslari','MS Office','Internet','Algoritmlar','Ma\'lumotlar bazasi','Tarmoqlar']},
        {'id':'economics',   'name':'Iqtisodiyot',   'emoji':'📊', 'level':'O\'rta',  'topics':['Mikroiqtisodiyot','Makroiqtisodiyot','Moliya','Bozor iqtisodiyoti','Tadbirkorlik','Buxgalteriya']},
    ]
    return jsonify({'success': True, 'subjects': subjects})


@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok', 'time': datetime.now().isoformat()})


# ============================================================
if __name__ == '__main__':
    print('🚀 Smart Study Backend ishga tushdi!')
    print('📡 http://localhost:5000')
    print('📧 Email sozlash uchun EMAIL_CONFIG ni o\'zgartiring')
    app.run(debug=True, port=5000)
