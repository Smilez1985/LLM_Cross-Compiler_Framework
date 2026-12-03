//! The engine's HTTP side, synchronous: `tiny_http` (HTTP/1.1) and the standard library's threads, on 127.0.0.1 only
//! (DESIGN, decision round 136): the gateway checks every request first (its route table from the block's reach) and is
//! the engine's only client. Each request runs on a thread of its own, at most MAX_ACTIVE at once (one more gets 503);
//! tiny_http sets no read timeouts, so the gateway's own timeouts and the body cap of MAX_BODY bound a request.
//!
//! - `GET /health`: 503 until the model is loaded and its checks passed (the gateway's wait after a start sees real
//!   readiness), then 200 with the model, its kind and the versions;
//! - `POST /detect`: the gateway's form (`image`, a JPEG or PNG, and the optional text field `options`, strict JSON);
//! - `POST /detect/image`: the image alone (image/jpeg or image/png), with the defaults;
//! - `GET /events`: the results of the engine's source as an event stream, one event per processed frame.
//!
//! The source (step 1: a folder of still images played at a fixed rate) runs only while at least one client follows
//! its events and stops a short time after the last one left. Only the latest frame counts: the inference takes the
//! newest frame whenever it is free, older frames are dropped, never queued, and each result says how many frames were
//! dropped since the last one. Every follower shares one inference; a slow follower skips results instead of making
//! the engine keep them (it always takes the newest result when it is ready for one). The event stream is written by
//! the engine itself as chunks, each flushed at once (tiny_http's own chunked writer holds 8 KiB back). The log holds
//! numbers and states only.

use crate::engine::Engine;
use crate::image::{self, Rgb};
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::net::TcpListener;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, AtomicU64, AtomicUsize, Ordering::Relaxed};
use std::sync::{Arc, Condvar, Mutex};
use std::time::{Duration, Instant};
use tiny_http::{Header, Method, Request, Response, Server};

/// The largest body the engine reads (the gateway's caps are smaller).
pub const MAX_BODY: usize = 16 * 1024 * 1024;
/// Requests served at once (event streams included); one more is answered 503 at once.
pub const MAX_ACTIVE: usize = 16;
const MAX_PARTS: usize = 8;
/// A comment line on an event stream while no result comes, so the gateway's idle timeout sees a living stream.
const KEEPALIVE: Duration = Duration::from_secs(10);
/// How long the source keeps running after its last follower left.
const LINGER: Duration = Duration::from_secs(5);
pub const MAX_SOURCE_FILES: usize = 1000;
const MAX_SOURCE_FILE: u64 = 16 * 1024 * 1024;

pub struct State {
    pub engine: Arc<Mutex<Option<Engine>>>,
    pub ready: AtomicBool,
    pub failed: Mutex<Option<String>>,
    pub uploads: AtomicU64,
    pub followers: AtomicUsize,
    pub results: Results,
    pub source: Option<Source>,
}

/// The source's newest result, shared by every follower: a generation number (counted up by each result) and the
/// result, under a mutex; the condition variable wakes the followers when a new one comes.
#[derive(Default)]
pub struct Results {
    latest: Mutex<(u64, Option<Arc<Vec<u8>>>)>,
    changed: Condvar,
}

impl Results {
    pub fn publish(&self, result: Vec<u8>) {
        if let Ok(mut l) = self.latest.lock() {
            l.0 += 1;
            l.1 = Some(Arc::new(result));
        }
        self.changed.notify_all();
    }

    /// The generation now: a new follower waits for results after it.
    pub fn generation(&self) -> u64 {
        self.latest.lock().map(|l| l.0).unwrap_or(0)
    }

    /// The newest result after generation `seen`, waiting at most `wait`; None when none came.
    pub fn newer(&self, seen: u64, wait: Duration) -> Option<(u64, Arc<Vec<u8>>)> {
        let guard = self.latest.lock().ok()?;
        let (guard, _) = self.changed.wait_timeout_while(guard, wait, |l| l.0 == seen).ok()?;
        match &guard.1 {
            Some(r) if guard.0 != seen => Some((guard.0, r.clone())),
            _ => None,
        }
    }
}

/// A folder of still images (JPEG or PNG by their first bytes) played in name order at `fps`, in a loop.
pub struct Source {
    pub files: Vec<PathBuf>,
    pub fps: u32,
}

