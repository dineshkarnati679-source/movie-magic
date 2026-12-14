import os, re, uuid, json, sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash

try:
    import boto3
    from boto3.dynamodb.conditions import Key
except ImportError:
    boto3 = None

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "change-this-development-secret")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

IST = ZoneInfo("Asia/Kolkata")
USE_DYNAMODB = os.getenv("USE_DYNAMODB", "false").lower() == "true"
AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
USERS_TABLE = os.getenv("USERS_TABLE", "MovieMagicUsers")
MOVIES_TABLE = os.getenv("MOVIES_TABLE", "MovieMagicMovies")
BOOKINGS_TABLE = os.getenv("BOOKINGS_TABLE", "MovieMagicBookings")
SNS_TOPIC_ARN = os.getenv("SNS_TOPIC_ARN", "")

INDIAN_CITIES = sorted(set("""Agartala Agra Ahmedabad Aizawl Ajmer Akola Aligarh Allahabad Amravati Amritsar Anand Asansol Aurangabad Bengaluru Belagavi Berhampur Bhilai Bhopal Bhubaneswar Bikaner Bilaspur Bokaro Chandigarh Chennai Coimbatore Cuttack Dehradun Delhi Dhanbad Dharamshala Dibrugarh Durgapur Erode Faridabad Gandhinagar Gangtok Gaya Ghaziabad Gorakhpur Greater Noida Guntur Gurugram Guwahati Gwalior Hubballi Hyderabad Imphal Indore Jabalpur Jaipur Jalandhar Jammu Jamnagar Jamshedpur Jhansi Jodhpur Kadapa Kakinada Kannur Kanpur Karimnagar Karnal Kochi Kolhapur Kolkata Kollam Kota Kozhikode Kurnool Lucknow Ludhiana Madurai Mangaluru Meerut Mumbai Mysuru Nagpur Nanded Nashik Nellore Noida Palakkad Panaji Patna Prayagraj Puducherry Pune Raipur Rajahmundry Rajkot Ranchi Rourkela Salem Sangli Shillong Shimla Siliguri Solapur Srinagar Surat Thane Thanjavur Thiruvananthapuram Thrissur Tiruchirappalli Tirupati Tiruppur Udaipur Ujjain Vadodara Varanasi Vellore Vijayawada Visakhapatnam Warangal""".split()))

GENRES = ["Action", "Comedy", "Drama", "Thriller", "Romance", "Sci-Fi", "Animation"]

