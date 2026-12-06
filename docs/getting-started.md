# Installation

Install **2G WavePilot AI on your own computer or server**, connect your RTL-SDR receiver, create an administrator account and verify live reception. You do not need the author's router arrangement, account, domain or API key.

**Project files:** [Official GitHub repository — 2GSolution/2g-wavepilot-ai](https://github.com/2GSolution/2g-wavepilot-ai) · [Download source ZIP](https://github.com/2GSolution/2g-wavepilot-ai/archive/refs/heads/main.zip).

## Choose the device you have

| Your equipment | Follow this installation path | Where the radio connects |
| --- | --- | --- |
| Raspberry Pi 4/5, CM4 or a Linux mini PC, with an RTL-SDR plugged into USB | [Linux / Raspberry Pi + USB](install-linux.md) | USB on the Linux host; Compose starts the driver and WavePilot |
| A receiver already running RTL-TCP on another computer, Pi or appliance | [Connect an existing RTL-TCP receiver](install-network.md) | Keep the existing receiver; install WavePilot on a separate reachable host |
| A Mac or Windows PC | [Native Python on macOS / Windows](install-native.md) | Use RTL-TCP on your network, or install a compatible local receiver driver |
| A Linux host where you prefer Python instead of Docker | [Native Python on Linux](install-native.md#linux-native-installation) | Existing local/network RTL-TCP source |
| A VPS or NAS | [Existing receiver + Docker](install-network.md) | Receiver must be reachable through your own private network/VPN; a VPS has no access to your home USB device by itself |
| No receiver yet; you only want to explore the interface | [Optional generated-signal demo](demo.md) | Simulated samples; no physical reception or paid AI requests |

**Recommended starting path for a dedicated radio appliance:** a 64-bit Linux Raspberry Pi/CM4 or mini PC, an RTL-SDR Blog V4 and the Linux USB guide. These are installation paths, not a claim that every listed device/OS combination has passed hardware testing.

## What you need before installing

- A computer that stays on while receiving or recording. A phone/tablet can be the browser, but does not host this Python application.
- For Docker paths: Docker Engine and the Compose plugin, permission to use Docker, and Internet access for the first image build.
- For native paths: Python 3.11 or newer, pip and virtual-environment support.
- A recent browser with WebSocket and Web Audio support.
- For real reception: RTL-SDR hardware with a compatible RTL-TCP driver and an antenna suitable for the frequency.
- Available storage for software, dependencies and recordings. There is no established universal minimum RAM or CPU specification for this public package; sample rate, VFO count and FFT size affect the load. Begin at a modest rate and measure your host.

The original deployment was tested with **RTL-SDR Blog V4**. The public Docker/USB package and the individual OS installation paths still require their own hardware validation. See [Hardware & antennas](hardware.md).

## Get the project files

The official repository is **[2GSolution/2g-wavepilot-ai](https://github.com/2GSolution/2g-wavepilot-ai)**.

With Git installed, open a terminal on the computer that will run WavePilot:

```sh
git clone https://github.com/2GSolution/2g-wavepilot-ai.git
cd 2g-wavepilot-ai
```

Or [download the source ZIP](https://github.com/2GSolution/2g-wavepilot-ai/archive/refs/heads/main.zip), extract it and open a terminal inside the extracted `2g-wavepilot-ai-main` folder. You should see `wavepilot.py`, `compose.yaml`, `requirements.txt` and `.env.example`. Do not run directly from inside the ZIP viewer.

No prebuilt container image is required: the Docker path builds from the source in your project folder. Choose one complete device-specific installation guide above before running a start command.

All commands in the installation guides run in that project folder unless a step explicitly says otherwise. On a headless Pi, open that terminal through SSH. Do not run application commands on your router.

## Follow one complete installation path

1. Choose the row that matches your hardware above.
2. Install the prerequisites for that host.
3. Configure a **live** source and start WavePilot. Docker defaults to a demo unless you explicitly set `MODE=live`.
4. Open the dashboard and create your own administrator account using the setup code printed in the application console.
5. Confirm the receiver connection, start reception and test a known local broadcast.
6. Follow [Keep your installation running](install-operations.md) for restart, logs, updates, storage and recovery.
7. Add [Internet access](internet-access.md) and [AI clients & MCP](chatgpt-mcp.md) only if you need them. The optional in-dashboard advisor uses your own [OpenAI API settings](ai-scout.md).

## Install and connect your receiver

Use the device-specific installation guides above to connect your own radio. Each path includes startup, account creation and reception checks. Basic radio operation works without an API key; remote AI control is configured after your receiver is working.

<a id="run-a-real-workstation"></a>

## After installation

- [Your first listening session](tutorial.md): tune, choose a mode, adjust the filter and hear audio.
- [Scheduled recording](scheduled-recording.md): prepare a channel, start time and duration.
- [Hardware & antennas](hardware.md): V4 compatibility and antenna guidance.
- [Troubleshooting](troubleshooting.md): connection, audio and OAuth problems.

## Start the demo

The demo has its own [optional guide](demo.md). It is not a prerequisite for installing the real system and cannot connect to physical hardware or save an OpenAI API key.