impl Source {
    /// The images of `dir`: plain files only (no links), at most MAX_SOURCE_FILES, each at most 16 MiB.
    pub fn open(dir: &Path, fps: u32) -> Result<Source, String> {
        let mut files = Vec::new();
        let entries = std::fs::read_dir(dir).map_err(|_| "the source folder cannot be read".to_string())?;
        for e in entries.flatten() {
            let p = e.path();
            let Ok(meta) = std::fs::symlink_metadata(&p) else { continue };
            if !meta.is_file() || meta.len() > MAX_SOURCE_FILE || meta.len() < 8 {
                continue;
            }
            let mut head = [0u8; 8];
            let ok = std::fs::File::open(&p).and_then(|mut f| std::io::Read::read_exact(&mut f, &mut head)).is_ok();
            if ok && image::sniff(&head).is_some() {
                files.push(p);
            }
        }
        files.sort();
        files.truncate(MAX_SOURCE_FILES);
        if files.is_empty() {
            return Err("the source folder holds no JPEG or PNG image".into());
        }
        Ok(Source { files, fps })
    }
}

/// An answer of the engine: a whole body, or the event stream (written by `stream_events`).
pub enum Reply {
    Full { status: u16, ctype: &'static str, body: Vec<u8> },
    Events,
}

impl Reply {
    fn status(&self) -> u16 {
        match self {
            Reply::Full { status, .. } => *status,
            Reply::Events => 200,
        }
    }
}

fn json_response(status: u16, v: &Value) -> Reply {
    Reply::Full { status, ctype: "application/json", body: v.to_string().into_bytes() }
}

fn error(status: u16, code: &str, message: &str) -> Reply {
    json_response(status, &json!({"error": {"code": code, "message": message}}))
}

/// A refusal: status, code and message.
type Refusal = (u16, &'static str, String);
/// The form's image and its options, slices of the body.
type Fields<'a> = (&'a [u8], Option<&'a [u8]>);

/// The engine's own form from the gateway (generic.rs there: declared fields only, each once): `image` and
/// `options`.
pub fn form<'a>(body: &'a [u8], boundary: &str) -> Result<Fields<'a>, Refusal> {
    let bad = |m: &str| (400, "invalid_multipart", m.to_string());
    if boundary.is_empty() || boundary.len() > 200 {
        return Err(bad("the form has no boundary"));
    }
    let delim = format!("--{boundary}");
    let b = body;
    if !b.starts_with(delim.as_bytes()) {
        return Err(bad("the form does not start with its boundary"));
    }
    let sep = format!("\r\n--{boundary}");
    let find = |hay: &[u8], needle: &[u8], from: usize| {
        hay[from..].windows(needle.len()).position(|w| w == needle).map(|p| p + from)
    };
    let mut pos = delim.len();
    let (mut image, mut options) = (None, None);
    let mut parts = 0;
    loop {
        if b[pos..].starts_with(b"--") {
            break;
        }
        if !b[pos..].starts_with(b"\r\n") {
            return Err(bad("a part does not start on its own line"));
        }
        parts += 1;
        if parts > MAX_PARTS {
            return Err(bad("too many parts"));
        }
        let head_start = pos + 2;
        let head_end = find(b, b"\r\n\r\n", head_start)
            .filter(|e| e - head_start <= 1024)
            .ok_or_else(|| bad("a part's head is missing or too long"))?;
        let head = std::str::from_utf8(&b[head_start..head_end]).map_err(|_| bad("a part's head is not text"))?;
        let name = head
            .split("\r\n")
            .find_map(|l| {
                let lower = l.to_ascii_lowercase();
                lower.starts_with("content-disposition:").then(|| {
                    l.split(';')
                        .find_map(|p| p.trim().strip_prefix("name=\"").and_then(|n| n.strip_suffix('"')))
                        .map(str::to_string)
                })?
            })
            .ok_or_else(|| bad("a part has no name"))?;
        let data_start = head_end + 4;
        let data_end = find(b, sep.as_bytes(), data_start).ok_or_else(|| bad("the form has no end"))?;
        let data = &body[data_start..data_end];
        let slot = match name.as_str() {
            "image" => &mut image,
            "options" => &mut options,
            _ => return Err((400, "unknown_field", "the form takes the fields image and options".into())),
        };
        if slot.is_some() {
            return Err(bad("a field twice"));
        }
        *slot = Some(data);
        pos = data_end + sep.len();
    }
    let image = image.ok_or((400, "missing_field", "the field image is needed".to_string()))?;
    Ok((image, options))
}

fn boundary_of(ctype: &str) -> Option<String> {
    let lower = ctype.to_ascii_lowercase();
    if !lower.trim_start().starts_with("multipart/form-data") {
        return None;
    }
    ctype.split(';').find_map(|p| {
        let p = p.trim();
        (p.len() > 9 && p[..9].eq_ignore_ascii_case("boundary=")).then(|| p[9..].trim_matches('"').to_string())
    })
}

