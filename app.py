"""
CloudVault - File Storage & Sharing App
AWS-hosted Flask Application
Covers: IaaS (EC2), PaaS (Elastic Beanstalk), DBaaS (RDS), Storage (S3), Security (IAM + Cognito)
"""

import os
import uuid
import boto3
from datetime import datetime
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from botocore.exceptions import ClientError

# ──────────────────────────────────────────────
# App Configuration
# ──────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-in-prod")

# database SQLite
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL",
    "sqlite:///cloudvault.db"
)

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# ── Storage as a Service: AWS S3 ──
S3_BUCKET        = os.environ.get("S3_BUCKET", "cloudvault-files")
S3_REGION        = os.environ.get("S3_REGION", "ap-south-1")   # Mumbai region
ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "gif", "txt", "docx", "xlsx", "zip", "mp4"}
MAX_FILE_SIZE_MB  = 100

db = SQLAlchemy(app)

# ── Security as a Service: AWS IAM credentials (via environment / IAM Role) ──
s3_client = boto3.client(
    "s3",
    region_name=S3_REGION,
    aws_access_key_id     = os.environ.get("AWS_ACCESS_KEY_ID"),
    aws_secret_access_key = os.environ.get("AWS_SECRET_ACCESS_KEY"),
)


# ──────────────────────────────────────────────
# Database Models  (DBaaS — RDS PostgreSQL)
# ──────────────────────────────────────────────
class User(db.Model):
    __tablename__ = "users"
    id            = db.Column(db.Integer, primary_key=True)
    username      = db.Column(db.String(80),  unique=True, nullable=False)
    email         = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)
    files         = db.relationship("File", backref="owner", lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class File(db.Model):
    __tablename__ = "files"
    id           = db.Column(db.Integer, primary_key=True)
    filename     = db.Column(db.String(256), nullable=False)       # original name
    s3_key       = db.Column(db.String(512), nullable=False)       # key in S3 bucket
    file_size    = db.Column(db.BigInteger, default=0)             # bytes
    mime_type    = db.Column(db.String(128))
    is_public    = db.Column(db.Boolean, default=False)
    share_token  = db.Column(db.String(64), unique=True)           # for shareable links
    uploaded_at  = db.Column(db.DateTime, default=datetime.utcnow)
    user_id      = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    def size_display(self):
        """Return human-readable file size."""
        kb = self.file_size / 1024
        if kb < 1024:
            return f"{kb:.1f} KB"
        return f"{kb / 1024:.1f} MB"


# ──────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────
def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def upload_to_s3(file_obj, s3_key, mime_type):
    """Upload a file object to AWS S3 (Storage as a Service)."""
    try:
        s3_client.upload_fileobj(
            file_obj,
            S3_BUCKET,
            s3_key,
            ExtraArgs={"ContentType": mime_type}
        )
        return True
    except ClientError as e:
        app.logger.error(f"S3 upload error: {e}")
        return False


def generate_presigned_url(s3_key, expiration=3600):
    """Generate a pre-signed URL for temporary file access (Security as a Service)."""
    try:
        url = s3_client.generate_presigned_url(
            "get_object",
            Params={"Bucket": S3_BUCKET, "Key": s3_key},
            ExpiresIn=expiration
        )
        return url
    except ClientError:
        return None


def delete_from_s3(s3_key):
    """Delete a file from S3."""
    try:
        s3_client.delete_object(Bucket=S3_BUCKET, Key=s3_key)
        return True
    except ClientError:
        return False


# ──────────────────────────────────────────────
# Routes — Auth
# ──────────────────────────────────────────────
@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email    = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        if not username or not email or not password:
            flash("All fields are required.", "danger")
            return render_template("register.html")

        if User.query.filter_by(email=email).first():
            flash("Email already registered.", "danger")
            return render_template("register.html")

        if User.query.filter_by(username=username).first():
            flash("Username already taken.", "danger")
            return render_template("register.html")

        user = User(username=username, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        session["user_id"]  = user.id
        session["username"] = user.username
        flash("Account created successfully!", "success")
        return redirect(url_for("dashboard"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email    = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            session["user_id"]  = user.id
            session["username"] = user.username
            flash("Welcome back!", "success")
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "danger")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


# ──────────────────────────────────────────────
# Routes — Dashboard & Files
# ──────────────────────────────────────────────
@app.route("/dashboard")
@login_required
def dashboard():
    user  = User.query.get(session["user_id"])
    files = File.query.filter_by(user_id=user.id).order_by(File.uploaded_at.desc()).all()
    total_bytes = sum(f.file_size for f in files)
    return render_template("dashboard.html", user=user, files=files, total_bytes=total_bytes)


@app.route("/upload", methods=["POST"])
@login_required
def upload():
    if "file" not in request.files:
        flash("No file selected.", "danger")
        return redirect(url_for("dashboard"))

    file = request.files["file"]
    if file.filename == "":
        flash("No file selected.", "danger")
        return redirect(url_for("dashboard"))

    if not allowed_file(file.filename):
        flash(f"File type not allowed. Permitted: {', '.join(ALLOWED_EXTENSIONS)}", "danger")
        return redirect(url_for("dashboard"))

    # Check file size
    file.seek(0, 2)
    size_bytes = file.tell()
    file.seek(0)
    if size_bytes > MAX_FILE_SIZE_MB * 1024 * 1024:
        flash(f"File too large. Max size: {MAX_FILE_SIZE_MB} MB", "danger")
        return redirect(url_for("dashboard"))

    original_name = secure_filename(file.filename)
    ext    = original_name.rsplit(".", 1)[1].lower()
    s3_key = f"users/{session['user_id']}/{uuid.uuid4().hex}.{ext}"
    mime   = file.content_type or "application/octet-stream"

    # Upload to S3 (Storage as a Service)
    if not upload_to_s3(file, s3_key, mime):
        flash("Upload failed. Please try again.", "danger")
        return redirect(url_for("dashboard"))

    # Save metadata to RDS (DBaaS)
    is_public = request.form.get("is_public") == "on"
    new_file  = File(
        filename    = original_name,
        s3_key      = s3_key,
        file_size   = size_bytes,
        mime_type   = mime,
        is_public   = is_public,
        share_token = uuid.uuid4().hex if is_public else None,
        user_id     = session["user_id"]
    )
    db.session.add(new_file)
    db.session.commit()

    flash(f"'{original_name}' uploaded successfully!", "success")
    return redirect(url_for("dashboard"))


@app.route("/download/<int:file_id>")
@login_required
def download(file_id):
    file = File.query.get_or_404(file_id)
    if file.user_id != session["user_id"]:
        flash("Access denied.", "danger")
        return redirect(url_for("dashboard"))

    # Generate pre-signed URL for secure S3 access (Security as a Service)
    url = generate_presigned_url(file.s3_key)
    if not url:
        flash("Could not generate download link.", "danger")
        return redirect(url_for("dashboard"))

    return redirect(url)


@app.route("/share/<string:token>")
def shared_file(token):
    """Public shareable file link."""
    file = File.query.filter_by(share_token=token, is_public=True).first_or_404()
    url  = generate_presigned_url(file.s3_key)
    return render_template("shared.html", file=file, download_url=url)


@app.route("/toggle_share/<int:file_id>", methods=["POST"])
@login_required
def toggle_share(file_id):
    file = File.query.get_or_404(file_id)
    if file.user_id != session["user_id"]:
        return jsonify({"error": "Access denied"}), 403

    file.is_public   = not file.is_public
    file.share_token = uuid.uuid4().hex if file.is_public else None
    db.session.commit()

    return jsonify({
        "is_public":   file.is_public,
        "share_token": file.share_token,
        "share_url":   url_for("shared_file", token=file.share_token, _external=True) if file.is_public else None
    })


@app.route("/delete/<int:file_id>", methods=["POST"])
@login_required
def delete_file(file_id):
    file = File.query.get_or_404(file_id)
    if file.user_id != session["user_id"]:
        flash("Access denied.", "danger")
        return redirect(url_for("dashboard"))

    delete_from_s3(file.s3_key)
    db.session.delete(file)
    db.session.commit()

    flash(f"'{file.filename}' deleted.", "info")
    return redirect(url_for("dashboard"))


# ──────────────────────────────────────────────
# Health Check (used by Elastic Beanstalk / ALB)
# ──────────────────────────────────────────────
@app.route("/health")
def health():
    return jsonify({"status": "healthy", "service": "CloudVault"}), 200


# ──────────────────────────────────────────────
# Init DB & Run
# ──────────────────────────────────────────────
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=False, host="0.0.0.0", port=5000)
