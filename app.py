from flask import Flask, render_template, request, session, redirect
from flask_mail import Mail, Message
from dotenv import load_dotenv
import os
import random
import mysql.connector

app = Flask(__name__)
app.secret_key = "secret123"

load_dotenv()

otp_storage = {}

# DB connection
db = mysql.connector.connect(
    host="localhost",
    user="root",
    password=os.getenv("DB_PASSWORD"),
    database="banking_system"
)

cursor = db.cursor()

# Mail config
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USERNAME'] = "smartcartecommerce@gmail.com" 
app.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD')
app.config['MAIL_USE_TLS'] = True

mail = Mail(app)

# ---------------- LOGIN ----------------

@app.route('/')
def home():
    return render_template("login.html")

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        return render_template("login.html")

    username = request.form['username']
    password = request.form['password']

    cursor.execute(
        "SELECT * FROM accounts WHERE username=%s AND password=%s",
        (username, password)
    )
    user = cursor.fetchone()

    if user:
        session['user'] = username
        return redirect('/dashboard')
    else:
        return render_template("login.html", error="Invalid username or password")

# ---------------- DASHBOARD ----------------

@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect('/')

    # account details
    cursor.execute("SELECT account_id, balance FROM accounts WHERE username=%s", (session['user'],))
    data = cursor.fetchone()
    acc_id = data[0]
    balance = data[1]

    # last 4 transactions
    cursor.execute("""
        SELECT * FROM transactions 
        WHERE account_id=%s 
        ORDER BY date DESC LIMIT 4
    """, (acc_id,))
    txns = cursor.fetchall()

    # 📊 REAL GRAPH DATA (MONTHLY)
    cursor.execute("""
        SELECT 
            MONTH(date) as month,
            SUM(
                CASE 
                    WHEN type='deposit' THEN amount
                    WHEN type='transfer_in' THEN amount
                    ELSE -amount
                END
            ) as total
        FROM transactions
        WHERE account_id=%s
        GROUP BY MONTH(date)
        ORDER BY MONTH(date)
    """, (acc_id,))

    result = cursor.fetchall()

    # convert month number → name
    month_names = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]

    months = []
    balances = []

    running_balance = 0

    for row in result:
        m = month_names[row[0]-1]
        running_balance += float(row[1])

        months.append(m)
        balances.append(running_balance)

    return render_template(
        "dashboard.html",
        username=session['user'],
        acc_id=acc_id,
        balance=balance,
        transactions=txns,
        months=months,
        balances=balances
    )
# ---------------- FORGOT PASSWORD + OTP ----------------

@app.route('/forgot', methods=['GET', 'POST'])
def forgot():
    if request.method == 'POST':
        username = request.form['username']

        cursor.execute("SELECT email FROM accounts WHERE username=%s", (username,))
        user = cursor.fetchone()

        if user:
            email = user[0]

            otp = random.randint(1000, 9999)
            otp_storage[username] = otp

            msg = Message(
                'OTP for Password Reset',
                sender=app.config['MAIL_USERNAME'],
                recipients=[email]
            )

            msg.body = f"Your OTP is {otp}"
            mail.send(msg)

            return render_template("otp.html", username=username)
        else:
            return render_template("forgot.html", message="User not found")

    return render_template("forgot.html")

@app.route('/verify_otp', methods=['POST'])
def verify_otp():
    username = request.form['username']
    entered_otp = request.form['otp']   # keep as string

    stored_otp = otp_storage.get(username)

    if stored_otp and str(stored_otp) == str(entered_otp):
        return render_template("reset.html", username=username)
    else:
        return "Invalid OTP"

@app.route('/reset_password', methods=['POST'])
def reset_password():
    username = request.form['username']
    new_password = request.form['new_password']   # FIXED

    cursor.execute(
        "UPDATE accounts SET password=%s WHERE username=%s",
        (new_password, username)
    )
    db.commit()

    return "Password Updated Successfully"

# ---------------- BANKING FUNCTIONS ----------------

@app.route('/deposit', methods=['GET', 'POST'])
def deposit():
    if 'user' not in session:
        return redirect('/')

    if request.method == 'POST':
        amount = request.form['amount']

        cursor.execute("SELECT account_id FROM accounts WHERE username=%s", (session['user'],))
        acc = cursor.fetchone()[0]

        cursor.execute("CALL deposit_money(%s,%s)", (acc, amount))
        db.commit()

        return render_template("deposit.html", message="Deposit Successful")

    return render_template("deposit.html")


@app.route('/transfer', methods=['GET', 'POST'])
def transfer():
    if 'user' not in session:
        return redirect('/')

    if request.method == 'POST':
        to_acc = request.form['to_account']
        amount = request.form['amount']

    # get sender account
        cursor.execute("SELECT account_id FROM accounts WHERE username=%s", (session['user'],))
        from_acc = cursor.fetchone()[0]

    # ✅ CHECK RECEIVER EXISTS
        cursor.execute("SELECT * FROM accounts WHERE account_id=%s", (to_acc,))
        receiver = cursor.fetchone()

        if not receiver:
            return render_template("transfer.html", message="❌ Receiver account does not exist")

        try:
            cursor.execute("CALL transfer_money(%s,%s,%s)", (from_acc, to_acc, amount))

# 🔥 READ RESULT (IMPORTANT)
            result = cursor.fetchone()

# Clear remaining results (important)
            while cursor.nextset():
                pass

            db.commit()

            message = result[0] if result else "Done"

            return render_template("transfer.html", message=message)
    
        except Exception as e:
            return render_template("transfer.html", message="❌ Transfer Failed")
    return render_template("transfer.html")
@app.route('/balance')
def balance():
    if 'user' not in session:
        return redirect('/')

    cursor.execute("SELECT balance FROM accounts WHERE username=%s", (session['user'],))
    bal = cursor.fetchone()[0]

    return f"Your Balance: ₹{bal}"

@app.route('/transactions')
def transactions():
    if 'user' not in session:
        return redirect('/')

    # get account id & balance
    cursor.execute("SELECT account_id, balance FROM accounts WHERE username=%s", (session['user'],))
    data = cursor.fetchone()
    acc_id = data[0]
    balance = data[1]

    # get transactions
    cursor.execute("SELECT * FROM transactions WHERE account_id=%s ORDER BY date DESC", (acc_id,))
    txns = cursor.fetchall()

    return render_template(
        "transactions.html",
        transactions=txns,
        balance=balance,
        username=session['user']
    )
@app.route('/logout')
def logout():
    session.pop('user', None)   # remove user session
    return redirect('/') 

# ---------------- RUN ----------------

if __name__ == "__main__":
    app.run(debug=True)