fn header<'a>(req: &'a Request, name: &str) -> Option<&'a str> {
    req.headers().iter().find(|h| h.field.as_str().as_str().eq_ignore_ascii_case(name)).map(|h| h.value.as_str())
}

/// The body, at most MAX_BODY (a larger Content-Length is refused before anything is read).
fn read_body(req: &mut Request) -> Result<Vec<u8>, Reply> {
    let too_large = || error(413, "body_too_large", "the body is larger than the engine takes");
    if req.body_length().is_some_and(|n| n > MAX_BODY) {
        return Err(too_large());
    }
    let mut body = Vec::new();
    match req.as_reader().take(MAX_BODY as u64 + 1).read_to_end(&mut body) {
        Ok(n) if n > MAX_BODY => Err(too_large()),
        Ok(_) => Ok(body),
        Err(_) => Err(error(400, "body_unreadable", "the body could not be read")),
    }
}

/// One posted image through the engine, decoded, inferred and written on the request's own thread.
fn detect(state: &State, image: &[u8], options: Option<&[u8]>) -> Reply {
    let seq = state.uploads.fetch_add(1, Relaxed) + 1;
    let done = (|| {
        let img = image::decode(image).map_err(|e| (e.status, e.code, e.message))?;
        let mut guard = state.engine.lock().map_err(|_| (500, "engine_error", "the engine stopped".to_string()))?;
        let eng = guard.as_mut().ok_or((503, "not_ready", "the model is not loaded yet".to_string()))?;
        let u = eng.options(options).map_err(|e| (400, "invalid_options", e))?;
        let out = eng.infer(&img, &u).map_err(|e| (500, "npu_error", e))?;
        Ok::<Value, Refusal>(eng.result(&out, "upload", seq, 0))
    })();
    match done {
        Ok(v) => json_response(200, &v),
        Err((status, code, msg)) => error(status, code, &msg),
    }
}

/// Counts a follower while its stream is open.
struct Follower(Arc<State>);

impl Drop for Follower {
    fn drop(&mut self) {
        self.0.followers.fetch_sub(1, Relaxed);
    }
}

/// One chunk of a chunked body, flushed at once; an error means the follower left.
fn chunk(w: &mut dyn Write, data: &[u8]) -> std::io::Result<()> {
    write!(w, "{:x}\r\n", data.len())?;
    w.write_all(data)?;
    w.write_all(b"\r\n")?;
    w.flush()
}

/// The event stream: the head, a first comment, then one event per newest result and a comment while none comes
/// within KEEPALIVE. It ends when a write fails (the follower left); the connection closes with it.
fn stream_events(state: &Arc<State>, req: Request) {
    state.followers.fetch_add(1, Relaxed);
    let _counted = Follower(state.clone());
    let mut seen = state.results.generation();
    let mut w = req.into_writer();
    let head = b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nCache-Control: no-cache\r\n\
                 Transfer-Encoding: chunked\r\nConnection: close\r\n\r\n";
    if w.write_all(head).and_then(|_| chunk(&mut *w, b": llmcf-detect events\n\n")).is_err() {
        return;
    }
    loop {
        let sent = match state.results.newer(seen, KEEPALIVE) {
            Some((generation, r)) => {
                seen = generation;
                let mut ev = Vec::with_capacity(r.len() + 8);
                ev.extend_from_slice(b"data: ");
                ev.extend_from_slice(&r);
                ev.extend_from_slice(b"\n\n");
                chunk(&mut *w, &ev)
            }
            None => chunk(&mut *w, b": keepalive\n\n"),
        };
        if sent.is_err() {
            return;
        }
    }
}

