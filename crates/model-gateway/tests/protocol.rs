use scriptorium_model_gateway::protocol::*;
use std::collections::BTreeSet;

#[test]
fn aggregates_fragmented_tool_deltas_and_computes_local_cost() {
    let allowed: BTreeSet<String> = ["quote_verify".into()].into();
    let mut acc = StreamAccumulator::new(allowed, true);
    acc.push(SemanticEvent::Provenance {
        provider: "Ollama".into(),
        protocol: "chat".into(),
        model: "mock-model".into(),
        endpoint: "http://127.0.0.1:11434/v1/chat/completions".into(),
        request_id: Some("req-001".into()),
        streamed: true,
        synthetic: true,
    })
    .unwrap();
    acc.push(SemanticEvent::TextDelta {
        text: "Verifying ".into(),
    })
    .unwrap();
    acc.push(SemanticEvent::TextDelta {
        text: "citation.".into(),
    })
    .unwrap();
    acc.push(SemanticEvent::ToolCallDelta {
        index: 0,
        id: Some("tc-1".into()),
        name: Some("quote_verify".into()),
        arguments_delta: "{\"quote\":".into(),
    })
    .unwrap();
    acc.push(SemanticEvent::ToolCallDelta {
        index: 0,
        id: None,
        name: None,
        arguments_delta: "\"abc\"}".into(),
    })
    .unwrap();
    acc.push(SemanticEvent::Usage {
        input_tokens: Some(12),
        output_tokens: Some(8),
        known: true,
    })
    .unwrap();
    acc.push(SemanticEvent::Finish {
        reason: "tool_calls".into(),
    })
    .unwrap();

    let out = acc.finalize();
    assert_eq!(out.status, CompletionStatus::Complete);
    assert_eq!(out.text, "Verifying citation.");
    assert_eq!(out.tool_proposals.len(), 1);
    assert_eq!(out.tool_proposals[0].id, "tc-1");
    assert_eq!(out.tool_proposals[0].name, "quote_verify");
    assert_eq!(out.tool_proposals[0].arguments_json, "{\"quote\":\"abc\"}");
    assert!(out.usage_known);
    assert_eq!(out.cost_micros, Some(0));
    assert_eq!(
        out.provenance.unwrap().request_id.as_deref(),
        Some("req-001")
    );
}

#[test]
fn rejects_unauthorized_tool_fail_closed() {
    let mut acc = StreamAccumulator::new(BTreeSet::new(), true);
    let err = acc.push(SemanticEvent::ToolCallDelta {
        index: 0,
        id: Some("tc-bad".into()),
        name: Some("shell_exec".into()),
        arguments_delta: "{}".into(),
    });
    assert_eq!(err, Err(ErrorKind::UnauthorizedTool));
    let out = acc.finalize();
    assert_eq!(out.status, CompletionStatus::Failed);
    assert_eq!(out.error_kind, Some(ErrorKind::UnauthorizedTool));
    assert!(out.tool_proposals.is_empty());
    assert_eq!(out.cost_micros, None);
    assert!(!out.usage_known);
}

#[test]
fn marks_truncated_stream_partial_with_unknown_cost() {
    let mut acc = StreamAccumulator::new(BTreeSet::new(), true);
    acc.push(SemanticEvent::TextDelta {
        text: "Incomplete output".into(),
    })
    .unwrap();
    acc.push(SemanticEvent::Usage {
        input_tokens: Some(10),
        output_tokens: None,
        known: false,
    })
    .unwrap();

    let out = acc.finalize();
    assert_eq!(out.status, CompletionStatus::Partial);
    assert_eq!(out.error_kind, Some(ErrorKind::Truncated));
    assert!(!out.usage_known);
    assert_eq!(out.cost_micros, None);
}

#[test]
fn missing_usage_never_pretends_free_even_when_local() {
    let mut acc = StreamAccumulator::new(BTreeSet::new(), true);
    acc.push(SemanticEvent::TextDelta {
        text: "Complete without usage".into(),
    })
    .unwrap();
    acc.push(SemanticEvent::Finish {
        reason: "stop".into(),
    })
    .unwrap();

    let out = acc.finalize();
    assert_eq!(out.status, CompletionStatus::Complete);
    assert!(!out.usage_known);
    assert_eq!(out.cost_micros, None);
}

#[test]
fn cloud_complete_response_keeps_cost_unknown_until_reconciled() {
    let mut acc = StreamAccumulator::new(BTreeSet::new(), false);
    acc.push(SemanticEvent::TextDelta { text: "OK".into() })
        .unwrap();
    acc.push(SemanticEvent::Usage {
        input_tokens: Some(5),
        output_tokens: Some(1),
        known: true,
    })
    .unwrap();
    acc.push(SemanticEvent::Finish {
        reason: "stop".into(),
    })
    .unwrap();

    let out = acc.finalize();
    assert_eq!(out.status, CompletionStatus::Complete);
    assert!(out.usage_known);
    assert_eq!(out.cost_micros, None);
}

#[test]
fn semantic_event_serde_roundtrip() {
    let ev = SemanticEvent::Error {
        kind: ErrorKind::RateLimit,
        message: "rate limited".into(),
        status_code: Some(429),
        retry_after_secs: Some(3),
    };
    let json = serde_json::to_string(&ev).unwrap();
    let decoded: SemanticEvent = serde_json::from_str(&json).unwrap();
    assert_eq!(ev, decoded);
}
