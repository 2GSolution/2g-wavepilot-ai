<p align="center"><img src="docs/assets/wordmark.svg" width="620" alt="2G WavePilot AI — a project by MoeSabbah and 2G"></p>

# Your radio. Now AI-connected.

[![Checks](https://github.com/2GSolution/2g-wavepilot-ai/actions/workflows/checks.yml/badge.svg)](https://github.com/2GSolution/2g-wavepilot-ai/actions/workflows/checks.yml) · **[▶ Live demo](https://demo.wavepilot.moesabbah.dev/)** · **[Documentation](https://wavepilot.moesabbah.dev)** · [Install](docs/getting-started.md) · [AI + MCP](docs/chatgpt-mcp.md) · [User guide](docs/user-guide.md) · [Support](docs/support.md)

**2G WavePilot AI** is a self-hosted software-defined radio workstation that brings a live web receiver, server-side recording and authenticated AI control into one shared experience.

Tune and listen in your browser. Ask ChatGPT or another compatible MCP client to operate the same receiver through MCP. Explore predicted satellite passes and turn an opportunity into a prepared channel or scheduled recording.

![WavePilot AI overview](docs/assets/banner.svg)

**A project by [MoeSabbah](https://github.com/moesabbah) & [2G](https://2-g.net/)**

| Partner | Role |
| --- | --- |
| [MoeSabbah](https://moesabbah.dev) | Creator & Lead Developer |
| [2G Solution LLC](https://2-g.net/) | Brand & Project Support |

**[2G website — 2-g.net](https://2-g.net/) · [MoeSabbah bio — bio.moesabbah.dev](https://bio.moesabbah.dev/) · [moesabbah.dev](https://moesabbah.dev)**

[ChatGPT profile](https://chatgpt.com/u/moesabbah) · [OpenAI community](https://community.openai.com/u/moesabbah/)

**[Documentation — wavepilot.moesabbah.dev](https://wavepilot.moesabbah.dev)** · [Installation & complete guides on GitHub](docs/getting-started.md)

## Try it in your browser

**[▶ Launch the live demo — no hardware or sign-in required](https://demo.wavepilot.moesabbah.dev/)**

Explore the spectrum, waterfall, audio, complete presets, Radio Scout and scheduled recording with simulated signals. Every visitor has an isolated temporary session: changes and generated captures are discarded when the session expires, is reset or the demo service restarts. No file uploads, persistent account, private receiver access or paid AI requests. You may download a generated sample to your own device.

[What the demo simulates](docs/showcase.md) · [Install your own receiver](docs/getting-started.md)

## Prefer us to install it for you?

**[2G offers installation, receiver setup and AI integration for a small fee →](mailto:info@2-g.net?subject=WavePilot%20AI%20installation)**

Tell us your device, operating system and RTL-SDR model at **info@2-g.net**. We will agree the scope and price before starting. [Self-installation guides](docs/getting-started.md) are available for anyone who wants to set it up themselves.

**[☕ Buy me a coffee — support MoeSabbah](https://buymeacoffee.com/moesabbah)**

Your support helps with maintenance, hardware testing and documentation. Visit the [support page](docs/support.md#support-ongoing-development) for all options. You can also contribute via **USDT on TRON (TRC20)**. Any amount is welcome; support is separate from paid setup services.

**USDT · TRON (TRC20) receiving address:**

```text
TSj1syGtYkneU8Vz3ViFfbVmGLVRuMBd9d
```

<p><a href="docs/assets/support-usdt-trc20.png"><img src="docs/assets/support-usdt-trc20.png" width="180" alt="USDT receiving address QR — TRON TRC20 only"></a></p>

Choose **USDT / TRON (TRC20)** in your wallet and confirm the address before sending. The QR encodes the address only; it does not select the asset or network.

## Why WavePilot AI?

| What you want to do | What the project provides |
| --- | --- |
| Control a receiver from another device | A password-protected browser workstation with live spectrum, waterfall and audio |
| Operate your radio conversationally | Streamable HTTP MCP with OAuth, shared tuning and validated receiver tools |
| Stop translating advice into manual settings | Ready opportunity cards with tune/listen, audio/IQ capture, alerts and scheduled recording |
| Keep useful channels | Groups, search and complete receiver presets, with SDR++-compatible import/export |
| Save a pass while your browser is closed | Server-side WAV and full-source IQ capture, protected downloads and SigMF metadata |
| Share listening without sharing control | Full and listen-only Viewer accounts enforced by the server |

![AI-to-radio workflow](docs/assets/ai-workflow.svg)

## Schedule the capture before the signal arrives

Prepare the frequency, mode, start time, recording type and duration ahead of a pass. The server can retune the shared receiver and capture audio or IQ at the saved time, even when the browser is closed in a normal installation. Review conflicts with other listeners and active recordings. In the hosted showcase, the same controls demonstrate temporary generated-signal captures that end with the visitor session.

## Two ways to bring AI to your radio

**Compatible AI clients + MCP:** connect an AI client to `/mcp`. Its tools operate the same receiver and recording library as the dashboard. Client examples include ChatGPT, Claude tools and Gemini CLI, subject to their current remote MCP/OAuth capabilities and account access. This path does **not** require an OpenAI API key in WavePilot; authorization uses your workstation account and the AI client's own service.

**In-dashboard Radio Scout — OpenAI API only:** optionally add your own OpenAI API key for evidence-grounded opportunity analysis. The key stays server-side. Suggestions contain ready receiver plans; they run when you choose an action. Exact station coordinates and recording contents are excluded from the advisor's automatic context. Text you type in your question is sent to the provider.

Example requests:

- “Read the receiver status, then tune 145.500 MHz in NFM and start reception.”
- “Record 60 seconds of audio and give me the completed file's download link.”
- “Find predicted weather-satellite and voice opportunities in the next three hours.”
- “Save this entire receiver setup in my Favorites group.”

Actual reception depends on the transmitter, location, antenna and hardware. Predictions are not proof of an active or received signal.

## Installation — start here

Choose the guide matching your actual hardware. Each path covers prerequisites, configuration, startup, your administrator account and a first reception check.

| Your setup | Installation guide |
| --- | --- |
| Raspberry Pi / CM4 or Linux PC with an RTL-SDR USB dongle | [Linux / Raspberry Pi + USB](docs/install-linux.md) |
| A receiver already running RTL-TCP on your network | [Existing RTL-TCP receiver](docs/install-network.md) |
| macOS / Windows, or Linux without Docker | [Native Python installation](docs/install-native.md) |
| Need help choosing a path | [Installation overview](docs/getting-started.md) |
| Installed already: reboot, storage, backups or updates | [Operations guide](docs/install-operations.md) |

The **original hardware deployment was developed and tested with RTL-SDR Blog V4**. The public Docker/USB package and individual OS paths still need their own hardware validation.

For a dedicated Linux USB host with Docker/Compose installed:

```sh
git clone https://github.com/2GSolution/2g-wavepilot-ai.git
cd 2g-wavepilot-ai
cp .env.example .env
# Edit .env: set MODE=live and RTL_HOST=rtl-sdr
docker compose --profile usb up -d --build
docker compose logs --tail=100 wavepilot
```

Open **http://localhost:8895**, use the first-run setup code from the log and create your own administrator. For a headless Pi, use the SSH-forwarding instructions in the Linux guide. The complete guide covers the receiver check and antenna/audio setup.

## Optional demo without hardware

Explore generated signals with `python wavepilot.py --demo` after installing Python dependencies, or use the default Docker demo. Follow the [demo guide](docs/demo.md). No OpenAI key or physical receiver is used in this mode.

A separate [hosted showcase mode](docs/showcase.md) provides temporary per-visitor sessions. It is a demonstration, not the installation path for your real radio. This repository provides the showcase mode for hosts that choose to run it; no hosted public demo is bundled.

## Access from the Internet

A main/secondary router arrangement is not required. The documented route uses an optional outbound HTTPS tunnel with a stable hostname. No inbound router port forwarding is required for that route. Your own workstation account still protects the application and MCP endpoint.

See [Internet access](docs/internet-access.md) and [ChatGPT & MCP](docs/chatgpt-mcp.md). Domain and tunnel setup are user-owned choices; none of the author's infrastructure is bundled.

## What is included

- NFM, mono WFM, AM, DSB, USB, LSB, CW and RAW; multiple VFOs within the sampled span.
- SDR++-style grouped digit tuning, configurable Snap steps and keyboard/wheel control.
- Live spectrum/waterfall, inline display controls, centered bandwidth dragging and explicit numeric filter edges.
- Audio controls, squelch on/off, gain, AGC, de-emphasis and implemented noise-processing options.
- WAV and full-source cu8 IQ recording, SigMF metadata, file downloads and IQ replay.
- Complete presets, groups, search, editing, import/export and range/list scanning.
- Satellite predictions, scheduled broadcasts, energy detection, paged/filterable pass browsing and contextual antenna guidance.
- Local accounts, Full/Viewer roles and OAuth 2.1-style PKCE authorization for MCP.

**Scope:** this is a receiver application, not a transmitter or a complete SDR++ plugin replacement. WFM stereo/RDS, external digital decoders and continuous Doppler tracking are not included. Digital satellite data does not turn into images simply by tuning; an appropriate external decoder is needed.

## See the workstation

Actual captures from the isolated, generated-signal demo. They contain fictional scenarios and no personal station data. The advisor screenshot is a local preview, not an authenticated OpenAI conversation.

| Receiver & waterfall | Ready opportunities |
| --- | --- |
| ![Receiver](docs/assets/screenshots/receiver.jpg) | ![Ready cards](docs/assets/screenshots/ready-opportunities.jpg) |
| Complete presets | WAV + IQ library |
| ![Presets](docs/assets/screenshots/presets.jpg) | ![Recording library](docs/assets/screenshots/recordings.jpg) |

[View the feature gallery](docs/screenshots.md), including the [scheduled capture form](docs/scheduled-recording.md).

## Documentation

| Guide | Contents |
| --- | --- |
| [Installation](docs/getting-started.md) | Choose your device, install, create your account and verify real reception |
| [First session](docs/tutorial.md) | A concise written tuning, listening, preset and recording tutorial |
| [User guide](docs/user-guide.md) | Receiver, waterfall, bandwidth, presets, accounts and recordings |
| [ChatGPT & MCP](docs/chatgpt-mcp.md) | Connection, authorization, tools and example requests |
| [Scheduled recording](docs/scheduled-recording.md) | Plan a pass, review conflicts, capture on the server |
| [Radio Scout & AI](docs/ai-scout.md) | Evidence, opportunities, optional API setup and privacy |
| [Internet access](docs/internet-access.md) | Stable HTTPS without a custom router arrangement |
| [Hardware](docs/hardware.md) | RTL-SDR Blog V4, USB, RTL-TCP and antenna considerations |
| [Troubleshooting](docs/troubleshooting.md) | Audio, source connection, bandwidth, data and OAuth |
| [Architecture](docs/architecture.md) | Services, data ownership and component boundaries |
| [License](docs/licensing.md) | Noncommercial use, required notices and commercial enquiries |

The same written guides are available at **[wavepilot.moesabbah.dev](https://wavepilot.moesabbah.dev)** and through `/docs/` on your own installation. Product images explain features and workflows; they are not a screenshot-by-screenshot installation tutorial.

## Prefer a guided setup?

2G can handle **installation, receiver configuration and AI integration on your own hardware for a small setup fee**. Contact **[info@2-g.net](mailto:info@2-g.net?subject=WavePilot%20AI%20installation)** with your device and requirements; scope and price are agreed before work begins. See [Setup help & voluntary project support](docs/support.md).

## License & attribution

The original project code is offered under **[PolyForm Noncommercial 1.0.0](LICENSE)**. This is source-available software with noncommercial terms, not an OSI open-source license. Preserve the license and the `Required Notice:` lines in [NOTICE](NOTICE) when redistributing.

For commercial uses outside the license's permitted purposes, contact **info@2-g.net** for separate permission. The unchanged license includes its own permissions for specified organizations; this README does not narrow or replace them. Third-party software and data keep their own terms: see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Development & validation

```sh
pip install -r requirements-dev.txt
python -B -m unittest discover -s tests -q
node tests/test_scout_results.cjs
node tests/test_doc_search.cjs
python -B tools/build_docs.py
python -B tools/release_check.py
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and [VERIFICATION.md](VERIFICATION.md) for the distinction between generated-signal tests, public-edition packaging and hardware acceptance.
