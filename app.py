from flask import Flask, request, send_from_directory, jsonify
import os
import uuid
import time
import threading
import logging
import subprocess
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
    """Remove arquivos antigos periodicamente"""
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
        time.sleep(300)

threading.Thread(target=cleanup_files, daemon=True).start()


def convert_pdf_to_standard(input_path, output_path):
    """
    Converte e padroniza o PDF para formato 1.7 usando Ghostscript.
    Remove metadados e aplica compressão leve.
    """
    try:
        cmd = [
            "gs",
            "-sDEVICE=pdfwrite",
            "-dCompatibilityLevel=1.7",
            "-dPDFSETTINGS=/printer",
            "-dNumRenderingThreads=4",
            "-dNOPAUSE",
            "-dQUIET",
            "-dBATCH",
            f"-sOutputFile={output_path}",
            input_path
        ]
        subprocess.run(cmd, check=True)
        logging.info(f"[CONVERT] PDF convertido para padrão 1.7: {output_path}")
        return True
    except subprocess.CalledProcessError as e:
        logging.error(f"[CONVERT] Falha na conversão do PDF: {e}")
        return False


@app.route("/upload", methods=["POST"])
def upload_file():
    logging.info(f"[UPLOAD] Nova requisição de upload de {request.remote_addr}")
    
    # Valida token
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer ") or auth.split(" ")[1] != API_TOKEN:
        logging.warning(f"[UPLOAD] Não autorizado de {request.remote_addr}")
        return jsonify({"error": "Não autorizado"}), 401

    if "file" not in request.files:
        logging.warning(f"[UPLOAD] Nenhum arquivo enviado por {request.remote_addr}")
        return jsonify({"error": "Nenhum arquivo enviado"}), 400

    file = request.files["file"]
    if file.filename == "":
        logging.warning(f"[UPLOAD] Nome de arquivo vazio enviado por {request.remote_addr}")
        return jsonify({"error": "Nome de arquivo vazio"}), 400

    # Nome temporário
    original_filename = f"{uuid.uuid4().hex}_{file.filename}"
    original_path = os.path.join(UPLOAD_FOLDER, original_filename)
    
    try:
        with open(original_path, "wb") as f:
            chunk_size = 1024 * 1024  # 1MB por chunk
            while True:
                chunk = file.stream.read(chunk_size)
                if not chunk:
                    break
                f.write(chunk)
        logging.info(f"[UPLOAD] Arquivo salvo temporariamente: {original_path}")
    except Exception as e:
        logging.error(f"[UPLOAD] Erro ao salvar arquivo: {e}")
        return jsonify({"error": "Erro ao salvar arquivo"}), 500

    # Cria nome final convertido
    converted_filename = f"{uuid.uuid4().hex}_converted.pdf"
    converted_path = os.path.join(UPLOAD_FOLDER, converted_filename)

    # Converte automaticamente para padrão do pdf2 (1.7)
    success = convert_pdf_to_standard(original_path, converted_path)

    # Remove original após conversão
    try:
        os.remove(original_path)
        logging.info(f"[UPLOAD] Arquivo original removido: {original_path}")
    except Exception:
        pass

    if not success or not os.path.exists(converted_path):
        return jsonify({"error": "Falha ao converter o PDF"}), 500

    # URL do arquivo convertido
    file_url = f"{BASE_URL}/files/{converted_filename}"
    logging.info(f"[UPLOAD] PDF padronizado disponível em: {file_url}")

    return jsonify({"mediaUrl": file_url})


@app.route("/files/<path:filename>")
def get_file(filename):
    logging.info(f"[DOWNLOAD] Arquivo solicitado: {filename} de {request.remote_addr}")
    return send_from_directory(UPLOAD_FOLDER, filename)


if __name__ == "__main__":
    logging.info("[START] Servidor iniciado")
    app.run(debug=True, host="0.0.0.0", port=5000)
