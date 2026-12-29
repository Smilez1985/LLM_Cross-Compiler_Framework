//! What a bundle brings, the person may use under their own account too (DESIGN, decision rounds 164 and 165): the
//! root copies of its components are readable by every account (install.rs make_copy), and the group `llmcf-users`
//! reads the running engine's key. The group and the folders are the ones the device runtime's root helper makes
//! (orchestrator/runtime/device/engine_place.py), so either may come first.

use std::fs::{self, File, OpenOptions};
use std::io::ErrorKind;
use std::os::fd::AsRawFd;
use std::os::unix::fs::{fchown, MetadataExt, OpenOptionsExt, PermissionsExt};
use std::path::{Path, PathBuf};

use crate::sys::{self, Account, Env};

// Linux's open flags on the boards' processors (O_NOFOLLOW differs between them)
#[cfg(any(target_arch = "aarch64", target_arch = "arm"))]
const O_NOFOLLOW: i32 = 0o100000;
#[cfg(not(any(target_arch = "aarch64", target_arch = "arm")))]
const O_NOFOLLOW: i32 = 0o400000;
const O_NONBLOCK: i32 = 0o4000;

pub const USERS: &str = "llmcf-users";
/// llmcf's own sign-in account (orchestrator/remote/own_account.py ACCOUNT); it is never the person.
pub const OWN_ACCOUNT: &str = "llmcf-deploy";
/// Root wrote the person's account name here at pairing (orchestrator/remote/gate.py PERSON_FILE).
pub const PERSON: &str = "/etc/llmcf/person";

/// The person's account: the caller, or the one of PERSON when llmcf's own account signed in.
pub fn person(env: &Env, caller: &Account) -> Result<Account, String> {
    if caller.name != OWN_ACCOUNT {
        return Ok(caller.clone());
    }
    let unknown = "the board does not say whose it is (pair it again)";
    let data = sys::read_checked(&env.path(PERSON), env.root_uid(), 256).map_err(|_| unknown.to_string())?;
    let name = String::from_utf8_lossy(&data).trim().to_string();
    match sys::account(env, &name) {
        Some(a) if a.uid != 0 && a.name != OWN_ACCOUNT && plain_name(&a.name) => Ok(a),
        _ => Err(unknown.into()),
    }
}

fn plain_name(name: &str) -> bool {
    !name.starts_with('-') && name.bytes().all(|c| c.is_ascii_alphanumeric() || b"._-".contains(&c))
}

fn group(env: &Env, name: &str) -> Option<(u32, Vec<String>)> {
    let text = fs::read_to_string(env.path(sys::GROUP)).unwrap_or_default();
    let line = text.lines().find(|l| l.split(':').next() == Some(name))?;
    let mut fields = line.split(':').skip(2);
    let gid = fields.next()?.parse().ok()?;
    Some((gid, fields.next().unwrap_or("").split(',').filter(|m| !m.is_empty()).map(str::to_string).collect()))
}

fn join(env: &Env, user: &str) -> Result<bool, String> {
    let member = |env: &Env| group(env, USERS).map(|g| g.1.iter().any(|m| m == user)).unwrap_or(false);
    if member(env) {
        return Ok(false);
    }
    if let Some(p) = env.tool(&["/usr/sbin/usermod", "/sbin/usermod"]) {
        env.run(&p, &["-a", "-G", USERS, user]);
    } else if let Some(p) = env.tool(&["/usr/sbin/addgroup", "/sbin/addgroup", "/bin/addgroup"]) {
        env.run(&p, &[user, USERS]);
    }
    if member(env) {
        Ok(true)
    } else {
        Err(format!("the account {user} could not join the group {USERS}"))
    }
}