SAMPLE_MOVIES = [
    {"movie_id":"IN001","title":"RRR","genre":"Action","language":"Telugu","industry":"Indian","description":"Indian action drama directed by S. S. Rajamouli.","poster":"https://placehold.co/400x600/111827/ffffff?text=RRR","city":"Hyderabad","theatre":"PVR INOX (sample listing)","showtimes":["10:30 AM","2:15 PM","6:45 PM"],"price":180},
    {"movie_id":"IN002","title":"Jawan","genre":"Action","language":"Hindi","industry":"Indian","description":"Hindi-language action thriller.","poster":"https://placehold.co/400x600/1f2937/ffffff?text=Jawan","city":"Mumbai","theatre":"PVR INOX (sample listing)","showtimes":["11:00 AM","3:30 PM","8:00 PM"],"price":220},
    {"movie_id":"IN003","title":"Kalki 2898 AD","genre":"Sci-Fi","language":"Telugu","industry":"Indian","description":"Indian science-fiction action film.","poster":"https://placehold.co/400x600/374151/ffffff?text=Kalki+2898+AD","city":"Hyderabad","theatre":"AMB Cinemas (sample listing)","showtimes":["9:45 AM","1:00 PM","7:15 PM"],"price":200},
    {"movie_id":"IN004","title":"Pushpa 2: The Rule","genre":"Action","language":"Telugu","industry":"Indian","description":"Indian action drama.","poster":"https://placehold.co/400x600/0f172a/ffffff?text=Pushpa+2","city":"Vijayawada","theatre":"INOX (sample listing)","showtimes":["10:00 AM","4:00 PM","9:00 PM"],"price":180},
    {"movie_id":"IN005","title":"Dangal","genre":"Drama","language":"Hindi","industry":"Indian","description":"Indian sports drama.","poster":"https://placehold.co/400x600/292524/ffffff?text=Dangal","city":"Delhi","theatre":"PVR (sample listing)","showtimes":["10:15 AM","2:45 PM","6:30 PM"],"price":160},
    {"movie_id":"IN006","title":"Baahubali 2: The Conclusion","genre":"Action","language":"Telugu","industry":"Indian","description":"Indian epic action film.","poster":"https://placehold.co/400x600/172554/ffffff?text=Baahubali+2","city":"Chennai","theatre":"Cinepolis (sample listing)","showtimes":["11:30 AM","3:15 PM","8:15 PM"],"price":190},
    {"movie_id":"HW001","title":"Avengers: Endgame","genre":"Action","language":"English","industry":"Hollywood","description":"Marvel superhero ensemble film.","poster":"https://placehold.co/400x600/172554/ffffff?text=Avengers+Endgame","city":"Hyderabad","theatre":"PVR INOX (sample listing)","showtimes":["10:00 AM","2:00 PM","7:00 PM"],"price":250},
    {"movie_id":"HW002","title":"Avatar: The Way of Water","genre":"Sci-Fi","language":"English","industry":"Hollywood","description":"Science-fiction adventure film.","poster":"https://placehold.co/400x600/0c4a6e/ffffff?text=Avatar+2","city":"Bengaluru","theatre":"Cinepolis (sample listing)","showtimes":["11:00 AM","3:00 PM","8:00 PM"],"price":280},
    {"movie_id":"HW003","title":"Spider-Man: No Way Home","genre":"Action","language":"English","industry":"Hollywood","description":"Superhero action film.","poster":"https://placehold.co/400x600/7f1d1d/ffffff?text=Spider-Man","city":"Mumbai","theatre":"PVR INOX (sample listing)","showtimes":["9:30 AM","1:30 PM","6:30 PM"],"price":240},
    {"movie_id":"HW004","title":"Oppenheimer","genre":"Drama","language":"English","industry":"Hollywood","description":"Historical thriller directed by Christopher Nolan.","poster":"https://placehold.co/400x600/292524/ffffff?text=Oppenheimer","city":"Pune","theatre":"INOX (sample listing)","showtimes":["10:30 AM","4:30 PM","9:00 PM"],"price":260},
    {"movie_id":"HW005","title":"Inside Out 2","genre":"Animation","language":"English","industry":"Hollywood","description":"Animated comedy-drama film.","poster":"https://placehold.co/400x600/1e3a8a/ffffff?text=Inside+Out+2","city":"Chennai","theatre":"PVR (sample listing)","showtimes":["10:00 AM","1:00 PM","5:00 PM"],"price":200},
    {"movie_id":"HW006","title":"The Batman","genre":"Action","language":"English","industry":"Hollywood","description":"Superhero crime thriller.","poster":"https://placehold.co/400x600/111827/ffffff?text=The+Batman","city":"Kolkata","theatre":"Cinepolis (sample listing)","showtimes":["11:00 AM","3:30 PM","8:30 PM"],"price":230}
]

# Directory examples only. These are not a complete or live feed of every cinema.
THEATRE_DIRECTORY = {
    "Hyderabad": ["Prasads Multiplex", "AMB Cinemas", "PVR INOX", "Asian Cinemas", "Cinepolis", "Sudarshan 35mm"],
    "Bengaluru": ["PVR INOX", "Cinepolis", "Miraj Cinemas", "INOX"],
    "Chennai": ["PVR INOX", "AGS Cinemas", "SPI Cinemas", "Luxe Cinemas", "Rohini Silver Screens"],
    "Mumbai": ["PVR INOX", "Cinepolis", "Maison PVR", "Metro INOX"],
    "Delhi": ["PVR INOX", "Cinepolis", "Movie Time", "INOX"],
    "Kolkata": ["PVR INOX", "INOX", "Cinepolis", "Miraj Cinemas"],
    "Pune": ["PVR INOX", "Cinepolis", "City Pride", "INOX"],
    "Vijayawada": ["PVR INOX", "INOX", "Cinepolis", "Capital Cinemas"],
    "Visakhapatnam": ["INOX", "PVR INOX", "Sri Venkateswara Theatre"]
}


