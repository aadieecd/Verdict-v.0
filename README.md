# VERDICT V0.8
Python + optional Gemini semantic auditing. Use Python 3.10+.
1. Install: `python -m pip install -r requirements.txt`
2. Copy `.env.example` to `.env`, add your Gemini API key and a model available to your account.
3. Run `python -m uvicorn backend.main:app --reload` and open http://127.0.0.1:8000.
4. Check /api/health for ai_configured, then load the demo and audit. Reports explicitly show AI status. Without a key or on provider failure, deterministic checks remain available.
AI findings are unverified recommendations; scores and difficulty are heuristic. No submitted code is executed. Progress is staged after the backend response, not streamed. Submitted problem packages are sent to Google when AI is configured; only use authorised non-confidential pre-publication material. Browser history is local. Do not publicly deploy without authentication, rate limiting and appropriate data protection. API key stays server-side. No live API call was tested during packaging.

## V0.9 optional Docker execution
Install Docker Desktop (Linux containers), start it, and run `docker pull python:3.12-slim` and `docker pull gcc:14`. Set `VERDICT_EXECUTION=1` in `.env`, then restart FastAPI. Use complete stdin/stdout programs. Only the published sample is executed; comparison ignores whitespace. Execution is disabled by default and never falls back to host execution. The runner uses non-root containers, no network, read-only root and submission, resource limits and a 15-second wall timeout including compilation. Docker is not a complete security boundary; use a dedicated disposable VM for untrusted submissions, not a public deployment or a machine holding secrets. Docker daemon access is privileged. Image tags are not pinned to digests. No production authentication, distributed rate limits or independent execution worker yet. Live Docker tests were not possible in the build environment. AI sends problem data to its provider when enabled.

## V0.10 difficulty rubric
Six weighted keyword-based factors, optional AI estimate blending, setter rating comparison and evidence bars. Illustrative bands are not historical comparable problems. No statistical calibration or confidence probabilities. Unknown problems without AI abstain. Existing Docker and Gemini setup remains unchanged.

## V0.11 adversarial testing
Set VERDICT_EXECUTION=1 and VERDICT_ADVERSARIAL=1 in .env to enable. Use Docker Linux containers on a disposable development VM. Supports flat whitespace-separated integer arrays, max/min/sum, explicit constraints such as `1 <= N <= 200000; -1000 <= A[i] <= 1000`. No N prefix. Up to six deterministic cases of at most 256 elements, stopping on first non-pass. Additional semantic constraints are not validated; review counterexamples manually. Each case uses the existing isolated runner. Audits may take over a minute. Arbitrary problem families are skipped. No AI-generated oracle or full-scale stress testing. 

## V0.13 authentication
Register at /register.html. Sessions expire after 24 hours. Passwords use salted scrypt; session tokens are hashed in SQLite. Audit ownership is enforced by the API. Legacy V0.12 audits remain in the old table and are not automatically assigned to accounts. Set VERDICT_SECURE_COOKIE=1 behind HTTPS. Local prototype only: add rate limiting, email verification, password recovery and production security review before public deployment.

## Password recovery (V0.15)
Set SMTP_HOST, SMTP_PORT (587), SMTP_USER, SMTP_PASSWORD, SMTP_FROM and VERDICT_PUBLIC_URL in .env. Gmail requires an eligible account with an app password. Reset links expire in 15 minutes, are single-use, and invalidate existing sessions. Only token hashes are stored. Requests have a 60-second per-account cooldown; production needs additional IP-based throttling, asynchronous email delivery and HTTPS. Google OAuth is not included in this build. Never commit .env.
