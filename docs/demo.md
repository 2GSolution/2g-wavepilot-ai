# Try the demo without hardware

The demo is optional. To install a receiver you can actually listen to, start with [Installation](getting-started.md).

## Try online

**[▶ Launch the live browser demo](https://demo.wavepilot.moesabbah.dev/)** with an isolated temporary session. No installation or radio is required. Signals and AI opportunity cards are simulated; changes and captures do not persist. [Session details](showcase.md).

## Start the demo

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python wavepilot.py --demo
```

Open `http://localhost:8895`. A demo banner identifies generated RF and fictional satellite scenarios. The demo cannot connect to physical receivers or store an OpenAI key. Its opportunity preview is local, not a paid AI request.

Or run `docker compose up -d --build` for the default Docker demo.

## Windows native demo

The shell examples above target Linux/macOS. In PowerShell you can avoid activation-policy changes by using the virtual environment executable directly:

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python wavepilot.py --demo
```

The public edition has been runtime-tested on the local macOS development host; Windows and Linux-container acceptance are separate checks. Some host meters are unavailable on platforms without the corresponding OS interfaces.


## Temporary visitor sessions

Use `python wavepilot.py --showcase` for isolated browser sessions. See [Hosted showcase](showcase.md) for lifecycle and limitations.
