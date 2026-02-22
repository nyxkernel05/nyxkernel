from flask import Flask, request, redirect, session, render_template_string
import sqlite3, datetime, hashlib

app = Flask(__name__)
app.secret_key = "nyx_dark_secret"

LEADERS = ["nyx0000","nyx0001"]

# ---------------- DB ----------------

def db():
    return sqlite3.connect("forum.db")

with db() as conn:
    conn.execute("""
    CREATE TABLE IF NOT EXISTS users(
        username TEXT PRIMARY KEY,
        password TEXT,
        role TEXT,
        last_seen INTEGER,
        nickname TEXT
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS messages(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        content TEXT,
        time TEXT
    )
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS dms(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sender TEXT,
        receiver TEXT,
        content TEXT,
        time TEXT
    )
    """)

def now():
    return datetime.datetime.utcnow() + datetime.timedelta(hours=3)

def time_str():
    return now().strftime("%d/%m %H:%M")

def hash_pw(pw):
    return hashlib.sha256(pw.encode()).hexdigest()

# Leader hesapları garanti
with db() as conn:
    conn.execute("INSERT OR IGNORE INTO users VALUES (?,?,?,?,?)",
                 ("nyx0000", hash_pw("nyxroot"), "leader", 0, None))
    conn.execute("INSERT OR IGNORE INTO users VALUES (?,?,?,?,?)",
                 ("nyx0001", hash_pw("duru1967"), "leader", 0, None))

# ---------------- HTML ----------------

HTML = """
<style>
body{background:#0b0b0b;color:#00ff88;font-family:monospace}
.wrap{display:flex}
.left{flex:3;padding:20px}
.right{flex:1;border-left:1px solid #00ff88;padding:10px}
.msg{border:1px solid #00ff88;margin:6px;padding:6px}
button,input,textarea{background:#000;color:#0f0;border:1px solid #0f0}
.leader{color:gold}
.yardimci{color:cyan}
.mod{color:orange}
</style>

<center>
<h1 style="font-size:60px">NYX</h1>
<div>welcome the darkness</div>
<div>siber güvenliğe dair her şey</div>
</center>
<hr>

{% if not user %}

<form method="post" action="/login">
Numara (4 haneli): <input name="num" maxlength="4">
Şifre: <input type="password" name="pw">
<button>Giriş / Kayıt</button>
</form>

{% else %}

<div class="wrap">
<div class="left">

<b>{{user}}</b>
{% if role=="leader" %}<span class="leader"> 🔱 </span>{% endif %}
{% if role=="yardimci" %}<span class="yardimci"> ★ </span>{% endif %}
{% if role=="mod" %}<span class="mod"> ◆ </span>{% endif %}
| <a href="/logout">çıkış</a>

<hr>

<form method="post">
<textarea name="msg" style="width:100%;height:70px"></textarea>
<button>Gönder</button>
</form>

<div id="chat"></div>
</div>

<div class="right">
<h3>Users</h3>
<div id="users_panel"></div>
</div>
</div>

<script>
let typingNick = false;

document.addEventListener("focusin", function(e){
    if(e.target.name==="nick"){ typingNick=true; }
});
document.addEventListener("focusout", function(e){
    if(e.target.name==="nick"){ typingNick=false; }
});

async function loadChat(){
    const r = await fetch("/messages");
    const t = await r.text();
    document.getElementById("chat").innerHTML = t;
}
async function loadUsers(){
    if(typingNick) return;
    const r = await fetch("/users_panel");
    const t = await r.text();
    document.getElementById("users_panel").innerHTML = t;
}
loadChat();
loadUsers();
setInterval(loadChat,2000);
setInterval(loadUsers,2000);
</script>

{% endif %}
"""

# ---------------- HOME ----------------

@app.route("/", methods=["GET","POST"])
def home():
    user=session.get("user")
    role=session.get("role")

    if user:
        with db() as conn:
            conn.execute("UPDATE users SET last_seen=? WHERE username=?",
                         (int(now().timestamp()),user))

    if user and request.method=="POST":
        with db() as conn:
            conn.execute("INSERT INTO messages(username,content,time) VALUES(?,?,?)",
                         (user,request.form["msg"],time_str()))
        return redirect("/")

    return render_template_string(HTML,user=user,role=role)

# ---------------- MESSAGES ----------------

@app.route("/messages")
def messages():
    role=session.get("role")

    with db() as conn:
        msgs=conn.execute("SELECT * FROM messages ORDER BY id DESC").fetchall()

    out=""
    for m in msgs:
        with db() as conn:
            u=conn.execute("SELECT role FROM users WHERE username=?",(m[1],)).fetchone()

        badge=""
        if u:
            if u[0]=="leader": badge=" 🔱"
            elif u[0]=="yardimci": badge=" ★"
            elif u[0]=="mod": badge=" ◆"

        delete_btn=""
        if role in ["leader","mod"]:
            delete_btn=f" <a href='/delmsg/{m[0]}'>❌</a>"

        out+=f"<div class='msg'><b>{m[1]}</b>{badge} [{m[3]}] : {m[2]}{delete_btn}</div>"

    return out

@app.route("/delmsg/<int:id>")
def delmsg(id):
    if session.get("role") in ["leader","mod"]:
        with db() as conn:
            conn.execute("DELETE FROM messages WHERE id=?",(id,))
    return redirect("/")

# ---------------- USERS PANEL ----------------

