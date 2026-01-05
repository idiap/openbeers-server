echo "Initializing database..."
database-init
echo "Launching server workers..."
uvicorn openbeers.app:app --host 0.0.0.0 --port 8000 --workers 16
