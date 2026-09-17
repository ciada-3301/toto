"""
Flask Web Interface for the Toto Agentic Translation System.
Powered by Nemotron 3 Super (Ollama Cloud) + Toto Unicode 14.0.
Strictly adheres to:
- No emojis
- No purple tones / AI slop
- Clean editorial / academic typography
- Translates ONLY when 'Translate' button is clicked
- Displays Native Toto Script, Romanized Toto, Interlinear Gloss, Linguistic Notes, and Model Reasoning.
"""

import os
import sys
from pathlib import Path
from flask import Flask, render_template, request, jsonify

# Ensure toto_agent and root are on sys.path
CURRENT_DIR = Path(__file__).resolve().parent
ROOT_DIR = CURRENT_DIR.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from toto_agent.agent import TotoAgent
from toto_agent.config import MODEL_NAME, BASE_URL

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

app = Flask(__name__, 
            template_folder=str(CURRENT_DIR / "templates"),
            static_folder=str(CURRENT_DIR / "static"))

# Initialize single agent instance
agent = None

def get_agent():
    global agent
    if agent is None:
        print(f"Initializing TotoAgent with {MODEL_NAME} @ {BASE_URL}...")
        agent = TotoAgent()
    return agent

@app.route('/')
@app.route('/index')
@app.route('/api')
@app.route('/api/index')
@app.route('/api/index.py')
def index():
    return render_template('index.html', model_name=MODEL_NAME)

@app.route('/api/translate', methods=['POST'])
@app.route('/translate', methods=['POST'])
def api_translate():
    data = request.get_json() or {}
    text = (data.get('text') or '').strip()
    if not text:
        return jsonify({'error': 'No input text provided'}), 400

    try:
        current_agent = get_agent()
        result = current_agent.translate(text)
        return jsonify(result)
    except Exception as e:
        return jsonify({
            'error': str(e),
            'toto': '',
            'toto_script': '',
            'literal_gloss': '',
            'notes': f'Translation error: {e}',
            'reasoning': ''
        }), 500

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5001))
    host = os.environ.get('HOST', '127.0.0.1')
    print(f"\n* Toto Agent Web Interface running at http://{host}:{port}")
    app.run(host=host, port=port, debug=False)
