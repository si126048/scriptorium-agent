//! Canonical typed semantic event contract for streaming and non-streaming model responses.
//! Tool calls are normalized into read-only proposals; this crate never executes side effects.
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Debug, Clone, Copy, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum ErrorKind {
    Auth,
    RateLimit,
    Timeout,
    Cancelled,
    Truncated,
    UnsupportedCapability,
    UnauthorizedTool,
    BudgetExceeded,
    CredentialLeak,
    Protocol,
    ProviderError,
    Transport,
}

#[derive(Debug, Clone, Copy, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum CompletionStatus {
    Complete,
    Partial,
    Cancelled,
    Failed,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct ProvenanceData {
    pub provider: String,
    pub protocol: String,
    pub model: String,
    pub endpoint: String,
    pub request_id: Option<String>,
    pub streamed: bool,
    pub synthetic: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct ToolProposal {
    pub id: String,
    pub name: String,
    pub arguments_json: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(tag = "type", rename_all = "snake_case")]
pub enum SemanticEvent {
    Provenance {
        provider: String,
        protocol: String,
        model: String,
        endpoint: String,
        request_id: Option<String>,
        streamed: bool,
        synthetic: bool,
    },
    TextDelta {
        text: String,
    },
    ToolCallDelta {
        index: usize,
        id: Option<String>,
        name: Option<String>,
        arguments_delta: String,
    },
    ToolCallComplete {
        id: String,
        name: String,
        arguments_json: String,
    },
    Usage {
        input_tokens: Option<u64>,
        output_tokens: Option<u64>,
        known: bool,
    },
    Finish {
        reason: String,
    },
    Error {
        kind: ErrorKind,
        message: String,
        status_code: Option<u16>,
        retry_after_secs: Option<u64>,
    },
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct NormalizedResponse {
    pub status: CompletionStatus,
    pub text: String,
    pub tool_proposals: Vec<ToolProposal>,
    pub input_tokens: Option<u64>,
    pub output_tokens: Option<u64>,
    pub usage_known: bool,
    pub cost_micros: Option<u64>,
    pub finish_reason: Option<String>,
    pub error_kind: Option<ErrorKind>,
    pub provenance: Option<ProvenanceData>,
}

#[derive(Default)]
struct PendingTool {
    id: String,
    name: String,
    arguments: String,
}

/// Reduces a stream of typed `SemanticEvent`s into a single fail-closed `NormalizedResponse`.
/// Never marks partial, cancelled, failed, or missing-usage responses as free (`cost_micros = Some(0)`).
pub struct StreamAccumulator {
    allowed_tools: BTreeSet<String>,
    local_free_when_complete: bool,
    provenance: Option<ProvenanceData>,
    text: String,
    pending_tools: BTreeMap<usize, PendingTool>,
    completed_tools: Vec<ToolProposal>,
    input_tokens: Option<u64>,
    output_tokens: Option<u64>,
    usage_seen_known: bool,
    finish_reason: Option<String>,
    error_kind: Option<ErrorKind>,
    cancelled: bool,
}

impl StreamAccumulator {
    pub fn new(allowed_tools: BTreeSet<String>, local_free_when_complete: bool) -> Self {
        Self {
            allowed_tools,
            local_free_when_complete,
            provenance: None,
            text: String::new(),
            pending_tools: BTreeMap::new(),
            completed_tools: Vec::new(),
            input_tokens: None,
            output_tokens: None,
            usage_seen_known: false,
            finish_reason: None,
            error_kind: None,
            cancelled: false,
        }
    }

    pub fn push(&mut self, event: SemanticEvent) -> Result<(), ErrorKind> {
        match event {
            SemanticEvent::Provenance {
                provider,
                protocol,
                model,
                endpoint,
                request_id,
                streamed,
                synthetic,
            } => {
                self.provenance = Some(ProvenanceData {
                    provider,
                    protocol,
                    model,
                    endpoint,
                    request_id,
                    streamed,
                    synthetic,
                });
            }
            SemanticEvent::TextDelta { text } => {
                self.text.push_str(&text);
            }
            SemanticEvent::ToolCallDelta {
                index,
                id,
                name,
                arguments_delta,
            } => {
                if let Some(ref tool_name) = name {
                    if !self.allowed_tools.contains(tool_name) {
                        self.error_kind = Some(ErrorKind::UnauthorizedTool);
                        return Err(ErrorKind::UnauthorizedTool);
                    }
                }
                let entry = self.pending_tools.entry(index).or_default();
                if let Some(call_id) = id {
                    entry.id = call_id;
                }
                if let Some(tool_name) = name {
                    entry.name = tool_name;
                }
                entry.arguments.push_str(&arguments_delta);
            }
            SemanticEvent::ToolCallComplete {
                id,
                name,
                arguments_json,
            } => {
                if !self.allowed_tools.contains(&name) {
                    self.error_kind = Some(ErrorKind::UnauthorizedTool);
                    return Err(ErrorKind::UnauthorizedTool);
                }
                self.completed_tools.push(ToolProposal {
                    id,
                    name,
                    arguments_json,
                });
            }
            SemanticEvent::Usage {
                input_tokens,
                output_tokens,
                known,
            } => {
                if input_tokens.is_some() {
                    self.input_tokens = input_tokens;
                }
                if output_tokens.is_some() {
                    self.output_tokens = output_tokens;
                }
                self.usage_seen_known =
                    known && self.input_tokens.is_some() && self.output_tokens.is_some();
            }
            SemanticEvent::Finish { reason } => {
                self.finish_reason = Some(reason);
            }
            SemanticEvent::Error { kind, .. } => {
                if kind == ErrorKind::Cancelled {
                    self.cancelled = true;
                }
                self.error_kind = Some(kind);
            }
        }
        Ok(())
    }

    pub fn finalize(mut self) -> NormalizedResponse {
        for (_idx, pending) in self.pending_tools {
            if !pending.name.is_empty() && !self.allowed_tools.contains(&pending.name) {
                self.error_kind = Some(ErrorKind::UnauthorizedTool);
            } else if !pending.name.is_empty() {
                self.completed_tools.push(ToolProposal {
                    id: pending.id,
                    name: pending.name,
                    arguments_json: pending.arguments,
                });
            }
        }

        let status = if self.cancelled {
            CompletionStatus::Cancelled
        } else if self.error_kind.is_some() {
            CompletionStatus::Failed
        } else if self.finish_reason.is_none() {
            self.error_kind = Some(ErrorKind::Truncated);
            CompletionStatus::Partial
        } else {
            CompletionStatus::Complete
        };

        let usage_known = status == CompletionStatus::Complete
            && self.usage_seen_known
            && self.input_tokens.is_some()
            && self.output_tokens.is_some();

        let cost_micros =
            if self.local_free_when_complete && status == CompletionStatus::Complete && usage_known
            {
                Some(0)
            } else {
                None
            };

        NormalizedResponse {
            status,
            text: self.text,
            tool_proposals: if status == CompletionStatus::Complete {
                self.completed_tools
            } else {
                Vec::new()
            },
            input_tokens: self.input_tokens,
            output_tokens: self.output_tokens,
            usage_known,
            cost_micros,
            finish_reason: self.finish_reason,
            error_kind: self.error_kind,
            provenance: self.provenance,
        }
    }
}
