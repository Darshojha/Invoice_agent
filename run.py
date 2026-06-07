"""Run server with automatic log directory creation."""
import os
import sys
import subprocess

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

# Run uvicorn
try:
    subprocess.run([
        sys.executable, "-m", "uvicorn",
        "app.main:app",
        "--host", "0.0.0.0",
        "--port", "8000",
        "--reload"
    ])
except KeyboardInterrupt:
    print("\nServer stopped")
    sys.exit(0)
