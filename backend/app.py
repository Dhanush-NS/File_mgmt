from flask import Flask, request, jsonify, send_from_directory, send_file
import mysql.connector
from mysql.connector import IntegrityError
import jwt, datetime
from database import db_connector
from werkzeug.security import generate_password_hash, check_password_hash
import secrets
import os
from functools import wraps
from werkzeug.utils import secure_filename

app = Flask(__name__)

SECRET_KEY = secrets.token_hex(32)
print(f"Secret key: {SECRET_KEY}")

# Folder to save uploaded files
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Allowed extensions for file upload
ALLOWED_EXTENSIONS = {'txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif', 'doc', 'docx', 'xls', 'xlsx'}

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ---------------- TOKEN CHECK ----------------
def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        if "Authorization" in request.headers:
            auth_header = request.headers["Authorization"]
            if auth_header.startswith("Bearer "):
                token = auth_header.split(" ")[1]

        if not token:
            return jsonify({"error": "Token is missing"}), 401

        try:
            decoded = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
            request.user = decoded["username"]
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Token expired"}), 401
        except jwt.InvalidTokenError:
            return jsonify({"error": "Invalid token"}), 401

        return f(*args, **kwargs)
    return decorated


# ---------------- AUTH ----------------
@app.route("/signup", methods=["POST"])
def signup():
    data = request.get_json()
    username = data.get("username")
    raw_password = data.get("password")
    password = generate_password_hash(raw_password)

    try:
        conn = db_connector()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO user (user_name, password) VALUES (%s, %s)", (username, password))
        conn.commit()
        return jsonify({"message": "User registered successfully"})
    except mysql.connector.IntegrityError:
        return jsonify({"error": "User already exists"}), 409
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()


@app.route("/login", methods=["POST"])
def login():
    data = request.json
    username = data.get("username")
    password = data.get("password")

    try:
        conn = db_connector()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM user WHERE user_name=%s", (username,))
        user = cursor.fetchone()

        if user and check_password_hash(user["password"], password):
            token = jwt.encode(
                {"username": username, "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=2)},
                SECRET_KEY,
                algorithm="HS256"
            )
            return jsonify({"token": token})
        else:
            return jsonify({"error": "Invalid username or password"}), 401
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()


# ---------------- FILES ----------------
@app.route("/upload_file", methods=["POST"])
@token_required
def upload_file():
    if "files" not in request.files:
        return jsonify({"error": "No file part"}), 400
    
    files = request.files.getlist("files")
    if not files or all(file.filename == '' for file in files):
        return jsonify({"error": "No files selected"}), 400
    
    saved_files = []
    for file in files:
        if file and file.filename:
            # Secure filename to prevent directory traversal attacks
            filename = secure_filename(file.filename)
            
            # Handle duplicate filenames by adding a counter
            original_filename = filename
            counter = 1
            while os.path.exists(os.path.join(UPLOAD_FOLDER, filename)):
                name, ext = os.path.splitext(original_filename)
                filename = f"{name}_{counter}{ext}"
                counter += 1
            
            file_path = os.path.join(UPLOAD_FOLDER, filename)
            file.save(file_path)
            saved_files.append(filename)
    
    return jsonify({
        "message": f"{len(saved_files)} file(s) uploaded successfully",
        "uploaded_files": saved_files
    }), 201


@app.route("/read_file/<path:filename>")
def read_file(filename):
    """Download file endpoint - no authentication required for direct downloads"""
    try:
        # Security check to prevent directory traversal
        safe_filename = secure_filename(filename)
        file_path = os.path.join(UPLOAD_FOLDER, safe_filename)
        
        # Check if file exists
        if not os.path.exists(file_path):
            return jsonify({"error": "File not found"}), 404
        
        return send_from_directory(
            UPLOAD_FOLDER,
            safe_filename,
            as_attachment=True,
            download_name=safe_filename
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/download_file/<path:filename>", methods=["GET"])
@token_required
def download_file_authenticated(filename):
    """Alternative authenticated download endpoint for API access"""
    try:
        safe_filename = secure_filename(filename)
        file_path = os.path.join(UPLOAD_FOLDER, safe_filename)
        
        if not os.path.exists(file_path):
            return jsonify({"error": "File not found"}), 404
        
        return send_from_directory(
            UPLOAD_FOLDER,
            safe_filename,
            as_attachment=True,
            download_name=safe_filename
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/list_files", methods=["GET"])
# @token_required
def list_files()
    try:
        files = []
        for filename in os.listdir(UPLOAD_FOLDER):
            file_path = os.path.join(UPLOAD_FOLDER, filename)
            if os.path.isfile(file_path):
                file_info = {
                    "filename": filename,
                    "size": os.path.getsize(file_path),
                    "modified": datetime.datetime.fromtimestamp(os.path.getmtime(file_path)).isoformat()
                }
                files.append(file_info)
        
        return jsonify({"uploaded_files": files})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/delete_file/<path:filename>", methods=["DELETE"])
@token_required
def delete_file(filename):
    """Delete a file"""
    try:
        # URL decode the filename
        import urllib.parse
        decoded_filename = urllib.parse.unquote(filename)
        safe_filename = secure_filename(decoded_filename)
        file_path = os.path.join(UPLOAD_FOLDER, safe_filename)
        
        if not os.path.exists(file_path):
            return jsonify({"error": "File not found"}), 404
        
        os.remove(file_path)
        return jsonify({"message": f"File '{safe_filename}' deleted successfully"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True, port=2300)