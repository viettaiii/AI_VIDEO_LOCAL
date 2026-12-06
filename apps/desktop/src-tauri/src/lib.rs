// UNVERIFIED-BY-COMPILER: Rust is not installed on the dev machine; this file has never been compiled.
//
// Shell responsibilities:
//  * release builds: spawn the bundled backend sidecar (`lacs-backend`, placed next to this executable by
//    Tauri's `bundle.externalBin`), wait for its `LACS_READY port=N` stdout line, and tell the UI where it is
//    via `window.__LACS_API_URL__` (initialization script). User data goes to the app data directory.
//  * debug builds (`tauri dev`): do NOT spawn anything; the UI uses http://127.0.0.1:8765 and the backend is
//    started separately with `npm run dev:backend`.
//  * the sidecar is stopped on app exit (stdin is closed -> graceful shutdown, then kill after a deadline). If
//    this process dies abruptly the backend notices (LACS_PARENT_PID / stdin EOF) and exits by itself.
//
// std::process is used instead of tauri-plugin-shell on purpose: nothing is exposed to the webview, so the
// frontend cannot spawn processes at all.
use std::{
    io::{BufRead, BufReader},
    path::PathBuf,
    process::{Child, ChildStdin, Command, Stdio},
    sync::{mpsc, Mutex},
    thread,
    time::{Duration, Instant},
};

use tauri::{Manager, RunEvent, WebviewUrl, WebviewWindowBuilder};

const DEV_API_URL: &str = "http://127.0.0.1:8765";
// Port 1 is never served; used when the backend failed to start so the UI shows "cannot reach the backend".
const UNREACHABLE_API_URL: &str = "http://127.0.0.1:1";
const READY_PREFIX: &str = "LACS_READY port=";
// The single-file sidecar unpacks itself and runs migrations; ~10 s was measured on first launch.
const READY_TIMEOUT: Duration = Duration::from_secs(90);
const STOP_TIMEOUT: Duration = Duration::from_secs(8);

struct Sidecar {
    child: Child,
    stdin: Option<ChildStdin>, // held open on purpose: closing it tells the backend to shut down
}

impl Sidecar {
    fn stop(mut self) {
        drop(self.stdin.take());
        let deadline = Instant::now() + STOP_TIMEOUT;
        while Instant::now() < deadline {
            match self.child.try_wait() {
                Ok(Some(_)) => return,
                Ok(None) => thread::sleep(Duration::from_millis(100)),
                Err(_) => break,
            }
        }
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

#[derive(Default)]
struct BackendState(Mutex<Option<Sidecar>>);

fn sidecar_path() -> Result<PathBuf, String> {
    let exe = std::env::current_exe().map_err(|e| format!("cannot locate executable: {e}"))?;
    let dir = exe.parent().ok_or("executable has no parent directory")?;
    Ok(dir.join("lacs-backend"))
}

fn spawn_backend(workspace: PathBuf) -> Result<(Sidecar, u16), String> {
    std::fs::create_dir_all(&workspace).map_err(|e| format!("cannot create {}: {e}", workspace.display()))?;
    let path = sidecar_path()?;
    let mut child = Command::new(&path)
        .env("LACS_MODE", "production")
        .env("LACS_WORKSPACE_ROOT", &workspace)
        .env("LACS_PORT", "0")
        .env("LACS_PARENT_PID", std::process::id().to_string())
        .env("LACS_WATCH_STDIN", "1")
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::inherit())
        .spawn()
        .map_err(|e| format!("cannot start {}: {e}", path.display()))?;

    let stdout = child.stdout.take().ok_or("backend stdout unavailable")?;
    let stdin = child.stdin.take();
    let (tx, rx) = mpsc::channel::<u16>();
    // Keeps draining stdout for the life of the backend so its pipe can never fill up.
    thread::spawn(move || {
        for line in BufReader::new(stdout).lines().map_while(Result::ok) {
            if let Some(rest) = line.strip_prefix(READY_PREFIX) {
                if let Ok(port) = rest.trim().parse::<u16>() {
                    let _ = tx.send(port);
                }
            }
        }
    });

    match rx.recv_timeout(READY_TIMEOUT) {
        Ok(port) => Ok((Sidecar { child, stdin }, port)),
        Err(e) => {
            let _ = child.kill();
            let _ = child.wait();
            Err(format!("backend did not report ready: {e}"))
        }
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let app = tauri::Builder::default()
        .manage(BackendState::default())
        .setup(|app| {
            let api_url = if cfg!(debug_assertions) {
                DEV_API_URL.to_string()
            } else {
                let workspace = app.path().app_data_dir()?;
                match spawn_backend(workspace) {
                    Ok((sidecar, port)) => {
                        *app.state::<BackendState>().0.lock().unwrap() = Some(sidecar);
                        format!("http://127.0.0.1:{port}")
                    }
                    Err(e) => {
                        eprintln!("backend start failed: {e}");
                        UNREACHABLE_API_URL.to_string()
                    }
                }
            };
            // api_url is built from digits only, so plain interpolation into JS is safe.
            let script = format!("window.__LACS_API_URL__ = \"{api_url}\";");
            WebviewWindowBuilder::new(app, "main", WebviewUrl::default())
                .title("Local AI Content Studio")
                .inner_size(1360.0, 860.0)
                .min_inner_size(1100.0, 700.0)
                .initialization_script(&script)
                .build()?;
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building Local AI Content Studio");

    app.run(|handle, event| {
        if let RunEvent::Exit = event {
            let sidecar = handle.state::<BackendState>().0.lock().unwrap().take();
            if let Some(sidecar) = sidecar {
                sidecar.stop();
            }
        }
    });
}
