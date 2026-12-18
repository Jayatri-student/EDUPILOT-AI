# Deployment (summary)
**Backend** (any Python host: Render, Railway, a VPS)
1. `pip install -r requirements.txt -r requirements-prod.txt`
2. Set env vars: `DJANGO_SECRET_KEY` (long random), `DJANGO_DEBUG=False`, `ALLOWED_HOSTS=yourdomain`, `FRONTEND_ORIGINS=https://your-frontend`, your AI key vars, and PostgreSQL vars `DB_NAME DB_USER DB_PASSWORD DB_HOST`.
3. `python manage.py migrate` then run `gunicorn config.wsgi`.

**Frontend** (Vercel, Netlify, any static host)
1. In `frontend`, set `VITE_API_URL=https://your-backend/api`, run `npm run build`.
2. Publish the `dist` folder.

Never commit `.env`. Uploaded files are not kept (only extracted text), so no media storage is needed.
