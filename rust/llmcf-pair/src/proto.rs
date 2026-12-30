//! The pairing protocol, version 2 (the framework's host side is orchestrator/remote/pair_pake.py; the two must stay
//! byte for byte the same):
//!
//! Every message is a frame: a 4-byte big-endian length, then that many bytes (at most MAX_FRAME).
//!
//! 1. board -> host  HELLO   = MAGIC (12 bytes) || SPAKE2 message of side A (33 bytes: b'A' || point)
//! 2. host  -> board PROOF   = SPAKE2 message of side B (33 bytes) || host confirmation (32 bytes)
//! 3. board -> host  WRONG   = b"WRONG" (the code did not match; the board counts the attempt and closes)
//!    or             WELCOME = board confirmation (32 bytes) || AEAD(board key, nonce 0, board facts JSON)
//! 4. host  -> board KIT     = AEAD(host key, nonce 0, the framework's pairing content JSON)
//! 5. board -> host  DONE    = AEAD(board key, nonce 1, {"received": true})
//! 6. board -> host  RESULT  = AEAD(board key, nonce 2, STEP) once the board's root step ended
//! 7. host  -> board KEPT    = AEAD(host key, nonce 1, {"paired": true or false})
//!
//! STEP is {"state": "installed"}, or {"state": "failed", "reason": WORD} or the same with "skipped". The framework
//! keeps the pairing only after "installed", and the board claims none before it read {"paired": true}.
//!
//! SPAKE2 runs over Ed25519 with the identities ID_A (the board) and ID_B (the framework) and the 8-digit code as the
//! password; its 32-byte key K never leaves either side. T = SHA-256(MAGIC || HELLO's message || PROOF's message) is
//! the transcript. From K, HKDF-SHA-256 (salt SALT) derives four 32-byte keys with the infos "confirm host",
//! "confirm board", "key host to board" and "key board to host". The confirmations are HMAC-SHA-256 over
//! b"host" || T and b"board" || T, checked in constant time; the board answers only after the host proved the code,
//! and the host trusts nothing before the board proved it. The AEAD is ChaCha20-Poly1305 with T as associated data;
//! each direction has its own key and a counter nonce (4 zero bytes || 8-byte big-endian counter), so no nonce is
//! used twice under one key.

use chacha20poly1305::aead::{Aead, KeyInit, Payload};
use chacha20poly1305::{ChaCha20Poly1305, Key, Nonce};
use hkdf::Hkdf;
use hmac::{Hmac, Mac};
use sha2::{Digest, Sha256};
use spake2::{Ed25519Group, Identity, Password, Spake2};
use std::io::{self, Read, Write};

pub const MAGIC: &[u8; 12] = b"LLMCF-PAIR/2";
pub const ID_A: &[u8] = b"llmcf-pair board";
pub const ID_B: &[u8] = b"llmcf-pair framework";
pub const SALT: &[u8] = b"llmcf-pair/2";
pub const WRONG: &[u8] = b"WRONG";
pub const MAX_FRAME: usize = 256 * 1024;
const MSG_LEN: usize = 33;
const MAC_LEN: usize = 32;

type HmacSha256 = Hmac<Sha256>;