/// The source's loop: while followed, the newest frame by the clock (frame k is due at start + k / fps) is inferred
/// whenever the engine is free; the frames that came in the meantime are counted as dropped.
pub fn run_source(state: Arc<State>) {
    let Some(src) = state.source.as_ref() else { return };
    let period = Duration::from_secs_f64(1.0 / src.fps as f64);
    let mut seq: u64 = 0;
    loop {
        // wait for a follower
        while state.followers.load(Relaxed) == 0 || !state.ready.load(Relaxed) {
            std::thread::sleep(Duration::from_millis(100));
        }
        eprintln!("llmcf-detect: source started ({} images at {} frames a second)", src.files.len(), src.fps);
        let start = Instant::now();
        let mut last: Option<u64> = None;
        let mut alone_since: Option<Instant> = None;
        loop {
            if state.followers.load(Relaxed) == 0 {
                let since = *alone_since.get_or_insert_with(Instant::now);
                if since.elapsed() >= LINGER {
                    break;
                }
            } else {
                alone_since = None;
            }
            let due = (start.elapsed().as_secs_f64() * src.fps as f64).floor() as u64;
            if last == Some(due) {
                let next = start + period.mul_f64((due + 1) as f64);
                std::thread::sleep(next.saturating_duration_since(Instant::now()));
                continue;
            }
            let dropped = last.map_or(0, |l| due.saturating_sub(l + 1));
            last = Some(due);
            seq += 1;
            let file = &src.files[(due % src.files.len() as u64) as usize];
            let done = (|| -> Result<Vec<u8>, String> {
                let data = std::fs::read(file).map_err(|_| "a source image cannot be read".to_string())?;
                let img: Rgb = image::decode(&data).map_err(|e| e.message)?;
                let mut guard = state.engine.lock().map_err(|_| "the engine stopped".to_string())?;
                let eng = guard.as_mut().ok_or("the model is not loaded")?;
                let u = eng.defaults.clone();
                let out = eng.infer(&img, &u)?;
                Ok(eng.result(&out, "files", seq, dropped).to_string().into_bytes())
            })();
            match done {
                Ok(b) => state.results.publish(b),
                Err(e) => {
                    eprintln!("llmcf-detect: a source frame failed: {}", e.chars().take(200).collect::<String>())
                }
            }
        }
        eprintln!("llmcf-detect: source stopped (no follower)");
    }
}

/// Serves one request on the current thread and logs it (numbers and states only).
fn handle(state: &Arc<State>, mut req: Request) {
    let started = Instant::now();
    let method = req.method().to_string();
    let path = req.url().split('?').next().unwrap_or("").to_string();
    let reply = route(state, &mut req, &path);
    let shown = if ["/health", "/detect", "/detect/image", "/events"].contains(&path.as_str()) {
        path.as_str()
    } else {
        "other"
    };
    if shown != "/health" {
        eprintln!("llmcf-detect: {method} {shown} {} {} ms", reply.status(), started.elapsed().as_millis());
    }
    respond(state, req, reply);
}

fn respond(state: &Arc<State>, req: Request, reply: Reply) {
    match reply {
        Reply::Full { status, ctype, body } => {
            let ctype = Header::from_bytes("Content-Type", ctype).expect("a valid header");
            let _ = req.respond(Response::from_data(body).with_status_code(status).with_header(ctype));
        }
        Reply::Events => stream_events(state, req),
    }
}

fn route(state: &Arc<State>, req: &mut Request, path: &str) -> Reply {
    match (req.method(), path) {
        (Method::Get, "/health") => {
            if let Some(why) = state.failed.lock().ok().and_then(|f| f.clone()) {
                return json_response(503, &json!({"status": "failed", "reason": why}));
            }
            if !state.ready.load(Relaxed) {
                return json_response(503, &json!({"status": "loading"}));
            }
            let mut v = state.engine.lock().ok().and_then(|g| g.as_ref().map(Engine::health)).unwrap_or(json!({}));
            v["source"] = json!(if state.source.is_some() { "files" } else { "none" });
            v["followers"] = json!(state.followers.load(Relaxed));
            json_response(200, &v)
        }
        (Method::Post, "/detect") => {
            let Some(boundary) = header(req, "Content-Type").and_then(boundary_of) else {
                return error(415, "unsupported_type", "the body is no multipart form");
            };
            let body = match read_body(req) {
                Ok(b) => b,
                Err(r) => return r,
            };
            match form(&body, &boundary) {
                Ok((img, options)) => detect(state, img, options),
                Err((s, c, m)) => error(s, c, &m),
            }
        }
        (Method::Post, "/detect/image") => match read_body(req) {
            Ok(body) => detect(state, &body, None),
            Err(r) => r,
        },
        (Method::Get, "/events") => match state.source {
            None => error(404, "no_source", "the engine has no source of its own (only posted images)"),
            Some(_) => Reply::Events,
        },
        (_, "/health" | "/detect" | "/detect/image" | "/events") => error(405, "method_not_allowed", "not this method"),
        _ => error(404, "not_found", "no such path"),
    }
}

/// Gives a request slot back when its thread ends.
struct Slot(Arc<AtomicUsize>);

impl Drop for Slot {
    fn drop(&mut self) {
        self.0.fetch_sub(1, Relaxed);
    }
}

