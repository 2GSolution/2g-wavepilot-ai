# Hardware & antenna setup

## RTL-SDR Blog V4

The original workstation deployment was developed and tested with **RTL-SDR Blog V4**. The public edition uses the same RTL-TCP architecture and a custom NumPy/SciPy DSP engine. Its new packaging, USB profile and platforms still need their own hardware acceptance; a successful demo is not a USB test.

The optional source container builds the official [RTL-SDR Blog driver](https://github.com/rtlsdrblog/rtl-sdr-blog) at a pinned source commit. This avoids depending on an unpublished image from the author's system. The driver runs as a separate GPL-licensed process and communicates with the app over TCP.

## Existing RTL-TCP receivers

Set the receiver's reachable hostname/port in Receiver connection or your private environment. The app expects the RTL0 handshake and the implemented RTL-TCP commands. Other compatible devices are candidates, not universally verified hardware.

## USB and operating systems

The bundled `/dev/bus/usb` profile targets Linux hosts. A container build or a Docker Desktop installation does not prove direct USB passthrough on macOS/Windows. For those hosts, running a compatible RTL-TCP server natively or on a separate Linux device is usually the clearer boundary.

If a kernel DVB driver or another SDR application has claimed the device, release it before starting the source. Review your operating system's RTL-SDR driver instructions rather than blindly applying kernel changes.

## Sample rate and storage

The UI exposes rates supported by the engine; it does not establish sustained USB/network performance for every host. Start conservatively and test continuity, temperature and storage under your real workload. Neither the app nor the Compose configuration imposes a CPU or RAM quota.

## Antenna guidance beside each opportunity

Use **Antenna setup** on ready results, pass cards, nearby/detected frequencies, presets or the tuner. The dialog uses the selected frequency, shows an approximate dipole arm length and explains placement/polarization. Saved antenna descriptions do not prove gain, matching or reception quality.

For 137 MHz weather reception, the kit guide describes approximately 53.4 cm per long arm and a horizontal 120° V-dipole configuration. General quarter-wave estimates are starting points, not calibrated tuning measurements. L-band and HF have different practical antenna requirements. Follow the [RTL-SDR Blog antenna-kit guide](https://www.rtl-sdr.com/using-our-new-dipole-antenna-kit/) and your actual antenna's mechanical limits.

Passive dipoles do not need Bias Tee power. Enable Bias Tee only for equipment whose instructions require it. The application cannot move or extend a physical antenna.

## Digital satellite data

Tuning RAW, recording IQ and decoding images/messages are separate operations. WavePilot does not bundle SatDump or all SDR++ digital plugins. Your antenna, sampled bandwidth and external decoder must suit the actual signal.
