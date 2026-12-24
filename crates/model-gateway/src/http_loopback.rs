//! Pure-Rust loopback HTTP/1.1 + SSE executor feeding `protocol::StreamAccumulator`.
//!
//! Safety invariants:
//! - Strictly accepts `http://127.0.0.1:<port><path>` only (zero external hosts, zero redirects).
//! - Integrates `RetryPolicy` and `CircuitBreaker` — never retries 401/403/400/3xx.
//! - Zero extra crates: pure `std::net::TcpStream` + existing `serde_json`.

use crate::protocol::{NormalizedResponse, SemanticEvent, StreamAccumulator};
use crate::reliability::{CircuitBreaker, RetryPolicy};
use serde_json::Value;
use std::collections::BTreeSet;
use std::io::{Read, Write};
use std::net::{SocketAddr, TcpStream};
use std::time::{Duration, SystemTime, UNIX_EPOCH};
use thiserror::Error;

#[derive(Debug, Clone)]
pub struct LoopbackRequest {
    pub url: String,
    pub model: String,
    pub body_json: String,
    pub allowed_tools: BTreeSet<String>,
    pub timeout_ms: u64,
}

#[derive(Debug, Error, PartialEq, Eq)]
pub enum LoopbackError {
    #[error("only http://127.0.0.1:<port> loopback targets are allowed")]
    NonLoopbackUrl,
    #[error("redirect refused by policy (HTTP {0})")]
    RedirectRefused(u16),
    #[error("provider rejected credentials (HTTP {0})")]
    AuthRejected(u16),
    #[error("rate limited (HTTP 429)")]
    RateLimited { retry_after_secs: Option<u64> },
    #[error("HTTP error {0}")]
    HttpError(u16),
    #[error("circuit breaker is open")]
    CircuitOpen,
    #[error("transport error: {0}")]
    Transport(String),
    #[error("protocol error: {0}")]
    Protocol(String),
}

pub fn parse_loopback_target(url: &str) -> Result<(SocketAddr, String), LoopbackError> {
    let rest = url
        .strip_prefix("http://127.0.0.1:")
        .ok_or(LoopbackError::NonLoopbackUrl)?;
    let (port_str, path) = match rest.split_once('/') {
        Some((p, tail)) => (p, format!("/{tail}")),
        None => (rest, "/".into()),
    };
    let port: u16 = port_str
        .parse()
        .map_err(|_| LoopbackError::NonLoopbackUrl)?;
    if port == 0 {
        return Err(LoopbackError::NonLoopbackUrl);
    }
    let addr = SocketAddr::from(([127, 0, 0, 1], port));
    Ok((addr, path))
}

fn decode_chunked(raw: &[u8]) -> Result<Vec<u8>, LoopbackError> {
    let mut out = Vec::new();
    let mut i = 0;
    while i < raw.len() {
        let Some(crlf) = raw[i..].windows(2).position(|w| w == b"\r\n") else {
            // Partial chunked body: return bytes decoded so far so SSE reports Partial
            break;
        };
        let size_line = std::str::from_utf8(&raw[i..i + crlf])
            .map_err(|_| LoopbackError::Protocol("invalid chunk size encoding".into()))?;
        let hex = size_line.split(';').next().unwrap_or("").trim();
        let size = usize::from_str_radix(hex, 16)
            .map_err(|_| LoopbackError::Protocol("invalid chunk size".into()))?;
        i += crlf + 2;
        if size == 0 {
            break;
        }
        let end = i.saturating_add(size).min(raw.len());
        out.extend_from_slice(&raw[i..end]);
        i = end;
        if raw[i..].starts_with(b"\r\n") {
            i += 2;
        }
    }
    Ok(out)
}

