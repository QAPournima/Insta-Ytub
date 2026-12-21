# Autonomous AI Video Studio

General-purpose studio for turning ideas and source material into reviewed, channel-specific videos for YouTube and Instagram.

## Run locally

Start Postgres and Redis:

```bash
cp .env.example .env
docker compose up -d postgres redis
```

Start the API:

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Start the worker. On macOS use the solo pool:

```bash
cd backend
source .venv/bin/activate
celery -A app.worker.celery_app worker --loglevel=info --pool=solo
```

Start the frontend:

```bash
cd frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173  
Default local password: `change-me`

YouTube and Instagram stay disconnected until OAuth credentials are added. The studio does not simulate successful publishing.

## Configure the LLM gateway and YouTube testing

1. Open Platform Settings at http://127.0.0.1:5173/settings
2. Save an OpenAI-compatible base URL, model, and API key. The key is write-only.
3. In Google Cloud, enable YouTube Data API v3 and create an OAuth web client.
4. Add this authorized redirect URI:
   `http://127.0.0.1:5173/api/v1/channels/oauth/youtube/callback`
5. Save the Google client ID and secret in Platform Settings. Do not paste secrets into chat or commit them.
6. Open Connected Channels and use Connect YouTube. Sign in with the Google account that owns the channel.

Create, review, and approve can run before a channel is connected. Publishing stays blocked until approval, and a job is marked published only after YouTube confirms the upload.

## Tests

```bash
cd backend
source .venv/bin/activate
pytest
```

## Planning docs

See `docs/` for the PRD, architecture, channel intelligence, schema, API contracts, and milestones.