@app.route("/users_panel")
def users_panel():
    role=session.get("role")
    current=session.get("user")

    with db() as conn:
        users=conn.execute("SELECT * FROM users").fetchall()

    online={}
    for u in users:
        online[u[0]]=(now().timestamp()-u[3])<15

    out=""
    for u in users:

        status="🟢" if online[u[0]] else "🔴"

        nick_display=u[0]
        if u[4]:
            nick_display+=f" ({u[4]})"

        badge=""
        if u[2]=="leader": badge=" 🔱"
        elif u[2]=="yardimci": badge=" ★"
        elif u[2]=="mod": badge=" ◆"

        controls=""

        if u[0] not in LEADERS:

            if role=="leader" and u[0]!=current:
                controls+=f"""
                <a href='/setrole/{u[0]}/yardimci'>Y</a>
                <a href='/setrole/{u[0]}/mod'>M</a>
                <a href='/makeuser/{u[0]}'>U</a>
                <a href='/deluser/{u[0]}'>❌</a>
                <form action='/setnick/{u[0]}' method='post' style='display:inline'>
                <input name='nick' size='5'>
                </form>
                """

            elif role=="mod" and u[0]!=current and u[2]!="leader":
                controls+=f"""
                <a href='/setrole/{u[0]}/yardimci'>Y</a>
                <a href='/deluser/{u[0]}'>❌</a>
                """

            elif role=="yardimci" and u[2]=="user":
                controls+=f"""
                <a href='/setrole/{u[0]}/yardimci'>Y</a>
                <a href='/deluser/{u[0]}'>❌</a>
                """

        out+=f"<div>{status} {nick_display}{badge} {controls} <a href='/dm/{u[0]}'>DM</a></div>"

    return out

@app.route("/setnick/<u>",methods=["POST"])
def setnick(u):
    if session.get("role")=="leader" and u not in LEADERS:
        with db() as conn:
            conn.execute("UPDATE users SET nickname=? WHERE username=?",
                         (request.form["nick"],u))
    return redirect("/")

# ---------------- ROLE ----------------

@app.route("/setrole/<u>/<r>")
def setrole(u,r):
    role=session.get("role")
    current=session.get("user")

    if u in LEADERS:
        return redirect("/")

    with db() as conn:
        target=conn.execute("SELECT role FROM users WHERE username=?",(u,)).fetchone()

    if not target:
        return redirect("/")

    target_role=target[0]
    allow=False

    if role=="leader":
        allow=True
    elif role=="mod" and r=="yardimci" and target_role=="user":
        allow=True
    elif role=="yardimci" and r=="yardimci" and target_role=="user":
        allow=True

    if allow and u!=current:
        with db() as conn:
            conn.execute("UPDATE users SET role=? WHERE username=?",(r,u))

    return redirect("/")

@app.route("/makeuser/<u>")
def makeuser(u):
    if session.get("role")=="leader" and u not in LEADERS:
        with db() as conn:
            conn.execute("UPDATE users SET role='user' WHERE username=?",(u,))
    return redirect("/")

# ---------------- DELETE USER ----------------

@app.route("/deluser/<u>")
def deluser(u):
    role=session.get("role")
    current=session.get("user")

    if u in LEADERS:
        return redirect("/")

    with db() as conn:
        target=conn.execute("SELECT role FROM users WHERE username=?",(u,)).fetchone()

    if not target:
        return redirect("/")

    target_role=target[0]
    allow=False

    if role=="leader":
        allow=True
    elif role=="mod" and target_role in ["user","yardimci"]:
        allow=True
    elif role=="yardimci" and target_role=="user":
        allow=True

    if allow and u!=current:
        with db() as conn:
            conn.execute("DELETE FROM users WHERE username=?",(u,))

    return redirect("/")

# ---------------- DM ----------------

@app.route("/dm/<target>",methods=["GET","POST"])
def dm(target):
    user=session.get("user")
    role=session.get("role")

    if request.method=="POST":
        with db() as conn:
            conn.execute("INSERT INTO dms(sender,receiver,content,time) VALUES(?,?,?,?)",
                         (user,target,request.form["msg"],time_str()))

    with db() as conn:
        if role=="leader":
            msgs=conn.execute("SELECT * FROM dms ORDER BY id DESC").fetchall()
        else:
            msgs=conn.execute("""
            SELECT * FROM dms
            WHERE (sender=? AND receiver=?)
               OR (sender=? AND receiver=?)
            ORDER BY id DESC
            """,(user,target,target,user)).fetchall()

    out="""
    <style>
    body{background:#0b0b0b;color:#00ff88;font-family:monospace}
    button,input{background:#000;color:#0f0;border:1px solid #0f0}
    </style>
    """

    out+="<a href='/'>geri</a><br><form method='post'><input name='msg'><button>gönder</button></form><hr>"
    for m in msgs:
        out+=f"<div><b>{m[1]}</b> → <b>{m[2]}</b> [{m[4]}] : {m[3]}</div>"

    return out

# ---------------- LOGIN ----------------

@app.route("/login",methods=["POST"])
def login():
    num=request.form["num"]

    if not num.isdigit() or len(num)!=4:
        return redirect("/")

    username="nyx"+num
    pw_hash=hash_pw(request.form["pw"])

    with db() as conn:
        row=conn.execute("SELECT username,role,password FROM users WHERE username=?",(username,)).fetchone()

        if row:
            if row[2]==pw_hash:
                session["user"]=row[0]
                session["role"]=row[1]
                return redirect("/")
            else:
                return redirect("/")

        if username in LEADERS:
            return redirect("/")

        conn.execute("INSERT INTO users VALUES (?,?,?,?,?)",
                     (username,pw_hash,"user",0,None))

    session["user"]=username
    session["role"]="user"
    return redirect("/")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

application = app