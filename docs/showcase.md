# Live browser demo and temporary sessions

**[▶ Open the live demo](https://demo.wavepilot.moesabbah.dev/)** — no hardware or sign-in required.

The showcase lets visitors explore the workstation without a radio or a real account. It is a demonstration environment, separate from a normal hardware installation.

```sh
python wavepilot.py --showcase
```

Or set `MODE=showcase` in your private Compose environment. Use your own stable HTTPS hostname and suitable hosting when publishing it. The project demo runs at [demo.wavepilot.moesabbah.dev](https://demo.wavepilot.moesabbah.dev/); use a hostname you control for your own showcase.

## Session-only behavior

- Each anonymous visitor gets a separate receiver simulation, settings, presets, library and account state.
- Tuning and preset edits affect that visitor's session only.
- Generated WAV/IQ captures are temporary and discarded with the session. Downloads are streamed; a visitor can choose to keep a local copy.
- Reset starts fresh. Closing/disconnecting is followed by a short reconnect grace period before abandoned-session cleanup.
- Idle sessions expire, and all session state is discarded on server restart.

The hosted project demo stores visitor state on a temporary filesystem, with no persistent visitor-data volume. The showcase uses temporary directories rather than the normal persistent data volume. Docker's `/tmp` mount is temporary. A final public host must size and monitor its temporary storage and compute appropriately.

## Deliberate isolation boundaries

There are no file/preset uploads, real OpenAI key configuration, physical receiver connections, browser push subscriptions or external MCP authorization in this browser showcase. Ready opportunity cards use fictional scenarios and do not call a paid model. The complete normal-mode installation provides the real connection/authentication paths described elsewhere.

Creating/editing presets, adjusting filters, listening to generated audio and making bounded demo recordings remain interactive. These are session actions, not writes to another person's radio or an enduring public account.

## Capacity and operation

`SHOWCASE_IDLE_SECONDS` defaults to 1800. `SHOWCASE_MAX_SESSIONS` defaults to 10 and should be sized for the host. These are hosting safeguards, not a claim that a small machine can process arbitrarily many concurrent SDR sessions. Start with a controlled audience and measure CPU, memory, temporary storage and network use before a broad public launch.

The generated source starts at 250 kSPS for the showcase. Its spectrum, audio and recordings are simulated evidence, not receiver-performance measurements. A physical RTL-SDR test belongs to normal mode.
