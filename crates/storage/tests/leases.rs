use scriptorium_storage::{Error, Event, Store, TaskStatus};
use tempfile::tempdir;

#[test]
fn lease_heartbeat_expiry_release_and_stale_worker_fence() {
    let dir = tempdir().unwrap();
    let mut store = Store::open(dir.path().join("journal.sqlite")).unwrap();
    let (p, r) = ("proj-a", "run-1");

    store
        .append(p, r, "start", 0, Event::Start { budget_micros: 100 })
        .unwrap();
    store
        .append(
            p,
            r,
            "q1",
            1,
            Event::TaskQueued {
                task: "t1".into(),
                kind: "citation_check".into(),
                role: "reader".into(),
            },
        )
        .unwrap();

    // First lease succeeds (attempt = 1)
    let leased = store
        .append(
            p,
            r,
            "l1",
            2,
            Event::TaskLeased {
                task: "t1".into(),
                lease_id: "lease-a".into(),
                expires_at: 100,
                now: 10,
            },
        )
        .unwrap();
    assert_eq!(leased.state.tasks["t1"].attempt, 1);
    assert_eq!(leased.state.tasks["t1"].status, TaskStatus::Leased);

    // Double lease while active must fail with Conflict
    let err = store
        .append(
            p,
            r,
            "l1-dup",
            3,
            Event::TaskLeased {
                task: "t1".into(),
                lease_id: "lease-b".into(),
                expires_at: 120,
                now: 50,
            },
        )
        .err()
        .unwrap();
    assert!(matches!(err, Error::Conflict));

    // Wrong lease_id heartbeat rejected
    let err = store
        .append(
            p,
            r,
            "hb-bad",
            3,
            Event::TaskHeartbeat {
                task: "t1".into(),
                lease_id: "lease-wrong".into(),
                expires_at: 150,
                now: 50,
            },
        )
        .err()
        .unwrap();
    assert!(matches!(err, Error::Lease));

    // Valid heartbeat extends expiry to 150
    let hb = store
        .append(
            p,
            r,
            "hb-ok",
            3,
            Event::TaskHeartbeat {
                task: "t1".into(),
                lease_id: "lease-a".into(),
                expires_at: 150,
                now: 80,
            },
        )
        .unwrap();
    assert_eq!(hb.state.tasks["t1"].lease_expires_at, Some(150));

    // Crash/expiry re-lease succeeds once now >= 150 (attempt = 2)
    let re = store
        .append(
            p,
            r,
            "l2",
            4,
            Event::TaskLeased {
                task: "t1".into(),
                lease_id: "lease-b".into(),
                expires_at: 250,
                now: 150,
            },
        )
        .unwrap();
    assert_eq!(re.state.tasks["t1"].attempt, 2);
    assert_eq!(re.state.tasks["t1"].lease_id.as_deref(), Some("lease-b"));

    // Stale worker A cannot complete or fail task t1 after re-lease
    let err = store
        .append(
            p,
            r,
            "stale-complete",
            5,
            Event::TaskCompleted {
                task: "t1".into(),
                lease_id: "lease-a".into(),
                result_ref: "proposal-1".into(),
                needs_review: true,
            },
        )
        .err()
        .unwrap();
    assert!(matches!(err, Error::Lease));

    // Active worker B completes task into WaitingReview
    let done = store
        .append(
            p,
            r,
            "ok-complete",
            5,
            Event::TaskCompleted {
                task: "t1".into(),
                lease_id: "lease-b".into(),
                result_ref: "proposal-2".into(),
                needs_review: true,
            },
        )
        .unwrap();
    assert_eq!(done.state.tasks["t1"].status, TaskStatus::WaitingReview);
    assert_eq!(done.state.tasks["t1"].lease_id, None);
    assert_eq!(
        done.state.tasks["t1"].result_ref.as_deref(),
        Some("proposal-2")
    );

    // Idempotent replay does not re-apply
    let dup = store
        .append(
            p,
            r,
            "ok-complete",
            5,
            Event::TaskCompleted {
                task: "t1".into(),
                lease_id: "lease-b".into(),
                result_ref: "proposal-2".into(),
                needs_review: true,
            },
        )
        .unwrap();
    assert!(!dup.applied);
    assert_eq!(dup.state.revision, 6);

    // Recovery matches snapshot
    let recovered = store.recover(p, r).unwrap();
    assert_eq!(recovered, done.state);
}

#[test]
fn cooperative_cancel_blocks_completion_and_finalizes_canceled() {
    let dir = tempdir().unwrap();
    let mut store = Store::open(dir.path().join("cancel.sqlite")).unwrap();
    let (p, r) = ("proj-b", "run-1");

    store
        .append(p, r, "start", 0, Event::Start { budget_micros: 0 })
        .unwrap();
    store
        .append(
            p,
            r,
            "q1",
            1,
            Event::TaskQueued {
                task: "t-cancel".into(),
                kind: "slow".into(),
                role: "worker".into(),
            },
        )
        .unwrap();
    store
        .append(
            p,
            r,
            "l1",
            2,
            Event::TaskLeased {
                task: "t-cancel".into(),
                lease_id: "lease-1".into(),
                expires_at: 200,
                now: 1,
            },
        )
        .unwrap();
    store
        .append(
            p,
            r,
            "cancel-req",
            3,
            Event::TaskCancelRequested {
                task: "t-cancel".into(),
            },
        )
        .unwrap();

    // Completion must be blocked once cancel is requested
    let err = store
        .append(
            p,
            r,
            "late-complete",
            4,
            Event::TaskCompleted {
                task: "t-cancel".into(),
                lease_id: "lease-1".into(),
                result_ref: "late".into(),
                needs_review: false,
            },
        )
        .err()
        .unwrap();
    assert!(matches!(err, Error::Canceled));

    let canceled = store
        .append(
            p,
            r,
            "cancel-ack",
            4,
            Event::TaskCanceled {
                task: "t-cancel".into(),
                lease_id: Some("lease-1".into()),
            },
        )
        .unwrap();
    assert_eq!(
        canceled.state.tasks["t-cancel"].status,
        TaskStatus::Canceled
    );
    assert_eq!(canceled.state.tasks["t-cancel"].lease_id, None);
    assert_eq!(store.recover(p, r).unwrap(), canceled.state);
}

#[test]
fn legacy_snapshot_without_tasks_field_deserializes() {
    let raw = r#"{"revision":1,"phase":"Running","budget":0,"spent":0,"pending":null,"calls":[]}"#;
    let state: scriptorium_storage::State = serde_json::from_str(raw).unwrap();
    assert!(state.tasks.is_empty());
}