fn parse_sse_events(body: &str, acc: &mut StreamAccumulator) -> Result<(), LoopbackError> {
    let mut seen_substantive_finish = false;
    for line in body.lines() {
        let line = line.trim_end_matches('\r');
        let Some(data) = line.strip_prefix("data:") else {
            continue;
        };
        let data = data.trim();
        if data.is_empty() {
            continue;
        }
        if data == "[DONE]" {
            if !seen_substantive_finish {
                let _ = acc.push(SemanticEvent::Finish {
                    reason: "done".into(),
                });
            }
            continue;
        }
        let val: Value = serde_json::from_str(data)
            .map_err(|e| LoopbackError::Protocol(format!("malformed SSE JSON: {e}")))?;
        if let Some(choices) = val.get("choices").and_then(|v| v.as_array()) {
            for ch in choices {
                if let Some(delta) = ch.get("delta") {
                    if let Some(txt) = delta.get("content").and_then(|v| v.as_str()) {
                        if !txt.is_empty() {
                            let _ = acc.push(SemanticEvent::TextDelta { text: txt.into() });
                        }
                    }
                    if let Some(tcs) = delta.get("tool_calls").and_then(|v| v.as_array()) {
                        for tc in tcs {
                            let idx =
                                tc.get("index").and_then(|v| v.as_u64()).unwrap_or(0) as usize;
                            let id = tc.get("id").and_then(|v| v.as_str()).map(String::from);
                            let fn_obj = tc.get("function");
                            let name = fn_obj
                                .and_then(|f| f.get("name"))
                                .and_then(|v| v.as_str())
                                .map(String::from);
                            let args = fn_obj
                                .and_then(|f| f.get("arguments"))
                                .and_then(|v| v.as_str())
                                .unwrap_or("")
                                .to_string();
                            let _ = acc.push(SemanticEvent::ToolCallDelta {
                                index: idx,
                                id,
                                name,
                                arguments_delta: args,
                            });
                        }
                    }
                }
                if let Some(reason) = ch.get("finish_reason").and_then(|v| v.as_str()) {
                    if !reason.is_empty() {
                        seen_substantive_finish = true;
                        let _ = acc.push(SemanticEvent::Finish {
                            reason: reason.into(),
                        });
                    }
                }
            }
        }
        if let Some(usage) = val.get("usage").and_then(|v| v.as_object()) {
            let inp = usage
                .get("prompt_tokens")
                .or_else(|| usage.get("input_tokens"))
                .and_then(|v| v.as_u64());
            let out = usage
                .get("completion_tokens")
                .or_else(|| usage.get("output_tokens"))
                .and_then(|v| v.as_u64());
            let _ = acc.push(SemanticEvent::Usage {
                input_tokens: inp,
                output_tokens: out,
                known: inp.is_some() && out.is_some(),
            });
        }
    }
    Ok(())
}

