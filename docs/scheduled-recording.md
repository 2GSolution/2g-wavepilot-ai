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
