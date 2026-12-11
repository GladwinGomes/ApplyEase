# ApplyEase Frontend

Standalone Bootstrap 5 + Vanilla JS frontend that communicates with the Django REST API in `../backend/`.

## Running Locally

1. **Start the Django backend** (port `8000`):
   ```powershell
   cd ..\backend
   ..\venv\Scripts\activate
   python manage.py runserver
   ```

2. **Serve the frontend** (port `3000` or `5500`):
   ```powershell
   cd ..\frontend
   python -m http.server 3000
   ```
   Then open `http://localhost:3000` in your browser.

> If you change the backend URL or port, update `frontend/assets/js/config.js`.
