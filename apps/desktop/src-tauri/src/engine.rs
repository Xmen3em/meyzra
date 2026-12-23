//! Starts the engine and tells the interface how to reach it.
//!
//! Nothing here stops the engine when the app closes. The engine watches the app's process ID and
//! exits by itself, which also covers a crash or a force-kill.

use std::io::{BufRead, BufReader};
use std::net::{Ipv4Addr, SocketAddr, TcpListener, TcpStream};
use std::path::PathBuf;
use std::process::{Child, ChildStderr, Command, Stdio};
use std::sync::{Mutex, PoisonError};
use std::thread::{self, JoinHandle};
use std::time::{Duration, Instant};

use tauri::{AppHandle, Manager, State};

const START_TIMEOUT: Duration = Duration::from_secs(30);
const POLL_INTERVAL: Duration = Duration::from_millis(50);
const TOKEN_BYTES: usize = 32;

#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x0800_0000;

/// What the interface needs to call the engine.
#[derive(Clone, serde::Serialize)]
pub struct EngineConnection {
    port: u16,
    token: String,
}

/// The engine of this app launch, if one was started.
#[derive(Default)]
pub struct EngineSlot(Mutex<Option<Engine>>);

struct Engine {
    process: Child,
    connection: EngineConnection,
}

/// Returns the running engine, starting one if needed. `restart` replaces a running engine.
#[tauri::command(async)]
pub fn connect_engine(
    app: AppHandle,
    restart: bool,
    slot: State<'_, EngineSlot>,
) -> Result<EngineConnection, String> {
    let mut slot = slot.0.lock().unwrap_or_else(PoisonError::into_inner);
    if let Some(mut engine) = slot.take() {
        if !restart && engine.is_running() {
            return Ok(slot.insert(engine).connection.clone());
        }
        engine.stop();
    }
    let mut command = Command::new(engine_path(&app)?);
    command.env("MEYZRA_DATA_FOLDER", data_folder(&app)?);
    let engine = Engine::start(command)?;
    Ok(slot.insert(engine).connection.clone())
}

/// The installer puts the engine in its own folder among the app's resources.
fn engine_path(app: &AppHandle) -> Result<PathBuf, String> {
    let resources = app
        .path()
        .resource_dir()
        .map_err(|error| format!("Meyzra couldn't find its own folder: {error}"))?;
    let file = format!("meyzra-engine{}", std::env::consts::EXE_SUFFIX);
    Ok(resources.join("engine").join(file))
}

/// Where the engine keeps documents: this user's own app data, apart from the installed program.
/// It is the local folder, not the roaming one, so that a CV isn't copied to other computers.
fn data_folder(app: &AppHandle) -> Result<PathBuf, String> {
    app.path()
        .app_local_data_dir()
        .map_err(|error| format!("Meyzra couldn't find a folder for your documents: {error}"))
}

impl Engine {
    fn start(mut command: Command) -> Result<Self, String> {
        let connection = EngineConnection {
            port: free_port()?,
            token: new_token()?,
        };
        command
            .env("MEYZRA_ENGINE_TOKEN", &connection.token)
            .env("MEYZRA_ENGINE_PORT", connection.port.to_string())
            .env("MEYZRA_APP_PID", std::process::id().to_string())
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::piped());
        hide_console(&mut command);

        let mut process = command.spawn().map_err(|error| {
            // Tauri gives Windows paths with a `\\?\` prefix, which means nothing to a reader.
            let program = command.get_program().to_string_lossy();
            let program = program.trim_start_matches(r"\\?\");
            format!("The engine at {program} couldn't be started: {error}")
        })?;
        let last_message = process.stderr.take().map(read_last_line);
        let mut engine = Self {
            process,
            connection,
        };
        engine.wait_until_listening(last_message)?;
        Ok(engine)
    }

