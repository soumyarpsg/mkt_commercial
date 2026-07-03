"""Run the Spencer's Marketing Commercial Approval Dashboard.

    python run.py            -> http://127.0.0.1:5000
    PORT=8080 python run.py  -> custom port
"""
import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=os.environ.get("FLASK_DEBUG") == "1")
