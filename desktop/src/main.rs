//! Onbeat.exe: the window, first-time setup, updates, and the Python server
//! behind it. The app itself is the web UI in `frontend/` and the server in
//! `backend/`; this only looks after them.

#![windows_subsystem = "windows"]

mod net;
mod setup;
mod update;
mod win;

use std::process::Child;
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use serde_json::json;
use tao::dpi::LogicalSize;
use tao::event::{Event, WindowEvent};
use tao::event_loop::{ControlFlow, EventLoopBuilder, EventLoopProxy};
use tao::window::{Icon, WindowBuilder};
use wry::{NewWindowResponse, WebContext, WebViewBuilder};

use setup::{Paths, Ready};

const TITLE: &str = "Onbeat";
const PAGE: &str = include_str!("setup.html");
const REPORT: &str = "https://github.com/ianmadez/onbeat/issues";

enum Do {
    /// Text and progress on the setup page.
    Tell(String, Option<f64>),
    Failed(String),
    Open(String),
    /// Back to the setup page.
    Setup,
    Work(Job),
    Restart,
    Exit,
}

#[derive(Clone, Copy, PartialEq)]
enum Job {
    Start,
    Update,
}

#[derive(Default)]
struct Engine {
    server: Option<Child>,
    port: u16,
    /// Goes up when the server is stopped on purpose, so its watcher lets go.
    round: u32,
}