/// Why a pairing session ended without success.
#[derive(Debug, PartialEq, Eq)]
pub enum Failure {
    /// The other side's confirmation did not match: a wrong code (or a side that never knew it).
    WrongCode,
    /// The other side broke the protocol (a frame of the wrong size or kind, a message that is not a point).
    Protocol(&'static str),
    /// The connection failed or timed out.
    Io(io::ErrorKind),
}

impl From<io::Error> for Failure {
    fn from(e: io::Error) -> Self {
        Failure::Io(e.kind())
    }
}

pub fn read_frame(r: &mut impl Read) -> Result<Vec<u8>, Failure> {
    let mut len = [0u8; 4];
    r.read_exact(&mut len)?;
    let n = u32::from_be_bytes(len) as usize;
    if n > MAX_FRAME {
        return Err(Failure::Protocol("frame too large"));
    }
    let mut buf = vec![0u8; n];
    r.read_exact(&mut buf)?;
    Ok(buf)
}

pub fn write_frame(w: &mut impl Write, data: &[u8]) -> Result<(), Failure> {
    if data.len() > MAX_FRAME {
        return Err(Failure::Protocol("frame too large"));
    }
    w.write_all(&(data.len() as u32).to_be_bytes())?;
    w.write_all(data)?;
    w.flush()?;
    Ok(())
}

/// The keys of one session, derived from the SPAKE2 key and bound to the transcript.
pub struct Keys {
    pub transcript: [u8; 32],
    confirm_host: [u8; 32],
    confirm_board: [u8; 32],
    host_to_board: [u8; 32],
    board_to_host: [u8; 32],
}

impl Keys {
    pub fn derive(k: &[u8], msg_a: &[u8], msg_b: &[u8]) -> Keys {
        let mut t = Sha256::new();
        t.update(MAGIC);
        t.update(msg_a);
        t.update(msg_b);
        let transcript: [u8; 32] = t.finalize().into();
        let hk = Hkdf::<Sha256>::new(Some(SALT), k);
        // Each key is HKDF's output for its label, written into a key-sized buffer of the cipher's own key type.
        let take = |info: &[u8]| -> [u8; 32] {
            let mut out = Key::default();
            hk.expand(info, &mut out).expect("32 bytes are a valid HKDF length");
            out.into()
        };
        Keys {
            transcript,
            confirm_host: take(b"confirm host"),
            confirm_board: take(b"confirm board"),
            host_to_board: take(b"key host to board"),
            board_to_host: take(b"key board to host"),
        }
    }

    fn mac(key: &[u8; 32], label: &[u8], transcript: &[u8; 32]) -> HmacSha256 {
        let mut m = <HmacSha256 as Mac>::new_from_slice(key).expect("HMAC takes any key length");
        m.update(label);
        m.update(transcript);
        m
    }

    pub fn host_confirmation(&self) -> [u8; 32] {
        Self::mac(&self.confirm_host, b"host", &self.transcript).finalize().into_bytes().into()
    }

    pub fn board_confirmation(&self) -> [u8; 32] {
        Self::mac(&self.confirm_board, b"board", &self.transcript).finalize().into_bytes().into()
    }

    pub fn host_confirmation_ok(&self, tag: &[u8]) -> bool {
        Self::mac(&self.confirm_host, b"host", &self.transcript).verify_slice(tag).is_ok()
    }

    pub fn board_confirmation_ok(&self, tag: &[u8]) -> bool {
        Self::mac(&self.confirm_board, b"board", &self.transcript).verify_slice(tag).is_ok()
    }

    /// The 96-bit nonce of frame `counter`: the counter big-endian in the low 64 bits, the high 32 bits zero, which
    /// are the low 12 bytes of the counter as a big-endian 128-bit number. Every frame of a direction has its own.
    fn nonce(counter: u64) -> Nonce {
        Nonce::clone_from_slice(&u128::from(counter).to_be_bytes()[4..])
    }

    fn seal(&self, key: &[u8; 32], counter: u64, plain: &[u8]) -> Vec<u8> {
        let cipher = ChaCha20Poly1305::new(Key::from_slice(key));
        let nonce = Self::nonce(counter);
        cipher
            .encrypt(&nonce, Payload { msg: plain, aad: &self.transcript })
            .expect("ChaCha20-Poly1305 seals any message of a frame's size")
    }

    fn open(&self, key: &[u8; 32], counter: u64, sealed: &[u8]) -> Result<Vec<u8>, Failure> {
        let cipher = ChaCha20Poly1305::new(Key::from_slice(key));
        let nonce = Self::nonce(counter);
        cipher
            .decrypt(&nonce, Payload { msg: sealed, aad: &self.transcript })
            .map_err(|_| Failure::Protocol("a sealed frame does not open"))
    }

    pub fn seal_board(&self, counter: u64, plain: &[u8]) -> Vec<u8> {
        self.seal(&self.board_to_host, counter, plain)
    }

    pub fn open_board(&self, counter: u64, sealed: &[u8]) -> Result<Vec<u8>, Failure> {
        self.open(&self.board_to_host, counter, sealed)
    }

    pub fn seal_host(&self, counter: u64, plain: &[u8]) -> Vec<u8> {
        self.seal(&self.host_to_board, counter, plain)
    }

