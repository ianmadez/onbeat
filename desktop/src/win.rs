//! The few things that need Windows itself.

use std::ffi::OsStr;
use std::os::windows::ffi::OsStrExt;
use std::os::windows::io::AsRawHandle;
use std::os::windows::process::CommandExt;
use std::path::Path;
use std::process::{Child, Command};
use std::ptr::{null, null_mut};
use std::sync::OnceLock;

use windows_sys::Win32::Foundation::{ERROR_ALREADY_EXISTS, GetLastError};
use windows_sys::Win32::System::JobObjects::{
    AssignProcessToJobObject, CreateJobObjectW, JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE, JOBOBJECT_EXTENDED_LIMIT_INFORMATION,
    JobObjectExtendedLimitInformation, SetInformationJobObject,
};
use windows_sys::Win32::System::Threading::{CREATE_NO_WINDOW, CreateMutexW};
use windows_sys::Win32::UI::Shell::ShellExecuteW;
use windows_sys::Win32::UI::WindowsAndMessaging::{
    FindWindowW, IDYES, MB_ICONERROR, MB_ICONQUESTION, MB_YESNO, MessageBoxW, SW_RESTORE, SW_SHOWNORMAL, SetForegroundWindow, ShowWindow,
};

fn wide(text: impl AsRef<OsStr>) -> Vec<u16> {
    text.as_ref().encode_wide().chain([0]).collect()
}

/// A command without a black window.
pub fn quiet(program: &Path) -> Command {
    let mut cmd = Command::new(program);
    cmd.creation_flags(CREATE_NO_WINDOW);
    cmd
}

pub fn shortcut(link: &Path, to: &Path) {
    let script = "$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:ONBEAT_LINK); $s.TargetPath = $env:ONBEAT_TO; $s.Save()";
    let _ = quiet(Path::new("powershell.exe"))
        .args(["-NoProfile", "-Command", script])
        .env("ONBEAT_LINK", link)
        .env("ONBEAT_TO", to)
        .status();
}

/// Windows ends the child, and everything it started, when we're gone, even
/// after a crash.
pub fn die_with_us(child: &Child) {
    static JOB: OnceLock<usize> = OnceLock::new();
    let job = *JOB.get_or_init(|| unsafe {
        let job = CreateJobObjectW(null(), null());
        let mut info: JOBOBJECT_EXTENDED_LIMIT_INFORMATION = std::mem::zeroed();
        info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
        let size = size_of::<JOBOBJECT_EXTENDED_LIMIT_INFORMATION>() as u32;
        SetInformationJobObject(job, JobObjectExtendedLimitInformation, (&raw const info).cast(), size);
        job as usize
    });
    unsafe { AssignProcessToJobObject(job as _, child.as_raw_handle() as _) };
}

/// `false` if this Onbeat is already open.
pub fn only_one(root: &Path) -> bool {
    let name: String = root.to_string_lossy().to_lowercase().chars().map(|c| if c.is_alphanumeric() { c } else { '_' }).collect();
    unsafe {
        let mutex = CreateMutexW(null(), 0, wide(format!("Onbeat-{name}")).as_ptr());
        if !mutex.is_null() && GetLastError() == ERROR_ALREADY_EXISTS {
            windows_sys::Win32::Foundation::CloseHandle(mutex);
            return false;
        }
    }
    true // the mutex stays ours until the program ends
}

pub fn show_open_window(title: &str) {
    unsafe {
        let window = FindWindowW(null(), wide(title).as_ptr());
        if !window.is_null() {
            ShowWindow(window, SW_RESTORE);
            SetForegroundWindow(window);
        }
    }
}

/// Open a web address in the default browser.
pub fn open(url: &str) {
    if url.starts_with("https://") || url.starts_with("http://") {
        unsafe { ShellExecuteW(null_mut(), wide("open").as_ptr(), wide(url).as_ptr(), null(), null(), SW_SHOWNORMAL) };
    }
}

pub fn ask(text: &str) -> bool {
    unsafe { MessageBoxW(null_mut(), wide(text).as_ptr(), wide("Onbeat").as_ptr(), MB_YESNO | MB_ICONQUESTION) == IDYES }
}

pub fn alert(text: &str) {
    unsafe { MessageBoxW(null_mut(), wide(text).as_ptr(), wide("Onbeat").as_ptr(), MB_ICONERROR) };
}
