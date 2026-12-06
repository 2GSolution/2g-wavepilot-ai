# Contributing

Thank you for helping make AI-connected radio tools useful and understandable.

## Before you start

Read `LICENSE`, `NOTICE` and the written guides. Keep public documentation in English. The dashboard also retains an optional Arabic interface. Changes should preserve established receiver workflows and make state-changing actions explicit.

## Local development

Use a dedicated virtual environment and `requirements-dev.txt`. Run `python wavepilot.py --demo` for generated RF rather than connecting tests to a personal/shared receiver. Demo scenarios must stay visibly labelled.

Run Python integration tests, JS checks and the release-content check. For a UI change, also exercise the actual browser path, including failure states and relevant dialogs. Passing a unit test does not establish visual quality or hardware reception.

## Reporting a problem

Include host OS, receiver/driver, source type, app mode and a reproducible sequence. Sanitize logs. Never attach auth/session files, API keys, tokens, actual recordings or private coordinates without deliberately reviewing what you are sharing.

## Contributions and rights

Submit work you have the right to contribute, identify copied/upstream material and preserve its notices. Contributions are expected under the project's stated license unless a separate written agreement says otherwise. A contribution does not automatically transfer its copyright to the maintainer; any later dual-licensing/relicensing must respect contributor rights.

Avoid adding telemetry, external AI calls, background paid requests or new public exposure without a clear documented purpose and user-controlled settings.

## Optional professional assistance

For installation and configuration assistance rather than a code contribution, contact `info@2-g.net` to discuss a paid setup.
