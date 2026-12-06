# Your first listening session

This is a written tutorial. First complete the [installation path for your device](getting-started.md), then use a frequency appropriate to your location. The generated-signal demo is an optional way to explore the controls.

## 1. Start reception

The demo starts its generated-signal receiver automatically. In normal mode, verify **Receiver connection** and press Play. The live indicator and spectrum should update. A moving spectrum establishes sample flow, not successful reception of a particular station.

## 2. Tune a channel

Enter a number with the unit selector, or type a unit such as `145.500 MHz`. The large display groups digits in threes. Click a digit's upper half to increase it, lower half to decrease it. Arrow keys select and change digits. Right-click a three-digit group to zero it.

The mouse wheel on the plot tunes by **Snap interval**. Use the center action to put the selected VFO at the source center when needed.

## 3. Choose the demodulator

Use the mode appropriate to the signal: WFM for ordinary FM broadcast reception, NFM for narrow FM, AM for AM, USB/LSB for the matching sideband, or CW for a beat note. RAW is digital/baseband work rather than a human-voice decoder. The demo's generated FM tone is at `100.100 MHz` in NFM.

## 4. Set bandwidth and listen

Dragging either highlighted filter edge changes both edges symmetrically around the selected VFO frequency. Dragging the channel body moves the channel. Numeric filter bounds support deliberate custom filters.

Enable the top speaker button and raise **Listening volume**. This is local to your browser. **Channel gain**, squelch and shared channel mute affect everyone hearing that channel. Disable squelch when diagnosing silence, and use an appropriate audio gain rather than assuming all silent output is a network failure.

## 5. Save the complete setup

Use **Add** in Saved setups. Give it a name and group, and keep **Capture current complete receiver setup** selected. This saves the source settings, all VFOs, filters, audio/DSP and display settings. Search and group filtering are available directly in the sidebar.

## 6. Record something useful

Choose a duration, then **Audio** for a WAV file or **Baseband IQ** for the complete sampled span. Stop and save when finished. Open Recordings for playback or a protected download link. IQ includes SigMF metadata and can be replayed in the workstation.

## 7. Let an AI client operate the same receiver

After completing the [MCP connection guide](chatgpt-mcp.md), ask the client to read status, tune a channel and start a bounded recording. The dashboard should update to that state. Your AI client may require confirmation before a write action; the server does not bypass the client's approval settings.

## 8. Explore an opportunity

Radio Scout lists predictions and scheduled broadcasts separately from measured energy. Use search, categories, time, elevation and antenna-range filters. Ready cards offer actions, alternate frequencies and antenna setup guidance. Scheduling pre-fills a recording form; saving it authorizes the future shared-receiver retune described in that form.