/// Serves on the listener (bound to 127.0.0.1 before the model is loaded, so /health answers 503 meanwhile): each
/// request on a thread of its own, at most MAX_ACTIVE at once; the source on a thread of its own.
pub fn serve(state: Arc<State>, listener: TcpListener) -> Result<(), String> {
    let server = Server::from_listener(listener, None).map_err(|e| format!("cannot serve: {e}"))?;
    if state.source.is_some() {
        let st = state.clone();
        std::thread::Builder::new()
            .name("source".into())
            .spawn(move || run_source(st))
            .map_err(|e| format!("cannot start the source: {e}"))?;
    }
    let active = Arc::new(AtomicUsize::new(0));
    for req in server.incoming_requests() {
        if active.fetch_add(1, Relaxed) >= MAX_ACTIVE {
            active.fetch_sub(1, Relaxed);
            respond(&state, req, error(503, "busy", "the engine serves as many requests as it takes"));
            continue;
        }
        let slot = Slot(active.clone());
        let st = state.clone();
        let spawned = std::thread::Builder::new().name("request".into()).spawn(move || {
            let _slot = slot;
            handle(&st, req);
        });
        if spawned.is_err() {
            eprintln!("llmcf-detect: no thread for a request");
        }
    }
    Err("the server stopped".into())
}

#[cfg(test)]
mod tests {
    use super::*;

    const B: &str = "llmcf-boundary";

    fn part(name: &str, file: bool, data: &[u8]) -> Vec<u8> {
        let mut v = format!("--{B}\r\nContent-Disposition: form-data; name=\"{name}\"").into_bytes();
        if file {
            v.extend_from_slice(format!("; filename=\"{name}.jpeg\"\r\nContent-Type: image/jpeg").as_bytes());
        }
        v.extend_from_slice(b"\r\n\r\n");
        v.extend_from_slice(data);
        v.extend_from_slice(b"\r\n");
        v
    }

    fn body(parts: &[Vec<u8>]) -> Vec<u8> {
        let mut v: Vec<u8> = parts.concat();
        v.extend_from_slice(format!("--{B}--\r\n").as_bytes());
        v
    }

    #[test]
    fn a_follower_gets_only_newer_results_and_a_timeout_without_one() {
        let r = Results::default();
        r.publish(b"old".to_vec());
        let seen = r.generation();
        assert!(r.newer(seen, Duration::from_millis(20)).is_none());
        r.publish(b"a".to_vec());
        r.publish(b"b".to_vec());
        let (g, latest) = r.newer(seen, Duration::from_millis(20)).unwrap();
        assert_eq!((g, latest.as_slice()), (seen + 2, &b"b"[..]));
        let r = Arc::new(r);
        let r2 = r.clone();
        let waiter = std::thread::spawn(move || r2.newer(g, Duration::from_secs(5)).map(|(_, v)| v.to_vec()));
        std::thread::sleep(Duration::from_millis(50));
        r.publish(b"c".to_vec());
        assert_eq!(waiter.join().unwrap(), Some(b"c".to_vec()));
    }

    #[test]
    fn a_chunk_is_its_length_in_hex_then_the_data() {
        let mut out = Vec::new();
        chunk(&mut out, b": keepalive\n\n").unwrap();
        assert_eq!(out, b"d\r\n: keepalive\n\n\r\n");
    }

    #[test]
    fn the_gateways_form_is_read_and_nothing_else() {
        let b = body(&[part("image", true, b"\xFF\xD8\xFFdata\r\n--not"), part("options", false, b"{}")]);
        let (img, opt) = form(&b, B).unwrap();
        assert_eq!(img, b"\xFF\xD8\xFFdata\r\n--not");
        assert_eq!(opt, Some(&b"{}"[..]));
        let b = body(&[part("image", true, b"x")]);
        let (img, opt) = form(&b, B).unwrap();
        assert_eq!((img, opt), (&b"x"[..], None));
        assert_eq!(form(&body(&[part("options", false, b"{}")]), B).unwrap_err().1, "missing_field");
        assert_eq!(
            form(&body(&[part("image", true, b"x"), part("image", true, b"y")]), B).unwrap_err().1,
            "invalid_multipart"
        );
        assert_eq!(form(&body(&[part("other", false, b"x")]), B).unwrap_err().1, "unknown_field");
        assert_eq!(form(b"--llmcf-boundary\r\nX", B).unwrap_err().1, "invalid_multipart");
        assert_eq!(boundary_of("multipart/form-data; boundary=\"abc\""), Some("abc".into()));
        assert_eq!(boundary_of("application/json"), None);
    }
}