/// Makes the group when it is missing and puts the engines' account `engine` and the person into it. The group's id
/// and whether the person joined just now.
pub fn users(env: &Env, engine: &Account, person: &Account) -> Result<(u32, bool), String> {
    if group(env, USERS).is_none() {
        if let Some(p) = env.tool(&["/usr/sbin/groupadd", "/sbin/groupadd"]) {
            env.run(&p, &["--system", USERS]);
        } else if let Some(p) = env.tool(&["/usr/sbin/addgroup", "/sbin/addgroup", "/bin/addgroup"]) {
            env.run(&p, &["-S", USERS]);
        }
    }
    let gid = group(env, USERS).ok_or_else(|| format!("the board could not make the group {USERS}"))?.0;
    join(env, &engine.name)?;
    let joined = join(env, &person.name)?;
    Ok((gid, joined))
}

/// The folders from the engine's home down to its key, with the mode that lets the group pass through (the last one
/// hands its group on to the key a start makes there).
const KEY_FOLDERS: [(&str, u32); 2] = [(".config", 0o750), ("llm-framework", 0o2750)];
const KEY_NAME: &str = "llama-server.key";

/// `name` inside the open folder `dir`, never through a link (the engines' account owns these folders, so a path could
/// change between a check and the change; an open folder cannot).
fn inside(dir: &File, name: &str) -> PathBuf {
    PathBuf::from(format!("/proc/self/fd/{}/{name}", dir.as_raw_fd()))
}

fn open_plain(path: &Path, shown: &str, folder: bool) -> Result<File, String> {
    let flags = O_NOFOLLOW | O_NONBLOCK;
    let file = OpenOptions::new().read(true).custom_flags(flags).open(path).map_err(|e| format!("{shown}: {e}"))?;
    let meta = file.metadata().map_err(|e| format!("{shown}: {e}"))?;
    if (folder && !meta.is_dir()) || (!folder && (!meta.is_file() || meta.nlink() != 1)) {
        return Err(format!("{shown} is not a plain {}", if folder { "folder" } else { "file" }));
    }
    Ok(file)
}

fn hand_over(env: &Env, file: &File, shown: &str, uid: u32, gid: u32, mode: u32) -> Result<(), String> {
    if env.can_chown() {
        fchown(file, Some(uid), Some(gid)).map_err(|e| format!("{shown}: {e}"))?;
    }
    file.set_permissions(fs::Permissions::from_mode(mode)).map_err(|e| format!("{shown}: {e}"))
}

/// Lets the group `gid` pass through the folders down to the engine's key and read the key, when there is one yet.
/// Folders that are missing are made.
pub fn open_key_way(env: &Env, engine: &Account, gid: u32) -> Result<(), String> {
    let mut shown = format!("{}/{}", sys::HOME_BASE, engine.name);
    let mut at = open_plain(&env.path(&shown), &shown, true)?;
    hand_over(env, &at, &shown, engine.uid, gid, 0o750)?;
    for (name, mode) in KEY_FOLDERS {
        shown = format!("{shown}/{name}");
        let path = inside(&at, name);
        match fs::create_dir(&path) {
            Err(e) if e.kind() != ErrorKind::AlreadyExists => return Err(format!("{shown}: {e}")),
            _ => {}
        }
        let next = open_plain(&path, &shown, true)?;
        hand_over(env, &next, &shown, engine.uid, gid, mode)?;
        at = next;
    }
    let key = inside(&at, KEY_NAME);
    if fs::symlink_metadata(&key).is_err() {
        return Ok(()); // the engine makes it at its first start, in the group of its folder
    }
    shown = format!("{shown}/{KEY_NAME}");
    hand_over(env, &open_plain(&key, &shown, false)?, &shown, engine.uid, gid, 0o640)
}

/// Whether the person can read every file of `files`, asked with a new login of their account (a group they just
/// joined counts there): the ones they cannot.
pub fn unreadable(env: &Env, person: &Account, files: &[PathBuf]) -> Result<Vec<PathBuf>, String> {
    let su = env.tool(&["/usr/bin/su", "/bin/su"]).ok_or("the board has no su")?;
    let mut out = Vec::new();
    for f in files {
        let test = format!("test -r '{}'", f.display());
        if !env.run(&su, &[&person.name, "-s", "/bin/sh", "-c", &test]).0 {
            out.push(f.clone());
        }
    }
    Ok(out)
}
