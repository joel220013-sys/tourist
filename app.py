from flask import Flask, request, jsonify, render_template
import sqlite3, time, os
import smtplib
from email.mime.text import MIMEText
import random
import hashlib
import base64

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "tourist.db")

app = Flask(__name__, template_folder="templates", static_folder="static")

# ---------- DB ----------
def generate_blockchain_hash(data):
    hash_input = f"{data['id']}{data['name']}{data['age']}{data['phone']}{data['address']}{data['gmail']}{data['password']}"
    return hashlib.sha256(hash_input.encode()).hexdigest()

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
      CREATE TABLE IF NOT EXISTS tourists(
        id TEXT PRIMARY KEY,
        name TEXT,
        age INTEGER,
        phone TEXT,
        address TEXT,
        gmail TEXT,
        password TEXT,
        blockchain_hash TEXT,
        image TEXT
      )
    """)
    c.execute("""
      CREATE TABLE IF NOT EXISTS locations(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tourist_id TEXT,
        lat REAL,
        lng REAL,
        timestamp TEXT
      )
    """)
    c.execute("""
      CREATE TABLE IF NOT EXISTS sos(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tourist_id TEXT,
        phone TEXT,
        timestamp TEXT
      )
    """)
    c.execute("""
      CREATE TABLE IF NOT EXISTS dispatches(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        team TEXT,
        note TEXT,
        timestamp TEXT
      )
    """)
    conn.commit()
    conn.close()

init_db()

# --- Geofence setup ---
GEOFENCES = [
    {
        "name": "North East India",
        "lat": 26.2006,
        "lng": 92.9376,
        "radius": 400
    },
    {
        "name": "Davanagere, Karnataka",
        "lat": 14.4660,
        "lng": 75.9249,
        "radius": 10
    },
    {
        "name": "Bangalore, Karnataka",
        "lat": 12.9716,
        "lng": 77.5946,
        "radius": 15
    },
    {
        "name": "Meghalaya Living Root Bridge",
        "lat": 25.2986,
        "lng": 91.5822,
        "radius": 2
    },
    {
        "name": "Barsey Rhododendron Trek",
        "lat": 27.1167,
        "lng": 88.1167,
        "radius": 3
    },
    {
        "name": "Monpa Trail",
        "lat": 28.6000,
        "lng": 94.2000,
        "radius": 5
    },
    {
        "name": "Nohkalikai Falls, Meghalaya",
        "lat": 25.2667,
        "lng": 91.6936,
        "radius": 3
    }
]

def is_inside_geofence(lat, lng):
    from math import radians, cos, sin, asin, sqrt
    def haversine(lat1, lon1, lat2, lon2):
        R = 6371
        dlat = radians(lat2 - lat1)
        dlon = radians(lon2 - lon1)
        a = sin(dlat/2)**2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon/2)**2
        c = 2 * asin(sqrt(a))
        return R * c

    for fence in GEOFENCES:
        dist = haversine(lat, lng, fence["lat"], fence["lng"])
        if dist <= fence["radius"]:
            return fence["name"]
    return "Outside"

# ---------- Pages ----------
@app.route("/")
def homepage():
    return render_template("homepage.html")

@app.route("/tourist")
def tourist_page():
    return render_template("index.html")

@app.route("/authority")
def authority_page():
    return render_template("authority.html")

# ---------- Tourist write APIs ----------
@app.route("/register", methods=["POST"])
def register():
    data = request.get_json(force=True)
    for k in ("id", "name", "age", "phone", "address", "gmail", "password"):
        if k not in data:
            return jsonify({"status": "error", "message": f"Missing {k}"}), 400
    blockchain_hash = generate_blockchain_hash(data)
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        "INSERT OR REPLACE INTO tourists (id,name,age,phone,address,gmail,password,blockchain_hash) VALUES (?,?,?,?,?,?,?,?)",
        (data["id"], data["name"], int(data["age"] or 0), data["phone"], data["address"], data["gmail"], data["password"], blockchain_hash)
    )
    conn.commit()
    conn.close()
    return jsonify({"status": "ok", "message": "Tourist registered", "blockchain_hash": blockchain_hash})

@app.route("/location", methods=["POST"])
def location():
    data = request.get_json(force=True)
    user = data.get("user", "")
    lat = data.get("lat", None)
    lng = data.get("lng", None)
    place_name = data.get("place_name", None)
    place_lat = data.get("place_lat", None)
    place_lng = data.get("place_lng", None)
    place_radius = data.get("place_radius", None)
    if not user or lat is None or lng is None:
        return jsonify({"status": "error", "message": "user/lat/lng required"}), 400

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id FROM tourists WHERE name=?", (user,))
    row = c.fetchone()
    tid = row[0] if row else "UNKNOWN"

    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    c.execute(
        "INSERT INTO locations (tourist_id,lat,lng,timestamp) VALUES (?,?,?,?)",
        (tid, float(lat), float(lng), ts)
    )
    conn.commit()
    conn.close()

    # Use selected geofence if provided
    if place_lat and place_lng and place_radius:
        from math import radians, cos, sin, asin, sqrt
        def haversine(lat1, lon1, lat2, lon2):
            R = 6371
            dlat = radians(lat2 - lat1)
            dlon = radians(lat2 - lon1)
            a = sin(dlat/2)**2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon/2)**2
            c = 2 * asin(sqrt(a))
            return R * c
        dist = haversine(float(lat), float(lng), float(place_lat), float(place_lng))
        inside = dist <= float(place_radius)
        fence_name = place_name if inside else "Outside"
        return jsonify({"status": "ok", "message": f"Location saved. Inside geofence: {fence_name}" if inside else "Location saved. Outside geofence"})
    else:
        fence_name = is_inside_geofence(float(lat), float(lng))
        if fence_name:
            return jsonify({"status": "ok", "message": f"Location saved. Inside geofence: {fence_name}"})
        else:
            return jsonify({"status": "ok", "message": "Location saved. Outside geofence"})

@app.route("/sos", methods=["POST"])
def sos():
    data = request.get_json(force=True)
    user = data.get("user", "")
    phone = data.get("phone", "")
    if not user or not phone:
        return jsonify({"status": "error", "message": "user/phone required"}), 400

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id FROM tourists WHERE name=?", (user,))
    row = c.fetchone()
    tid = row[0] if row else "UNKNOWN"

    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    c.execute(
        "INSERT INTO sos (tourist_id,phone,timestamp) VALUES (?,?,?)",
        (tid, phone, ts)
    )
    conn.commit()
    conn.close()
    return jsonify({"status": "ok", "message": "SOS logged"})

# ---------- Authority read APIs ----------
@app.route("/api/locations", methods=["GET"])
def api_locations():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    rows = c.execute("""
      SELECT COALESCE(t.name,'UNKNOWN') AS name, l.lat, l.lng, l.timestamp, COALESCE(t.phone,''), COALESCE(t.gmail,'')
      FROM locations l
      LEFT JOIN tourists t ON t.id = l.tourist_id
      ORDER BY l.id DESC
      LIMIT 200
    """).fetchall()
    conn.close()
    payload = [{"user": r[0], "lat": r[1], "lng": r[2], "time": r[3], "contact": r[4], "gmail": r[5]} for r in rows]
    payload.reverse()
    return jsonify(payload)

@app.route("/api/locations/latest", methods=["GET"])
def api_locations_latest():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    rows = c.execute("""
      WITH last_loc AS (
        SELECT tourist_id, MAX(id) AS max_id
        FROM locations
        GROUP BY tourist_id
      )
      SELECT COALESCE(t.name,'UNKNOWN') AS name, l.lat, l.lng, l.timestamp, COALESCE(t.phone,''), COALESCE(t.gmail,'')
      FROM last_loc j
      JOIN locations l ON l.id = j.max_id
      LEFT JOIN tourists t ON t.id = j.tourist_id
      ORDER BY l.timestamp ASC
    """).fetchall()
    conn.close()
    payload = []
    for r in rows:
        geofence = is_inside_geofence(r[1], r[2])
        payload.append({
            "user": r[0],
            "lat": r[1],
            "lng": r[2],
            "time": r[3],
            "contact": r[4],
            "gmail": r[5],
            "geofence": geofence
        })
    return jsonify(payload)

@app.route("/api/sos", methods=["GET"])
def api_sos_list():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    rows = c.execute("""
      SELECT COALESCE(t.name,'UNKNOWN') AS name, s.phone, s.timestamp, COALESCE(t.gmail,'')
      FROM sos s
      LEFT JOIN tourists t ON t.id = s.tourist_id
      ORDER BY s.id DESC
      LIMIT 100
    """).fetchall()
    conn.close()
    payload = [{"user": r[0], "phone": r[1], "time": r[2], "gmail": r[3]} for r in rows]
    return jsonify(payload)

# ---------- Authority action API (Dispatch) ----------
@app.route("/api/dispatch", methods=["POST"])
def api_dispatch():
    data = request.get_json(force=True)
    team = data.get("team", "")
    note = data.get("note", "")
    if not team:
        return jsonify({"status": "error", "message": "team required"}), 400

    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        "INSERT INTO dispatches (team,note,timestamp) VALUES (?,?,?)",
        (team, note, ts)
    )
    conn.commit()
    conn.close()
    return jsonify({"status": "ok", "message": "dispatched", "time": ts})

@app.route("/api/dispatches", methods=["GET"])
def api_dispatches():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    rows = c.execute(
        "SELECT team, note, timestamp FROM dispatches ORDER BY id DESC LIMIT 20"
    ).fetchall()
    conn.close()
    return jsonify([{"team": r[0], "note": r[1], "time": r[2]} for r in rows])

# ---------- New API to serve logged-in accounts ----------
@app.route("/api/logins", methods=["GET"])
def api_logins():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    rows = c.execute("SELECT id, name, age, phone, address, gmail, password, blockchain_hash, image FROM tourists").fetchall()
    conn.close()
    payload = [
        {"id": r[0], "name": r[1], "age": r[2], "phone": r[3], "address": r[4], "gmail": r[5], "password": r[6], "blockchain_hash": r[7], "image": r[8]}
        for r in rows
    ]
    return jsonify(payload)

@app.route("/send_police_email", methods=["POST"])
def send_police_email():
    data = request.get_json(force=True)
    subject = data.get("subject", "Alert")
    message = data.get("message", "")
    gmail_user = "yourgmail@gmail.com"
    gmail_password = "your_app_password"  # Use Gmail App Password
    recipient = "policecontrolroom@gmail.com"

    msg = MIMEText(message)
    msg['Subject'] = subject
    msg['From'] = gmail_user
    msg['To'] = recipient

    try:
        server = smtplib.SMTP_SSL('smtp.gmail.com', 465)
        server.login(gmail_user, gmail_password)
        server.sendmail(gmail_user, [recipient], msg.as_string())
        server.quit()
        return jsonify({"status": "ok", "message": "Email sent"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})

@app.route("/health")
def health():
    return jsonify({"status": "up"})

@app.route("/login", methods=["POST"])
def login():
    data = request.get_json(force=True)
    gmail = data.get("gmail")
    password = data.get("password")
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, name, age, phone, address, gmail, image FROM tourists WHERE gmail=? AND password=?", (gmail, password))
    row = c.fetchone()
    conn.close()
    if row:
        user = {
            "id": row[0],
            "name": row[1],
            "age": row[2],
            "phone": row[3],
            "address": row[4],
            "gmail": row[5],
            "image": row[6] if len(row) > 6 else ""
        }
        return jsonify({"status": "ok", "user": user})
    else:
        return jsonify({"status": "error"})

@app.route("/api/paths")
def api_paths():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    rows = c.execute(
        "SELECT tourist_id, lat, lng, timestamp FROM locations ORDER BY tourist_id, id ASC"
    ).fetchall()
    conn.close()
    paths = {}
    for tid, lat, lng, ts in rows:
        if tid not in paths:
            paths[tid] = []
        paths[tid].append({"lat": lat, "lng": lng, "timestamp": ts})
    return jsonify(paths)

@app.route("/update_profile", methods=["POST"])
def update_profile():
    data = request.get_json(force=True)
    tid = data.get("id")
    name = data.get("name")
    age = data.get("age")
    phone = data.get("phone")
    address = data.get("address")
    if not tid or not name or not age or not phone or not address:
        return jsonify({"status": "error", "message": "Missing fields"}), 400
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        "UPDATE tourists SET name=?, age=?, phone=?, address=? WHERE id=?",
        (name, int(age), phone, address, tid)
    )
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})

@app.route("/upload_profile_image", methods=["POST"])
def upload_profile_image():
    data = request.get_json(force=True)
    tid = data.get("id")
    image_data = data.get("image")
    print("Received image upload for:", tid)
    print("Image data starts with:", image_data[:30] if image_data else "None")
    if not tid or not image_data:
        return jsonify({"status": "error", "message": "Missing fields"}), 400
    try:
        header, encoded = image_data.split(",", 1)
        ext = "png" if "png" in header else "jpg"
        filename = f"profile_{tid}.{ext}"
        filepath = os.path.join(app.static_folder, filename)
        with open(filepath, "wb") as f:
            f.write(base64.b64decode(encoded))
        image_url = f"/static/{filename}"
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("UPDATE tourists SET image=? WHERE id=?", (image_url, tid))
        conn.commit()
        conn.close()
        print("Image saved to:", filepath)
        return jsonify({"status": "ok", "image_url": image_url})
    except Exception as e:
        print("Error uploading image:", e)
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/generate_efir", methods=["POST"])
def generate_efir():
    data = request.get_json(force=True)
    name = data.get("name")
    location = data.get("location")
    contact = data.get("contact")
    details = data.get("details", "")
    if not name or not location or not contact:
        return jsonify({"status": "error", "message": "Missing required fields"}), 400
    # Compose E-FIR content
    efir_text = f"""
    E-FIR for Missing Person

    Name: {name}
    Last Known Location: {location}
    Contact Number: {contact}
    Additional Details: {details}
    Time: {time.strftime('%Y-%m-%d %H:%M:%S')}
    """
    # Send to police control room (reuse send_police_email logic)
    gmail_user = "yourgmail@gmail.com"
    gmail_password = "your_app_password"
    recipient = "policecontrolroom@gmail.com"
    msg = MIMEText(efir_text)
    msg['Subject'] = f"E-FIR: Missing Person - {name}"
    msg['From'] = gmail_user
    msg['To'] = recipient
    try:
        server = smtplib.SMTP_SSL('smtp.gmail.com', 465)
        server.login(gmail_user, gmail_password)
        server.sendmail(gmail_user, [recipient], msg.as_string())
        server.quit()
        return jsonify({"status": "ok"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})

if __name__ == "__main__":
    app.run(debug=True)
