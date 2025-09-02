from flask import Flask, request, send_from_directory, jsonify
import os
import uuid
import time
import threading
from dotenv import load_dotenv

# Carrega variáveis do .env
load_dotenv()

API_TOKEN = os.getenv("API_TOKEN", "default_token")
BASE_URL = os.getenv("BASE_URL", "http://localhost:5000")

app = Flask(__name__)

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

FILE_TTL = 3600  # 1 hora

def cleanup_files():
    """Remove arquivos antigos"""
    while True:
        now = time.time()
        for filename in os.listdir(UPLOAD_FOLDER):
            filepath = os.path.join(UPLOAD_FOLDER, filename)
            if os.path.isfile(filepath):
                if now - os.path.getctime(filepath) > FILE_TTL:
                    os.remove(filepath)
                    print(f"[CLEANUP] Removido: {filepath}")
        time.sleep(60)

threading.Thread(target=cleanup_files, daemon=True).start()

@app.route("/upload", methods=["POST"])
def upload_file():
    # Valida token no header
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer ") or auth.split(" ")[1] != API_TOKEN:
        return jsonify({"error": "Não autorizado"}), 401

    if "file" not in request.files:
        return jsonify({"error": "Nenhum arquivo enviado"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "Nome de arquivo vazio"}), 400

    # Nome único
    filename = f"{uuid.uuid4().hex}_{file.filename}"
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    file.save(filepath)

    # Usa BASE_URL do .env
    file_url = f"{BASE_URL}/files/{filename}"

    return jsonify({"mediaUrl": file_url})

@app.route("/files/<path:filename>")
def get_file(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
