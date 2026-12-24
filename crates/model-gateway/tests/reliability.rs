use scriptorium_model_gateway::{
    embedding::{
        validate_vector, verify_index_compatibility, EmbeddingError, EmbeddingVector, IndexSpec,
    },
    reliability::{CircuitBreaker, CircuitState, RetryPolicy},
};

#[test]
fn retry_policy_filters_errors_and_bounds_backoff() {
    assert!(RetryPolicy::is_retryable(Some(429), false));
    assert!(RetryPolicy::is_retryable(Some(503), false));
    assert!(RetryPolicy::is_retryable(None, true));
    assert!(!RetryPolicy::is_retryable(Some(401), false));
    assert!(!RetryPolicy::is_retryable(Some(403), false));
    assert!(!RetryPolicy::is_retryable(Some(400), false));
    assert!(!RetryPolicy::is_retryable(Some(302), false));
    assert!(!RetryPolicy::is_retryable(None, false));

    let policy = RetryPolicy {
        max_retries: 3,
        base_delay_ms: 200,
        max_delay_ms: 1_500,
    };
    assert_eq!(policy.next_delay_ms(0, Some(1), 99), Some(1_000));
    assert_eq!(policy.next_delay_ms(0, Some(30), 99), Some(1_500));
    let d0 = policy.next_delay_ms(0, None, 17).unwrap();
    let d1 = policy.next_delay_ms(1, None, 17).unwrap();
    assert!((200..250).contains(&d0));
    assert!((400..450).contains(&d1));
    assert_eq!(policy.next_delay_ms(3, None, 0), None);
}

#[test]
fn circuit_breaker_transitions_closed_open_half_open_closed() {
    let mut cb = CircuitBreaker::new(2, 60);
    assert_eq!(cb.state(), CircuitState::Closed);
    assert!(cb.allow_request(10));
    cb.record_failure(10);
    assert_eq!(cb.state(), CircuitState::Closed);
    cb.record_failure(12);
    assert_eq!(cb.state(), CircuitState::Open);
    assert!(!cb.allow_request(50));
    assert!(cb.allow_request(72));
    assert_eq!(cb.state(), CircuitState::HalfOpen);
    cb.record_failure(73);
    assert_eq!(cb.state(), CircuitState::Open);
    assert!(cb.allow_request(140));
    cb.record_success();
    assert_eq!(cb.state(), CircuitState::Closed);
}

#[test]
fn embedding_index_and_vector_checks_fail_closed() {
    let base = IndexSpec {
        model_id: "bge-m3".into(),
        model_version: "1.0".into(),
        dimension: 3,
        normalized: true,
    };
    assert_eq!(verify_index_compatibility(&base, &base), Ok(()));
    assert_eq!(
        verify_index_compatibility(
            &base,
            &IndexSpec {
                dimension: 4,
                ..base.clone()
            }
        ),
        Err(EmbeddingError::DimensionMismatch {
            index: 3,
            incoming: 4
        })
    );
    assert_eq!(
        verify_index_compatibility(
            &base,
            &IndexSpec {
                model_version: "2.0".into(),
                ..base.clone()
            }
        ),
        Err(EmbeddingError::VersionDrift {
            index: "1.0".into(),
            incoming: "2.0".into()
        })
    );
    assert_eq!(
        verify_index_compatibility(
            &base,
            &IndexSpec {
                normalized: false,
                ..base.clone()
            }
        ),
        Err(EmbeddingError::NormalizationMismatch)
    );

    assert_eq!(
        validate_vector(
            &base,
            &EmbeddingVector {
                id: "v1".into(),
                values: vec![1.0, 0.0, 0.0]
            }
        ),
        Ok(())
    );
    assert_eq!(
        validate_vector(
            &base,
            &EmbeddingVector {
                id: "v2".into(),
                values: vec![1.0, f32::NAN, 0.0]
            }
        ),
        Err(EmbeddingError::NonFiniteValue)
    );
    assert_eq!(
        validate_vector(
            &base,
            &EmbeddingVector {
                id: "v3".into(),
                values: vec![2.0, 0.0, 0.0]
            }
        ),
        Err(EmbeddingError::NotNormalized)
    );
}
