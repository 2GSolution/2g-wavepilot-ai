# Troubleshooting

## The spectrum moves, but there is no sound

1. Press the top speaker button and raise Listening volume. Resume it after a browser interruption.
2. Check the mode. RAW is not decoded voice; CW is a beat-note mode, not ordinary FM.
3. Check shared channel mute, channel gain, AGC and squelch. Disable squelch while diagnosing.
4. Confirm the channel/filter is inside the sampled span and matches the signal.
5. Check your device's output, tab/site mute and audio routing.

The local demo provides a generated NFM tone at 100.100 MHz to separate browser playback from real-world reception. A signal meter or unmapped catalogue frequency does not prove a human voice is present.

## Receiver unavailable or occupied

Check the source hostname/port, driver and USB enumeration. Close other clients that own the same exclusive receiver. The normal app starts reception only when requested; it does not seize hardware during account setup.

## First-run code or login problems

Read the setup code from your own server console or `docker compose logs wavepilot`. It is not a shared password. Once setup completes, sign in with your chosen credentials. Keep `data/` or the named volume persistent. Do not use the demo data directory for a normal instance.

## The bandwidth drag changes size unexpectedly

Dragging an edge centers the two bounds around the selected VFO. It is constrained by the sampled span and DSP width. Existing numeric asymmetric filters may recenter on the next edge drag. USB/LSB defaults and deliberate numeric filter edits can differ from symmetric channel filters.

## Satellite results are empty

Save the antenna site, check provider status and allow orbital calculation to finish. Widen the time/elevation/category filters. An empty completed result means no matching opportunities under those settings, not that no satellites exist overhead. Missing or pending data is not a reception verdict.

## ChatGPT cannot connect

Check exact HTTPS origin, public reachability or your private tunnel, OAuth metadata and certificate trust. A localhost address is not a public endpoint. An unrelated login gateway can block the client. Reconnect after a password change or expired/revoked grant. Use your client's current supported custom MCP settings.

## The optional advisor reports an API error

Check that your key is enabled, the selected model is available to that API project and the account has appropriate access/billing. Model-name examples are not an access guarantee. Keep sensitive text out of questions.

## IQ files are unexpectedly large

IQ records the full sample rate, not only the highlighted channel. Reduce duration/rate appropriately or schedule only the needed pass. A completed file can still contain weak, absent or undecodable RF.

## Need assistance?

Describe your host OS, receiver model, native/Docker mode, source type, relevant sanitized log and reproducible steps. Never attach passwords, tokens, complete auth files or precise private locations to a public issue.

For optional paid installation/configuration support, contact **[info@2-g.net](mailto:info@2-g.net)**.
