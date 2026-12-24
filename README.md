<h1 align="center">Onbeat</h1>

<p align="center"><b>Your lyrics, on the beat.</b><br>
Turn your song and any footage into a lyric video for Reels, TikTok, Shorts and YouTube.<br>
Free, open source, and it runs on your own computer.</p>

<p align="center">
<a href="https://github.com/ianmadez/onbeat/releases/latest/download/Onbeat.exe"><b>Download Onbeat.exe</b></a> (Windows 10 and 11, about 2 MB) ·
<a href="https://getonbeat.vercel.app">Website</a> ·
<a href="https://ko-fi.com/ianmadezoss">Ko-fi</a>
</p>

![The five lyric looks, on real Onbeat exports](docs/img/looks.webp)

Drop in a track and some footage. Onbeat finds the beat, writes out your lyrics word by word, cuts the footage on the beat and puts the words on top as they're sung.

- **Free.** No account, no watermark, no subscription.
- **Private.** Your songs, clips and videos stay on your computer. No tracking.
- **Yours to change.** Fix any word, star your favourite moments, pick the look, font, colours and cuts.

## Get it

1. Download **[Onbeat.exe](https://github.com/ianmadez/onbeat/releases/latest/download/Onbeat.exe)** and double-click it.
2. It sets itself up once, while you pick your song and footage. If you already have ffmpeg, uv or the AI models, it uses those.
3. After that it opens in seconds. When there's a new version, an update button shows at the top of the window.

The program isn't signed yet, so Windows may warn you: choose "More info", then "Run anyway". Prefer a folder you can move? Get [Onbeat.zip](https://github.com/ianmadez/onbeat/releases/latest/download/Onbeat.zip), unzip it and open the `Onbeat.exe` inside.

**You'll need:** Windows 10 or 11 and 8 GB of RAM. Setup uses about 2.5 GB of disk without an NVIDIA GPU or about 5 GB with one, plus about 1 GB of AI models on your first song. A GPU makes analysis faster but isn't required.

Mac and Linux: see [docs/install.md](docs/install.md).

## The five steps

### 1. Song

Drop in your track and pick the part you want. Onbeat finds the tempo and every beat, then writes out the words of that part.

![The Song step: tempo, beats and the chosen part of the song](site/public/screens/step-1-song.webp)

### 2. Footage

Upload clips, or paste a YouTube link to a video you have the rights to use. Star the moments you love, or let Onbeat pick them.

![The Footage step: two clips selected, with favourite moments starred](site/public/screens/step-2-footage.webp)

### 3. Style

See all five looks on your own lyrics and footage. Then choose the shape (tall, square or wide), colours, font and cuts. Use any Google Font or your own file.

![The Style step: five looks playing over the footage](site/public/screens/step-3-style.webp)

### 4. Lyrics

Heard it wrong? Type over it. Make one word big, give it its own font, or paste in your own lyrics.

![The Lyrics step: every word in its own box](site/public/screens/step-4-lyrics.webp)

### 5. Export

Check the preview, make the MP4 and save any frame as your cover. Everything you've made is under "Finished videos".

![The Export step: the finished video, ready to download](site/public/screens/step-5-export.webp)

## Privacy

Onbeat goes online only to set itself up, get AI models and fonts, fetch a YouTube link you paste, and check for a new version. The [safety section on the website](https://getonbeat.vercel.app/#safety) lists it all.

## Support it

Onbeat is free. If it helps you, a [Ko-fi tip](https://ko-fi.com/ianmadezoss) keeps it growing. Found a problem? [Tell us here](https://github.com/ianmadez/onbeat/issues).

## For developers

FastAPI, ffmpeg and libass behind a React app, with a small Rust program for the window, setup and updates.

```powershell
# one time
cd backend; python -m venv venv; .\venv\Scripts\pip install -r requirements-dev.txt; cd ..
# every time: starts backend + frontend and opens the app
.\start.bat
```

You also need `ffmpeg` on your PATH (`winget install Gyan.FFmpeg`). `start.bat` installs the frontend packages on first run.

Start with [CONTRIBUTING.md](CONTRIBUTING.md), [ROADMAP.md](ROADMAP.md) and [docs/architecture.md](docs/architecture.md). If you work with Claude Code, read [CLAUDE.md](CLAUDE.md) too.

## License

MIT, see [LICENSE](LICENSE). Bundled fonts keep their own licences (`backend/app/assets/fonts/`). Demo footage from NASA.
