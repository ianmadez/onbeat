Put the VirusTotal screenshot of the current `Onbeat.exe` here as `virustotal.png` (or .jpg, .webp).
Then add `"scan": { "flagged": 0, "engines": 70, "date": "24 December 2026" }` to `../release.json`.
The scan button on the page appears once both are there.
`../release.json` holds the version and SHA-256 it belongs to; `scripts/package_release.py` updates it.
