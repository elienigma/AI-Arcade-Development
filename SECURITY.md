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

## Demo evidence

On 2026-12-04 a disposable player registered in Microsoft Edge, finished all three practice games, appeared on each full leaderboard, signed out, received a Mailpit reset code, set a new password, and signed in again. Browser screenshots show [Mystery](evidence/browser/mystery.png), [Kitchen](evidence/browser/kitchen.png), and [Quiz](evidence/browser/quiz.png).

The isolated Compose TLS profile returned HTTP 301 from the HTTP health URL to HTTPS. The HTTPS health call returned 200 after validating the server certificate against the test stack's Caddy root, with HSTS max-age 31536000. A separate HTTP smoke load of 20 health requests with four concurrent clients returned 20 successes and 20 distinct gateway request IDs. Median latency was 9.8 ms and p95 was 2063.4 ms. This sample covers the health route.

### HTTP and HTTPS comparison

On 2026-12-05, Wireshark captured local sign-in traffic from Windows Command Prompt on the Npcap loopback adapter. The test used demo credentials. AI Arcade served direct HTTP on port 3100 and Caddy served HTTPS on port 3443 using its local CA. The HTTPS retry used the exported Caddy root and curl's best-effort revocation option after Windows reported that revocation status was unavailable.

**Figure 1. HTTP sign-in on port 3100.** Packet 84 shows `POST /api/auth/login` over HTTP/1.1. Wireshark decoded the unencrypted JSON body and displayed its `email` and `password` fields with their values collapsed.

![Wireshark HTTP login request with the email and password field names visible](evidence/wireshark/http-login-evidence.png)

**Figure 2. HTTPS sign-in on port 3443.** The capture shows TLS 1.2 Client Hello and Server Hello messages. Packet 14 shows encrypted application data sent to port 3443. The request path and JSON fields are encrypted in this capture.

![Wireshark TLS handshake and encrypted application data on port 3443](evidence/wireshark/https-login-evidence.png)

### Public response scan

The 2026-12-05 practice-stack scan inspected 42 public gateway response bodies across account flows, all three games, and leaderboards. It found no private fields or values in the sampled bodies. [Response scan coverage and results](evidence/response-scan-2026-12-05.md)

### Release verification

For the final demo, use a disposable local account and the HTTPS URL. Set `WEB_URL=https://localhost:3443` and `SECURE_COOKIES=1` in `.env`, start the Compose TLS profile, and trust the locally generated Caddy CA on the demo machine.

On 2026-12-05, the running demo reported Caddy 2.11.9, meeting the brief's minimum. The upstream release notes and published advisories were reviewed. The Compose proxy uses `reverse_proxy` with a local TLS CA. A live check returned HTTP 301 on port 3080 and HTTP 200 on port 3443 with `Strict-Transport-Security: max-age=31536000`. [Caddy release notes](https://github.com/caddyserver/caddy/releases/tag/v2.11.9) · [Caddy security advisories](https://github.com/caddyserver/caddy/security/advisories)

The demo images used Alpine 3.24.4 for Caddy, PostgreSQL and Mailpit, Alpine 3.22.8 for Redis, Debian 12 for the frontend, and Debian 13 for the gateway and three game services. The Trivy 0.69.3 OS-package review identified available fixes, including zlib, zstd and PAM in the Debian 12 frontend, OpenSSL and zstd in the Debian 13 gateway, and BusyBox and OpenSSL in Alpine PostgreSQL. The Compose build now uses Debian 13 for the frontend and applies distribution updates to all nine demo images. Caddy retains its 2.11.9 base. [Alpine security database](https://secdb.alpinelinux.org/) · [Debian Security Tracker](https://security-tracker.debian.org/tracker/)

A fresh Ubuntu runner rebuilt and started all nine images from the updated Compose configuration. It confirmed Caddy 2.11.9, the HTTP-to-HTTPS redirect, the HTTPS health response and HSTS header, and the frontend page over HTTPS. The Trivy OS-package scan recorded these results after the rebuild. [Container verification run and raw scan artifact](https://github.com/elienigma/AI-Arcade-Development/actions/runs/47476983722)

| Rebuilt image | OS | Findings | High | Critical | Fix version listed |
| --- | --- | ---: | ---: | ---: | ---: |
| Frontend | Debian 13.8 | 189 | 46 | 0 | 0 |
| Gateway, Mystery, Kitchen and Quiz (each) | Debian 13.8 | 193 | 47 | 0 | 0 |
| Caddy, PostgreSQL and Mailpit (each) | Alpine 3.24.4 | 0 | 0 | 0 | 0 |
| Redis | Alpine 3.22.8 | 0 | 0 | 0 | 0 |

The remaining Debian findings had no fixed package version listed in the scanner database at the time of the check. Counts are package findings per image, so the same advisory can appear across several packages or images. The scan covered OS packages. The application dependency audit is recorded above. The refreshed stack was verified on the hosted runner after the local Alpine build encountered a transient package-mirror DNS error.

Both test installers built, installed and launched successfully in separate fresh GitHub-hosted jobs on Windows and Ubuntu 22.04. Each smoke test verified the packaged frontend and healthy responses from the gateway and all three game services. The test used application snapshot `23f75a50bf4be31624a49638e0ed3e9bece0af2f`. The run retained `arcade-exe` and `arcade-deb` as test artifacts and skipped release publication. [Installer verification run and artifacts](https://github.com/elienigma/AI-Arcade-Development/actions/runs/47474904115)
