# Security verification

- Passwords are hashed with Argon2. JWTs use HS256 and short-lived access cookies, with rotating refresh tokens. A replay of a spent refresh token revokes that session.
- Account responses omit emails, passwords and hashes. Game result writes are server-only. The game services require a shared internal credential and verify game ownership.
- Local Compose binds public ports to loopback. Containers that implement games have no host port mapping. The optional Caddy profile proxies traffic through HTTPS with a local CA, an HTTP redirect, and HSTS.
- Reset mail links to the reset page and supplies the one-time code separately, so the code never appears in a URL. The server only stores the code's digest.
- Game solutions in the downloaded source are readable by someone who inspects their own installation. The UI and model inputs are the boundaries tested for secrecy.

## Release verification on 2026-12-04

The eight-service Docker Compose stack passed an HTTP smoke test using a disposable database and the practice model. Requests went through the Nuxt frontend proxy. A disposable player registered, signed in, completed all three games, appeared on each leaderboard, and signed out. The gateway then returned HTTP 401 on the account endpoint.

| Audit scope | Result |
| --- | --- |
| Frontend lockfile, including development dependencies, with `npm audit` | 10 affected package entries. Nine were moderate and one was high (`tar`). Some entries inherit findings through other dependencies. |
| Installed Python packages in the four rebuilt service images, with `pip-audit` | Gateway 41 packages, Mystery 58, Kitchen 124, Quiz 89. Each audit flagged only `pip 25.0.1`, with 12 records covering six distinct advisory IDs. No packages were skipped. |

The Python findings were PYSEC-2026-196, PYSEC-2026-1795, PYSEC-2026-1796, PYSEC-2026-2875, PYSEC-2026-2876 and PYSEC-2026-3721. The highest listed fix version was 26.2.0.

After remediation on the same date, the frontend lockfile resolved the affected dependency paths to `tar 8.1.2` and `minimatch 11.0.10`. The new npm audit returned zero findings. All four Python images were rebuilt with an updated pip and individually re-audited using their installed package versions. Each returned zero known vulnerabilities. The rebuilt frontend and backend passed the practice-mode Docker smoke test again. Container OS packages, the optional TLS profile and packaged installers require separate checks.

### Combined developer environment

On 2026-12-04 the combined requirements audit flagged OpenTelemetry API, json-repair and ChromaDB in the older framework dependency tree. Raising the minimum CrewAI version to 1.15.49 and Google ADK to 2.16.0 allowed the combined environment to use OpenTelemetry API 1.45.2 and json-repair 0.60.1 and removed the dependency on ChromaDB. Both the requirements audit and the installed-package audit reported zero known vulnerabilities, and `python -m pip check` passed. The local audit tool uses pip-audit 2.9.0 for compatibility with CrewAI's TOML dependencies.

#### Audit and regression evidence

Recorded on 2026-12-04 in the Windows `arcade` Conda environment. All four commands exited with code 0. The table reproduces the final output line from each command.

| Command | Final output |
| --- | --- |
| `python -m pip_audit -r requirements.txt` | `No known vulnerabilities found` |
| `python -m pip_audit --local` | `No known vulnerabilities found` |
| `python -m pip check` | `No broken requirements found.` |
| `python -m pytest -q` | `6 passed, 57 warnings in 14.26s` |

The regression suite completed with zero failures and zero errors. Its warnings included framework deprecations. The separate offline evaluation passed all 20 cases per game across three repeats and recorded no failed cases. [Saved evaluation result](evals/results/2026-12-04_163729.json)

## Demo evidence still required

On 2026-12-04 a disposable player registered in Microsoft Edge, finished all three practice games, appeared on each full leaderboard, signed out, received a Mailpit reset code, set a new password, and signed in again. Browser screenshots show [Mystery](evidence/browser/mystery.png), [Kitchen](evidence/browser/kitchen.png), and [Quiz](evidence/browser/quiz.png).

The isolated Compose TLS profile returned HTTP 301 from the HTTP health URL to HTTPS. The HTTPS health call returned 200 after validating the server certificate against the test stack's Caddy root, with HSTS max-age 31536000. A separate HTTP smoke load of 20 health requests with four concurrent clients returned 20 successes and 20 distinct gateway request IDs. Median latency was 9.8 ms and p95 was 2063.4 ms. This sample covers the health route.

Use a disposable local account. Set WEB_URL=https://localhost:3443 and SECURE_COOKIES=1 in .env, start the Compose tls profile, and trust the locally generated Caddy CA on your own demo machine. Use the HTTPS URL for the final demo. Run the instructor's HTTP versus HTTPS comparison on your own localhost traffic, redact disposable values in screenshots, and attach the figures here.

The brief specifies Caddy 2.11.9 or newer. The supplied Compose file pins 2.11.9 and uses reverse_proxy. Before hand-in, review the Caddy and container OS advisories. Packet-capture evidence is pending.

The included tests exercise hashing, authentication, ownership, rate limiting and selected public-view fields. A complete response scan and clean-system installer checks are still required for final submission.
