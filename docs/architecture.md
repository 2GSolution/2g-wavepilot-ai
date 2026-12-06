# Architecture & data ownership

## One shared workstation

The Python application owns the receiver state, DSP, presets, recordings, accounts and MCP interface. Browser clients receive state, spectrum and PCM audio over WebSocket. MCP clients call authenticated HTTP tools against the same state.

The source boundary is **RTL-TCP**. A physical receiver/driver process supplies raw IQ; the app performs its own NumPy/SciPy demodulation. The optional Linux USB container is separate from the application. In demo mode, a loopback-only generated source replaces that boundary.

## Components

| Component | Responsibility |
| --- | --- |
| `wavepilot.py` | Portable launch, mode, origin, storage and isolated demo |
| `server.py` | HTTP/API, shared WebSocket stream, tools and protected files |
| `auth.py` | First-run account, sessions, roles, OAuth/PKCE and grant rotation |
| `engine.py` | Source control, DSP, VFOs, FFT, recording and IQ replay |
| `scout.py` | Public catalogues, orbital calculations, alerts and schedules |
| `ai_advisor.py` | Optional Responses API analysis and catalogue-derived action plans |
| `web/` | Browser workstation and local listening controls |
| `docs/`, `site/` | Written documentation and its static presentation |

## AI boundaries

ChatGPT brings its own model through MCP. The in-dashboard advisor optionally uses your API project. The latter receives a limited evidence context and returns priorities/explanations; executable receiver plans are generated from actual catalogue rows and validated against tool schemas. Neither route establishes successful RF reception merely by issuing a tune command.

## Persistent data

Your data directory contains credentials, optional API settings, presets, site information, push keys and recordings. It is excluded from Git and container image builds. The app uses private file permissions for authentication and AI secrets. Public static docs contain no runtime settings.

Back up the data directory privately. Do not use a Git repository as a backup for accounts or recordings. Signed download URLs are user/version-bound and expire.

## Deployment boundaries

The Compose application publishes a loopback browser port by default. The optional source is exposed only to the container network. An outbound tunnel is a separate optional service. No router-brand assumptions, author-operated endpoints or CPU/RAM quotas are embedded.

## Documentation hosting

The proposed project introduction/documentation hostname is **wavepilot.moesabbah.dev**. It is not configured or published by this checkout. The `site/` directory can be hosted statically after review; the actual radio dashboard remains self-hosted by each user.