impl Engine {
    fn stop(&mut self) {
        self.round += 1;
        if let Some(mut child) = self.server.take() {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
}

type Shared = Arc<Mutex<Engine>>;

fn main() {
    let root = setup::find_root();
    if update::hand_over(&root) {
        return;
    }
    let updated = std::env::args().any(|a| a == "--updated");
    let until = Instant::now() + Duration::from_secs(if updated { 15 } else { 0 });
    while !win::only_one(&root) {
        if Instant::now() >= until {
            win::show_open_window(TITLE);
            return;
        }
        std::thread::sleep(Duration::from_millis(200)); // the old one is still closing
    }
    update::tidy();
    let paths = Arc::new(Paths { root });
    let engine: Shared = Arc::default();

    let events = EventLoopBuilder::<Do>::with_user_event().build();
    let send = events.create_proxy();
    let hidden = std::env::var_os("ONBEAT_HIDDEN").is_some(); // for tests
    let window = WindowBuilder::new()
        .with_title(TITLE)
        .with_inner_size(LogicalSize::new(1280.0, 860.0))
        .with_min_inner_size(LogicalSize::new(480.0, 560.0))
        .with_window_icon(icon())
        .with_visible(!hidden)
        .build(&events)
        .expect("a window");

    let mut context = WebContext::new(Some(paths.runtime().join("webview")));
    let page = {
        let (ipc, engine) = (send.clone(), engine.clone());
        WebViewBuilder::new_with_web_context(&mut context)
            .with_html(PAGE)
            .with_background_color((9, 10, 14, 255))
            .with_ipc_handler(move |message| {
                let _ = match message.body().as_str() {
                    "retry" => ipc.send_event(Do::Work(Job::Start)),
                    "update" => ipc.send_event(Do::Work(Job::Update)),
                    "report" => {
                        win::open(REPORT);
                        Ok(())
                    }
                    _ => Ok(()),
                };
            })
            .with_navigation_handler(move |url| {
                let port = engine.lock().unwrap().port;
                let ours = !url.starts_with("http") || url.starts_with(&format!("http://127.0.0.1:{port}/"));
                if !ours {
                    win::open(&url);
                }
                ours
            })
            .with_new_window_req_handler(|url, _| {
                win::open(&url);
                NewWindowResponse::Deny
            })
            .build(&window)
    };
    let page = match page {
        Ok(page) => page,
        Err(e) => {
            win::alert(&format!("Onbeat needs Microsoft Edge WebView2 to show its window. Get it from microsoft.com/edge/webview2, then open Onbeat again.\n\n{e}"));
            return;
        }
    };

    // `Onbeat.exe --update` gets the latest version first, like the button does
    let first = if std::env::args().any(|a| a == "--update") { Job::Update } else { Job::Start };
    work(first, &paths, &engine, &send);
    let mut closing = false;
    events.run(move |event, _, flow| {
        *flow = ControlFlow::Wait;
        match event {
            Event::UserEvent(Do::Tell(text, progress)) => {
                let _ = page.evaluate_script(&format!("window.tell?.({})", json!({ "text": text, "progress": progress })));
            }
            Event::UserEvent(Do::Failed(text)) => {
                let _ = page.evaluate_script(&format!("window.tell?.({})", json!({ "text": text, "failed": true })));
            }
            Event::UserEvent(Do::Open(url)) => {
                let _ = page.load_url(&url);
            }
            Event::UserEvent(Do::Setup) => {
                let _ = page.load_html(PAGE);
            }
            Event::UserEvent(Do::Work(job)) => {
                if job == Job::Update {
                    let _ = page.evaluate_script("window.dispatchEvent(new Event('pagehide'))");
                }
                work(job, &paths, &engine, &send);
            }
            Event::UserEvent(Do::Restart) => {
                let exe = update::renew_exe(&paths);
                let _ = std::process::Command::new(exe).arg("--updated").spawn();
                *flow = ControlFlow::Exit;
            }
            Event::UserEvent(Do::Exit) => {
                engine.lock().unwrap().stop();
                *flow = ControlFlow::Exit;
            }
            Event::WindowEvent { event: WindowEvent::CloseRequested, .. } if !closing => {
                let port = engine.lock().unwrap().port;
                if busy(port) && !win::ask("Onbeat is still making your video. Close it anyway?") {
                    return;
                }
                closing = true;
                // the page saves the project one last time
                let _ = page.evaluate_script("window.dispatchEvent(new Event('pagehide'))");
                window.set_visible(false);
                let send = send.clone();
                std::thread::spawn(move || {
                    std::thread::sleep(Duration::from_millis(600));
                    let _ = send.send_event(Do::Exit);
                });
            }
            _ => {}
        }
    });
}

/// Is a video being made right now?
fn busy(port: u16) -> bool {
    let url = format!("http://127.0.0.1:{port}/api/setup");
    port != 0 && net::get_text(&url, Duration::from_secs(1)).is_ok_and(|t| t.contains("\"busy\":true"))
}

fn work(job: Job, paths: &Arc<Paths>, engine: &Shared, send: &EventLoopProxy<Do>) {
    let (paths, engine, send) = (paths.clone(), engine.clone(), send.clone());
    std::thread::spawn(move || {
        let done = match job {
            Job::Start => start(&paths, &engine, &send),
            Job::Update => replace(&paths, &engine, &send),
        };
        if let Err(problem) = done {
            let _ = send.send_event(Do::Failed(problem));
        }
    });
}

fn teller(send: &EventLoopProxy<Do>) -> impl FnMut(&str, Option<f64>) + use<> {
    let send = send.clone();
    let mut last = (Instant::now() - Duration::from_secs(1), String::new());
    move |text, progress| {
        // downloads report thousands of times a second
        if last.1 != text || last.0.elapsed() > Duration::from_millis(200) {
            last = (Instant::now(), text.to_string());
            let _ = send.send_event(Do::Tell(text.to_string(), progress));
        }
    }
}

fn start(paths: &Arc<Paths>, engine: &Shared, send: &EventLoopProxy<Do>) -> net::Result<()> {
    let mut tell = teller(send);
    if !paths.app().join("VERSION").is_file() {
        std::fs::create_dir_all(paths.runtime()).map_err(|e| e.to_string())?;
        update::install(paths, &mut tell)?; // just the exe was downloaded
    }
    update::settle(paths);
    let ready = setup::basics(paths, &mut tell)?;
    let ai = setup::ai_ready(paths, &ready);
    setup::write_status(paths, ai, if ai { "" } else { "Getting the audio AI ready" }, None, None);
    tell("Opening Onbeat", None);

    let port = setup::pick_port();
    let child = setup::start_server(paths, &ready, port)?;
    let round = {
        let mut engine = engine.lock().unwrap();
        engine.server = Some(child);
        engine.port = port;
        engine.round
    };
    let _ = send.send_event(Do::Open(format!("http://127.0.0.1:{port}/")));

    let ready = Arc::new(ready);
    {
        let (paths, engine, ready, send) = (paths.clone(), engine.clone(), ready.clone(), send.clone());
        std::thread::spawn(move || watch(&paths, &engine, &ready, &send, round));
    }
    get_audio_ai(paths, &ready);
    if let Some(version) = update::available(paths) {
        setup::write_status(paths, true, "", None, Some(&version));
    }
    Ok(())
}

/// Keeps trying: Onbeat is open meanwhile, and says what's going on.
fn get_audio_ai(paths: &Paths, ready: &Ready) {
    loop {
        let mut last = Instant::now() - Duration::from_secs(1);
        let done = setup::audio_ai(paths, ready, &mut |text, progress| {
            if last.elapsed() > Duration::from_millis(500) {
                last = Instant::now();
                setup::write_status(paths, false, text, progress, None);
            }
        });
        match done {
            Ok(()) => return setup::write_status(paths, true, "", None, None),
            Err(e) => setup::write_status(paths, false, &format!("The audio AI isn't here yet ({e}). Trying again"), None, None),
        }
        std::thread::sleep(Duration::from_secs(20));
    }
}

/// Bring the server back if it ever crashes. The page keeps its place.
fn watch(paths: &Paths, engine: &Shared, ready: &Ready, send: &EventLoopProxy<Do>, round: u32) {
    let mut crashes = Vec::new();
    loop {
        std::thread::sleep(Duration::from_millis(500));
        let mut held = engine.lock().unwrap();
        if held.round != round {
            return;
        }
        if !matches!(held.server.as_mut().map(Child::try_wait), Some(Ok(Some(_)))) {
            continue;
        }
        crashes.retain(|t: &Instant| t.elapsed() < Duration::from_secs(120));
        crashes.push(Instant::now());
        if crashes.len() > 3 {
            let _ = send.send_event(Do::Failed("Onbeat's engine keeps stopping. Details are in runtime\\server.log".into()));
            return;
        }
        if let Ok(child) = setup::start_server(paths, ready, held.port) {
            held.server = Some(child);
        }
    }
}

fn replace(paths: &Paths, engine: &Shared, send: &EventLoopProxy<Do>) -> net::Result<()> {
    std::thread::sleep(Duration::from_millis(600)); // last save
    let _ = send.send_event(Do::Setup);
    engine.lock().unwrap().stop();
    update::install(paths, &mut teller(send))?;
    let _ = send.send_event(Do::Restart);
    Ok(())
}

fn icon() -> Option<Icon> {
    // 64x64 RGBA, made from the same picture as onbeat.ico
    Icon::from_rgba(include_bytes!("../onbeat.rgba").to_vec(), 64, 64).ok()
}
