# Install with an existing RTL-TCP receiver

**For:** a receiver already served by `rtl_tcp` on a Pi, Linux computer or another compatible appliance. WavePilot can run on a different computer. The receiver's host and TCP port must be reachable **from the WavePilot host/container**, not merely from your browser.

**Project files:** [Official GitHub repository — 2GSolution/2g-wavepilot-ai](https://github.com/2GSolution/2g-wavepilot-ai) · [Download source ZIP](https://github.com/2GSolution/2g-wavepilot-ai/archive/refs/heads/main.zip).

## 1. Check what you already have

Note the RTL-TCP hostname and port from the source service's settings/logs. The common port is `1234`, but use your actual value. Confirm the driver supports your dongle; RTL-SDR Blog V4 needs a compatible driver. If you have no running source yet, use [Linux + USB](install-linux.md) or the [native source instructions](install-native.md#prepare-a-local-rtl-tcp-source).

A phone opening the dashboard does not connect the radio itself. A remote VPS requires private connectivity/VPN to the receiver; the project does not create that link. Keep raw RTL-TCP on a trusted/private network; public access is through the authenticated WavePilot HTTPS endpoint.

## 2. Install the application prerequisites

Install Docker Engine/Compose on Linux using the [official OS-specific instructions](https://docs.docker.com/engine/install/), or Docker Desktop on a supported desktop host. Verify:

```sh
docker version
docker compose version
```

Alternatively, use [native Python](install-native.md) to avoid Docker. This guide continues with Compose.

## 3. Configure the receiver address

Extract the project, open a terminal in its folder and copy the sample on the first installation:

```sh
cp .env.example .env
```

In `.env`, replace `receiver.local` with your reachable receiver hostname:

```ini
MODE=live
PORT=8895
ORIGIN=http://localhost:8895
RTL_HOST=receiver.local
RTL_PORT=1234
TUNNEL_TOKEN=
```

Do not put `localhost` in `RTL_HOST` for a receiver outside this app container: that would point back into the app container. On Docker Desktop, a source running on the host may be reachable as `host.docker.internal`; on Linux, use a reachable host address/name appropriate to your network. Discovery names ending in `.local` are not guaranteed to resolve inside Docker; use your configured DNS hostname or reachable address if needed.

## 4. Start WavePilot without a USB container

```sh
docker compose up -d --build
docker compose ps
docker compose logs --tail=100 wavepilot
```

Do **not** add the `usb` profile: the receiver is already running elsewhere. The app container does not need USB access.

Open **http://localhost:8895** on this host. For a headless app host, use the [SSH forwarding method](install-linux.md#4-open-the-dashboard). Create your administrator with the setup code printed in the WavePilot log, your own username and a password of at least ten characters.

## 5. Test the source end to end

Open **Receiver connection** and confirm hostname/port. Choose a known local broadcast, WFM for FM broadcast, and a modest sample rate such as 1.024 MSPS. Start reception, enable audio, then make and play a short WAV recording.

If connection fails, inspect both application and receiver logs. Check hostname resolution, host firewall, source listening address and whether another client already owns the receiver. The public package does not infer the topology of your network or reconfigure your router.

## 6. Restart, remote access and AI

Keep the receiver service and WavePilot host running for scheduled recordings. See [Operations](install-operations.md) for persistent data and updates. Add a public authenticated URL through [Internet access](internet-access.md), then follow [AI clients & MCP](chatgpt-mcp.md). The optional dashboard advisor uses [OpenAI settings](ai-scout.md).

## Validation status

The custom receiver engine has a V4-tested deployment basis. This new public Docker package and your source/network combination require their own reception check; a successful local demo does not establish compatibility.