def db_conn():
    conn = sqlite3.connect("movie_magic.db")
    conn.row_factory = sqlite3.Row
    return conn

def init_sqlite():
    with db_conn() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
            phone TEXT NOT NULL, password_hash TEXT NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS movies (
            movie_id TEXT PRIMARY KEY, data TEXT NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS bookings (
            booking_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, movie_id TEXT NOT NULL,
            movie_title TEXT NOT NULL, city TEXT NOT NULL, theatre TEXT NOT NULL,
            show_date TEXT NOT NULL, show_time TEXT NOT NULL, seats TEXT NOT NULL,
            total_price INTEGER NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL)""")
        for movie in SAMPLE_MOVIES:
            con.execute("INSERT OR REPLACE INTO movies VALUES (?,?)", (movie["movie_id"], json.dumps(movie)))

def dynamodb_resource():
    if not boto3:
        raise RuntimeError("Install boto3: pip install boto3")
    return boto3.resource("dynamodb", region_name=AWS_REGION)

def ensure_dynamodb_tables():
    """Create tables for a student/demo account. In production, manage tables using IaC."""
    dynamodb = dynamodb_resource()
    existing = dynamodb.meta.client.list_tables()["TableNames"]
    definitions = [
        (USERS_TABLE, [{"AttributeName":"user_id","KeyType":"HASH"}], [{"AttributeName":"user_id","AttributeType":"S"}]),
        (MOVIES_TABLE, [{"AttributeName":"movie_id","KeyType":"HASH"}], [{"AttributeName":"movie_id","AttributeType":"S"}]),
        (BOOKINGS_TABLE, [{"AttributeName":"booking_id","KeyType":"HASH"}], [{"AttributeName":"booking_id","AttributeType":"S"}])
    ]
    for name, keys, attrs in definitions:
        if name not in existing:
            dynamodb.create_table(TableName=name, KeySchema=keys, AttributeDefinitions=attrs, BillingMode="PAY_PER_REQUEST").wait_until_exists()
    movies = dynamodb.Table(MOVIES_TABLE)
    for movie in SAMPLE_MOVIES:
        movies.put_item(Item=movie)

def get_movies(city="", genre="", industry=""):
    if USE_DYNAMODB:
        items = dynamodb_resource().Table(MOVIES_TABLE).scan().get("Items", [])
    else:
        with db_conn() as con:
            items = [json.loads(r["data"]) for r in con.execute("SELECT data FROM movies")]
    if city:
        items = [m for m in items if m.get("city") == city]
    if genre:
        items = [m for m in items if m.get("genre") == genre]
    if industry:
        items = [m for m in items if m.get("industry") == industry]
    return items

def get_movie(movie_id):
    if USE_DYNAMODB:
        return dynamodb_resource().Table(MOVIES_TABLE).get_item(Key={"movie_id":movie_id}).get("Item")
    with db_conn() as con:
        row = con.execute("SELECT data FROM movies WHERE movie_id=?", (movie_id,)).fetchone()
    return json.loads(row["data"]) if row else None

def create_user(name, email, phone, password):
    user_id = str(uuid.uuid4())
    item = {"user_id":user_id,"name":name,"email":email,"phone":phone,"password_hash":generate_password_hash(password)}
    if USE_DYNAMODB:
        dynamodb_resource().Table(USERS_TABLE).put_item(Item=item, ConditionExpression="attribute_not_exists(email)")
    else:
        with db_conn() as con:
            con.execute("INSERT INTO users VALUES (?,?,?,?,?)", (user_id,name,email,phone,item["password_hash"]))
    return item

def find_user(email):
    if USE_DYNAMODB:
        result = dynamodb_resource().Table(USERS_TABLE).scan(
            FilterExpression="#em = :email",
            ExpressionAttributeNames={"#em":"email"},
            ExpressionAttributeValues={":email":email}
        )
        items = result.get("Items", [])
        return items[0] if items else None
    with db_conn() as con:
        row = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    return dict(row) if row else None

def save_booking(booking):
    if USE_DYNAMODB:
        # Conditional put prevents reusing the same booking ID. Seat-level concurrency
        # should be strengthened with a transaction/seat inventory table for production.
        dynamodb_resource().Table(BOOKINGS_TABLE).put_item(
            Item=booking, ConditionExpression="attribute_not_exists(booking_id)"
        )
    else:
        with db_conn() as con:
            con.execute("""INSERT INTO bookings VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (booking["booking_id"],booking["user_id"],booking["movie_id"],booking["movie_title"],
                 booking["city"],booking["theatre"],booking["show_date"],booking["show_time"],
                 json.dumps(booking["seats"]),booking["total_price"],booking["status"],booking["created_at"]))

