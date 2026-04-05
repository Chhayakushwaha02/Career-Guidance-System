from flask import Flask, render_template, request, redirect, session, send_file
import mysql.connector
import re
from PyPDF2 import PdfReader
from docx import Document
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet

from dotenv import load_dotenv
import os

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")


# ================= DATABASE =================
db = mysql.connector.connect(
    host=os.getenv("DB_HOST"),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME")
)
cursor = db.cursor()

# ================= HOME =================
@app.route('/')
def home():
    return render_template('splash.html')

@app.route('/auth')
def auth():
    return render_template('auth.html')

# ================= SIGNUP =================
@app.route('/signup', methods=['POST'])
def signup():
    name = request.form['name']
    email = request.form['email']
    phone = request.form['phone']
    age = request.form['age']
    gender = request.form['gender']
    password = request.form['password']

    if not re.fullmatch(r'[0-9]{10}', phone):
        return redirect('/auth?error=Phone must be 10 digits&section=register')

    cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
    if cursor.fetchone():
        return redirect('/auth?error=Email already exists&section=register')

    cursor.execute(
        "INSERT INTO users (name,email,phone,age,gender,password) VALUES (%s,%s,%s,%s,%s,%s)",
        (name, email, phone, age, gender, password)
    )
    db.commit()

    return redirect('/auth?success=Registered Successfully&section=register')

# ================= LOGIN =================
@app.route('/login', methods=['POST'])
def login():
    email = request.form['email']
    password = request.form['password']

    cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
    user = cursor.fetchone()

    if user and user[6] == password:
        session['user'] = user[1]
        return redirect('/dashboard')
    else:
        return redirect('/auth?error=Invalid login')

# ================= DASHBOARD =================
@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect('/auth')

    return render_template(
        'dashboard.html',
        name=session['user'],
        msg=session.pop('msg', None),
        resume_text=session.get('resume_text', '')
    )

# ================= RESUME UPLOAD =================
@app.route('/upload', methods=['POST'])
def upload():
    if 'user' not in session:
        return redirect('/auth')

    file = request.files.get('resume')

    if not file:
        session['msg'] = "Upload a file"
        return redirect('/dashboard')

    text = ""
    filename = file.filename.lower()

    try:
        if filename.endswith('.pdf'):
            reader = PdfReader(file)
            for page in reader.pages:
                text += page.extract_text() or ""

        elif filename.endswith('.docx'):
            doc = Document(file)
            for para in doc.paragraphs:
                text += para.text + "\n"

        elif filename.endswith('.txt'):
            text = file.read().decode('utf-8', errors='ignore')

        else:
            session['msg'] = "Only PDF, DOCX, TXT allowed"
            return redirect('/dashboard')

    except:
        session['msg'] = "Error reading file"
        return redirect('/dashboard')

    if not text.strip():
        session['msg'] = "No readable content"
        return redirect('/dashboard')

    session['resume_text'] = text
    session['msg'] = "✅ Resume Uploaded Successfully!"

    return redirect('/dashboard')

# ================= CHATBOT =================
@app.route('/chatbot')
def chatbot():
    if 'user' not in session:
        return redirect('/auth')
    return render_template('chatbot.html')

# ================= REPORT PAGE =================
@app.route('/report')
def report():
    if 'user' not in session:
        return redirect('/auth')
    return render_template('report.html')

# ================= DOWNLOAD PDF =================
@app.route('/download_pdf', methods=['POST'])
def download_pdf():
    if 'user' not in session:
        return redirect('/auth')

    text = request.form.get('report')

    if not text:
        return "No content to generate PDF"

    filename = "career_report.pdf"

    doc = SimpleDocTemplate(filename)
    styles = getSampleStyleSheet()

    content = []

    for line in text.split("\n"):
        content.append(Paragraph(line, styles["Normal"]))
        content.append(Spacer(1, 10))

    doc.build(content)

    return send_file(filename, as_attachment=True)

# ================= VERIFY EMAIL =================
@app.route('/verify_email', methods=['POST'])
def verify_email():
    email = request.form['email']

    cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
    user = cursor.fetchone()

    if user:
        return redirect(f'/auth?step=reset&email={email}')
    else:
        return redirect('/auth?error=Email not found&section=verify')

# ================= RESET PASSWORD =================
@app.route('/reset_password', methods=['POST'])
def reset_password():
    email = request.form['email']
    new_pass = request.form['new_password']
    confirm_pass = request.form['confirm_password']

    if new_pass != confirm_pass:
        return redirect(f'/auth?step=reset&email={email}&error=Passwords do not match')

    cursor.execute("UPDATE users SET password=%s WHERE email=%s", (new_pass, email))
    db.commit()

    return redirect('/auth?success=Password changed successfully')

# ================= LOGOUT =================
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/auth')

# ================= RUN =================
if __name__ == '__main__':
    app.run(debug=True)