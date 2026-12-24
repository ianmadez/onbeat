//! Gets everything Onbeat needs onto the computer, and starts its server.
//!
//! Layout (the same as before there was an exe, so old installs carry on):
//!   app\      Onbeat itself (replaced by updates)
//!   tools\    uv + ffmpeg
//!   runtime\  Python + packages
//!   storage\  songs, projects, videos, fonts (never touched by updates)

use std::fs;
use std::net::TcpListener;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::time::Duration;

use serde_json::json;

use crate::net::{self, Result};
use crate::win;

const PYTHON: &str = "3.13";
const UV: &str = "https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip";
const FFMPEG: &str = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip";
const TORCH: [(&str, &str); 3] = [("torch", "2.6.0"), ("torchaudio", "2.6.0"), ("torchvision", "0.21.0")];
const NEEDS: &str = "import torch, torchaudio, whisperx, demucs, librosa, faster_whisper, fastapi, uvicorn, fontTools, yt_dlp";

/// What the window shows while it works: text and 0..1, or no number.
pub type Tell<'a> = &'a mut dyn FnMut(&str, Option<f64>);

pub struct Paths {
    pub root: PathBuf,
}

impl Paths {
    pub fn app(&self) -> PathBuf {
        self.root.join("app")
    }
    pub fn runtime(&self) -> PathBuf {
        self.root.join("runtime")
    }
    pub fn storage(&self) -> PathBuf {
        self.root.join("storage")
    }
    /// How far the audio AI is; the server reads it (`backend/app/api/setup.py`).
    pub fn status(&self) -> PathBuf {
        self.runtime().join("setup.json")
    }
    fn stamp(&self, name: &str) -> PathBuf {
        self.runtime().join(format!("{name}.installed.txt"))
    }
}

/// Which folder Onbeat lives in.
pub fn find_root() -> PathBuf {
    if let Some(root) = std::env::var_os("ONBEAT_ROOT") {
        return root.into();
    }
    let beside = std::env::current_exe().ok().and_then(|e| e.parent().map(Path::to_path_buf)).unwrap_or_default();
    let home = std::env::var_os("LOCALAPPDATA").map(|dir| Path::new(&dir).join("Onbeat"));
    let user = std::env::var_os("USERPROFILE").map(PathBuf::from);
    let places: Vec<PathBuf> = user.iter().flat_map(|u| ["Downloads", "Desktop", "Documents"].map(|d| u.join(d))).collect();
    root_for(&beside, home.as_deref(), &places)
}

/// The install around the exe; else the one in the user's app folder; else an
/// Onbeat folder with its packages near the exe or in one of `places`, so a
/// newly downloaded exe doesn't download them all again.
fn root_for(beside: &Path, home: Option<&Path>, places: &[PathBuf]) -> PathBuf {
    let here = |root: &Path| root.join("app").join("VERSION").is_file();
    if here(beside) {
        return beside.to_path_buf();
    }
    // `app\Onbeat.exe` is the copy that updates bring; people open that one too
    if let Some(root) = beside.parent().filter(|r| beside.file_name().is_some_and(|n| n.eq_ignore_ascii_case("app")) && here(r)) {
        return root.to_path_buf();
    }
    let Some(home) = home else { return beside.to_path_buf() };
    if here(home) {
        return home.to_path_buf();
    }
    let set_up = |r: &PathBuf| here(r) && (r.join("python-path.txt").is_file() || r.join("runtime/venv/Scripts/python.exe").is_file());
    [beside.to_path_buf()].iter().chain(places).map(|d| d.join("Onbeat")).find(set_up).unwrap_or_else(|| home.to_path_buf())
}

pub struct Tools {
    uv: PathBuf,
    own_uv: bool,
    ffmpeg: PathBuf,
    ffprobe: PathBuf,
}

fn on_path(exe: &str) -> Option<PathBuf> {
    std::env::split_paths(&std::env::var_os("PATH")?).map(|d| d.join(exe)).find(|p| p.is_file())
}

pub fn unzip(zip: &Path, to: &Path) -> Result<()> {
    let file = fs::File::open(zip).map_err(|e| e.to_string())?;
    let done = zip::ZipArchive::new(file).and_then(|mut z| z.extract(to));
    done.map_err(|e| {
        let _ = fs::remove_file(zip); // damaged: get it again next time
        format!("a download was damaged ({e})")
    })
}

fn find_file(dir: &Path, name: &str) -> Option<PathBuf> {
    fs::read_dir(dir).ok()?.flatten().map(|e| e.path()).find_map(|p| match p.is_dir() {
        true => find_file(&p, name),
        false => (p.file_name()? == name).then_some(p),
    })
}