def user_bookings(user_id):
    if USE_DYNAMODB:
        result = dynamodb_resource().Table(BOOKINGS_TABLE).scan(
            FilterExpression="user_id = :uid",
            ExpressionAttributeValues={":uid":user_id}
        )
        return sorted(result.get("Items", []), key=lambda x:x.get("created_at",""), reverse=True)
    with db_conn() as con:
        rows = con.execute("SELECT * FROM bookings WHERE user_id=? ORDER BY created_at DESC", (user_id,)).fetchall()
    result = []
    for row in rows:
        item = dict(row); item["seats"] = json.loads(item["seats"]); result.append(item)
    return result

def send_confirmation(booking, email):
    if not SNS_TOPIC_ARN:
        app.logger.info("SNS_TOPIC_ARN not configured; skipping SNS email.")
        return
    if not USE_DYNAMODB:
        app.logger.warning("SNS configured but USE_DYNAMODB is false; SNS publish still attempted.")
    client = boto3.client("sns", region_name=AWS_REGION)
    message = (
        f"Movie Magic booking confirmed!\\nBooking ID: {booking['booking_id']}\\n"
        f"Movie: {booking['movie_title']}\\nCity: {booking['city']}\\n"
        f"Theatre: {booking['theatre']}\\nDate: {booking['show_date']}\\n"
        f"Show: {booking['show_time']}\\nSeats: {', '.join(booking['seats'])}\\n"
        f"Total: ₹{booking['total_price']}"
    )
    client.publish(TopicArn=SNS_TOPIC_ARN, Subject="Movie Magic – Booking Confirmation", Message=message)

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

@app.context_processor
def inject_globals():
    return {"indian_cities":INDIAN_CITIES, "genres":GENRES, "current_year":datetime.now(IST).year}

@app.route("/")
def index():
    city = request.args.get("city","")
    genre = request.args.get("genre","")
    industry = request.args.get("industry","")
    q = request.args.get("q","").strip().lower()
    movies = get_movies(city, genre, industry)
    if q:
        movies = [m for m in movies if q in m.get("title","").lower()]
    return render_template("index.html", movies=movies, selected_city=city, selected_genre=genre, selected_industry=industry, q=q)

