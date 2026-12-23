"""AI Mock Interview Assistant - candidate-side Flask application."""

import os

from flask import Flask, render_template, request, jsonify, redirect, session
from werkzeug.utils import secure_filename

import config
from db import init_db
from rag.knowledge_base import kb
from routes_candidate import candidate_bp


app = Flask(__name__)
app.config['SECRET_KEY'] = config.SECRET_KEY
app.config['MAX_CONTENT_LENGTH'] = 32 * 1024 * 1024
os.makedirs(config.UPLOAD_FOLDER, exist_ok=True)
init_db()
app.register_blueprint(candidate_bp)

ALLOWED_EXTENSIONS = {'pdf'}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def extract_pdf_text(filepath):
    from pypdf import PdfReader
    reader = PdfReader(filepath)
    texts = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            texts.append(text)
    return '\n'.join(texts)


@app.route('/')
def index():
    return redirect('/candidate')


@app.route('/login')
def login_page():
    return render_template('login.html')


@app.route('/candidate')
def candidate_page():
    if not session.get('user_id'):
        return redirect('/login')
    return render_template('mock_interview.html')


@app.route('/api/upload_resume', methods=['POST'])
def upload_resume():
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded.'}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'Empty filename.'}), 400
    if not allowed_file(file.filename):
        return jsonify({'error': 'Unsupported format. Please upload a PDF file.'}), 400

    filename = secure_filename(file.filename)
    filepath = os.path.join(config.UPLOAD_FOLDER, filename)
    file.save(filepath)

    try:
        text = extract_pdf_text(filepath)
    except Exception as exc:
        return jsonify({'error': f'Failed to extract text: {str(exc)}'}), 500

    if not text or not text.strip():
        return jsonify({'error': 'No text could be extracted from the file.'}), 400

    return jsonify({
        'success': True,
        'filename': filename,
        'text': text.strip(),
        'length': len(text.strip()),
        'format': 'pdf'
    })


@app.route('/api/search_knowledge', methods=['POST'])
def search_knowledge():
    data = request.get_json()
    query = data.get('query', '').strip()
    category = data.get('category', '')
    if not query:
        return jsonify({'error': 'Please provide a search query.'}), 400
    kb.initialize()
    docs = kb.search(query, top_k=5, category=category if category else None)
    return jsonify({'results': docs, 'count': len(docs)})


@app.route('/api/categories')
def get_categories():
    kb.initialize()
    return jsonify({'categories': kb.get_categories()})


if __name__ == '__main__':
    print('=' * 55)
    print('  AI Mock Interview Assistant')
    print('  Candidate-side product powered by LangChain + LangGraph')
    print('=' * 55)
    kb.initialize()
    print(f'  Knowledge Base: {kb.get_count()} documents loaded')
    print(f'  Upload folder: {config.UPLOAD_FOLDER}')
    print(f'  Server: http://{config.FLASK_HOST}:{config.FLASK_PORT}')
    print('=' * 55)
    app.run(host=config.FLASK_HOST, port=config.FLASK_PORT, debug=config.FLASK_DEBUG)
