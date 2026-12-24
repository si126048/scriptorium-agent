//! Retry policy with bounded jitter and deterministic circuit breaker (P1-M03).

use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct RetryPolicy {
    pub max_retries: u32,
    pub base_delay_ms: u64,
    pub max_delay_ms: u64,
}

impl Default for RetryPolicy {
    fn default() -> Self {
        Self {
            max_retries: 3,
            base_delay_ms: 250,
            max_delay_ms: 10_000,
        }
    }
}

impl RetryPolicy {
    /// Retry ONLY transient HTTP 429 / 5xx or transport timeouts.
    /// Never retry 401/403 auth errors, 400/422 bad requests, 3xx redirects, or policy denials.
    pub fn is_retryable(status_code: Option<u16>, is_transport_timeout: bool) -> bool {
        match status_code {
            Some(429) | Some(500..=599) => true,
            Some(_) => false,
            None => is_transport_timeout,
        }
    }

    /// Compute the next backoff delay, or `None` once `attempt >= max_retries`.
    /// Honors upstream `Retry-After` (clamped to `max_delay_ms`) when present.
    pub fn next_delay_ms(
        &self,
        attempt: u32,
        retry_after_secs: Option<u64>,
        jitter_seed: u64,
    ) -> Option<u64> {
        if attempt >= self.max_retries {
            return None;
        }
        if let Some(secs) = retry_after_secs {
            return Some(secs.saturating_mul(1000).min(self.max_delay_ms));
        }
        let exp = 1u64.checked_shl(attempt.min(20)).unwrap_or(u64::MAX);
        let raw = self.base_delay_ms.saturating_mul(exp);
        let jitter_cap = (self.base_delay_ms / 4).max(1);
        let jitter = jitter_seed % jitter_cap;
        Some(raw.saturating_add(jitter).min(self.max_delay_ms))
    }
}

#[derive(Debug, Clone, Copy, Serialize, Deserialize, PartialEq, Eq)]
pub enum CircuitState {
    Closed,
    Open,
    HalfOpen,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct CircuitBreaker {
    pub failure_threshold: u32,
    pub cooldown_secs: u64,
    state: CircuitState,
    failures: u32,
    opened_at_secs: Option<u64>,
}

impl CircuitBreaker {
    pub fn new(failure_threshold: u32, cooldown_secs: u64) -> Self {
        Self {
            failure_threshold: failure_threshold.max(1),
            cooldown_secs,
            state: CircuitState::Closed,
            failures: 0,
            opened_at_secs: None,
        }
    }

    pub fn state(&self) -> CircuitState {
        self.state
    }

    pub fn allow_request(&mut self, now_secs: u64) -> bool {
        match self.state {
            CircuitState::Closed | CircuitState::HalfOpen => true,
            CircuitState::Open => {
                if let Some(opened) = self.opened_at_secs {
                    if now_secs >= opened.saturating_add(self.cooldown_secs) {
                        self.state = CircuitState::HalfOpen;
                        return true;
                    }
                }
                false
            }
        }
    }

    pub fn record_success(&mut self) {
        self.state = CircuitState::Closed;
        self.failures = 0;
        self.opened_at_secs = None;
    }

    pub fn record_failure(&mut self, now_secs: u64) {
        self.failures = self.failures.saturating_add(1);
        if self.state == CircuitState::HalfOpen || self.failures >= self.failure_threshold {
            self.state = CircuitState::Open;
            self.opened_at_secs = Some(now_secs);
        }
    }
}
