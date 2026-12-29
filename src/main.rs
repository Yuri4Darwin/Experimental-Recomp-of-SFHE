#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn action_changes_only_for_ready_build() {
        assert_eq!(action(false), "Recompile");
        assert_eq!(action(true), "Play");
    }
    #[test]
    fn incomplete_install_is_not_playable() {
        assert!(!ready(Path::new("/private/tmp")));
    }
    #[test]
    fn rejects_other_files() {
        assert!(!supported(Path::new("Cargo.toml")));
    }
    #[test]
    fn settings_are_independent() {
        assert_eq!(switches(1), ("1", "0"));
        assert_eq!(switches(2), ("0", "1"));
        assert_eq!(switches(0), ("0", "0"));
    }
}

use std::io::Write;
use std::os::unix::fs::OpenOptionsExt;
use std::{
    env,
    ffi::{c_char, CStr, CString},
    fs, io,
    os::unix::ffi::OsStrExt,
    path::{Path, PathBuf},
    process::Command,
};
fn cheats(flags: i32) -> i32 {
    (flags >> 3) & 7
}
#[test]
fn independent_cheats() {
    for mask in 0..=7 {
        let flags = (120 << 8) | (mask << 3) | 7;
        assert_eq!(cheats(flags), mask);
        assert_eq!(cap(flags), 120);
        assert_eq!(switches(flags), ("1", "1"));
    }
}
fn cap(flags: i32) -> i32 {
    match flags >> 8 {
        60 => 60,
        120 => 120,
        _ => 30,
    }
}
#[test]
fn debug_flags() {
    for hz in [30, 60, 120] {
        let flags = (hz << 8) | 7;
        assert_eq!(cap(flags), hz);
        assert_eq!(switches(flags), ("1", "1"));
    }
    assert_eq!(cap(0), 30);
}
fn log_file(flags: i32) -> io::Result<Option<fs::File>> {
    if flags & 4 == 0 {
        return Ok(None);
    }
    let dir = PathBuf::from(
        env::var_os("HOME").ok_or_else(|| io::Error::other("Home folder not found"))?,
    )
    .join("Library/Logs/Experimental Recomp of SFHE");
    fs::create_dir_all(&dir)?;
    let start = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap_or_default()
        .as_millis();
    let mut file = fs::OpenOptions::new()
        .create_new(true)
        .write(true)
        .mode(0o600)
        .open(dir.join(format!("session-{start}.log")))?;
    writeln!(
        file,
        "Experimental Recomp of SFHE | Metal | limit={} | started={start}",
        cap(flags)
    )?;
    Ok(Some(file))
}
const GAME: &str = "Experimental Recomp of SFHE Game.app";
const HASH: &str = "51cafc6522f7972549952270d28481b63dfa83ab3994d7b8807d37d1213840f3";
const PATH: &str = "/usr/bin:/bin:/usr/sbin:/sbin";
fn action(ready: bool) -> &'static str {
    if ready {
        "Play"
    } else {
        "Recompile"
    }
}
fn switches(flags: i32) -> (&'static str, &'static str) {
    (
        if flags & 1 != 0 { "1" } else { "0" },
        if flags & 2 != 0 { "1" } else { "0" },
    )
}
fn supported(path: &Path) -> bool {
    Command::new("/usr/bin/shasum")
        .args(["-a", "256", "--"])
        .arg(path)
        .output()
        .is_ok_and(|o| o.status.success() && o.stdout.starts_with(HASH.as_bytes()))
}
fn ready(app: &Path) -> bool {
    let res = app.join("Contents/Resources");
    app.join("Contents/MacOS/ExtractionHD").is_file()
        && fs::read_to_string(res.join("launcher-version")).is_ok_and(|v| v.trim() == "12")
        && res.join("analysis/recomp/air/air_core.dylib").is_file()
        && res
            .join("extraction/Payload/Extraction HD.app/Root.swf")
            .is_file()
        && Command::new("/usr/bin/codesign")
            .args(["--verify", "--deep"])
            .arg(app)
            .output()
            .is_ok_and(|out| out.status.success())
}
fn bundle() -> PathBuf {
    env::current_exe()
        .unwrap()
        .ancestors()
        .nth(3)
        .unwrap()
        .to_owned()
}
fn support() -> PathBuf {
    PathBuf::from(env::var_os("HOME").unwrap())
        .join("Library/Application Support/Extraction HD/Builds")
}
fn find_game() -> Option<PathBuf> {
    let sibling = bundle().parent()?.join(GAME);
    if ready(&sibling) {
        return Some(sibling);
    }
    let mut list = fs::read_dir(support())
        .ok()?
        .flatten()
        .map(|d| d.path())
        .filter(|p| p.file_name().unwrap().as_bytes().starts_with(b"release-"))
        .collect::<Vec<_>>();
    list.sort();
    list.into_iter()
        .rev()
        .map(|p| p.join(GAME))
        .find(|p| ready(p))
}
fn run(c: &mut Command, err: &str) -> io::Result<()> {
    let result = c.env("PATH", PATH).output()?;
    if !result.status.success() {
        eprintln!("{:?}\n{}", c, String::from_utf8_lossy(&result.stderr));
        return Err(io::Error::other(err));
    }
    Ok(())
}
struct Stage(PathBuf);
impl Drop for Stage {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}
fn build(ipa: &Path, base: &Path, resources: &Path, report: impl Fn(&str)) -> io::Result<PathBuf> {
    report("Checking the IPA…");
    fs::create_dir_all(base)?;
    let nonce = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_nanos();
    let dir = base.join(format!(".stage-{nonce}"));
    fs::create_dir(&dir)?;
    let _stage = Stage(dir.clone());
    let source = dir.join("input.ipa");
    fs::copy(ipa, &source)?;
    if !supported(&source) {
        return Err(io::Error::other(
            "Unsupported IPA. Choose the original Extraction HD file for this build.",
        ));
    }
    run(
        Command::new("/usr/bin/xcrun").args(["--find", "clang"]),
        "Install Apple Command Line Tools with xcode-select --install.",
    )?;
    report("Extracting game resources…");
    for name in ["recipe.zip", "template.zip"] {
        run(
            Command::new("/usr/bin/ditto")
                .args(["-x", "-k"])
                .arg(resources.join(name))
                .arg(&dir),
            "Could not unpack the launcher tools.",
        )?;
    }
    let app = dir.join(GAME);
    let res = app.join("Contents/Resources");
    let extracted = dir.join("extraction");
    run(
        Command::new("/usr/bin/unzip")
            .arg("-qq")
            .arg(&source)
            .arg("Payload/Extraction HD.app/*")
            .arg("-d")
            .arg(&extracted),
        "Could not extract the IPA.",
    )?;
    for (script, label) in [
        ("batch.py", "Translating ARMv7 game code…"),
        ("runtime.py", "Translating runtime functions…"),
        ("air/build.py", "Compiling for Apple Silicon…"),
    ] {
        report(label);
        run(
            Command::new("/usr/bin/python3")
                .current_dir(&dir)
                .env("PYTHONNOUSERSITE", "1")
                .env_remove("PYTHONPATH")
                .env_remove("PYTHONHOME")
                .arg("-B")
                .arg(format!("analysis/recomp/{script}")),
            "Compilation failed. Check Apple Command Line Tools and free disk space.",
        )?;
    }
    report("Signing and verifying the game…");
    let target = res.join("extraction/Payload/Extraction HD.app");
    fs::create_dir_all(&target)?;
    for item in [
        "Extraction HD",
        "Root.swf",
        "assets",
        "assets@2x",
        "const",
        "META-INF",
    ] {
        fs::rename(
            extracted.join("Payload/Extraction HD.app").join(item),
            target.join(item),
        )?;
    }
    let core = "analysis/recomp/air/air_core.dylib";
    fs::rename(dir.join(core), res.join(core))?;
    run(
        Command::new("/usr/bin/codesign")
            .args(["--force", "--sign", "-"])
            .arg(&app),
        "Could not sign the game.",
    )?;
    if !ready(&app) {
        return Err(io::Error::other("The build did not pass verification."));
    }
    let dest = base.join(format!("release-{nonce}"));
    fs::create_dir(&dest)?;
    fs::rename(&app, dest.join(GAME))?;
    Ok(dest.join(GAME))
}
fn launch(app: &Path, flags: i32, gold: i32, profile: &CStr, log: Option<&fs::File>) -> io::Result<()> {
    let (credit, fps) = switches(flags);
    let mut game = Command::new(app.join("Contents/MacOS/ExtractionHD"));
    if let Some(file) = log {
        game.stdout(file.try_clone()?).stderr(file.try_clone()?);
    }
    game.env_remove("SFHE_GOLD");
    if (0..=99_999_999).contains(&gold) {
        game.env("SFHE_GOLD", gold.to_string());
    }
    let status = game
        .env("SFHE_CHEATS", cheats(flags).to_string())
        .env("SFHE_LIMIT", cap(flags).to_string())
        .env("SFHE_LOG", if log.is_some() { "1" } else { "0" })
        .env("EXTRACTION_CREDIT", credit)
        .env("EXTRACTION_FPS", fps)
        .env(
            "EXTRACTION_INPUT",
            std::ffi::OsStr::from_bytes(profile.to_bytes()),
        )
        .status()?;
    if let Some(mut f) = log {
        let _ = writeln!(f, "Game status {status}");
    }
    if status.success() {
        Ok(())
    } else {
        Err(io::Error::other("The game stopped unexpectedly."))
    }
}
#[cfg(test)]
#[test]
#[ignore]
fn rebuild_original() {
    let root = PathBuf::from(env::var_os("BUILD_ROOT").unwrap());
    let app = build(
        Path::new(&env::var_os("SFHE_IPA").expect("Set SFHE_IPA to the supported IPA")),
        &root.join("Builds"),
        &root,
        |s| println!("{s}"),
    )
    .unwrap();
    assert!(ready(&app));
    println!("{}", app.display());
}
#[cfg(not(test))]
extern "C" {
    fn show_ui(action: *const c_char, ready: i32);
    fn update_ui(message: *const c_char, action: *const c_char, state: i32);
}
#[cfg(not(test))]
fn update(message: &str, state: i32) {
    let text = CString::new(message).unwrap_or_default();
    let button = CString::new(action(state == 1)).unwrap();
    unsafe { update_ui(text.as_ptr(), button.as_ptr(), state) }
}
#[cfg(not(test))]
#[no_mangle]
pub unsafe extern "C" fn start_job(path: *const c_char, flags: i32, input: *const c_char, gold: i32) {
    let profile = CStr::from_ptr(input).to_owned();
    let source = if path.is_null() {
        None
    } else {
        Some(PathBuf::from(std::ffi::OsStr::from_bytes(
            CStr::from_ptr(path).to_bytes(),
        )))
    };
    std::thread::spawn(move || {
        let session = match log_file(flags) {
            Ok(log) => log,
            Err(e) => {
                update(
                    &format!("Could not create log. {e}"),
                    i32::from(find_game().is_some()),
                );
                return;
            }
        };
        let record = |s: &str| {
            if let Some(mut file) = session.as_ref() {
                let _ = writeln!(file, "{s}");
            }
        };
        let result = if let Some(ipa) = source {
            build(
                &ipa,
                &support(),
                &bundle().join("Contents/Resources"),
                |s| {
                    record(s);
                    update(s, 2)
                },
            )
            .map(|_| ())
        } else if let Some(game) = find_game() {
            update("Game running", 3);
            launch(&game, flags, gold, &profile, session.as_ref())
        } else {
            Err(io::Error::other(
                "Game files are missing. Recompile from your IPA.",
            ))
        };
        let state = i32::from(find_game().is_some());
        record(&format!("Session result {result:?}"));
        match result {
            Ok(()) => update("", state),
            Err(e) => update(&e.to_string(), state),
        }
    });
}
#[cfg(not(test))]
fn main() {
    let ready = find_game().is_some();
    let button = CString::new(action(ready)).unwrap();
    unsafe { show_ui(button.as_ptr(), ready as i32) }
}
#[cfg(test)]
#[no_mangle]
pub extern "C" fn start_job(_: *const c_char, _: i32, _: *const c_char) {}
