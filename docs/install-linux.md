# Install on Linux / Raspberry Pi with USB

**For:** a Raspberry Pi 4/5, CM4 carrier with working USB host ports, or a Linux mini PC with an RTL-SDR physically attached. This path builds two containers: WavePilot and a separate RTL-TCP USB driver. It does not modify or require any particular router.

**Project files:** [Official GitHub repository — 2GSolution/2g-wavepilot-ai](https://github.com/2GSolution/2g-wavepilot-ai) · [Download source ZIP](https://github.com/2GSolution/2g-wavepilot-ai/archive/refs/heads/main.zip).

## 1. Prepare the Linux host

Use a supported 64-bit Debian/Ubuntu-family installation. Confirm USB host support on your CM4 carrier, connect the antenna, and plug in the RTL-SDR. Existing Balena appliances, managed NAS systems and customized operating systems need their own platform-specific deployment work; do not overwrite an existing device configuration using this generic guide.

Install Docker Engine and its Compose plugin using the instructions for your actual OS: [Debian](https://docs.docker.com/engine/install/debian/) or [Ubuntu](https://docs.docker.com/engine/install/ubuntu/). Raspberry Pi users should choose the instructions matching their installed OS and architecture. Enable Docker at boot using that OS's service manager.

Run on the Linux host:

```sh
uname -m
lsusb
docker version
docker compose version
```

Expected: the correct host architecture, the Realtek/RTL-SDR USB device in `lsusb`, a reachable Docker server, and Compose v2. If `lsusb` is missing on Debian/Ubuntu, install the `usbutils` package. If Docker reports a permission error, follow Docker's documented permissions setup or run the Docker commands with `sudo` consistently.

Stop SDR++, another `rtl_tcp` service or any application currently owning this same dongle before starting the bundled USB service. One physical device cannot be claimed by two drivers at once.

## 2. Get the project and configure live reception

Extract the source archive and open a terminal in its project folder as described in [Installation](getting-started.md#get-the-project-files). Copy the sample environment only on your **first** installation:

```sh
cp .env.example .env
```

Open `.env` in a text editor and set these values, leaving the tunnel token empty:

```ini
MODE=live
PORT=8895
ORIGIN=http://localhost:8895
RTL_HOST=rtl-sdr
RTL_PORT=1234
TUNNEL_TOKEN=
```

`rtl-sdr` is the internal container service name, not an address to enter in your browser. `MODE=live` enables real accounts, hardware and persistent data. The default sample uses demo mode; change it explicitly.

## 3. Build and start both services

```sh
docker compose --profile usb up -d --build
docker compose ps
docker compose logs --tail=100 rtl-sdr
docker compose logs --tail=100 wavepilot
```

The first build downloads dependencies and compiles the pinned RTL-SDR Blog driver; allow it to finish. The USB source log should identify the device and start listening for RTL-TCP connections. The WavePilot log should include **normal mode** and a **First-run setup code**. Keep that code private.

If USB cannot be opened, check the host's `lsusb`, cable/power and other programs using the device. The bundled driver is built with kernel-driver detach support. If the host kernel or permissions still prevent access, inspect the actual error before changing that host's driver configuration. See the [upstream RTL-SDR Blog driver](https://github.com/rtlsdrblog/rtl-sdr-blog).

## 4. Open the dashboard

On the Linux host itself, open **http://localhost:8895**.

On a headless Pi/CM4, the default binding is intentionally loopback-only. From your own laptop terminal, replace `YOUR_USER` and `YOUR_PI_HOSTNAME` with the SSH account/hostname you use for the Pi:

```sh
ssh -N -L 8895:127.0.0.1:8895 YOUR_USER@YOUR_PI_HOSTNAME
```

Keep that SSH window open and open **http://localhost:8895** on the laptop. If that laptop port is occupied, follow [Ports, local access and public URLs](install-operations.md#ports-local-access-and-public-urls) to change the application port and origin consistently before forwarding that port.

## 5. Create your administrator account

Enter the first-run setup code, choose your username and a password of at least ten characters, then sign in. There is no shared default production password. The setup page closes once the first owner exists; later starts should show the normal sign-in page.

Open **Receiver connection** in the dashboard. The source should be **`rtl-sdr`**, port **`1234`**. Stop reception before editing a source.

## 6. Verify real reception

1. Select a modest available sample rate, for example **1.024 MSPS**, to begin measuring host performance.
2. Tune to a known local FM broadcast in your region and choose **WFM**. Do not reuse a demo frequency as evidence of a real station.
3. Press the receiver Play button. Confirm connection and a changing spectrum/waterfall.
4. Enable local audio and raise listening volume. Disable squelch initially if it blocks the signal.
5. Record a short audio clip, stop it, open **Recordings** and play/download the WAV.
6. Save the working channel as a complete preset.

Successful sample flow does not by itself prove antenna quality or reception of a specific transmitter. If the device works but audio is silent, follow [Troubleshooting](troubleshooting.md) and [Your first session](tutorial.md).

## 7. Keep it running and add AI

The services use `restart: unless-stopped`; they restart when Docker starts unless you explicitly stopped them. Verify the Docker daemon itself starts at boot. Scheduled recordings require the host and services to stay on.

Continue with [Operations, storage & updates](install-operations.md), then optional [Internet access](internet-access.md) and [AI clients & MCP](chatgpt-mcp.md). No OpenAI key is needed for basic reception or MCP client authorization.

## Validation status

The original deployment used RTL-SDR Blog V4. This newly packaged Docker/USB path has not been built or physically verified in the current local review. These instructions describe the supplied configuration and distinguish that from hardware acceptance.
