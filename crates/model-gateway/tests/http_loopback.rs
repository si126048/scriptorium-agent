use scriptorium_model_gateway::{
    http_loopback::{execute_once, execute_with_reliability, LoopbackError, LoopbackRequest},
    protocol::CompletionStatus,
    reliability::{CircuitBreaker, RetryPolicy},
};
use std::{
    collections::BTreeSet,
    io::{Read, Write},
    net::TcpListener,
    sync::{
        atomic::{AtomicUsize, Ordering},
        Arc,
    },
    thread,
};

fn spawn_mock(responses: Vec<String>) -> (String, Arc<AtomicUsize>, thread::JoinHandle<()>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let addr = listener.local_addr().unwrap();
    let hits = Arc::new(AtomicUsize::new(0));
    let hits_clone = hits.clone();
    let handle = thread::spawn(move || {
        for resp in responses {
            if let Ok((mut sock, _)) = listener.accept() {
                hits_clone.fetch_add(1, Ordering::SeqCst);
                let mut buf = [0u8; 4096];
                let _ = sock.read(&mut buf);
                let _ = sock.write_all(resp.as_bytes());
                let _ = sock.flush();
            }
        }
    });
    (format!("http://{addr}/v1/chat/completions"), hits, handle)
}

fn make_req(url: String) -> LoopbackRequest {
    LoopbackRequest {
        url,
        model: "mock".into(),
        body_json: r#"{"model":"mock","stream":true}"#.into(),
        allowed_tools: BTreeSet::new(),
        timeout_ms: 2_000,
    }
}

#[test]
fn sse_complete_stream_parses_usage_request_id_and_preserves_finish_reason() {
    let sse = concat!(
        "data: {\"choices\":[{\"delta\":{\"content\":\"Hello \"}}]}\n\n",
        "data: {\"choices\":[{\"delta\":{\"content\":\"Rust\"}}]}\n\n",
        "data: {\"choices\":[{\"delta\":{},\"finish_reason\":\"stop\"}]}\n\n",
        "data: {\"choices\":[],\"usage\":{\"prompt_tokens\":10,\"completion_tokens\":2}}\n\n",
        "data: [DONE]\n\n"
    );
    let resp = format!(
        "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream; charset=utf-8\r\nX-Request-Id: rs-sse-1\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{sse}",
        sse.len()
    );
    let (url, _hits, handle) = spawn_mock(vec![resp]);
    let out = execute_once(&make_req(url)).unwrap();
    handle.join().unwrap();

    assert_eq!(out.status, CompletionStatus::Complete);
    assert_eq!(out.text, "Hello Rust");
    assert_eq!(out.finish_reason.as_deref(), Some("stop"));
    assert_eq!(out.input_tokens, Some(10));
    assert_eq!(out.output_tokens, Some(2));
    assert!(out.usage_known);
    assert_eq!(out.cost_micros, Some(0));
    assert_eq!(
        out.provenance.unwrap().request_id.as_deref(),
        Some("rs-sse-1")
    );
}

#[test]
fn truncated_sse_marks_partial_and_unknown_cost() {
    let sse = "data: {\"choices\":[{\"delta\":{\"content\":\"HALF\"}}]}\n\n";
    let resp = format!(
        "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{sse}",
        sse.len()
    );
    let (url, _hits, handle) = spawn_mock(vec![resp]);
    let out = execute_once(&make_req(url)).unwrap();
    handle.join().unwrap();

    assert_eq!(out.status, CompletionStatus::Partial);
    assert!(!out.usage_known);
    assert_eq!(out.cost_micros, None);
}

#[test]
fn retries_429_rejects_401_and_302_and_trips_circuit_breaker() {
    let sse_ok = concat!(
        "data: {\"choices\":[{\"delta\":{\"content\":\"OK\"}}]}\n\n",
        "data: {\"choices\":[{\"delta\":{},\"finish_reason\":\"stop\"}]}\n\n",
        "data: {\"choices\":[],\"usage\":{\"prompt_tokens\":1,\"completion_tokens\":1}}\n\n",
        "data: [DONE]\n\n"
    );
    let r429 = "HTTP/1.1 429 Too Many Requests\r\nRetry-After: 0\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".into();
    let r200 = format!(
        "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{sse_ok}",
        sse_ok.len()
    );
    let (url, hits, handle) = spawn_mock(vec![r429, r200]);
    let policy = RetryPolicy {
        max_retries: 2,
        base_delay_ms: 1,
        max_delay_ms: 10,
    };
    let mut cb = CircuitBreaker::new(5, 60);
    let out = execute_with_reliability(&make_req(url), &policy, &mut cb).unwrap();
    handle.join().unwrap();
    assert_eq!(out.text, "OK");
    assert_eq!(hits.load(Ordering::SeqCst), 2);

    // 401: zero retries
    let r401 = "HTTP/1.1 401 Unauthorized\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".into();
    let (url401, hits401, h401) = spawn_mock(vec![r401]);
    let err = execute_with_reliability(&make_req(url401), &policy, &mut cb).unwrap_err();
    h401.join().unwrap();
    assert_eq!(err, LoopbackError::AuthRejected(401));
    assert_eq!(hits401.load(Ordering::SeqCst), 1);

    // 302: refused fail-closed
    let r302 = "HTTP/1.1 302 Found\r\nLocation: https://evil.example/\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".into();
    let (url302, _h, h302) = spawn_mock(vec![r302]);
    assert_eq!(
        execute_once(&make_req(url302)).unwrap_err(),
        LoopbackError::RedirectRefused(302)
    );
    h302.join().unwrap();

    // Circuit breaker trips on repeated 503
    let r503 = "HTTP/1.1 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n";
    let (url503, hits503, h503) = spawn_mock(vec![r503.into(), r503.into()]);
    let mut tight_cb = CircuitBreaker::new(2, 600);
    let no_retry = RetryPolicy {
        max_retries: 0,
        base_delay_ms: 1,
        max_delay_ms: 10,
    };
    let _ = execute_with_reliability(&make_req(url503.clone()), &no_retry, &mut tight_cb);
    let _ = execute_with_reliability(&make_req(url503.clone()), &no_retry, &mut tight_cb);
    assert_eq!(
        execute_with_reliability(&make_req(url503), &no_retry, &mut tight_cb).unwrap_err(),
        LoopbackError::CircuitOpen
    );
    assert_eq!(hits503.load(Ordering::SeqCst), 2);
    h503.join().unwrap();

    // Non-loopback URL rejected
    assert_eq!(
        execute_once(&make_req(
            "https://api.openai.com/v1/chat/completions".into()
        ))
        .unwrap_err(),
        LoopbackError::NonLoopbackUrl
    );
}