    pub fn open_host(&self, counter: u64, sealed: &[u8]) -> Result<Vec<u8>, Failure> {
        self.open(&self.host_to_board, counter, sealed)
    }
}

/// How the board's root step ended, as the probe says it in one line: "installed", "failed WORD" or "skipped WORD".
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum StepResult {
    Installed,
    Not { state: &'static str, reason: String },
}

impl StepResult {
    pub fn failed(reason: &str) -> StepResult {
        StepResult::Not { state: "failed", reason: reason.to_string() }
    }

    /// The probe's line; anything but the three forms counts as a failed step, never as an installed one.
    pub fn parse(line: &str) -> StepResult {
        let mut words = line.split_ascii_whitespace();
        match (words.next(), words.next(), words.next()) {
            (Some("installed"), None, None) => StepResult::Installed,
            (Some(state @ ("failed" | "skipped")), Some(word), None) if plain_word(word) => {
                let state = if state == "skipped" { "skipped" } else { "failed" };
                StepResult::Not { state, reason: word.to_string() }
            }
            _ => StepResult::failed("unknown"),
        }
    }
}

/// A reason word as the probe's result file and the framework take it: ^[a-z][a-z-]{0,23}$.
fn plain_word(word: &str) -> bool {
    (1..=24).contains(&word.len())
        && word.as_bytes()[0].is_ascii_lowercase()
        && word.bytes().all(|b| b.is_ascii_lowercase() || b == b'-')
}

/// A JSON object of at most MAX_FRAME bytes, else a protocol failure.
pub fn json_object(bytes: &[u8]) -> Result<serde_json::Value, Failure> {
    match serde_json::from_slice::<serde_json::Value>(bytes) {
        Ok(v) if v.is_object() => Ok(v),
        _ => Err(Failure::Protocol("not a JSON object")),
    }
}

/// The board's side of one session over `stream`: proves nothing before the host proved the code, then sends
/// `facts` (a JSON object: the probe's identity and the board's SSH host keys) and returns the host's pairing content
/// (a JSON object) after it acknowledged it, with the session's keys for board_result.
pub fn board_session<S: Read + Write>(
    stream: &mut S,
    code: &str,
    facts: &[u8],
) -> Result<(serde_json::Value, Keys), Failure> {
    let (state, msg_a) =
        Spake2::<Ed25519Group>::start_a(&Password::new(code.as_bytes()), &Identity::new(ID_A), &Identity::new(ID_B));
    let mut hello = Vec::with_capacity(MAGIC.len() + MSG_LEN);
    hello.extend_from_slice(MAGIC);
    hello.extend_from_slice(&msg_a);
    write_frame(stream, &hello)?;
    let proof = read_frame(stream)?;
    if proof.len() != MSG_LEN + MAC_LEN {
        return Err(Failure::Protocol("the host's proof has the wrong size"));
    }
    let (msg_b, tag) = proof.split_at(MSG_LEN);
    let k = state.finish(msg_b).map_err(|_| Failure::Protocol("the host's SPAKE2 message is not valid"))?;
    let keys = Keys::derive(&k, &msg_a, msg_b);
    if !keys.host_confirmation_ok(tag) {
        let _ = write_frame(stream, WRONG);
        return Err(Failure::WrongCode);
    }
    let mut welcome = keys.board_confirmation().to_vec();
    welcome.extend_from_slice(&keys.seal_board(0, facts));
    write_frame(stream, &welcome)?;
    let kit = keys.open_host(0, &read_frame(stream)?)?;
    let content = json_object(&kit)?;
    write_frame(stream, &keys.seal_board(1, br#"{"received":true}"#))?;
    Ok((content, keys))
}

/// The end of the board's session: tells the host how the board's root step ended and returns whether the host keeps
/// the pairing. A failure means that the board does not know, so no pairing may be claimed on the board.
pub fn board_result<S: Read + Write>(stream: &mut S, keys: &Keys, result: &StepResult) -> Result<bool, Failure> {
    let value = match result {
        StepResult::Installed => serde_json::json!({"state": "installed"}),
        StepResult::Not { state, reason } => serde_json::json!({"state": state, "reason": reason}),
    };
    write_frame(stream, &keys.seal_board(2, value.to_string().as_bytes()))?;
    let kept = json_object(&keys.open_host(1, &read_frame(stream)?)?)?;
    Ok(kept.get("paired") == Some(&serde_json::Value::Bool(true)))
}

/// The framework's side of one session up to the content (the tests' stand-in for orchestrator/remote/pair_pake.py):
/// returns the board's facts after it proved the code, having sent `content`, with the session's keys for host_result.
pub fn host_session<S: Read + Write>(
    stream: &mut S,
    code: &str,
    content: &[u8],
) -> Result<(serde_json::Value, Keys), Failure> {
    let hello = read_frame(stream)?;
    if hello.len() != MAGIC.len() + MSG_LEN || &hello[..MAGIC.len()] != MAGIC {
        return Err(Failure::Protocol("not a pairing board"));
    }
    let msg_a = &hello[MAGIC.len()..];
    let (state, msg_b) =
        Spake2::<Ed25519Group>::start_b(&Password::new(code.as_bytes()), &Identity::new(ID_A), &Identity::new(ID_B));
    let k = state.finish(msg_a).map_err(|_| Failure::Protocol("the board's SPAKE2 message is not valid"))?;
    let keys = Keys::derive(&k, msg_a, &msg_b);
    let mut proof = msg_b.clone();
    proof.extend_from_slice(&keys.host_confirmation());
    write_frame(stream, &proof)?;
    let welcome = read_frame(stream)?;
    if welcome == WRONG {
        return Err(Failure::WrongCode);
    }
    if welcome.len() < MAC_LEN || !keys.board_confirmation_ok(&welcome[..MAC_LEN]) {
        return Err(Failure::WrongCode);
    }
    let facts = json_object(&keys.open_board(0, &welcome[MAC_LEN..])?)?;
    write_frame(stream, &keys.seal_host(0, content))?;
    let done = json_object(&keys.open_board(1, &read_frame(stream)?)?)?;
    if done.get("received") != Some(&serde_json::Value::Bool(true)) {
        return Err(Failure::Protocol("the board did not take the content"));
    }
    Ok((facts, keys))
}

/// The end of the framework's session (the tests' stand-in): the board's result, answered with whether the pairing is
/// kept, which is so only after "installed".
pub fn host_result<S: Read + Write>(stream: &mut S, keys: &Keys) -> Result<serde_json::Value, Failure> {
    let result = json_object(&keys.open_board(2, &read_frame(stream)?)?)?;
    let kept = result.get("state") == Some(&serde_json::Value::from("installed"));
    write_frame(stream, &keys.seal_host(1, serde_json::json!({"paired": kept}).to_string().as_bytes()))?;
    Ok(result)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::os::unix::net::UnixStream;
    use std::thread;

    type Both<T, U> = (Result<T, Failure>, Result<U, Failure>);

    /// Both halves of one session: the board's content and what it learnt about the pairing, the host's facts and the
    /// result it read.
    fn run(
        board_code: &'static str,
        host_code: &'static str,
        step: StepResult,
    ) -> Both<(serde_json::Value, bool), (serde_json::Value, serde_json::Value)> {
        let (mut a, mut b) = UnixStream::pair().unwrap();
        let board = thread::spawn(move || {
            let (content, keys) = board_session(&mut a, board_code, br#"{"host_keys":[]}"#)?;
            Ok((content, board_result(&mut a, &keys, &step)?))
        });
        let host = host_session(&mut b, host_code, br#"{"public_key":"ssh-ed25519 AAAA"}"#)
            .and_then(|(facts, keys)| Ok((facts, host_result(&mut b, &keys)?)));
        drop(b);
        (board.join().unwrap(), host)
    }

    #[test]
    fn the_right_code_pairs_both_ways() {
        let (board, host) = run("12345678", "12345678", StepResult::Installed);
        let (content, kept) = board.unwrap();
        assert_eq!(content["public_key"], "ssh-ed25519 AAAA");
        assert!(kept);
        let (facts, result) = host.unwrap();
        assert_eq!(facts["host_keys"], serde_json::json!([]));
        assert_eq!(result, serde_json::json!({"state": "installed"}));
    }

    #[test]
    fn a_failed_root_step_reaches_the_host_with_its_reason_and_is_not_kept() {
        let (board, host) = run("12345678", "12345678", StepResult::failed("sshd-config"));
        assert!(!board.unwrap().1);
        assert_eq!(host.unwrap().1, serde_json::json!({"state": "failed", "reason": "sshd-config"}));
    }

    #[test]
    fn a_host_that_leaves_before_the_result_keeps_nothing() {
        let (mut a, mut b) = UnixStream::pair().unwrap();
        let board = thread::spawn(move || {
            let (_, keys) = board_session(&mut a, "12345678", b"{}").unwrap();
            thread::sleep(std::time::Duration::from_millis(100));
            board_result(&mut a, &keys, &StepResult::Installed)
        });
        host_session(&mut b, "12345678", b"{}").unwrap();
        drop(b);
        assert!(matches!(board.join().unwrap(), Err(Failure::Io(_))));
    }

    #[test]
    fn only_the_three_forms_of_the_probe_s_line_count() {
        assert_eq!(StepResult::parse("installed\n"), StepResult::Installed);
        assert_eq!(StepResult::parse("failed sshd-config\n"), StepResult::failed("sshd-config"));
        assert_eq!(
            StepResult::parse("skipped account"),
            StepResult::Not { state: "skipped", reason: "account".into() }
        );
        for odd in ["", "\n", "installed yes", "failed", "failed Not_a_word", "failed a b", "failed -x", "ok"] {
            assert_eq!(StepResult::parse(odd), StepResult::failed("unknown"), "{odd:?}");
        }
        assert_eq!(StepResult::parse(&format!("failed {}", "a".repeat(25))), StepResult::failed("unknown"));
    }

    #[test]
    fn a_wrong_code_fails_on_both_sides() {
        let (board, host) = run("12345678", "12345679", StepResult::Installed);
        assert_eq!(board.unwrap_err(), Failure::WrongCode);
        assert_eq!(host.unwrap_err(), Failure::WrongCode);
    }

    #[test]
    fn the_keys_differ_per_direction_and_bind_the_transcript() {
        let a = Keys::derive(&[7u8; 32], &[1u8; 33], &[2u8; 33]);
        let b = Keys::derive(&[7u8; 32], &[1u8; 33], &[3u8; 33]);
        assert_ne!(a.host_confirmation(), a.board_confirmation());
        assert_ne!(a.host_confirmation(), b.host_confirmation());
        let sealed = a.seal_host(0, b"x");
        assert!(a.open_board(0, &sealed).is_err());
        assert!(b.open_host(0, &sealed).is_err());
        assert_eq!(a.open_host(0, &sealed).unwrap(), b"x");
        assert!(a.open_host(1, &sealed).is_err());
    }

    #[test]
    fn the_nonce_is_the_counter_in_its_low_eight_bytes() {
        assert_eq!(Keys::nonce(0x0102_0304_0506_0708).as_slice(), &[0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8]);
        assert_eq!(Keys::nonce(u64::MAX).as_slice(), &[0, 0, 0, 0, 255, 255, 255, 255, 255, 255, 255, 255]);
        assert_ne!(Keys::nonce(1), Keys::nonce(2));
    }

    #[test]
    fn the_derived_keys_and_sealed_frames_stay_the_same() {
        // Known answers: a change of the key derivation or the nonce would break pairing with a board of this version.
        let a = Keys::derive(&[7u8; 32], &[1u8; 33], &[2u8; 33]);
        let h = |b: &[u8]| b.iter().map(|x| format!("{x:02x}")).collect::<String>();
        assert_eq!(h(&a.host_confirmation()), "c93c94467e65c5c03cb2999e6e41d97d440d283bf4af245ec636f1829b9583ad");
        assert_eq!(h(&a.board_confirmation()), "a78ea3897cdc92c2ce33fdf06f7daefc03afab4c8595711ea9cca178eb1562cc");
        assert_eq!(h(&a.seal_host(0x0102_0304_0506_0708, b"frame")), "5276de1ea5261248937b57bbd0e0624a777bfea92d");
        assert_eq!(h(&a.seal_board(5, b"frame")), "ea448c18174ae9bbc611c3465315146b60664f8aa2");
    }

    #[test]
    fn an_oversized_frame_is_refused() {
        let mut data: &[u8] = &[0x7f, 0xff, 0xff, 0xff];
        assert_eq!(read_frame(&mut data).unwrap_err(), Failure::Protocol("frame too large"));
    }
}
