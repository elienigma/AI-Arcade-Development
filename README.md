# AI Arcade

One sign-in opens three games. The interface has a black and neon-orange theme, plus a light mode that keeps the orange accent.

| Game | What you do |
| --- | --- |
| Midnight Mansion | Investigate Blackthorn Hall from a first-person room view. Move between four rooms, question five suspects, collect clues, and confirm your accusation. |
| Fridge Wars | Turn leftovers into a studio dish. The inspector, chef, nutritionist, and critic hand off the work. The kitchen can reject a dish or send it back for a redo. |
| Quiz Showdown | Enter the Lockbox Protocol, an original suspense-themed quiz. Answer five timed questions and compare scores with three AI rivals. |

The mansion, characters, and quiz setting are original. The mansion uses a pointer and arrow-key look-around with room-to-room navigation.

## Player build

Once release builds are published, download the Windows setup executable or Linux Debian package from the GitHub Releases page. Install and launch AI Arcade from the applications menu. The local browser tab asks for an OpenAI key. Choose **Test key**, then save it locally. Gmail password recovery is optional. Developer mode uses a local Mailpit inbox. The packaged data folder is under `%APPDATA%\AIArcade` on Windows and `~/.config/ai-arcade` on Linux. The installer sources are included in this project.

## Open the developer preview on Windows

Use Python 3.12 and Node.js 22 or newer. Extract the folder, then open Windows Command Prompt inside AI_arcade.

~~~cmd
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe configure.py
cd frontend
npm ci
npm run build
cd ..
.venv\Scripts\python.exe runner.py all
~~~

Open [http://localhost:3100](http://localhost:3100), create an account and sign in. Practice mode makes zero paid model calls. The preview uses SQLite and single-process rate limits. For the developer deployment with PostgreSQL, Redis, Mailpit and separate service dependencies, see [DEVELOPING.md](DEVELOPING.md).

Each leaderboard is calculated from gateway-recorded results. Mystery uses cases solved then fewest questions on solved cases. Kitchen uses total approved critic scores then fewest redos. Quiz uses total points then most games completed.

## Evidence and project status

The December 4, 2026 benchmark measured 20 games per title. The 60 measured games used 830 model calls at an estimated total cost of $0.0490, excluding warm-ups. See the [benchmark report](reports/cost_report_2026-12-04.md) and [offline evaluations](evals/results/).

The Windows EXE and Ubuntu 22.04 DEB passed installation and launch checks on fresh GitHub-hosted runners. The manual verification run produced test artifacts. [Installer verification run](https://github.com/elienigma/AI-Arcade-Development/actions/runs/47474904115)

See [Architecture](ARCHITECTURE.md), [AI harness](HARNESS.md), [production plan](PRODUCTION.md), and [security verification](SECURITY.md).
