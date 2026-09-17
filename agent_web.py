"""
Convenience launcher for Toto Agentic Translation Web Application.
"""

import sys
from pathlib import Path

# Add current dir and toto_agent to sys.path
BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from toto_agent.app import app

if __name__ == '__main__':
    port = 5001
    print(f"\n========================================================")
    print(f"Starting Toto Agentic Translation Web Interface")
    print(f"Open your browser at: http://127.0.0.1:{port}")
    print(f"========================================================\n")
    app.run(host='127.0.0.1', port=port, debug=False)
