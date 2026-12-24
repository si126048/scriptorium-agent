use scriptorium_storage::{Error, Event::*, Phase, State, Store};
#[test]
fn concurrent_delivery_is_applied_once() {
    let dir = tempfile::tempdir().unwrap();
    let db = dir.path().join("two.db");
    let handles = [Store::open(&db).unwrap(), Store::open(&db).unwrap()].map(|mut store| {
        std::thread::spawn(move || {
            store
                .append("p", "r", "start", 0, Start { budget_micros: 1 })
                .unwrap()
                .applied
        })
    });
    assert_eq!(
        handles
            .into_iter()
            .map(|h| h.join().unwrap())
            .filter(|x| *x)
            .count(),
        1
    );
}
#[test]
fn unexpected_overage_is_retained_and_stops_the_run() {
    let dir = tempfile::tempdir().unwrap();
    let mut db = Store::open(dir.path().join("run.db")).unwrap();
    db.append("p", "r", "start", 0, Start { budget_micros: 1 })
        .unwrap();
    db.append(
        "p",
        "r",
        "request",
        1,
        Reserve {
            call: "one".into(),
            limit: 1,
        },
    )
    .unwrap();
    let state = db
        .append(
            "p",
            "r",
            "settle",
            2,
            Settle {
                call: "one".into(),
                cost: Some(2),
            },
        )
        .unwrap()
        .state;
    assert_eq!((state.phase, state.spent), (Phase::Paused, 2));
    assert!(matches!(
        db.append("p", "r", "resume", 3, Resume),
        Err(Error::Budget)
    ));
}
#[test]
fn reopen_backup_and_duplicate_delivery() {
    let dir = tempfile::tempdir().unwrap();
    let file = dir.path().join("test.db");
    let mut db = Store::open(&file).unwrap();
    let start = Start { budget_micros: 10 };
    db.append("p", "r", "a", 0, start.clone()).unwrap();
    db.append("p", "r", "b", 1, Pause).unwrap();
    assert!(matches!(
        db.append("p", "r", "c", 1, Resume),
        Err(Error::Conflict)
    ));
    assert!(matches!(
        db.append("p", "r", "a", 0, Finish),
        Err(Error::Conflict)
    ));
    drop(db);
    let mut db = Store::open(&file).unwrap();
    let replay = db.append("p", "r", "a", 0, start).unwrap();
    assert!(!replay.applied);
    assert_eq!(replay.state.phase, Phase::Paused);
    assert_eq!(db.recover("other", "r").unwrap(), State::default());
    let after = db.append("p", "r", "c", 2, Resume).unwrap().state;
    let backup = dir.path().join("backup.db");
    db.backup(&backup).unwrap();
    assert!(db.backup(&backup).is_err());
    assert_eq!(
        Store::open(backup).unwrap().recover("p", "r").unwrap(),
        after
    );
}
#[test]
fn interrupted_call_and_unknown_charge_block_retries() {
    let dir = tempfile::tempdir().unwrap();
    let file = dir.path().join("test.db");
    let mut db = Store::open(&file).unwrap();
    db.append("p", "r", "a", 0, Start { budget_micros: 10 })
        .unwrap();
    let reserve = Reserve {
        call: "one".into(),
        limit: 8,
    };
    db.append("p", "r", "b", 1, reserve.clone()).unwrap();
    drop(db);
    let mut db = Store::open(&file).unwrap();
    assert!(
        !db.append("p", "r", "b", 1, reserve.clone())
            .unwrap()
            .applied
    );
    assert!(db.append("p", "r", "retry", 2, reserve.clone()).is_err());
    let state = db
        .append(
            "p",
            "r",
            "c",
            2,
            Settle {
                call: "one".into(),
                cost: None,
            },
        )
        .unwrap()
        .state;
    assert_eq!(state.phase, Phase::NeedsReview);
    assert!(db.append("p", "r", "d", 3, Resume).is_err());
    db.append(
        "p",
        "r",
        "d",
        3,
        Reconcile {
            call: "one".into(),
            cost: 2,
        },
    )
    .unwrap();
    assert!(matches!(
        db.append("p", "r", "e", 4, reserve),
        Err(Error::Conflict)
    ));
    assert!(matches!(
        db.append(
            "p",
            "r",
            "e",
            4,
            Reserve {
                call: "two".into(),
                limit: 9
            }
        ),
        Err(Error::Budget)
    ));
    assert_eq!(db.recover("p", "r").unwrap().spent, 2);
}
#[test]
fn reject_foreign_database_and_inconsistent_snapshot() {
    let dir = tempfile::tempdir().unwrap();
    let file = dir.path().join("foreign.db");
    rusqlite::Connection::open(&file)
        .unwrap()
        .execute_batch("CREATE TABLE docs(id);")
        .unwrap();
    assert!(matches!(Store::open(&file), Err(Error::Database)));
    let own = dir.path().join("own.db");
    let mut db = Store::open(&own).unwrap();
    db.append("p", "r", "a", 0, Start { budget_micros: 0 })
        .unwrap();
    rusqlite::Connection::open(own)
        .unwrap()
        .execute_batch("DELETE FROM snapshots")
        .unwrap();
    assert!(matches!(db.recover("p", "r"), Err(Error::Integrity)));
}
#[test]
fn failure_before_commit_rolls_back_event() {
    let dir = tempfile::tempdir().unwrap();
    let file = dir.path().join("failure.db");
    let mut db = Store::open(&file).unwrap();
    rusqlite::Connection::open(&file).unwrap().execute_batch("CREATE TRIGGER fail BEFORE INSERT ON snapshots BEGIN SELECT RAISE(ABORT,'injected'); END;").unwrap();
    assert!(db
        .append("p", "r", "a", 0, Start { budget_micros: 10 })
        .is_err());
    assert_eq!(db.recover("p", "r").unwrap(), State::default());
}