@app.route("/theatres")
def theatres():
    city = request.args.get("city", "Hyderabad")
    names = THEATRE_DIRECTORY.get(city, ["PVR INOX", "INOX", "Cinepolis", "Miraj Cinemas"])
    return render_template("theatres.html", selected_city=city, theatre_names=names)

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name","").strip()
        email = request.form.get("email","").strip().lower()
        phone = request.form.get("phone","").strip().replace(" ","")
        password = request.form.get("password","")
        if not name or not email or len(password) < 8:
            flash("Enter your name and email, and use a password with at least 8 characters.", "danger")
        elif not re.fullmatch(r"(?:\+91)?[6-9]\d{9}", phone):
            flash("Enter a valid Indian mobile number, e.g. +919876543210.", "danger")
        elif find_user(email):
            flash("This email is already registered. Please log in.", "warning")
        else:
            try:
                user = create_user(name,email,phone,password)
                session["user_id"] = user["user_id"]; session["user_name"] = name
                flash("Account created successfully!", "success")
                return redirect(url_for("index"))
            except Exception as exc:
                app.logger.exception(exc); flash("Could not create account. Check database configuration.", "danger")
    return render_template("register.html")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        user = find_user(request.form.get("email","").strip().lower())
        if user and check_password_hash(user["password_hash"], request.form.get("password","")):
            session["user_id"] = user["user_id"]; session["user_name"] = user["name"]
            flash("Welcome back!", "success")
            return redirect(url_for("index"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear(); flash("You have been logged out.", "info")
    return redirect(url_for("index"))

@app.route("/movie/<movie_id>")
def movie_detail(movie_id):
    movie = get_movie(movie_id)
    if not movie: return "Movie not found", 404
    return render_template("movie.html", movie=movie)

@app.route("/book/<movie_id>", methods=["GET","POST"])
@login_required
def book(movie_id):
    movie = get_movie(movie_id)
    if not movie: return "Movie not found", 404
    if request.method == "POST":
        city = request.form.get("city", movie["city"])
        show_date = request.form.get("show_date","")
        show_time = request.form.get("show_time","")
        seats = sorted(set(request.form.getlist("seats")))
        valid_seats = {f"{row}{num}" for row in "ABCDEFGH" for num in range(1,11)}
        if city not in INDIAN_CITIES or show_time not in movie["showtimes"] or not seats or not set(seats).issubset(valid_seats):
            flash("Please choose a valid city, showtime and seats.", "danger")
            return redirect(url_for("book", movie_id=movie_id))
        try:
            datetime.strptime(show_date,"%Y-%m-%d")
            if show_date < datetime.now(IST).date().isoformat():
                raise ValueError()
        except ValueError:
            flash("Choose a valid date (today or a future date).", "danger")
            return redirect(url_for("book", movie_id=movie_id))
        booking = {
            "booking_id":"MM-"+uuid.uuid4().hex[:10].upper(),
            "user_id":session["user_id"], "movie_id":movie_id, "movie_title":movie["title"],
            "city":city, "theatre":movie["theatre"], "show_date":show_date, "show_time":show_time,
            "seats":seats, "total_price":int(movie["price"])*len(seats),
            "status":"CONFIRMED", "created_at":datetime.now(IST).isoformat()
        }
        try:
            save_booking(booking)
            user = find_user_by_id(session["user_id"])
            if user: send_confirmation(booking,user["email"])
            session["last_booking"] = booking
            return redirect(url_for("confirmation"))
        except Exception as exc:
            app.logger.exception(exc); flash("Booking could not be saved. Please check the database setup.", "danger")
    return render_template("book.html", movie=movie)

def find_user_by_id(user_id):
    if USE_DYNAMODB:
        result = dynamodb_resource().Table(USERS_TABLE).get_item(Key={"user_id":user_id})
        return result.get("Item")
    with db_conn() as con:
        row = con.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone()
    return dict(row) if row else None

@app.route("/confirmation")
@login_required
def confirmation():
    booking = session.get("last_booking")
    if not booking: return redirect(url_for("history"))
    return render_template("confirmation.html", booking=booking)

@app.route("/history")
@login_required
def history():
    return render_template("history.html", bookings=user_bookings(session["user_id"]))

@app.route("/health")
def health():
    return {"status":"ok","application":"Movie Magic","timezone":"Asia/Kolkata"}

@app.cli.command("init-db")
def init_db_command():
    if USE_DYNAMODB:
        ensure_dynamodb_tables()
        print("DynamoDB tables checked and sample movies inserted.")
    else:
        init_sqlite()
        print("Local SQLite database initialized.")

if __name__ == "__main__":
    if not USE_DYNAMODB: init_sqlite()
    app.run(host="0.0.0.0", port=int(os.getenv("PORT","5000")), debug=os.getenv("FLASK_DEBUG","false").lower()=="true")
