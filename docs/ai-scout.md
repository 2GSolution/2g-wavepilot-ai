# Radio Scout & the optional AI advisor

Scout helps answer “what can I usefully receive next?” and turns selected opportunities into receiver actions.

## Evidence, not promises

| Label | Meaning |
| --- | --- |
| Predicted | An orbital pass calculation for the saved antenna site |
| Scheduled | A broadcast catalogue says a transmission is scheduled |
| Detected energy | The receiver measured a spectral peak, without proving identity |
| Demo | Generated RF or a fictional scenario; not a real-world observation |

The public data sources include CelesTrak orbital elements, SatNOGS transmitters/TLE fallback and EiBi broadcast schedules. Their availability, accuracy and licensing remain their providers' responsibility. Source status, timestamps and orbital age are shown. Old orbital elements are excluded from prediction.

## Antenna site and browsing

Save the actual **antenna location**, not the phone's location when you are listening remotely. Geolocation runs only after you press the location button and grant permission. You can enter, save or remove coordinates explicitly.

The 24-hour list has search, weather/voice/CW/data categories, time windows, elevation and declared antenna-range filters, plus 12/24/48-result pages. Transmitter duplicates are removed. Multiple channels for one ready opportunity are grouped in a selector.

## Ready actions

- **Tune and listen:** applies the prepared mode/bandwidth, starts reception and enables local browser audio from your click.
- **Prepare data reception:** tunes a digital channel without claiming to decode it.
- **Record audio / IQ now:** starts a bounded recording; its duration is shown.
- **Schedule capture:** opens a pre-filled form for you to review and save.
- **Notify me:** creates the selected alert.
- **Antenna setup:** explains frequency-dependent dipole dimensions and placement, with separate HF/L-band and decoder limitations.

None of these is executed merely by generating an analysis. The server generates action plans from catalogue rows, validates their tool arguments, and lets the AI prioritize the resulting cards. A prompt cannot manufacture an arbitrary shell command.

## OpenAI is the only in-dashboard API provider

Other AI products can act as MCP clients; this does not add their model APIs to the dashboard. The advisor currently supports OpenAI only.

## Enable the in-dashboard advisor

In normal mode, open Radio Scout → OpenAI settings. Paste **your own** API key, select a model available to that project, choose an output-token budget and enable the advisor. The model list is fetched using your key; a model name in documentation does not guarantee account access.

The repository and demo contain no working key. Keys are stored server-side in a private data file and are omitted from API status responses and image builds. Requests are on demand and billed by your provider.

## What is sent

The automatic context includes receiver settings, relative levels, public opportunities and antenna description/range. Exact saved coordinates, credentials, accounts and recording contents are excluded. Your free-text question is included, so avoid putting secrets or precise coordinates into it. Requests use the Responses API with `store: false`; provider terms and retention controls still apply.

The demo previews deterministic opportunity cards without making an OpenAI request. Start normal mode to use real orbital sources and your optional model.
