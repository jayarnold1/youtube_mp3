import os
import re
import uuid
import subprocess
import logging
from flask import Flask, request, jsonify, send_file, send_from_directory
from flask_cors import CORS
import time

app = Flask(__name__, static_folder='static')
CORS(app)  # Izinkan semua origin (penting untuk fetch dari frontend)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DOWNLOAD_FOLDER = 'downloads'
os.makedirs(DOWNLOAD_FOLDER, exist_ok=True)

# Bersihkan file lama > 1 jam
def clean_old_files():
    now = time.time()
    for f in os.listdir(DOWNLOAD_FOLDER):
        path = os.path.join(DOWNLOAD_FOLDER, f)
        if os.path.isfile(path) and (now - os.path.getmtime(path)) > 3600:
            os.remove(path)
            logger.info(f"Menghapus file lama: {f}")
clean_old_files()

@app.route('/')
def index():
    return send_from_directory('static', 'index.html')

@app.route('/convert', methods=['POST'])   # ← PERHATIKAN methods=['POST']
def convert():
    data = request.get_json()
    if not data or 'url' not in data:
        return jsonify({'error': 'URL tidak diberikan'}), 400

    url = data['url'].strip()
    if not re.match(r'^(https?://)?(www\.)?(youtube\.com|youtu\.be)/', url):
        return jsonify({'error': 'URL YouTube tidak valid'}), 400

    try:
        uid = str(uuid.uuid4())[:8]
        output_template = os.path.join(DOWNLOAD_FOLDER, f'%(title)s_{uid}.%(ext)s')

        cmd = [
            'yt-dlp',
            '--extract-audio',
            '--audio-format', 'mp3',
            '--audio-quality', '0',
            '--output', output_template,
            '--no-playlist',
            '--quiet',
            url
        ]

        logger.info(f"Memproses URL: {url}")
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

        if result.returncode != 0:
            error_msg = result.stderr.strip() or 'Gagal mengunduh/konversi'
            logger.error(f"yt-dlp error: {error_msg}")
            return jsonify({'error': error_msg}), 500

        # Cari file MP3 yang dihasilkan
        files = os.listdir(DOWNLOAD_FOLDER)
        mp3_files = [f for f in files if uid in f and f.endswith('.mp3')]
        if not mp3_files:
            mp3_files = [f for f in files if f.endswith('.mp3')]
            if not mp3_files:
                return jsonify({'error': 'File MP3 tidak ditemukan setelah konversi.'}), 500
            mp3_files.sort(key=lambda f: os.path.getmtime(os.path.join(DOWNLOAD_FOLDER, f)), reverse=True)

        filename = mp3_files[0]
        filepath = os.path.join(DOWNLOAD_FOLDER, filename)

        # Kirim file sebagai attachment (download langsung)
        return send_file(filepath, as_attachment=True, download_name=filename)

    except subprocess.TimeoutExpired:
        return jsonify({'error': 'Proses konversi timeout (terlalu lama).'}), 500
    except Exception as e:
        logger.exception("Terjadi error:")
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))