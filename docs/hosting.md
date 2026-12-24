# Hosting and distribution (Phase 3)

## Live
- Landing page: https://getonbeat.vercel.app (Vercel project `onbeat`; `onbeat.vercel.app` belongs to someone else)
- Repo: https://github.com/ianmadez/onbeat (public)
- Deploy the landing page (project root dir is `site`):
  ```
  cd site; npm run build; cd ..
  rm -rf .vercel/output; mkdir -p .vercel/output/static; cp -r site/dist/. .vercel/output/static/; echo '{"version":3}' > .vercel/output/config.json
  vercel deploy --prebuilt --prod --yes
  ```
  Auto-deploy on push needs the Vercel GitHub App installed on `ianmadez/onbeat` (one click at https://github.com/apps/vercel). The project already has root `site` and the right install/build commands.
- The download button serves the newest release's `Onbeat.exe`; the zip is a link under it.
- After each release: put a VirusTotal screenshot of the published exe in `site/src/scan/` as `virustotal.webp` or `.png` (delete the old one), add `scan` to `site/src/release.json` (see the README there), then deploy. `package_release.py` writes the version and SHA-256 to `site/src/release.json`.

## The key fact
Onbeat runs **on the artist's computer** (torch, demucs, whisper, ffmpeg). Running it in the cloud for everyone would mean paying for GPUs per render, which you can't keep free. So "hosting" only means the landing page and the download, and both of those can be $0.

## Recommended setup ($0)
| Piece | Use | Why |
| :--- | :--- | :--- |
| Code and releases | **GitHub** public repo plus **GitHub Releases** | free bandwidth, versioned zips, the update script reads its API |
| Landing and download page | **Cloudflare Pages**, **Vercel Hobby** or **GitHub Pages** (a static site in `site/`) | free, custom domain, deploys on push |
| "Download" button | links to `https://github.com/<you>/onbeat/releases/latest/download/Onbeat.zip` | always the newest version, no re-deploy |
| Donations | **Ko-fi**: https://ko-fi.com/ianmadezoss | 0% fee on one-off tips, no backend needed |
| Domain (optional) | about $10/yr, e.g. `onbeat.app` if it's free | the only real cost |

The download page should have: one big button that detects Windows or Mac, a 3-step picture guide (unzip, double-click, wait for the browser), a 30-second demo reel, the system requirements, a donate button and a "Having trouble?" link to GitHub Discussions.

## Why not Firebase Storage
New projects need the paid Blaze plan for Cloud Storage, and egress is billed per GB. A 100 MB zip × 10k downloads ≈ 1 TB, which costs real money. GitHub Releases does the same job for free.

## Your repo idea, adjusted
The repo is fine as the **source**. It just shouldn't be the **download**. Users get a Release zip with `Onbeat.exe` ([install.md](install.md)), and the repo stays for contributors.

## Later, if you want a "try in browser" demo
A hosted demo that renders one fixed 10-second sample is cheap to fake with a pre-rendered video. A real cloud render tier would be a paid product, not this free app.