pub fn execute_once(req: &LoopbackRequest) -> Result<NormalizedResponse, LoopbackError> {
    let (addr, path) = parse_loopback_target(&req.url)?;
    let timeout = Duration::from_millis(req.timeout_ms.max(100));
    let mut stream = TcpStream::connect_timeout(&addr, timeout)
        .map_err(|e| LoopbackError::Transport(e.to_string()))?;
    let _ = stream.set_read_timeout(Some(timeout));
    let _ = stream.set_write_timeout(Some(timeout));

    let raw_req = format!(
        "POST {path} HTTP/1.1\r\nHost: {addr}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
        req.body_json.len(),
        req.body_json
    );
    stream
        .write_all(raw_req.as_bytes())
        .map_err(|e| LoopbackError::Transport(e.to_string()))?;
    let _ = stream.flush();

    let mut raw_resp = Vec::new();
    stream
        .read_to_end(&mut raw_resp)
        .map_err(|e| LoopbackError::Transport(e.to_string()))?;

    let split = raw_resp
        .windows(4)
        .position(|w| w == b"\r\n\r\n")
        .ok_or_else(|| LoopbackError::Protocol("missing HTTP header terminator".into()))?;
    let header_str = std::str::from_utf8(&raw_resp[..split])
        .map_err(|_| LoopbackError::Protocol("invalid HTTP header encoding".into()))?;
    let mut lines = header_str.lines();
    let status_line = lines
        .next()
        .ok_or_else(|| LoopbackError::Protocol("empty HTTP response".into()))?;
    let status_code: u16 = status_line
        .split_whitespace()
        .nth(1)
        .and_then(|s| s.parse().ok())
        .ok_or_else(|| LoopbackError::Protocol("invalid HTTP status line".into()))?;

    let mut request_id: Option<String> = None;
    let mut retry_after_secs: Option<u64> = None;
    let mut chunked = false;
    let mut is_sse = false;
    for line in lines {
        if let Some((k, v)) = line.split_once(':') {
            let key = k.trim().to_ascii_lowercase();
            let val = v.trim();
            match key.as_str() {
                "x-request-id" | "request-id" => request_id = Some(val.to_string()),
                "retry-after" => retry_after_secs = val.parse().ok(),
                "transfer-encoding" => chunked = val.to_ascii_lowercase().contains("chunked"),
                "content-type" => is_sse = val.to_ascii_lowercase().contains("text/event-stream"),
                _ => {}
            }
        }
    }

    if (300..400).contains(&status_code) {
        return Err(LoopbackError::RedirectRefused(status_code));
    }
    if matches!(status_code, 401 | 403) {
        return Err(LoopbackError::AuthRejected(status_code));
    }
    if status_code == 429 {
        return Err(LoopbackError::RateLimited { retry_after_secs });
    }
    if status_code >= 400 {
        return Err(LoopbackError::HttpError(status_code));
    }

    let body_slice = &raw_resp[split + 4..];
    let body_bytes = if chunked {
        decode_chunked(body_slice)?
    } else {
        body_slice.to_vec()
    };
    let body_str = String::from_utf8(body_bytes)
        .map_err(|_| LoopbackError::Protocol("invalid UTF-8 response body".into()))?;

    let mut acc = StreamAccumulator::new(req.allowed_tools.clone(), true);
    let _ = acc.push(SemanticEvent::Provenance {
        provider: "loopback".into(),
        protocol: "chat".into(),
        model: req.model.clone(),
        endpoint: req.url.clone(),
        request_id,
        streamed: is_sse,
        synthetic: true,
    });
    if is_sse {
        parse_sse_events(&body_str, &mut acc)?;
    } else {
        let val: Value = serde_json::from_str(&body_str)
            .map_err(|e| LoopbackError::Protocol(format!("malformed JSON response: {e}")))?;
        if let Some(txt) = val
            .pointer("/choices/0/message/content")
            .and_then(|v| v.as_str())
        {
            let _ = acc.push(SemanticEvent::TextDelta { text: txt.into() });
        }
        let reason = val
            .pointer("/choices/0/finish_reason")
            .and_then(|v| v.as_str())
            .unwrap_or("stop");
        let _ = acc.push(SemanticEvent::Finish {
            reason: reason.into(),
        });
        if let Some(usage) = val.get("usage").and_then(|v| v.as_object()) {
            let inp = usage.get("prompt_tokens").and_then(|v| v.as_u64());
            let out = usage.get("completion_tokens").and_then(|v| v.as_u64());
            let _ = acc.push(SemanticEvent::Usage {
                input_tokens: inp,
                output_tokens: out,
                known: inp.is_some() && out.is_some(),
            });
        }
    }
    Ok(acc.finalize())
}

fn now_secs() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or(0)
}

pub fn execute_with_reliability(
    req: &LoopbackRequest,
    policy: &RetryPolicy,
    breaker: &mut CircuitBreaker,
) -> Result<NormalizedResponse, LoopbackError> {
    let mut attempt = 0u32;
    loop {
        let now = now_secs();
        if !breaker.allow_request(now) {
            return Err(LoopbackError::CircuitOpen);
        }
        match execute_once(req) {
            Ok(resp) => {
                breaker.record_success();
                return Ok(resp);
            }
            Err(err) => {
                let (code, is_timeout, retry_after) = match &err {
                    LoopbackError::RateLimited { retry_after_secs } => {
                        (Some(429), false, *retry_after_secs)
                    }
                    LoopbackError::HttpError(c) => (Some(*c), false, None),
                    LoopbackError::Transport(_) => (None, true, None),
                    _ => (None, false, None),
                };
                if matches!(
                    err,
                    LoopbackError::HttpError(500..=599)
                        | LoopbackError::RateLimited { .. }
                        | LoopbackError::Transport(_)
                ) {
                    breaker.record_failure(now);
                }
                if !RetryPolicy::is_retryable(code, is_timeout) {
                    return Err(err);
                }
                let Some(delay_ms) = policy.next_delay_ms(attempt, retry_after, u64::from(attempt))
                else {
                    return Err(err);
                };
                if delay_ms > 0 {
                    std::thread::sleep(Duration::from_millis(delay_ms.min(200)));
                }
                attempt += 1;
            }
        }
    }
}
