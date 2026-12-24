//! Index immutable source snapshots. Only the current project's eligible
//! source IDs may be returned, even after restoring an older revision.
use rusqlite::{params, Connection, TransactionBehavior};
use serde_json::{json, Value};
use std::error::Error;

pub fn candidates(db: &mut Connection, project: &str, q: &Value) -> Result<Value, Box<dyn Error>> {
    let phrase = q["phrase"].as_str().ok_or("phrase")?;
    let allowed = q["sources"].as_array().ok_or("sources")?;
    let tx = db.transaction_with_behavior(TransactionBehavior::Immediate)?;
    let state: String = tx.query_row(
        "SELECT state FROM versions WHERE project=?1 AND revision=?2
         AND revision=(SELECT MAX(revision) FROM versions WHERE project=?1)",
        params![project, q["rev"].as_i64()],
        |row| row.get(0),
    )?;
    let state: Value = serde_json::from_str(&state)?;
    tx.execute_batch(
        "CREATE VIRTUAL TABLE IF NOT EXISTS passages USING fts5(
            body, tokenize='trigram case_sensitive 1'
         );
         CREATE TABLE IF NOT EXISTS indexed_sources(
            project TEXT, source TEXT, hash TEXT, passage INTEGER PRIMARY KEY,
            UNIQUE(project,source,hash)
         );
         CREATE TEMP TABLE scope(passage INTEGER PRIMARY KEY, source TEXT);",
    )?;
    for source in state["sources"].as_array().ok_or("invalid sources")? {
        if !allowed.contains(&source["id"]) {
            continue;
        }
        let id = source["id"].as_str().ok_or("source id")?;
        let hash = source["hash"].as_str().ok_or("source hash")?;
        let inserted = tx.execute(
            "INSERT OR IGNORE INTO indexed_sources(project,source,hash) VALUES(?,?,?)",
            params![project, id, hash],
        )?;
        if inserted > 0 {
            let passage = tx.last_insert_rowid();
            tx.execute(
                "INSERT INTO passages(rowid,body) VALUES(?,?)",
                params![passage, source["text"].as_str().ok_or("source text")?],
            )?;
        }
        tx.execute(
            "INSERT INTO scope SELECT passage,source FROM indexed_sources
             WHERE project=? AND source=? AND hash=?",
            params![project, id, hash],
        )?;
    }
    let ids = {
        let mut statement = tx.prepare(
            "SELECT source FROM scope JOIN passages ON passages.rowid=scope.passage
             WHERE passages MATCH ?1",
        )?;
        let literal = format!("\"{}\"", phrase.replace('"', "\"\""));
        let rows = statement.query_map([literal], |row| row.get::<_, String>(0))?;
        rows.collect::<rusqlite::Result<Vec<_>>>()?
    };
    tx.commit()?;
    Ok(json!(ids))
}
