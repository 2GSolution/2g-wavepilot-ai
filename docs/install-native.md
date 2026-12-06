# Install with Python on macOS, Windows or Linux

**For:** running WavePilot without Docker. The application connects to an RTL-TCP source; it does not open USB directly. Choose either an existing network source or prepare a local driver below. You need Python **3.11 or newer**. No Node.js or GPU is required by the receiver application.

**Project files:** [Official GitHub repository — 2GSolution/2g-wavepilot-ai](https://github.com/2GSolution/2g-wavepilot-ai) · [Download source ZIP](https://github.com/2GSolution/2g-wavepilot-ai/archive/refs/heads/main.zip).

## Prepare a local RTL-TCP source

Skip this section if you already have a working source. Use its hostname/port in the commands below instead of `127.0.0.1`.

### Linux source build for RTL-SDR Blog V4

On a Debian/Ubuntu-family receiver host, install build tools and build the same upstream driver revision used by the USB container. Run this outside the WavePilot project folder:

```sh
sudo apt-get update
sudo apt-get install -y git cmake build-essential pkg-config libusb-1.0-0-dev
git clone https://github.com/rtlsdrblog/rtl-sdr-blog.git
cd rtl-sdr-blog
git checkout 67d4a4ed54e964be128a69c05bf95625a16c52d2
cmake -S . -B build -DDETACH_KERNEL_DRIVER=ON -DINSTALL_UDEV_RULES=ON
cmake --build build -j2
sudo cmake --install build
sudo ldconfig
sudo udevadm control --reload-rules
```

Reconnect the dongle after installing its rules. Stop other programs using it. Start a local source in its own terminal:

```sh
rtl_tcp -a 127.0.0.1 -p 1234
```

Leave that source terminal running while using WavePilot. If you need a different computer to reach it, configure a private listening address and host firewall deliberately; the loopback example is for the same machine only.

### Windows USB source

Use the [RTL-SDR Blog V4 driver instructions](https://www.rtl-sdr.com/v4/) and [manufacturer quick-start guide](https://www.rtl-sdr.com/rtl-sdr-quick-start-guide/) to install the correct USB interface driver and obtain compatible RTL-SDR tools. Select only the RTL-SDR device when installing its USB driver. A generic older DLL may not support V4 correctly.

In a separate PowerShell window opened in the compatible tools folder, start:

```powershell
.\rtl_tcp.exe -a 127.0.0.1 -p 1234
```

Keep it running. If your downloaded tools do not include `rtl_tcp.exe`, this command cannot create it: obtain/build the compatible upstream tools or use a network receiver instead. WavePilot's archive does not bundle Windows driver binaries. Close SDR# or any other program currently using the same dongle.

### macOS USB source

Use a compatible RTL-TCP build for your hardware, following the [upstream driver](https://github.com/rtlsdrblog/rtl-sdr-blog). A working unrelated SDR application does not prove that your installed `rtl_tcp` uses a V4-compatible library. Once installed, start it in a separate terminal:

```sh
rtl_tcp -a 127.0.0.1 -p 1234
```

The reproducible path when a local driver build is unavailable is a separate Linux/Pi receiver using the [Linux USB guide](install-linux.md), or an existing network RTL-TCP source. Docker Desktop USB passthrough is not assumed by this guide.

## macOS native installation

Install Python 3.11+ from [python.org](https://www.python.org/downloads/), then open Terminal **inside the extracted WavePilot project folder**. Check that `python3` refers to the intended interpreter:

```sh
python3 --version
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
MODE=live RTL_HOST=127.0.0.1 RTL_PORT=1234 .venv/bin/python wavepilot.py
```

For a network receiver, replace `127.0.0.1` with that receiver's hostname. The source must be running separately. Open **http://localhost:8895** and continue with account creation below.

## Windows native installation

Install Python 3.11+ from [python.org](https://www.python.org/downloads/windows/). Open PowerShell **inside the extracted project folder**. These commands use the virtual environment executable directly, so changing PowerShell script execution policy is unnecessary:

```powershell
py --version
py -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:MODE = 'live'
$env:RTL_HOST = '127.0.0.1'
$env:RTL_PORT = '1234'
.venv\Scripts\python.exe wavepilot.py
```

For a network source, change `RTL_HOST` before starting. Open **http://localhost:8895**. Leave PowerShell and the source process running. This is a foreground installation, not a Windows background service.

## Linux native installation

Install Python 3.11+ with pip and venv support using your distribution packages. On a Debian/Ubuntu release that provides that Python version:

```sh
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip
python3 --version
```

If the version is older than 3.11, choose a supported OS/interpreter before continuing. Inside the extracted WavePilot folder:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
MODE=live RTL_HOST=127.0.0.1 RTL_PORT=1234 .venv/bin/python wavepilot.py
```

Do not run the application with `sudo`. USB permissions belong to the separate driver/source process. For a headless host, use [SSH forwarding](install-linux.md#4-open-the-dashboard) to open its loopback dashboard from your laptop.

## Create your account and verify reception

The application console prints **normal mode**, the dashboard address and a **First-run setup code**. If it prints DEMO, remove `--demo` and any inherited `MODE=demo` environment value before restarting with a fresh normal data directory.

1. Open the dashboard, enter the code, choose a username and a password of at least ten characters.
2. Sign in and open **Receiver connection**. Confirm the RTL-TCP source hostname and port.
3. Choose a modest sample rate such as 1.024 MSPS, a known local FM broadcast and WFM.
4. Start reception, enable local audio and adjust listening volume. Confirm a changing spectrum and audible programme.
5. Record a short WAV and play/download it from **Recordings**.

A Python dependency install is not a receiver test. If the source is unavailable, the application may start successfully while reception fails. Inspect both terminals and use [Troubleshooting](troubleshooting.md).

## Stop, restart and keep data

Press Ctrl+C in the WavePilot terminal to stop it. Start again from the same project folder with the same source settings. Normal data is stored in `data/`; it survives process restarts. A source you set through the UI is saved there and overrides the initial environment source on later starts.

Native mode does **not** automatically install a system service. For unattended startup on a dedicated Linux host, use the supplied Docker paths with their restart policy, or configure your own OS service using the absolute virtual-environment Python path and the project working directory. See [Operations](install-operations.md).

## Validation status

The local review exercised the application on macOS with generated samples. Windows, Linux-native driver installation and this public package's physical USB reception have not been verified here. Follow the checks above on your actual machine before relying on unattended recordings.
