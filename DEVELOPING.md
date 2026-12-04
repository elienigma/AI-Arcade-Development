# Developing AI Arcade

## Full local system

Use Python 3.12, Node.js 22, and Docker Compose. Fork or clone the repository and create a feature branch. Keep secrets in the local .env. The developer stack uses PostgreSQL, Redis, Mailpit, Nuxt, and four separate Python containers, so the framework dependencies are installed independently.

~~~cmd
py -3.12 configure.py
docker compose up --build
~~~

Open http://localhost:3100. Mailpit is on http://127.0.0.1:8025. Use Ctrl+C to stop the attached command, or run docker compose down from another terminal. The volumes hold local accounts and game data. Keep them if you want to continue saved games.

The three game ports are 8301, 8302 and 8303 on the private Docker network. The gateway is 8300. The source preview in README binds these processes directly to loopback to make them easier to debug. For separate local virtual environments, install requirements-mystery.txt, requirements-kitchen.txt, requirements-quiz.txt and requirements-gateway.txt into their own venvs. Run python runner.py SERVICE using the corresponding environment. In a separate terminal start the built Nuxt app with python runner.py web. Generate one local configuration first so all services share the same internal secret.

## Frontend and game modules

| Path | Role |
| --- | --- |
| gateway/ | Accounts, JWTs, session rotation, rate limiting, results, and forwarding |
| mystery/ | Case data and persistent LangGraph |
| kitchen/ | CrewAI roles, flow and background jobs |
| quiz/ | Google ADK question writer and parallel panel |
| shared/ | Runtime settings, model adapters, storage and call recorder |
| frontend/ | Nuxt 4 routes, shared session helpers, and the permission-checked proxy |
| installer/ | Native package scripts |
| evals/ and tests/ | Repeated evaluations and regression checks |

To add a game, first define its state, rules and public response. Add its internal port and allowed actions to the gateway, then extend the Nuxt proxy and picker. Add its result rule and a matching arcade.json entry. Add tests before merging a pull request.

## Tests and paid benchmark

~~~cmd
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe evals\run.py --model fake
~~~

For live reports, configure the same real OpenAI model, API key, and per-million token prices in the process running the report and the game services. Use the local preview runner (all services and the report share ARCADE_DATA). Then run python report.py --runs 20. It displays the prospective call count and asks for approval. A warm-up per game is excluded. The configured budget is checked between games. Check that all three games produced 20 measured runs before including the generated Markdown, CSV, and summary.json in Git. Keep developer logs, database files, and .env out of commits.

Before opening a PR, run pytest, the fake eval harness, and npm run build from frontend. Test the Docker stack on your machine. Run dependency audits and record actual results in SECURITY.md.

## Player packaging

On each OS, run npm ci and npm run generate from frontend. Install requirements.txt and PyInstaller into a build venv, then run python installer/build.py 1.0.0. Windows uses Inno Setup; Linux uses dpkg-deb and should build on Ubuntu 22.04. The release workflow can be dispatched for test artifacts. Publish a version tag only after testing both installers on clean systems.

## ADK developer view

From the project root, use the Quiz virtual environment and run adk web quiz/adk_workspace. Open the supplied local address and choose arcade_panel to inspect a demo of the parallel panel. Practice mode keeps this walkthrough offline.
