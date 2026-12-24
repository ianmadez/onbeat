//! Downloads that carry on where they stopped.

use std::fs::{self, File, OpenOptions};
use std::io::{Read, Write};
use std::path::Path;
use std::time::Duration;

pub type Result<T> = std::result::Result<T, String>;

const AGENT: &str = "Onbeat-desktop";

fn agent(body: Duration) -> ureq::Agent {
    ureq::Agent::config_builder()
        .user_agent(AGENT)
        .timeout_connect(Some(Duration::from_secs(20)))
        .timeout_recv_response(Some(Duration::from_secs(30)))
        // A stalled connection ends here, and the next request carries on.
        .timeout_recv_body(Some(body))
        .http_status_as_error(false)
        .build()
        .into()
}

pub fn get_text(url: &str, wait: Duration) -> Result<String> {
    let mut res = agent(wait).get(url).call().map_err(|e| e.to_string())?;
    if res.status().as_u16() != 200 {
        return Err(format!("{url} answered {}", res.status()));
    }
    res.body_mut().read_to_string().map_err(|e| e.to_string())
}

/// Total size from `Content-Range: bytes 5-9/10`.
fn total_of(range: &str) -> Option<u64> {
    range.rsplit('/').next()?.trim().parse().ok()
}

/// Download `url` to `out`. A half-finished `out.part` is continued, also
/// after a restart. `on` gets (bytes so far, bytes in total).
pub fn fetch(url: &str, out: &Path, on: &mut dyn FnMut(u64, u64)) -> Result<()> {
    if out.exists() {
        return Ok(());
    }
    if let Some(dir) = out.parent() {
        fs::create_dir_all(dir).map_err(|e| e.to_string())?;
    }
    let mut name = out.file_name().unwrap_or_default().to_os_string();
    name.push(".part");
    let part = out.with_file_name(name);
    let mut stuck = 0;
    loop {
        let before = fs::metadata(&part).map(|m| m.len()).unwrap_or(0);
        let problem = match fetch_some(url, &part, before, on) {
            Ok(true) => return fs::rename(&part, out).map_err(|e| e.to_string()),
            Ok(false) => "the connection stopped".to_string(),
            Err(e) => e,
        };
        let after = fs::metadata(&part).map(|m| m.len()).unwrap_or(0);
        stuck = if after > before { 0 } else { stuck + 1 };
        if stuck >= 4 {
            return Err(problem);
        }
        std::thread::sleep(Duration::from_secs(if stuck == 0 { 0 } else { 2 * stuck }));
    }
}

/// One request's worth. `true` once the file is complete.
fn fetch_some(url: &str, part: &Path, have: u64, on: &mut dyn FnMut(u64, u64)) -> Result<bool> {
    let mut req = agent(Duration::from_secs(120)).get(url);
    if have > 0 {
        req = req.header("Range", format!("bytes={have}-"));
    }
    let mut res = req.call().map_err(|e| e.to_string())?;
    let header = |name: &str| res.headers().get(name).and_then(|v| v.to_str().ok()).map(str::to_string);
    let length = header("content-length").and_then(|v| v.parse::<u64>().ok());
    let range = header("content-range").and_then(|v| total_of(&v));
    let (mut at, total) = match res.status().as_u16() {
        206 => (have, range.or(length.map(|l| l + have))),
        200 => (0, length), // no resuming here: start over
        416 => {
            // all there already, or a leftover from another file
            if range == Some(have) {
                return Ok(true);
            }
            fs::remove_file(part).map_err(|e| e.to_string())?;
            return Ok(false);
        }
        code => return Err(format!("the download answered {code}")),
    };
    let mut file: File = OpenOptions::new()
        .create(true)
        .write(true)
        .append(at > 0)
        .truncate(at == 0)
        .open(part)
        .map_err(|e| e.to_string())?;
    let mut body = res.body_mut().with_config().limit(u64::MAX).reader();
    let mut buf = vec![0u8; 1 << 17];
    loop {
        let n = match body.read(&mut buf) {
            Ok(0) => break,
            Ok(n) => n,
            Err(_) => return Ok(false), // keep what arrived, ask for the rest
        };
        file.write_all(&buf[..n]).map_err(|e| format!("can't write to the disk: {e}"))?;
        at += n as u64;
        on(at, total.unwrap_or(0));
    }
    Ok(total.is_none_or(|t| at == t))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::{BufRead, BufReader};
    use std::net::TcpListener;

    /// A server that hangs up after `chunk` bytes of every answer.
    fn flaky(data: Vec<u8>, chunk: usize, ranges: bool) -> String {
        let server = TcpListener::bind("127.0.0.1:0").unwrap();
        let url = format!("http://{}/file", server.local_addr().unwrap());
        std::thread::spawn(move || {
            for stream in server.incoming() {
                let mut stream = stream.unwrap();
                let mut from = 0;
                for line in BufReader::new(stream.try_clone().unwrap()).lines() {
                    let line = line.unwrap().to_lowercase();
                    if let Some(r) = line.strip_prefix("range: bytes=") {
                        from = r.trim_end_matches('-').parse().unwrap();
                    }
                    if line.is_empty() {
                        break;
                    }
                }
                let size = data.len();
                if ranges && from >= size {
                    let _ = write!(stream, "HTTP/1.1 416 No\r\nContent-Range: bytes */{size}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n");
                    continue;
                }
                if !ranges {
                    from = 0;
                }
                let status = if from > 0 { "206 Partial" } else { "200 OK" };
                let _ = write!(stream, "HTTP/1.1 {status}\r\nContent-Length: {}\r\nContent-Range: bytes {from}-{}/{size}\r\nConnection: close\r\n\r\n", size - from, size - 1);
                let _ = stream.write_all(&data[from..size.min(from + chunk)]);
            }
        });
        url
    }

    fn scratch(name: &str) -> std::path::PathBuf {
        let dir = std::env::temp_dir().join(format!("onbeat-net-{name}-{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        dir
    }

    #[test]
    fn carries_on_after_every_hang_up() {
        let data: Vec<u8> = (0..1_000_000u32).map(|i| (i % 251) as u8).collect();
        let dir = scratch("resume");
        let out = dir.join("a.bin");
        fs::write(dir.join("a.bin.part"), &data[..1234]).unwrap(); // from last time
        let mut last = (0, 0);
        fetch(&flaky(data.clone(), 300_000, true), &out, &mut |a, b| last = (a, b)).unwrap();
        assert!(fs::read(&out).unwrap() == data);
        assert_eq!(last, (1_000_000, 1_000_000));
        fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn a_finished_part_is_recognised_and_a_wrong_one_replaced() {
        let data = vec![7u8; 5000];
        let dir = scratch("parts");
        let url = flaky(data.clone(), usize::MAX, true);
        fs::write(dir.join("full.part"), &data).unwrap();
        fetch(&url, &dir.join("full"), &mut |_, _| ()).unwrap();
        fs::write(dir.join("long.part"), vec![1u8; 9000]).unwrap();
        fetch(&url, &dir.join("long"), &mut |_, _| ()).unwrap();
        assert!(fs::read(dir.join("full")).unwrap() == data && fs::read(dir.join("long")).unwrap() == data);
        fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn servers_without_resuming_start_over() {
        let data = vec![9u8; 5000];
        let dir = scratch("norange");
        fs::write(dir.join("a.part"), [1u8; 100]).unwrap();
        fetch(&flaky(data.clone(), usize::MAX, false), &dir.join("a"), &mut |_, _| ()).unwrap();
        assert!(fs::read(dir.join("a")).unwrap() == data);
        fs::remove_dir_all(dir).unwrap();
    }
}