fn share(have: u64, total: u64) -> Option<f64> {
    (total > 0).then(|| have as f64 / total as f64)
}

fn mb(n: u64) -> u64 {
    n / 1_000_000
}

fn get_tools(p: &Paths, tell: Tell) -> Result<Tools> {
    let tools = p.root.join("tools");
    let mut uv = tools.join("uv").join("uv.exe");
    let mut own_uv = true;
    if !uv.is_file() {
        if let Some(found) = on_path("uv.exe") {
            (uv, own_uv) = (found, false);
        } else {
            let zip = tools.join("uv.zip");
            net::fetch(UV, &zip, &mut |a, b| tell("Getting the installer helper", share(a, b)))?;
            unzip(&zip, &tools.join("uv"))?;
            let _ = fs::remove_file(zip);
        }
    }
    let dir = tools.join("ffmpeg");
    let (mut ffmpeg, mut ffprobe) = (dir.join("ffmpeg.exe"), dir.join("ffprobe.exe"));
    if !(ffmpeg.is_file() && ffprobe.is_file()) {
        if let (Some(a), Some(b)) = (on_path("ffmpeg.exe"), on_path("ffprobe.exe")) {
            (ffmpeg, ffprobe) = (a, b);
        } else {
            let (zip, tmp) = (tools.join("ffmpeg.zip"), tools.join("ffmpeg.new"));
            net::fetch(FFMPEG, &zip, &mut |a, b| tell("Getting the video engine", share(a, b)))?;
            let _ = fs::remove_dir_all(&tmp);
            unzip(&zip, &tmp)?;
            fs::create_dir_all(&dir).map_err(|e| e.to_string())?;
            for (name, to) in [("ffmpeg.exe", &ffmpeg), ("ffprobe.exe", &ffprobe)] {
                let from = find_file(&tmp, name).ok_or("the video engine download is incomplete")?;
                fs::rename(from, to).map_err(|e| e.to_string())?;
            }
            let _ = fs::remove_dir_all(tmp);
            let _ = fs::remove_file(zip);
        }
    }
    Ok(Tools { uv, own_uv, ffmpeg, ffprobe })
}

/// A Python that already runs Onbeat (developers): `ONBEAT_PYTHON`, or a
/// `python-path.txt` next to the exe.
fn existing_python(p: &Paths) -> Option<PathBuf> {
    let named = std::env::var("ONBEAT_PYTHON").ok().or_else(|| fs::read_to_string(p.root.join("python-path.txt")).ok())?;
    let python = PathBuf::from(named.trim_start_matches('\u{feff}').trim().trim_matches('"'));
    if !python.is_file() {
        return None;
    }
    // Importing it all takes half a minute, so only when something changed.
    let lists = ["core", "ai", "nodeps"].map(|n| read(&p.app().join(format!("requirements.{n}.txt"))));
    let want = format!("{}\n{}", python.display(), lists.join("\n"));
    if read(&p.stamp("existing")) == want {
        return Some(python);
    }
    let works = win::quiet(&python).args(["-c", NEEDS]).output().is_ok_and(|o| o.status.success());
    if works {
        let _ = fs::write(p.stamp("existing"), want);
    }
    works.then_some(python)
}

fn log(p: &Paths, name: &str) -> Stdio {
    let file = fs::OpenOptions::new().create(true).append(true).open(p.runtime().join(name));
    file.map_or_else(|_| Stdio::null(), Stdio::from)
}

fn uv(p: &Paths, t: &Tools, args: &[&str], what: &str) -> Result<()> {
    let mut cmd = win::quiet(&t.uv);
    cmd.args(args).env("UV_PYTHON_INSTALL_DIR", p.runtime().join("python"));
    cmd.env("UV_LINK_MODE", "copy"); // OneDrive folders can't hardlink
    if t.own_uv {
        cmd.env("UV_CACHE_DIR", p.runtime().join("cache"));
    }
    let done = cmd.stdout(log(p, "setup.log")).stderr(log(p, "setup.log")).status().map_err(|e| format!("{what}: {e}"))?;
    if done.success() { Ok(()) } else { Err(format!("{what} didn't work. Details are in runtime\\setup.log")) }
}

fn read(path: &Path) -> String {
    fs::read_to_string(path).unwrap_or_default()
}

pub struct Ready {
    pub python: PathBuf,
    pub tools: Tools,
    /// Python came with everything; there's nothing to install.
    complete: bool,
}

