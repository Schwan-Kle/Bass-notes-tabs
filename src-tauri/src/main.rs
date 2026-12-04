// Kein Konsolenfenster unter Windows
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use base64::{engine::general_purpose::STANDARD as B64, Engine};
use std::path::{Path, PathBuf};
use std::process::Command;

/// Sucht die installierte Audiveris-Programmdatei (oder nimmt den vom Nutzer angegebenen Pfad).
fn find_audiveris(user: &str) -> Option<PathBuf> {
    let mut c: Vec<PathBuf> = Vec::new();
    let u = user.trim().trim_matches('"');
    if !u.is_empty() {
        let p = PathBuf::from(u);
        if p.is_dir() {
            c.push(p.join("Audiveris.exe"));
            c.push(p.join("bin").join("Audiveris.bat"));
        } else {
            c.push(p);
        }
    }
    for var in ["ProgramFiles", "ProgramW6432", "ProgramFiles(x86)", "LOCALAPPDATA"] {
        if let Ok(base) = std::env::var(var) {
            let b = PathBuf::from(base);
            c.push(b.join("Audiveris").join("Audiveris.exe"));
            c.push(b.join("Programs").join("Audiveris").join("Audiveris.exe"));
            c.push(b.join("Audiveris").join("bin").join("Audiveris.bat"));
        }
    }
    c.into_iter().find(|p| p.is_file())
}

/// Sucht die erzeugte MusicXML-Datei (.mxl, sonst .xml/.musicxml) im Ausgabeordner, auch in Unterordnern.
fn find_result(dir: &Path) -> Option<PathBuf> {
    let mut found: Vec<PathBuf> = Vec::new();
    let mut stack = vec![dir.to_path_buf()];
    while let Some(d) = stack.pop() {
        if let Ok(rd) = std::fs::read_dir(&d) {
            for e in rd.flatten() {
                let p = e.path();
                if p.is_dir() {
                    stack.push(p);
                } else if let Some(x) = p.extension().and_then(|x| x.to_str()) {
                    let x = x.to_lowercase();
                    if x == "mxl" || x == "musicxml" || (x == "xml" && !p.to_string_lossy().contains(".omr")) {
                        found.push(p);
                    }
                }
            }
        }
    }
    found.sort();
    found.into_iter().next()
}

#[derive(serde::Serialize)]
struct ScanResult {
    file: String,
    data: String,
}

/// Erkennt Noten in einem Bild/PDF mit Audiveris (Batch-Modus, unsichtbar) und liefert die MusicXML-Datei zurück.
#[tauri::command]
async fn scan_notes(name: String, data: String, exe: String) -> Result<ScanResult, String> {
    let prog = find_audiveris(&exe).ok_or_else(|| "NOTFOUND".to_string())?;
    let bytes = B64.decode(data.as_bytes()).map_err(|e| format!("Datei unlesbar: {e}"))?;

    let stamp = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_millis())
        .unwrap_or(0);
    let work = std::env::temp_dir().join(format!("basstab-scan-{stamp}"));
    let out = work.join("out");
    std::fs::create_dir_all(&out).map_err(|e| e.to_string())?;
    let safe: String = name
        .chars()
        .map(|ch| if ch.is_alphanumeric() || ch == '.' || ch == '-' || ch == '_' { ch } else { '_' })
        .collect();
    let input = work.join(if safe.is_empty() { "scan.png".to_string() } else { safe });
    std::fs::write(&input, &bytes).map_err(|e| e.to_string())?;

    let mut cmd = if prog.extension().and_then(|x| x.to_str()).map(|x| x.eq_ignore_ascii_case("bat")).unwrap_or(false) {
        let mut c = Command::new("cmd");
        c.arg("/C").arg(&prog);
        c
    } else {
        Command::new(&prog)
    };
    cmd.arg("-batch").arg("-export").arg("-output").arg(&out).arg("--").arg(&input);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
    }
    let res = tauri::async_runtime::spawn_blocking(move || cmd.output())
        .await
        .map_err(|e| e.to_string())?
        .map_err(|e| format!("Audiveris ließ sich nicht starten: {e}"))?;

    let result = find_result(&out);
    let answer = match result {
        Some(p) => {
            let b = std::fs::read(&p).map_err(|e| e.to_string())?;
            Ok(ScanResult {
                file: p.file_name().map(|f| f.to_string_lossy().to_string()).unwrap_or_default(),
                data: B64.encode(b),
            })
        }
        None => {
            let log = String::from_utf8_lossy(&res.stdout).to_string() + &String::from_utf8_lossy(&res.stderr);
            let tail: String = log.lines().rev().take(6).collect::<Vec<_>>().into_iter().rev().collect::<Vec<_>>().join("\n");
            Err(format!("NORESULT\n{tail}"))
        }
    };
    let _ = std::fs::remove_dir_all(&work);
    answer
}

fn main() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![scan_notes])
        .run(tauri::generate_context!())
        .expect("App konnte nicht gestartet werden");
}
