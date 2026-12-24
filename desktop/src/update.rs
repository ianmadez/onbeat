//! New versions from GitHub Releases. Only `app\` and the exe are replaced.

use std::fs;
use std::path::{Path, PathBuf};
use std::time::Duration;

use crate::net::{self, Result};
use crate::setup::{Paths, Tell, unzip};

const LATEST: &str = "https://api.github.com/repos/ianmadez/onbeat/releases/latest";

pub fn installed(p: &Paths) -> String {
    fs::read_to_string(p.app().join("VERSION")).unwrap_or_default().trim().to_string()
}

fn numbers(version: &str) -> Vec<u32> {
    version.trim_start_matches('v').split('.').map(|n| n.parse().unwrap_or(0)).collect()
}

fn newer(a: &str, b: &str) -> bool {
    numbers(a) > numbers(b)
}

/// (version, address of Onbeat.zip) of the latest release.
fn latest() -> Result<(String, String)> {
    let url = std::env::var("ONBEAT_RELEASES").unwrap_or_else(|_| LATEST.into());
    let text = net::get_text(&url, Duration::from_secs(20))?;
    let release: serde_json::Value = serde_json::from_str(&text).map_err(|e| e.to_string())?;
    let version = release["tag_name"].as_str().unwrap_or_default().trim_start_matches('v').to_string();
    let assets = release["assets"].as_array().cloned().unwrap_or_default();
    let zip = assets.iter().find(|a| a["name"] == "Onbeat.zip").and_then(|a| a["browser_download_url"].as_str());
    match zip {
        Some(zip) if !version.is_empty() => Ok((version, zip.to_string())),
        _ => Err("the latest release has no download".into()),
    }
}

/// A newer version than the one here, if there is one.
pub fn available(p: &Paths) -> Option<String> {
    latest().ok().map(|(v, _)| v).filter(|v| newer(v, &installed(p)))
}

/// Download the latest release and put it in place. The server must be stopped.
pub fn install(p: &Paths, tell: Tell) -> Result<()> {
    tell("Looking for the latest version", None);
    let (version, url) = latest()?;
    let work = p.root.join("runtime").join("update");
    let zip = work.join(format!("Onbeat-{version}.zip"));
    let text = format!("Getting Onbeat {version}");
    net::fetch(&url, &zip, &mut |a, b| tell(&text, (b > 0).then(|| a as f64 / b as f64)))?;
    let fresh = work.join("new");
    let _ = fs::remove_dir_all(&fresh);
    unzip(&zip, &fresh)?;
    let new_app = fresh.join("Onbeat").join("app");
    if !new_app.join("VERSION").is_file() || !new_app.join("requirements.core.txt").is_file() {
        return Err("the downloaded update is incomplete".into());
    }
    tell("Putting it in place", None);
    swap(&new_app, &p.app(), &p.root.join("app.old"))?;
    for name in ["README.txt", "LICENSE"] {
        let _ = fs::copy(fresh.join("Onbeat").join(name), p.root.join(name));
    }
    let _ = fs::remove_dir_all(work);
    Ok(())
}

/// Put `new` where `app` is; if that fails, the old one goes back.
fn swap(new: &Path, app: &Path, old: &Path) -> Result<()> {
    let _ = fs::remove_dir_all(old);
    if app.exists() {
        retry(|| fs::rename(app, old)).map_err(|e| format!("the old version is still in use: {e}"))?;
    }
    if let Err(e) = retry(|| fs::rename(new, app)) {
        let _ = fs::rename(old, app);
        return Err(format!("the new version can't be put in place: {e}"));
    }
    let _ = fs::remove_dir_all(old);
    Ok(())
}

/// Virus scanners and OneDrive hold files for a moment.
fn retry(mut step: impl FnMut() -> std::io::Result<()>) -> std::io::Result<()> {
    for _ in 0..20 {
        if step().is_ok() {
            return Ok(());
        }
        std::thread::sleep(Duration::from_millis(250));
    }
    step()
}

/// Replace the running exe with the one that came in `app\`. Windows lets a
/// running program be renamed, not overwritten. Returns the exe to start.
pub fn renew_exe(p: &Paths) -> PathBuf {
    let me = std::env::current_exe().unwrap_or_default();
    let fresh = p.app().join("Onbeat.exe");
    if fs::read(&fresh).ok().is_some_and(|new| fs::read(&me).ok().is_some_and(|now| now != new)) {
        let old = old_exe(&me);
        let _ = fs::remove_file(&old);
        if fs::rename(&me, &old).is_ok() && fs::copy(&fresh, &me).is_err() {
            let _ = fs::rename(&old, &me);
        }
    }
    me
}

/// The exe was downloaded on its own: keep a copy with the rest of Onbeat, and
/// put that in the Start menu, so the download can be thrown away.
pub fn settle(p: &Paths) {
    let me = std::env::current_exe().unwrap_or_default();
    let home = p.root.join("Onbeat.exe");
    if me.parent() == Some(p.root.as_path()) {
        return;
    }
    let fresh = fs::read(p.app().join("Onbeat.exe")).unwrap_or_default();
    if !fresh.is_empty() && fs::read(&home).ok().as_ref() != Some(&fresh) {
        let _ = fs::write(&home, fresh);
    }
    let Some(menu) = std::env::var_os("APPDATA") else { return };
    let link = Path::new(&menu).join("Microsoft/Windows/Start Menu/Programs/Onbeat.lnk");
    if !link.exists() && home.is_file() {
        crate::win::shortcut(&link, &home);
    }
}

/// Opened as `app\Onbeat.exe`: carry on as the exe in the main folder, because
/// updates can't replace `app\` while something in it is running.
pub fn hand_over(root: &Path) -> bool {
    let me = std::env::current_exe().unwrap_or_default();
    if me.parent() != Some(root.join("app").as_path()) {
        return false;
    }
    settle(&Paths { root: root.to_path_buf() });
    std::process::Command::new(root.join("Onbeat.exe")).args(std::env::args_os().skip(1)).spawn().is_ok()
}

fn old_exe(me: &Path) -> PathBuf {
    me.with_extension("old")
}

/// Leftovers of the last update.
pub fn tidy() {
    if let Ok(me) = std::env::current_exe() {
        let _ = fs::remove_file(old_exe(&me));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn versions_compare_as_numbers() {
        assert!(newer("1.10.0", "1.9.9") && newer("v2.0.0", "1.6.0") && newer("1.0.0", ""));
        assert!(!newer("1.6.0", "1.6.0") && !newer("1.5.9", "1.6.0"));
    }

    #[test]
    fn a_failed_swap_puts_the_old_version_back() {
        let dir = std::env::temp_dir().join(format!("onbeat-swap-{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let (new, app, old) = (dir.join("new"), dir.join("app"), dir.join("app.old"));
        fs::create_dir_all(&app).unwrap();
        fs::write(app.join("VERSION"), "1").unwrap();
        assert!(swap(&new, &app, &old).is_err());
        assert_eq!(fs::read_to_string(app.join("VERSION")).unwrap(), "1");
        fs::create_dir_all(&new).unwrap();
        fs::write(new.join("VERSION"), "2").unwrap();
        swap(&new, &app, &old).unwrap();
        assert_eq!(fs::read_to_string(app.join("VERSION")).unwrap(), "2");
        assert!(!old.exists());
        fs::remove_dir_all(dir).unwrap();
    }
}
