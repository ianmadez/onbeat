# Onbeat

Turn your song into a beat-synced lyric video in a few clicks. Free and open source, and it runs on your own computer.

Drop in a track and some footage. Onbeat finds the beat, transcribes your lyrics word by word, cuts the footage on the beat and burns the lyrics in. You get an MP4 that's ready for Reels, TikTok and Shorts.

- **Free.** No account, no watermark, no subscription.
- **Private.** Your music never leaves your computer.
- **Yours to edit.** Fix any lyric, move any cut, then pick a style and export.

![Onbeat: pick a lyric style and font, with a live Reels-style preview](docs/img/step-3-style.png)

<p align="center"><a href="https://getonbeat.vercel.app"><b>getonbeat.vercel.app</b></a> · <a href="https://github.com/ianmadez/onbeat/releases/latest/download/Onbeat.zip">Download for Windows</a> · <a href="https://ko-fi.com/ianmadezoss">Ko-fi</a></p>

## Get it (Windows)

1. Download **[Onbeat.zip](https://github.com/ianmadez/onbeat/releases/latest/download/Onbeat.zip)** (also on [getonbeat.vercel.app](https://getonbeat.vercel.app)).
2. Unzip it anywhere, for example your Desktop.
3. Double-click **`Onbeat.exe`**.

The first launch sets itself up, one time only. It reuses anything already on your PC (Python, ffmpeg, uv, AI models) and downloads only what's missing. After that it opens in seconds, in its own window. A button at the top of the window tells you when there is a newer version. Windows may warn that it does not know the program: choose "More info", then "Run anyway".

**You'll need:** Windows 10 or 11 and 8 GB of RAM. Disk: about 2.5 GB without an NVIDIA GPU or about 5 GB with one, plus about 1 GB of AI models on your first song. An NVIDIA GPU makes analysis much faster but isn't required.

Mac and Linux: see [docs/install.md](docs/install.md).

## How to use it

![Step 1: drop in your song](docs/img/step-1-song.png)

![Step 2: paste a YouTube link or upload clips](docs/img/step-2-footage.png)


1. **Song.** Upload your track and trim the part you want (15 to 60 seconds works best).
2. **Lyrics.** Onbeat transcribes them. Fix any wrong word in the editor.
3. **Footage.** Add your clips (or a link to a video you have the rights to).
4. **Style.** Pick a template and a font, and watch the preview.
5. **Export.** Hit render. The MP4 lands in the `storage/outputs` folder.

## Support it

Onbeat is free. If it saves you time, a [Ko-fi tip](https://ko-fi.com/ianmadezoss) keeps it growing.

## For developers

```powershell
# one time
cd backend; python -m venv venv; .\venv\Scripts\pip install -r requirements-dev.txt; cd ..
# every time: starts backend + frontend and opens the app
.\start.bat
```

You also need `ffmpeg` on your PATH (`winget install Gyan.FFmpeg`). `start.bat` installs the frontend packages on first run. Start with [ROADMAP.md](ROADMAP.md) and [docs/architecture.md](docs/architecture.md). Contributors working with Claude Code should read [CLAUDE.md](CLAUDE.md).

## License

MIT, see [LICENSE](LICENSE). Bundled fonts keep their own licences (`backend/app/assets/fonts/`).
