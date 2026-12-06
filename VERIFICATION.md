# Verification & compatibility

Automated checks are available in [GitHub Actions](https://github.com/2GSolution/2g-wavepilot-ai/actions/workflows/checks.yml). Reproduce the source checks locally using [CONTRIBUTING.md](CONTRIBUTING.md).

## Checked behavior

| Area | Evidence and scope |
| --- | --- |
| Application | 29 Python integration tests passed locally: first-run accounts, role/OAuth flows, receiver controls, generated audio/IQ recording, playback, scheduling and showcase isolation |
| Browser | The local macOS/Chrome review exercised spectrum/audio controls, presets, recordings, a completed scheduled capture, reset, documentation navigation and full-text search |
| JavaScript | Syntax checks and focused pagination/filter/search checks passed |
| Documentation | 20 English guides, generated site, local links, search index and indexed section anchors checked |
| Public contents | Release checker validates the unchanged license and scans distributable files for private runtime data and recognizable secret material |
| Support QR | An independent decoder matched the public TRC20 receiving address at full size, 240px and 180px |

These are concrete verification scopes, not a claim of exhaustive coverage. A moving generated spectrum proves the demonstration path, not physical reception of a real station.

## Docker packaging

The supplied CI workflow builds the application image and the separate RTL-SDR Blog source image, then checks the application container's documentation endpoint in showcase mode. See the actual workflow run for its current result. A successful image build does not validate physical USB passthrough, your antenna, or reception on your host.

## Hardware and platform boundaries

- The original engine deployment was developed and tested with **RTL-SDR Blog V4**. The newly packaged public edition needs its own device acceptance test.
- The local review used macOS and generated samples. Windows installation and your own Linux USB/source setup must be checked on the actual device.
- Some OS metrics are unavailable on platforms without the required host interfaces; the dashboard labels them unavailable.
- Your receiver must support the RTL-TCP features you use. Sample rate, FFT size and VFO count affect performance.

## AI integration boundaries

The dashboard API provider is **OpenAI only**, configured with your own optional key. No working creator API key is included in the source, demo or tests.

Cloud callback and local-loopback OAuth flows were tested at protocol level. Actual Claude/Gemini account connections were not exercised in the local review; check the client-specific requirements in [AI clients & MCP](docs/chatgpt-mcp.md).

## Privacy and installation

Private accounts, keys, source settings, exact station coordinates and recordings are excluded from source control and release archives. The generated-signal demo and temporary visitor showcase are separate from a real installation. Source checks cannot guarantee the absence of every possible sensitive string; review your own contributions before sharing them.

Use the [installation guide](docs/getting-started.md) to connect your hardware and create your own administrator. Publishing this repository does not expose or configure any physical receiver.