/// Everything except the audio AI: enough to open Onbeat.
pub fn basics(p: &Paths, tell: Tell) -> Result<Ready> {
    for dir in [p.runtime(), p.storage()] {
        fs::create_dir_all(&dir).map_err(|e| format!("can't make the folder {}: {e}", dir.display()))?;
    }
    tell("Checking what's already here", None);
    let tools = get_tools(p, tell)?;
    tell("Checking what's already here", None);
    if let Some(python) = existing_python(p) {
        return Ok(Ready { python, tools, complete: true });
    }
    let venv = p.runtime().join("venv");
    let python = venv.join("Scripts").join("python.exe");
    let list = p.app().join("requirements.core.txt");
    let want = format!("{PYTHON}\n{}", read(&list));
    if !python.is_file() || read(&p.stamp("core")) != want {
        tell("Installing Python", None);
        let venv = venv.to_string_lossy();
        uv(p, &tools, &["venv", &venv, "--python", PYTHON, "--allow-existing", "--quiet"], "Installing Python")?;
        tell("Installing Onbeat's packages (about 150 MB)", None);
        let (py, list) = (python.to_string_lossy(), list.to_string_lossy());
        uv(p, &tools, &["pip", "install", "--python", &py, "--no-deps", "-r", &list], "Installing the packages")?;
        fs::write(p.stamp("core"), want).map_err(|e| e.to_string())?;
    }
    Ok(Ready { python, tools, complete: false })
}

pub fn write_status(p: &Paths, ready: bool, text: &str, progress: Option<f64>, update: Option<&str>) {
    let body = json!({ "ready": ready, "text": text, "progress": progress, "update": update }).to_string();
    let tmp = p.runtime().join("setup.json.new");
    if fs::write(&tmp, body).is_ok() {
        let _ = fs::rename(tmp, p.status());
    }
}

fn flavour() -> String {
    std::env::var("ONBEAT_TORCH").ok().unwrap_or_else(|| {
        let system = std::env::var_os("SystemRoot").map(|r| Path::new(&r).join("System32").join("nvidia-smi.exe").is_file());
        let nvidia = system == Some(true) || on_path("nvidia-smi.exe").is_some();
        if nvidia { "cu124" } else { "cpu" }.to_string()
    })
}

fn ai_wanted(p: &Paths, flavour: &str) -> String {
    let lists = ["requirements.ai.txt", "requirements.nodeps.txt"].map(|n| read(&p.app().join(n)));
    format!("{PYTHON} {flavour} {TORCH:?}\n{}\n{}", lists[0], lists[1])
}

pub fn ai_ready(p: &Paths, r: &Ready) -> bool {
    r.complete || read(&p.stamp("ai")) == ai_wanted(p, &flavour())
}

/// Already in Onbeat's own Python? (`RECORD` is there once it's fully installed.)
fn has_package(p: &Paths, name: &str, version: &str) -> bool {
    p.runtime().join(format!("venv/Lib/site-packages/{name}-{version}.dist-info/RECORD")).is_file()
}

/// The audio AI, while Onbeat is already open.
pub fn audio_ai(p: &Paths, r: &Ready, tell: Tell) -> Result<()> {
    if ai_ready(p, r) {
        return Ok(());
    }
    let flavour = flavour();
    let wheels = p.runtime().join("wheels");
    let mut files = Vec::new();
    for (name, version) in TORCH {
        if has_package(p, name, &format!("{version}+{flavour}")) {
            continue;
        }
        let file = format!("{name}-{version}+{flavour}-cp313-cp313-win_amd64.whl");
        let url = format!("https://download.pytorch.org/whl/{flavour}/{}", file.replace('+', "%2B"));
        let to = wheels.join(&file);
        net::fetch(&url, &to, &mut |a, b| {
            tell(&format!("Downloading the audio AI ({} of {} MB)", mb(a), mb(b)), share(a, b).map(|s| s * 0.8))
        })?;
        files.push(to.to_string_lossy().into_owned());
    }
    tell("Installing the audio AI", Some(0.82));
    let py = r.python.to_string_lossy().into_owned();
    if !files.is_empty() {
        let mut args = vec!["pip", "install", "--python", &py, "--no-deps"];
        args.extend(files.iter().map(String::as_str));
        if let Err(e) = uv(p, &r.tools, &args, "Installing the audio AI") {
            let _ = fs::remove_dir_all(&wheels); // maybe damaged: get it again
            return Err(e);
        }
    }
    for (list, at) in [("requirements.ai.txt", 0.88), ("requirements.nodeps.txt", 0.97)] {
        tell("Installing the audio AI", Some(at));
        let list = p.app().join(list).to_string_lossy().into_owned();
        uv(p, &r.tools, &["pip", "install", "--python", &py, "--no-deps", "-r", &list], "Installing the audio AI")?;
    }
    fs::write(p.stamp("ai"), ai_wanted(p, &flavour)).map_err(|e| e.to_string())?;
    let _ = fs::remove_dir_all(wheels);
    if r.tools.own_uv {
        let _ = fs::remove_dir_all(p.runtime().join("cache")); // about 2 GB, only needed to install
    }
    Ok(())
}

