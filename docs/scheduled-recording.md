# Scheduled recording

Prepare the capture before the signal arrives. In a normal installation, the server can tune the selected channel and record audio or full-source IQ at the saved time, even after you close the dashboard.

## From a pass to a recording

1. Open Radio Scout and filter the upcoming passes/opportunities.
2. Select the channel you intend to receive.
3. Choose **Schedule capture**. The form shows the opportunity name, frequency and mode, and pre-fills a start time and duration.
4. Choose Audio or Baseband IQ and review the time/duration.
5. Save the schedule. Saving authorizes the future shared-receiver retune described in the form.

The selected start is stored as an absolute timestamp. The browser form uses local date/time and preserves seconds. Check your device time zone and the pass times before saving.

![Prepared scheduled capture in the session demo](assets/screenshots/scheduled-recording.jpg)

## What happens at the saved time

The schedule worker checks due jobs, the user's continuing permissions, location-dependent validity and receiver/capture conflicts. A job can be blocked or missed rather than silently overriding an active capture. The worker is periodic; this is not a sub-second timing guarantee.

When a runnable job starts, it applies the saved channel settings, starts reception and records for the saved duration. The recording library provides status, size and protected download links. A scheduled file is not proof that a transmitter was active, the antenna received it, or a digital decoder can decode it.

## Shared receiver considerations

There is one hardware source. Scheduling a different frequency affects everyone using it. Avoid overlapping jobs, check storage and source availability, and ensure your antenna is physically ready. WavePilot cannot extend, rotate or track an antenna for you.

IQ is the complete sampled span and can consume much more storage than audio. Plan the sample rate and duration accordingly. Digital satellite data may require an external decoder after capture.

## Temporary showcase behavior

The same form and workflow can be explored in the session showcase with generated RF. Jobs and files exist only in that visitor's temporary session and are discarded with it. A showcase schedule is not a persistent overnight recording service; use your normal installation for that.


## Captured samples and integrity

Baseband recording saves the full interleaved unsigned 8-bit IQ source before live demodulation or spectrum rendering. VFO audio settings and filter width do not crop a baseband file. A CU8 capture of `duration × sample_rate` complex samples contains `duration × sample_rate × 2` payload bytes. For example, 10 seconds at 1.024 MSPS is exactly 20,480,000 bytes. WAV audio uses mono 16-bit PCM at 48 kHz; its header is additional to the sample payload.

The capture has both a sample target and a bounded wall-clock deadline. It finishes normally when the requested samples have actually been written and flushed. A short packet-arrival grace period allows an in-flight block to finish; it does not stretch a missed pass indefinitely. Live DSP uses a separate bounded queue, so slow waterfall/audio processing cannot evict recorded IQ. If live DSP cannot keep up during an audio recording, skipped source samples are recorded as an integrity failure rather than silently labelled complete.

The library shows **Captured duration**, requested duration and **Sample coverage**. `completed` means the sample target was verified, `incomplete` means samples or processing were short, `interrupted` means a source/I/O failure, and `stopped` means a requested capture was ended early by an operator. The same checks apply to manual and scheduled captures. Source disconnection closes the interrupted capture; automatic receiver recovery does not append a new stream across a hidden gap.

Older captures are assessed from their actual file size/sample count when listed. A file formerly labelled completed can therefore appear incomplete without altering its IQ payload or original metadata. Scheduler results follow that file assessment. Keep the original file: missing historical RF samples cannot be recreated or filled with fabricated data.

For decoding, use the source sample rate and center frequency recorded in its metadata/SigMF sidecar, which can differ from the VFO frequency. A complete file verifies stored samples; signal quality and decoder compatibility still determine whether reception decodes successfully.