    fn wait_until_listening(
        &mut self,
        last_message: Option<JoinHandle<String>>,
    ) -> Result<(), String> {
        let address = SocketAddr::from((Ipv4Addr::LOCALHOST, self.connection.port));
        let deadline = Instant::now() + START_TIMEOUT;
        while Instant::now() < deadline {
            if !self.is_running() {
                let reason = last_message.and_then(|reader| reader.join().ok());
                return Err(match reason {
                    Some(reason) if !reason.is_empty() => {
                        format!("The engine stopped while starting: {reason}")
                    }
                    _ => "The engine stopped while starting and gave no reason.".into(),
                });
            }
            if TcpStream::connect_timeout(&address, POLL_INTERVAL).is_ok() {
                return Ok(());
            }
            thread::sleep(POLL_INTERVAL);
        }
        self.stop();
        Err(format!(
            "The engine didn't answer within {} seconds.",
            START_TIMEOUT.as_secs()
        ))
    }

    fn is_running(&mut self) -> bool {
        matches!(self.process.try_wait(), Ok(None))
    }

    fn stop(&mut self) {
        let _ = self.process.kill();
        let _ = self.process.wait();
    }
}

fn free_port() -> Result<u16, String> {
    TcpListener::bind((Ipv4Addr::LOCALHOST, 0))
        .and_then(|listener| listener.local_addr())
        .map(|address| address.port())
        .map_err(|error| format!("No free port was found for the engine: {error}"))
}

fn new_token() -> Result<String, String> {
    let mut bytes = [0u8; TOKEN_BYTES];
    getrandom::fill(&mut bytes)
        .map_err(|error| format!("An access token couldn't be created: {error}"))?;
    Ok(bytes.iter().map(|byte| format!("{byte:02x}")).collect())
}

/// Reads the engine's error output until it closes, so that the engine never blocks on a full
/// pipe, and returns the last line that says something.
fn read_last_line(output: ChildStderr) -> JoinHandle<String> {
    thread::spawn(move || {
        let mut last = String::new();
        for line in BufReader::new(output).split(b'\n').map_while(Result::ok) {
            let line = String::from_utf8_lossy(&line).trim().to_owned();
            if !line.is_empty() {
                last = line;
            }
        }
        last
    })
}

#[cfg(windows)]
fn hide_console(command: &mut Command) {
    use std::os::windows::process::CommandExt;
    command.creation_flags(CREATE_NO_WINDOW);
}

#[cfg(not(windows))]
fn hide_console(_: &mut Command) {}

#[cfg(test)]
mod tests {
    use super::*;

    fn start_error(command: Command) -> String {
        Engine::start(command).err().expect("the engine started")
    }

    #[test]
    fn a_missing_engine_file_is_named_in_the_error() {
        let (given, shown) = if cfg!(windows) {
            (r"\\?\C:\no-such-engine.exe", r"C:\no-such-engine.exe")
        } else {
            ("/no-such-engine", "/no-such-engine")
        };

        let error = start_error(Command::new(given));

        assert!(
            error.starts_with(&format!("The engine at {shown} couldn't be started")),
            "{error}"
        );
    }

    #[test]
    fn an_engine_that_stops_while_starting_reports_its_last_message() {
        let mut command;
        if cfg!(windows) {
            command = Command::new("cmd");
            command.args(["/C", "echo first 1>&2 & echo port in use 1>&2 & exit 1"]);
        } else {
            command = Command::new("sh");
            command.args(["-c", "echo first >&2; echo port in use >&2; exit 1"]);
        }

        let error = start_error(command);

        assert_eq!(error, "The engine stopped while starting: port in use");
    }

    #[test]
    fn each_token_is_32_random_bytes() {
        let (first, second) = (new_token().unwrap(), new_token().unwrap());

        assert_eq!(first.len(), 2 * TOKEN_BYTES);
        assert!(first.bytes().all(|byte| byte.is_ascii_hexdigit()));
        assert_ne!(first, second);
    }
}
