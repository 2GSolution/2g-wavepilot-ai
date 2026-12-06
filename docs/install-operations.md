# Keep your installation running

Use this guide **after** [Installation](getting-started.md) and your first successful real reception test. It covers everyday operation, startup after reboot, updates, backups, ports and common installation failures.

**Project files:** [Official GitHub repository — 2GSolution/2g-wavepilot-ai](https://github.com/2GSolution/2g-wavepilot-ai) · [Download source ZIP](https://github.com/2GSolution/2g-wavepilot-ai/archive/refs/heads/main.zip).

## Start automatically after a reboot

Compose services use `restart: unless-stopped`. Ensure the host's Docker daemon starts at boot; on a systemd Linux host with Docker installed, inspect `systemctl is-enabled docker` and follow Docker's installation instructions to enable the daemon if needed.

After a host restart, check from the project folder:

```sh
docker compose ps
docker compose logs --tail=100 wavepilot
```

For the bundled USB path, check `docker compose logs --tail=100 rtl-sdr` too. Explicitly stopping a service prevents its automatic return until you start it again. A scheduled recording requires the host, source, application and storage to remain available; closing your browser is fine in normal mode.

Native Python commands run in the foreground and do not install startup services. Do not assume closing that terminal or rebooting keeps them running. Use Compose on a dedicated Linux host for the documented unattended path.

## Stop and restart safely

From the same project folder:

```sh
docker compose stop wavepilot
docker compose start wavepilot
```

For the bundled source, use `docker compose stop rtl-sdr` / `docker compose start rtl-sdr` when you intend to release/reopen the USB device. Stop recordings before a planned restart. To apply `.env` changes, rerun the start command for your installation path; a plain restart does not recreate the container environment:

```sh
docker compose --profile usb up -d --build
```

Omit `--profile usb` for an existing network receiver. Preserve the `internet` profile too if you enabled it. Do not change a working source or public origin as part of unrelated maintenance.

## Where settings, accounts and recordings live

| Installation | Persistent location |
| --- | --- |
| Native live | `data/` in the project working directory, unless `--data-dir` or `DATA_DIR` was set |
| Compose live | `/data/live` in the `wavepilot-data` named volume |
| Native local demo | `.local/demo/`, separate from real accounts |
| Session showcase | Temporary per-visitor directories; not a persistent installation |

Private data includes accounts, settings, optional API credentials, presets and recordings. Keep it outside source control and public archives. Keep your `.env` private as well. Changing the project folder name can change Compose's default project/volume identity; preserve the project name or deliberately migrate data.

Recording size depends on format and rate. Raw cu8 IQ uses roughly **2 bytes per complex sample**: 1.024 MSPS is about 123 MB/minute before sidecar metadata. Audio is much smaller. Monitor free space before unattended captures and choose durations deliberately.

## Back up a Compose installation

On a POSIX shell, create a private backup directory. Stop the app briefly for a consistent copy; this interrupts reception and scheduled work. The source can remain running. Run from the project folder:

```sh
mkdir -p backup
docker compose stop wavepilot
docker compose cp wavepilot:/data/live ./backup/live
docker compose start wavepilot
```

Choose an empty destination on subsequent backups to avoid ambiguous nested copies. Copy `.env` separately using your own private backup method. Protect the backup like a password store because it contains private account/API data. For native installs, stop the app, copy its actual `data/` directory and private environment settings, then restart.

Do not use `docker compose down -v` as a routine stop/update command: it deletes named volumes. Resetting a demo is separate from deleting production accounts.

## Restore a backup

Use a host you control and the same application version initially. For Compose, create the live service without starting it, then copy the saved live directory into its mounted data volume:

```sh
docker compose create wavepilot
docker compose cp ./backup/live wavepilot:/data
```

The app runs as UID/GID `10001`. A host copy can change ownership; verify it can write the restored directory before proceeding. If ownership needs repair, use the same service image with its volume mounted to set it explicitly:

```sh
docker compose run --rm --no-deps --user 0 --entrypoint chown wavepilot -R 10001:10001 /data/live
```

Restore your private `.env`, then start using your path's normal Compose command. Check existing sign-in, source, presets, recordings and scheduled jobs before enabling reception. Review pending job times to avoid unexpected retunes. For native installs, restore the saved directory to the original data path while stopped, preserve user write permissions and restart.

Backup/restore commands are documented procedures; a real volume restoration has not been exercised in this local review.

## Update the application

1. Back up persistent data and `.env`; note your current source version.
2. Stop active recordings and read the new release notes.
3. Replace application source files with the chosen release, preserving private `.env` and persistent data. Do not overwrite your own configuration with `.env.example`.
4. Run your original Compose start command with `--build`, including your selected profiles.
5. Check sign-in, receiver source, audio, presets and a short recording before scheduling unattended captures.

Native installs need the new source and `.venv/bin/python -m pip install -r requirements.txt` (Windows: `.venv\Scripts\python.exe -m pip install -r requirements.txt`), followed by restarting the actual app service/process. This project does not install a self-updater.

## Ports, local access and public URLs

The default browser port is **8895**, bound to loopback. A different device cannot reach a loopback binding directly. Use the [SSH-forwarding method](install-linux.md#4-open-the-dashboard) for private headless setup, or the documented [HTTPS tunnel](internet-access.md) for enduring remote browser/MCP access.

In Compose, set both values in `.env` when changing the host port:

```ini
PORT=8896
ORIGIN=http://localhost:8896
```

The container still listens internally on `8000`. For a native live instance, use `python wavepilot.py --port 8896 --origin http://localhost:8896`. Public OAuth metadata and signed links must use your actual public `ORIGIN`, as explained in [Internet access](internet-access.md).

## Installation troubleshooting

| Symptom | Check next |
| --- | --- |
| Dashboard says SESSION DEMO / generated RF | Check `.env` and process flags; use `MODE=live`, remove `--demo` / `--showcase`, and use a normal data directory |
| `docker compose` command unavailable | Install the Compose plugin for the actual Docker host; verify `docker compose version` |
| No setup screen; unfamiliar existing login | You may be using a previous data volume, different port or another running instance; identify its path and logs before changing anything |
| Source connects on the host but fails in Docker | `localhost` inside the container is not the host; check the configured hostname and container reachability |
| USB busy / no device | Check `lsusb`, USB power, device permissions and other SDR processes; inspect the driver log |
| Dashboard opens on host but not phone | Default binding is loopback-only; use the documented access route rather than guessing a router rule |
| Native start fails during pip install | Verify Python 3.11+, the intended virtual environment and wheel/build errors for that architecture |
| WAV exists but no useful audio | Check actual reception, mode/filter, squelch, local audio state and antenna; generated UI activity is not a station test |

See [Troubleshooting](troubleshooting.md) for additional audio/MCP diagnostics.
