# AI Assist POC

Local proof of concept for the AI Assist product loop:

1. authenticate to Google with localhost OAuth;
2. read a Google Doc by ID;
3. send full-document context to OpenAI;
4. receive a structured replacement proposal;
5. approve or reject the action;
6. apply only after the backend re-checks the current Google Doc text.

This repo intentionally avoids AWS, CDK, KMS, production auth, durable storage,
and deployment concerns. Secrets live only in local ignored `.env` files.

## Setup

```sh
cp .env.example .env
```

Fill in `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `OPENAI_API_KEY`.
Configure the Google OAuth client with this redirect URI:

```text
http://localhost:8787/auth/google/callback
```

This is a test application. If Google shows `Error 403: access_denied` because
the app has not completed verification, the signed-in account must be added as a
test user. Contact the repo author to request tester access.

Install backend dependencies:

```sh
cd backend
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[dev]"
```

Install frontend dependencies:

```sh
cd ../frontend
npm install
```

## Run

One-command local run:

```sh
scripts/run-poc.sh
```

The script starts the backend and frontend, waits until both respond, and opens
`http://localhost:5179` in Firefox. Press `Ctrl+C` in that terminal to stop both
servers.

If the terminal is closed or a process is left behind, stop both default POC
ports with:

```sh
scripts/stop-poc.sh
```

To start without opening Firefox:

```sh
scripts/run-poc.sh --no-open
```

Run the backend and frontend in separate terminals from the repo root.

Terminal 1, backend API:

```sh
cd backend
. .venv/bin/activate
uvicorn ai_assist_poc.app:app --reload --host 127.0.0.1 --port 8787
```

Terminal 2, frontend:

```sh
cd frontend
npm run dev
```

Open:

```text
http://127.0.0.1:5179
```

Use the app in this order:

1. Click `Connect Google` and complete the localhost OAuth flow.
2. Paste a Google Doc ID.
3. Click `Read` to verify the backend can fetch the document.
4. Enter an instruction for the edit you want.
5. Click `Propose` to ask OpenAI for a structured replacement proposal.
6. Review the target and replacement text.
7. Click `Approve`, then `Apply` to write the replacement to Google Docs.

## Checks

Backend unit tests avoid real Google/OpenAI credentials:

```sh
cd backend
python3 -m unittest discover -s tests
python3 -m compileall ai_assist_poc
```

Frontend:

```sh
cd frontend
npm run build
```

## Safety Limits

- Only `REPLACE_TEXT` actions are supported.
- A proposal is rejected unless the target text appears exactly once in the
  latest fetched Google Doc.
- Apply re-reads the Google Doc and verifies the original text hash before
  mutating.
- The POC does not log provider keys, OAuth tokens, document text, or model
  output.
