//! Revisioned project snapshots. The loopback host passes data on stdin, never argv.
use rusqlite::{params, Connection, OptionalExtension, TransactionBehavior};
use serde_json::{json, Value};
use std::{
    error::Error,
    io::{self, Read},
    time::Duration,
};

pub fn execute(path: &str) -> Result<(), Box<dyn Error>> {
    let q: Value = serde_json::from_reader(io::stdin().lock().take(128 << 20))?;
    let mut db = Connection::open(path)?;
    db.busy_timeout(Duration::from_secs(6))?;
    let app: i64 = db.query_row("PRAGMA application_id", [], |r| r.get(0))?;
    if app != 1396920913 {
        if app != 0
            || db.query_row("SELECT EXISTS(SELECT 1 FROM sqlite_master)", [], |r| {
                r.get::<_, bool>(0)
            })?
        {
            return Err("foreign db".into());
        }
        db.execute_batch("BEGIN IMMEDIATE; CREATE TABLE versions(project TEXT NOT NULL, revision INTEGER NOT NULL, command TEXT NOT NULL, kind TEXT NOT NULL, title TEXT NOT NULL, state TEXT NOT NULL, created INTEGER DEFAULT(unixepoch()),PRIMARY KEY(project,revision),UNIQUE(project,command)); PRAGMA application_id=1396920913; PRAGMA user_version=1; COMMIT;")?;
    }
    db.pragma_update(None, "journal_mode", "WAL")?;
    db.pragma_update(None, "synchronous", "FULL")?;
    let project = q["id"].as_str().unwrap_or("");
    let result = match q["op"].as_str() {
        Some("search") => crate::search::candidates(&mut db, project, &q)?,
        Some("receipt") => {
            let key = q["command"].as_str().ok_or("command")?;
            let seen = db.query_row(
                "SELECT revision, json_extract(state,'$._request') FROM versions WHERE project=? AND command=?",
                [project,key],
                |r| Ok((r.get::<_,i64>(0)?,r.get::<_,Option<String>>(1)?))
            ).optional()?;
            json!(seen)
        }
        Some("list") => {
            let mut stmt=db.prepare("SELECT project,title,revision,created FROM versions v WHERE revision=(SELECT MAX(revision) FROM versions WHERE project=v.project) ORDER BY created DESC,revision DESC")?;
            let list=stmt.query_map([],|r|Ok(json!({"id":r.get::<_,String>(0)?,"title":r.get::<_,String>(1)?,"rev":r.get::<_,i64>(2)?,"time":r.get::<_,i64>(3)?})))?.collect::<rusqlite::Result<Vec<_>>>()?;
            json!(list)
        }
        Some("history") => {
            let mut stmt=db.prepare("SELECT revision,kind,created FROM versions WHERE project=? ORDER BY revision DESC LIMIT 500")?;
            let list=stmt.query_map([project],|r|Ok(json!({"rev":r.get::<_,i64>(0)?,"kind":r.get::<_,String>(1)?,"time":r.get::<_,i64>(2)?})))?.collect::<rusqlite::Result<Vec<_>>>()?;
            json!(list)
        }
        Some("read") => {
            let row=db.query_row("SELECT revision,state FROM versions WHERE project=?1 AND (?2 IS NULL OR revision=?2) ORDER BY revision DESC LIMIT 1",params![project,q["rev"].as_i64()],|r|Ok((r.get::<_,i64>(0)?,r.get::<_,String>(1)?))).optional()?;
            if let Some((rev, state)) = row {
                let mut v: Value = serde_json::from_str(&state)?;
                v["rev"] = json!(rev);
                v
            } else {
                Value::Null
            }
        }
        Some("write") => {
            let state = &q["state"];
            let key = q["command"].as_str().ok_or("command")?;
            if project.is_empty() || state["id"] != project || key.is_empty() {
                return Err("project mismatch".into());
            }
            let tx = db.transaction_with_behavior(TransactionBehavior::Immediate)?;
            let rev = tx.query_row(
                "SELECT COALESCE(MAX(revision),0) FROM versions WHERE project=?",
                [project],
                |r| r.get::<_, i64>(0),
            )?;
            let seen = tx
                .query_row(
                    "SELECT revision FROM versions WHERE project=? AND command=?",
                    [project, key],
                    |r| r.get::<_, i64>(0),
                )
                .optional()?;
            if let Some(n) = seen {
                json!({"duplicate":n})
            } else if Some(rev) != q["expected"].as_i64() {
                json!({"conflict":rev})
            } else {
                tx.execute("INSERT INTO versions(project,revision,command,kind,title,state) VALUES(?,?,?,?,?,?)",params![project,rev+1,key,q["kind"].as_str(),state["title"].as_str(),state.to_string()])?;
                tx.commit()?;
                json!({"rev":rev+1})
            }
        }
        _ => return Err("unknown workspace operation".into()),
    };
    serde_json::to_writer(io::stdout().lock(), &result)?;
    Ok(())
}
