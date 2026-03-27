import sqlite3
import uuid
import pyshorteners
import random
import string
from flask import Flask, request, render_template, make_response, abort

app = Flask(__name__)

# --- הגדרת כתובת ה-NGROK שלך ---
BASE_URL = "https://anthroposophical-squirtingly-leisa.ngrok-free.dev"

def init_db():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS accounts 
                      (username TEXT PRIMARY KEY, password TEXT, short_ask TEXT, short_play TEXT, short_admin TEXT)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS victims 
                      (owner_id TEXT, u_uuid TEXT, ip TEXT, real_name TEXT)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS messages 
                      (owner_id TEXT, content TEXT, ip TEXT, u_uuid TEXT)''')
    conn.commit()
    conn.close()

init_db()

def verify_user(username):
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM accounts WHERE username = ?", (username,))
    exists = cursor.fetchone() is not None
    conn.close()
    return exists

def shorten_url(long_url):
    try:
        s = pyshorteners.Shortener()
        return s.isgd.short(long_url)
    except:
        return long_url

# --- דפי ניהול והרשמה ---

@app.route('/')
def signup_page():
    return render_template('signup.html')

@app.route('/create_account', methods=['POST'])
def create_account():
    raw_user = request.form.get('username').lower().strip().replace(" ", "")
    password = request.form.get('password')
    suffix = ''.join(random.choices(string.digits, k=5))
    final_username = f"{raw_user}{suffix}"
    
    s_ask = shorten_url(f"{BASE_URL}/ask/{final_username}")
    s_play = shorten_url(f"{BASE_URL}/play/{final_username}")
    s_admin = shorten_url(f"{BASE_URL}/admin/{final_username}") 
    
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute("INSERT INTO accounts VALUES (?, ?, ?, ?, ?)", 
                   (final_username, password, s_ask, s_play, s_admin))
    conn.commit()
    conn.close()
    
    return render_template('signup_success.html', username=final_username, password=password, admin_url=s_admin)

@app.route('/admin/<username>', methods=['GET', 'POST'])
def admin_panel(username):
    if not verify_user(username):
        abort(404)

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute("SELECT password FROM accounts WHERE username = ?", (username,))
    correct_password = cursor.fetchone()[0]
    conn.close()

    if request.method == 'POST':
        if request.form.get('password') == correct_password:
            return show_dashboard(username)
        return "<h1>סיסמה שגויה!</h1><a href=''>נסה שוב</a>"
    return render_template('login.html', username=username)

def show_dashboard(username):
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM accounts WHERE username = ?", (username,))
    links = cursor.fetchone()
    cursor.execute("SELECT * FROM messages WHERE owner_id = ? ORDER BY ROWID DESC", (username,))
    messages = [dict(row) for row in cursor.fetchall()]
    
    for msg in messages:
        cursor.execute("SELECT real_name FROM victims WHERE owner_id = ? AND u_uuid = ?", (username, msg['u_uuid']))
        res = cursor.fetchone()
        if res:
            msg['real_name'], msg['confidence'] = res['real_name'], "high"
        else:
            cursor.execute("SELECT real_name FROM victims WHERE owner_id = ? AND ip = ? ORDER BY ROWID DESC", (username, msg['ip']))
            res_ip = cursor.fetchone()
            msg['real_name'] = res_ip['real_name'] if res_ip else None
            msg['confidence'] = "medium" if res_ip else "none"
    conn.close()
    return render_template('admin.html', owner_id=username, messages=messages, links=links)

# --- דפי קצה (NGL + מלכודת) ---

@app.route('/ask/<username>')
def ask_page(username):
    if not verify_user(username):
        abort(404)
    return render_template('ask.html', owner_id=username)

@app.route('/send_message', methods=['POST'])
def send_message():
    owner_id = request.form.get('owner_id')
    if not verify_user(owner_id):
        abort(403)
    content = request.form.get('question')
    u_uuid = request.cookies.get('u_tracker')
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute("INSERT INTO messages (owner_id, content, ip, u_uuid) VALUES (?, ?, ?, ?)",
                   (owner_id, content, request.remote_addr, u_uuid))
    conn.commit()
    conn.close()
    return "<h1>ההודעה נשלחה בהצלחה!</h1>"

@app.route('/play/<username>')
def play_page(username):
    if not verify_user(username):
        abort(404)
    return render_template('game.html', owner_id=username, registered=False)

@app.route('/register_ip', methods=['POST'])
def register_ip():
    owner_id = request.form.get('owner_id')
    if not verify_user(owner_id):
        abort(403)
    real_name = request.form.get('real_name')
    new_uuid = str(uuid.uuid4())
    
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute("INSERT INTO victims VALUES (?, ?, ?, ?)", (owner_id, new_uuid, request.remote_addr, real_name))
    conn.commit()
    conn.close()
    
    # טעינה ישירה של דף המשחק עם סטטוס רשום
    resp = make_response(render_template('game.html', owner_id=owner_id, registered=True))
    resp.set_cookie('u_tracker', new_uuid, max_age=60*60*24*30)
    return resp

if __name__ == '__main__':
    app.run(debug=True, port=5000)