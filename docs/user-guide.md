# Workstation guide

## Receiver and VFOs

The source supplies one sampled RF span. VFOs are independently demodulated channels inside that span. Changing hardware center or sample rate affects the entire receiver. A second application cannot ordinarily claim the same exclusive RTL-TCP source at the same time.

Implemented modes are NFM, mono WFM, AM, DSB, USB, LSB, CW and RAW. Gain, tuner/RTL AGC, PPM and supported driver options are exposed. RTL-TCP does not acknowledge each hardware command individually; an accepted setting does not establish that every tuner implements it.

## Spectrum and waterfall

The inline toolbar controls FFT size, averaging, floor/ceiling, auto range, zoom, palette, speed, peak hold and display freeze. Freezing the display does not stop the server receiver or recordings. Waterfall history resets when the source band changes so old rows are not presented as the new band.

Levels are relative dBFS, not calibrated dBm. Peak detection finds energy; it cannot identify a station or decoder protocol by itself.

## Audio

The top speaker and listening slider control your browser. The channel mute, channel gain, AGC, squelch and processing settings are shared receiver parameters. A browser may require a user click to start or resume audio after a background interruption. RAW data is not decoded voice.

## Frequency Manager

Use the sidebar for search, group filtering, add/edit/delete, group management and import/export. The expanded manager shows the same records. Complete presets preserve receiver and VFO settings. Imported legacy bookmarks are labelled as frequency-only entries rather than pretending to contain a full setup.

Native JSON, SDR++ configuration JSON and SDR++ bookmark export shapes are supported. Export a backup before importing a large collection.

## Recording and replay

Audio is mono PCM WAV at 48 kHz. IQ is unsigned interleaved 8-bit complex data for the **full source span**, with SigMF metadata. It is not just the highlighted VFO filter. Capture continues after the browser closes.

At 1.536 MSPS, raw IQ uses roughly 184 MB per minute before metadata. Keep disk space available. The engine stops captures when its storage reserve is reached. Recording counters and sizes update in the dashboard.

The library provides protected links, audio playback, IQ replay, seeking and looping. An IQ replay has a fixed recorded center/rate; VFOs must stay inside it.

## Accounts

Full users control the shared receiver and manage accounts. Viewers listen to and watch the current receiver without tuning, recording, changing settings or downloading private recordings. The original owner is protected from removal/demotion. Changing an account's password invalidates that account's existing sessions and OAuth grants.

## Alerts and scheduled capture

Satellite pass alerts depend on the saved antenna location and fresh orbital data. Quiet hours suppress audible/push delivery as implemented. Browser notification permission is explicit and optional. Scheduled captures can retune the shared radio at the saved start time; review conflicts with other listeners and recordings.
