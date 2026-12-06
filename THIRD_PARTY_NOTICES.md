# Third-party software, data & marks

The project license covers original WavePilot code and does not replace the terms of dependencies, data providers or separately built software. This is a high-level inventory; installed distributions supply their authoritative license files.

| Component | Role | Upstream terms/source |
| --- | --- | --- |
| Python | Runtime | Python Software Foundation license; python.org |
| aiohttp | HTTP/WebSocket server/client | Apache-2.0 and associated notices; github.com/aio-libs/aiohttp |
| NumPy | Sample processing | BSD-3-Clause; numpy.org |
| SciPy | Filters/resampling | BSD-3-Clause plus bundled component notices; scipy.org |
| Skyfield | Orbital calculations | MIT; github.com/skyfielders/python-skyfield |
| sgp4, jplephem | Orbit/math dependencies | Their upstream package license files |
| pywebpush | Optional browser push | MPL-2.0; github.com/web-push-libs/pywebpush |
| py-vapid, cryptography and other dependencies | Push/crypto support | Their upstream package license files |
| Markdown | Documentation build tooling | BSD-3-Clause; python-markdown.github.io |
| PyYAML, MCP Python SDK | Development checks | Their installed/upstream license files |

## Separate RTL-SDR driver process

The optional USB source builds `rtlsdrblog/rtl-sdr-blog` at commit `67d4a4ed54e964be128a69c05bf95625a16c52d2` from <https://github.com/rtlsdrblog/rtl-sdr-blog>. The driver is GPL-2.0-or-later and runs separately from the Python app, communicating through RTL-TCP. This repository provides a build recipe, not a relicensed copy of its source.

If you distribute driver binaries or a built source image, comply with that driver's license and corresponding-source obligations. The pinned upstream source and build recipe identify the source used; retain upstream copyright/license notices.

## Public data

- **CelesTrak:** public GP/OMM elements, <https://celestrak.org/NORAD/elements/>. Follow provider access/use terms and avoid unnecessary refreshes.
- **SatNOGS DB:** transmitters and fallback TLE data, <https://db.satnogs.org/>. Dataset attribution: SatNOGS DB, CC BY-SA; retain applicable attribution/share-alike obligations for redistributed/adapted data. Live provider data is not bundled with the repository.
- **EiBi:** broadcast schedules and transmitter-site reference, <http://www.eibispace.de/>. Provider terms apply. Schedules are downloaded at runtime, not packaged as project-owned data.

Predictions, schedules and energy detection are different kinds of evidence. None guarantees reception or transmitter activity.

## Names and artwork

RTL-SDR, SDR++, ChatGPT, OpenAI, Cloudflare and other names identify interoperability or third-party products. No affiliation or endorsement is claimed. The 2G company mark comes from <https://2-g.net/assets/icons/logo-mark.svg>. The project owner authorized its use for this 2G-supported project.

The GitHub navigation mark is from [Primer Octicons](https://github.com/primer/octicons), under the [MIT license](docs/assets/octicons-LICENSE.txt). GitHub marks belong to GitHub, Inc. and identify the source repository link.
