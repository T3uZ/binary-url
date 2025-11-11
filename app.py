from flask import Flask, request, send_from_directory, jsonify
import os
import uuid
import time
import threading
import logging
from dotenv import load_dotenv

# Configuração de logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

# Carrega variáveis do .env
load_dotenv()
API_TOKEN = os.getenv("API_TOKEN", "default_token")
BASE_URL = os.getenv("BASE_URL", "http://localhost:5000")

app = Flask(__name__)

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

FILE_TTL = int(os.getenv("FILE_TTL", "86400"))  # segundos, padrão 24 horas

def cleanup_files():
    """Remove arquivos antigos"""
    while True:
        now = time.time()
        for filename in os.listdir(UPLOAD_FOLDER):
            filepath = os.path.join(UPLOAD_FOLDER, filename)
            if os.path.isfile(filepath):
                if now - os.path.getctime(filepath) > FILE_TTL:
                    try:
                        os.remove(filepath)
                        logging.info(f"[CLEANUP] Removido: {filepath}")
                    except Exception as e:
                        logging.error(f"[CLEANUP] Erro ao remover {filepath}: {e}")
        time.sleep(60)

threading.Thread(target=cleanup_files, daemon=True).start()

@app.route("/upload", methods=["POST"])
def upload_file():
    logging.info(f"[UPLOAD] Nova requisição de upload de {request.remote_addr}")
    
    # Valida token no header
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer ") or auth.split(" ")[1] != API_TOKEN:
        logging.warning(f"[UPLOAD] Não autorizado de {request.remote_addr}")
        return jsonify({"error": "Não autorizado"}), 401

    if "file" not in request.files:
        logging.warning(f"[UPLOAD] Nenhum arquivo enviado por {request.remote_addr}")
        return jsonify({"error": "Nenhum arquivo enviado"}), 400

    file = request.files["file"]
    if file.filename == "":
        logging.warning(f"[UPLOAD] Arquivo com nome vazio enviado por {request.remote_addr}")
        return jsonify({"error": "Nome de arquivo vazio"}), 400

    # Nome único
    filename = f"{uuid.uuid4().hex}_{file.filename}"
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    try:
        file.save(filepath)
        logging.info(f"[UPLOAD] Arquivo salvo: {filepath}")
    except Exception as e:
        logging.error(f"[UPLOAD] Erro ao salvar arquivo: {e}")
        return jsonify({"error": "Erro ao salvar arquivo"}), 500

    # Usa BASE_URL do .env
    file_url = f"{BASE_URL}/files/{filename}"
    logging.info(f"[UPLOAD] URL gerada: {file_url}")

    return jsonify({"mediaUrl": file_url})

@app.route("/files/<path:filename>")
def get_file(filename):
    logging.info(f"[DOWNLOAD] Arquivo solicitado: {filename} de {request.remote_addr}")
    return send_from_directory(UPLOAD_FOLDER, filename)

if __name__ == "__main__":
    logging.info("[START] Servidor iniciado")
    app.run(debug=True, host="0.0.0.0", port=5000)