pub fn healthy(port: u16) -> bool {
    net::get_text(&format!("http://127.0.0.1:{port}/api/health"), Duration::from_secs(2)).is_ok_and(|t| t.contains("\"ok\""))
}

/// The usual port, or the next free one if another program has it.
pub fn pick_port() -> u16 {
    let first = std::env::var("ONBEAT_PORT").ok().and_then(|v| v.parse().ok()).unwrap_or(8000);
    (first..first + 20).find(|&port| TcpListener::bind(("127.0.0.1", port)).is_ok()).unwrap_or(first)
}

pub fn start_server(p: &Paths, r: &Ready, port: u16) -> Result<Child> {
    let mut path = vec![r.tools.ffmpeg.parent().unwrap_or(Path::new("")).to_path_buf()]; // yt-dlp looks there
    path.extend(std::env::split_paths(&std::env::var_os("PATH").unwrap_or_default()));
    let _ = fs::remove_file(p.runtime().join("server.log"));
    let mut cmd: Command = win::quiet(&r.python);
    cmd.current_dir(p.app().join("backend"))
        .args(["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--log-level", "warning", "--port", &port.to_string()])
        .env("ONBEAT_STORAGE", p.storage())
        .env("ONBEAT_FFMPEG", &r.tools.ffmpeg)
        .env("ONBEAT_FFPROBE", &r.tools.ffprobe)
        .env("ONBEAT_SETUP", p.status())
        .env("PATH", std::env::join_paths(path).map_err(|e| e.to_string())?)
        .env("PYTHONUTF8", "1")
        .stdin(Stdio::null())
        .stdout(log(p, "server.log"))
        .stderr(log(p, "server.log"));
    let mut child = cmd.spawn().map_err(|e| format!("Onbeat's engine can't start: {e}"))?;
    win::die_with_us(&child);
    for _ in 0..450 {
        if healthy(port) {
            return Ok(child);
        }
        if let Ok(Some(_)) = child.try_wait() {
            return Err("Onbeat's engine stopped while starting. Details are in runtime\\server.log".into());
        }
        std::thread::sleep(Duration::from_millis(200));
    }
    let _ = child.kill();
    Err("Onbeat's engine didn't answer after 90 seconds".into())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn folder(name: &str) -> PathBuf {
        let dir = std::env::temp_dir().join(format!("onbeat-{name}-{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        dir
    }

    fn install(root: &Path) {
        fs::create_dir_all(root.join("app")).unwrap();
        fs::write(root.join("app/VERSION"), "1").unwrap();
    }

    #[test]
    fn finds_the_onbeat_that_is_already_there() {
        let dir = folder("root");
        let (downloads, home, desk) = (dir.join("Downloads"), dir.join("Local/Onbeat"), dir.join("Desktop"));
        let zip = downloads.join("Onbeat");
        let places = [downloads.clone(), desk.clone()];
        assert_eq!(root_for(&downloads, Some(&home), &places), home); // nothing yet
        install(&zip);
        assert_eq!(root_for(&zip, Some(&home), &places), zip); // next to the exe
        assert_eq!(root_for(&zip.join("app"), Some(&home), &places), zip); // the exe inside app\
        assert_eq!(root_for(&desk, Some(&home), &places), home); // unzipped, never set up
        fs::write(zip.join("python-path.txt"), "x").unwrap();
        assert_eq!(root_for(&desk, Some(&home), &places), zip); // set up: use its packages
        install(&home);
        assert_eq!(root_for(&desk, Some(&home), &places), home);
        fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn a_package_counts_once_fully_installed() {
        let p = Paths { root: folder("pkg") };
        let info = p.runtime().join("venv/Lib/site-packages/torch-2.6.0+cpu.dist-info");
        fs::create_dir_all(&info).unwrap();
        assert!(!has_package(&p, "torch", "2.6.0+cpu"));
        fs::write(info.join("RECORD"), "").unwrap();
        assert!(has_package(&p, "torch", "2.6.0+cpu") && !has_package(&p, "torch", "2.6.0+cu124"));
        fs::remove_dir_all(p.root).unwrap();
    }
}
