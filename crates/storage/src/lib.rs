//! The run journal stores no prompts, API credentials or source texts.
use rusqlite::{params, Connection, OptionalExtension, TransactionBehavior};
use serde::{Deserialize, Serialize};
use std::{path::Path, time::Duration};
use thiserror::Error;

#[derive(Error, Debug)]
pub enum Error {
    #[error(transparent)]
    Sql(#[from] rusqlite::Error),
    #[error(transparent)]
    Codec(#[from] serde_json::Error),
    #[error("not a supported Scriptorium run database")]
    Database,
    #[error("invalid project, run or command identifier")]
    Identifier,
    #[error("stale revision or idempotency key reused with different input")]
    Conflict,
    #[error("invalid state transition")]
    Transition,
    #[error("budget exceeded")]
    Budget,
    #[error("projection and journal disagree")]
    Integrity,
}
type Result<T> = std::result::Result<T, Error>;

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub enum Event {
    Start { budget_micros: u64 },
    Pause,
    Resume,
    Reserve { call: String, limit: u64 },
    Settle { call: String, cost: Option<u64> },
    Reconcile { call: String, cost: u64 },
    Finish,
}
#[derive(Debug, Clone, Default, Serialize, Deserialize, PartialEq, Eq)]
pub enum Phase {
    #[default]
    New,
    Running,
    Paused,
    InFlight,
    NeedsReview,
    Finished,
}
#[derive(Debug, Clone, Default, Serialize, Deserialize, PartialEq, Eq)]
pub struct State {
    pub revision: u64,
    pub phase: Phase,
    pub budget: u64,
    pub spent: u64,
    pub pending: Option<String>,
    pub calls: std::collections::BTreeSet<String>,
}
fn valid(id: &str) -> bool {
    !id.is_empty()
        && id.len() <= 128
        && id
            .bytes()
            .all(|x| x.is_ascii_alphanumeric() || b"._-".contains(&x))
}
impl State {
    fn apply(&mut self, e: &Event) -> Result<()> {
        use Event::*;
        use Phase::*;
        match (&self.phase, e) {
            (New, Start { budget_micros }) => {
                self.budget = *budget_micros;
                self.phase = Running;
            }
            (Running, Pause) => self.phase = Paused,
            (Paused, Resume) if self.spent > self.budget => return Err(Error::Budget),
            (Paused, Resume) => self.phase = Running,
            (Running, Reserve { call, limit }) => {
                if !valid(call) {
                    return Err(Error::Identifier);
                }
                if *limit > self.budget.saturating_sub(self.spent) || self.spent > self.budget {
                    return Err(Error::Budget);
                }
                if !self.calls.insert(call.clone()) {
                    return Err(Error::Conflict);
                }
                self.pending = Some(call.clone());
                self.phase = InFlight;
            }
            (InFlight, Settle { call, cost: None }) if self.pending.as_ref() == Some(call) => {
                self.phase = NeedsReview
            }
            (
                InFlight,
                Settle {
                    call,
                    cost: Some(cost),
                },
            )
            | (NeedsReview, Reconcile { call, cost })
                if self.pending.as_ref() == Some(call) =>
            {
                self.spent = self.spent.checked_add(*cost).ok_or(Error::Budget)?;
                self.pending = None;
                self.phase = if self.spent > self.budget {
                    Paused
                } else {
                    Running
                };
            }
            (Running, Finish) => self.phase = Finished,
            _ => return Err(Error::Transition),
        }
        self.revision += 1;
        Ok(())
    }
}

pub struct Store(Connection);
pub struct Receipt {
    pub state: State,
    pub applied: bool,
}
impl Store {
    pub fn open_read_only(path: impl AsRef<Path>) -> Result<Self> {
        let db = Connection::open_with_flags(path, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY)?;
        let app: i64 = db.query_row("PRAGMA application_id", [], |r| r.get(0))?;
        let version: i64 = db.query_row("PRAGMA user_version", [], |r| r.get(0))?;
        if (version, app) != (1, 1396920912) {
            return Err(Error::Database);
        }
        Ok(Self(db))
    }
    pub fn open(path: impl AsRef<Path>) -> Result<Self> {
        let mut db = Connection::open(path)?;
        db.busy_timeout(Duration::from_secs(3))?;
        let tx = db.transaction_with_behavior(TransactionBehavior::Immediate)?;
        let version: i64 = tx.query_row("PRAGMA user_version", [], |r| r.get(0))?;
        let app: i64 = tx.query_row("PRAGMA application_id", [], |r| r.get(0))?;
        match (version, app) {
            (0, 0)
                if !tx.query_row("SELECT EXISTS(SELECT 1 FROM sqlite_master)", [], |r| {
                    r.get::<_, bool>(0)
                })? =>
            {
                tx.execute_batch("CREATE TABLE events(
    id INTEGER PRIMARY KEY, project TEXT NOT NULL, run TEXT NOT NULL, revision INTEGER NOT NULL,
    command TEXT NOT NULL, payload TEXT NOT NULL, schema_version INTEGER NOT NULL DEFAULT 1,
    recorded_at INTEGER NOT NULL DEFAULT(unixepoch()),
    UNIQUE(project,run,revision), UNIQUE(project,run,command));
    CREATE TABLE snapshots(project TEXT NOT NULL,run TEXT NOT NULL,state TEXT NOT NULL,PRIMARY KEY(project,run));
    PRAGMA application_id=1396920912; PRAGMA user_version=1;")?;
            }
            (1, 1396920912) => (),
            _ => return Err(Error::Database),
        }
        tx.commit()?;
        db.pragma_update(None, "journal_mode", "WAL")?;
        db.pragma_update(None, "synchronous", "FULL")?;
        Ok(Self(db))
    }
    fn snapshot(db: &Connection, project: &str, run: &str) -> Result<State> {
        let raw: Option<String> = db
            .query_row(
                "SELECT state FROM snapshots WHERE project=? AND run=?",
                [project, run],
                |r| r.get(0),
            )
            .optional()?;
        Ok(raw
            .map(|s| serde_json::from_str(&s))
            .transpose()?
            .unwrap_or_default())
    }
    fn replay(db: &Connection, project: &str, run: &str) -> Result<State> {
        let mut stmt=db.prepare("SELECT revision,payload,schema_version FROM events WHERE project=? AND run=? ORDER BY revision")?;
        let mut rows = stmt.query([project, run])?;
        let mut state = State::default();
        while let Some(row) = rows.next()? {
            if row.get::<_, u64>(0)? != state.revision + 1 || row.get::<_, i64>(2)? != 1 {
                return Err(Error::Integrity);
            }
            state.apply(&serde_json::from_str(&row.get::<_, String>(1)?)?)?;
        }
        if state != Self::snapshot(db, project, run)? {
            return Err(Error::Integrity);
        }
        Ok(state)
    }
    pub fn recover(&self, project: &str, run: &str) -> Result<State> {
        let tx = self.0.unchecked_transaction()?;
        let state = Self::replay(&tx, project, run)?;
        tx.commit()?;
        Ok(state)
    }
    pub fn append(
        &mut self,
        project: &str,
        run: &str,
        key: &str,
        expected: u64,
        event: Event,
    ) -> Result<Receipt> {
        if ![project, run, key].into_iter().all(valid) {
            return Err(Error::Identifier);
        }
        let tx = self
            .0
            .transaction_with_behavior(TransactionBehavior::Immediate)?;
        let mut state = Self::replay(&tx, project, run)?;
        let payload = serde_json::to_string(&event)?;
        let prior: Option<(String, u64)> = tx
            .query_row(
                "SELECT payload,revision FROM events WHERE project=? AND run=? AND command=?",
                [project, run, key],
                |r| Ok((r.get(0)?, r.get(1)?)),
            )
            .optional()?;
        if let Some((saved, rev)) = prior {
            if saved != payload || rev - 1 != expected {
                return Err(Error::Conflict);
            }
            return Ok(Receipt {
                state,
                applied: false,
            });
        }
        if state.revision != expected {
            return Err(Error::Conflict);
        }
        state.apply(&event)?;
        tx.execute(
            "INSERT INTO events(project,run,revision,command,payload) VALUES(?,?,?,?,?)",
            params![project, run, state.revision, key, payload],
        )?;
        tx.execute("INSERT INTO snapshots VALUES(?,?,?) ON CONFLICT(project,run) DO UPDATE SET state=excluded.state",params![project,run,serde_json::to_string(&state)?])?;
        tx.commit()?;
        Ok(Receipt {
            state,
            applied: true,
        })
    }
    pub fn backup(&self, path: &Path) -> Result<()> {
        std::fs::File::create_new(path).map_err(|_| Error::Database)?;
        self.0.backup("main", path, None)?;
        Ok(())
    }
}
