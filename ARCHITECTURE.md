# Architecture

~~~mermaid
flowchart TD
    B["Browser"] --> N["Nuxt 4 on port 3100"]
    N -->|"Allowed paths and session cookies"| G["FastAPI gateway"]
    G --> A["PostgreSQL accounts and results"]
    G --> R["Redis rate limits"]
    G --> M["LangGraph mystery"]
    G --> K["CrewAI kitchen"]
    G --> Q["Google ADK quiz"]
    M --> AI["Practice fixtures or cloud model"]
    K --> AI
    Q --> AI
~~~

## One click

| Step | Location | What happens |
| --- | --- | --- |
| 1 | Nuxt game page | Sends the move and browser sends its HttpOnly session cookie. |
| 2 | Nuxt server route | Checks method, path and POST origin, assigns a request ID, and proxies to FastAPI. |
| 3 | Gateway | Validates the JWT and active session, applies rate limits, and forwards verified player identity and the internal secret. |
| 4 | Game | Checks the service credential and game ownership. The framework runs the game step. Server code applies the rules. |
| 5 | Model adapter | Calls the configured cloud model or returns a practice fixture. Record model metadata without prompts or keys. |
| 6 | Result | The service sends a public view. The gateway stores a finished result once and returns the view to the page. |

The browser can retry after refresh-token rotation. An unauthenticated move returns 401. A rate limit returns 429 with Retry-After. Model or transport failures return a readable error. The kitchen marks its job failed and never serves the draft.

Mystery stores checkpoints in its own SQLite database. Kitchen and Quiz save private game state in separate SQLite files. PostgreSQL holds developer accounts and results; Redis shares counters across gateway workers. The local preview keeps gateway data in SQLite and uses process-local counters.

## Installed layout

The bundled launcher starts gateway and all three services on loopback and serves pre-generated Nuxt assets through the gateway. The player data folder holds embedded SQLite and local settings. The browser and API share a local origin. The public developer demo uses a reverse proxy for HTTPS.

## Entry points

| Paths | Purpose |
| --- | --- |
| /api/health, /api/me | Health and current account |
| /api/auth/register, login, logout, logout-all, refresh | Account signup and sessions |
| /api/auth/forgot, reset | Request and consume a one-time reset code |
| /api/account/username, password, delete | Account changes with current-password verification |
| /api/games/{game}/games | Create a game |
| /api/games/{game}/games/{id} | Retrieve public state |
| /api/games/{game}/games/{id}/{action} | Game moves. Each service has an action allow-list. |
| /api/leaderboard/{game} | Top ten plus signed-in player's rank |
| /api/setup/status, test, save | Local player installer configuration |
