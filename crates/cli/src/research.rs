//! One local research run. Only Rust writes the journal and durable artifacts.
use scriptorium_model_gateway::{Capability, Catalog, Class, Policy, Protocol, Request};
use scriptorium_storage::{Event, Phase, Store};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    error::Error,
    fs,
    io::{Seek, Write},
    path::{Path, PathBuf},
    process::{Command, Stdio},
    time::Duration,
};
use wait_timeout::ChildExt;
type Result<T> = std::result::Result<T, Box<dyn Error>>;
const PIN: &str = "37977c8db81b22e116be221cd981eb59db1c8859";

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Topic {
    project: String,
    document: String,
    question: String,
    terms: Vec<String>,
    start_line: String,
    stop_line: String,
}
#[derive(Deserialize, Serialize)]
struct Source {
    id: String,
    title: String,
    edition: String,
    status: String,
    source_path: String,
    reading_path: String,
    sha256: String,
    body_sha256: String,
}
#[derive(Debug, PartialEq)]
struct Hit {
    start: usize,
    line: usize,
    section: String,
    quote: String,
}
fn hash(data: impl AsRef<[u8]>) -> String {
    format!("{:x}", Sha256::digest(data))
}

#[cfg(test)]
#[path = "research_tests.rs"]
mod tests;
fn read(root: &Path, name: &str, limit: u64) -> Result<Vec<u8>> {
    let path = root.join(name).canonicalize()?;
    if !path.starts_with(root) || !path.is_file() || path.metadata()?.len() > limit {
        return Err("invalid library path or size".into());
    }
    Ok(fs::read(path)?)
}
fn load(root: &Path, id: &str) -> Result<(Source, String)> {
    let entries: Vec<Source> =
        serde_json::from_slice(&read(root, "00 文献总目录/manifest.json", 16 << 20)?)?;
    let mut candidates = entries.into_iter().filter(|e| e.id == id);
    let src = candidates.next().ok_or("document not found")?;
    if candidates.next().is_some() {
        return Err("duplicate document".into());
    }
    if hash(read(root, &src.source_path, 64 << 20)?) != src.sha256 {
        return Err("raw source changed".into());
    }
    let text = String::from_utf8(read(root, &src.reading_path, 2 << 20)?)?.replace("\r\n", "\n");
    let body = text
        .trim_start_matches('\u{feff}')
        .strip_prefix("---\n")
        .and_then(|s| s.split_once("\n---\n"))
        .ok_or("missing reading header")?
        .1
        .trim()
        .to_owned();
    if hash(&body) != src.body_sha256 {
        return Err("reading body changed".into());
    }
    Ok((src, body))
}
fn locate(body: &str, t: &Topic) -> Result<Vec<Hit>> {
    if t.terms.is_empty()
        || t.terms.len() > 16
        || t.terms.iter().any(|s| s.trim().is_empty())
        || t.question.trim().is_empty()
    {
        return Err("invalid question or terms".into());
    }
    let lines: Vec<_> = body.lines().collect();
    let marker = |s: &str| -> Result<usize> {
        let mut matches = lines.iter().enumerate().filter(|(_, v)| **v == s);
        let (n, _) = matches.next().ok_or("missing boundary")?;
        if s.is_empty() || matches.next().is_some() {
            return Err("ambiguous boundary".into());
        }
        Ok(n)
    };
    let begin = marker(&t.start_line)?;
    let end = marker(&t.stop_line)?;
    if begin >= end {
        return Err("invalid body boundaries".into());
    }
    let mut offset = 0;
    let mut section = String::new();
    let mut hits = vec![];
    let mut matched = vec![false; t.terms.len()];
    for (index, line) in lines.iter().enumerate().take(end) {
        if index > begin && !line.is_empty() {
            if line.chars().all(|c| "一二三四五六七八九十".contains(c)) {
                section = (*line).to_owned()
            } else {
                let mut start = offset;
                for sentence in line.split_inclusive(['。', '！', '？']) {
                    let mut keep = false;
                    for (term, seen) in t.terms.iter().zip(&mut matched) {
                        if sentence.contains(term) {
                            *seen = true;
                            keep = true
                        }
                    }
                    if keep {
                        if hits.len() >= 16 || sentence.chars().count() > 1000 {
                            return Err("narrow search scope".into());
                        }
                        hits.push(Hit {
                            start,
                            line: index + 1,
                            section: section.clone(),
                            quote: sentence.into(),
                        })
                    }
                    start += sentence.chars().count();
                }
            }
        }
        offset += line.chars().count() + 1;
    }
    if matched.contains(&false) {
        return Err("missing evidence for one or more terms".into());
    }
    Ok(hits)
}
fn verify_checkout(root: &Path) -> Result<()> {
    for (args, expected) in [
        (["rev-parse", "HEAD"], PIN),
        (["status", "--porcelain"], ""),
    ] {
        let out = Command::new("git").current_dir(root).args(args).output()?;
        if !out.status.success() || String::from_utf8(out.stdout)?.trim() != expected {
            return Err("expected clean pinned Misaka checkout".into());
        }
    }
    Ok(())
}
fn worker(root: &Path, job: &Value) -> Result<Vec<u8>> {
    let tmp = tempfile::tempdir()?;
    let mut input = tempfile::tempfile()?;
    serde_json::to_writer(&input, job)?;
    writeln!(input)?;
    input.rewind()?;
    let output = tmp.path().join("reply");
    let script = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../scripts/research-worker.py")
        .canonicalize()?;
    let mut cmd = Command::new("python");
    cmd.env_clear();
    for key in [
        "PATH",
        "SYSTEMROOT",
        "WINDIR",
        "TEMP",
        "TMP",
        "LANG",
        "LOCALAPPDATA",
        "COMSPEC",
        "PATHEXT",
    ] {
        if let Some(v) = std::env::var_os(key) {
            cmd.env(key, v);
        }
    }
    let mut child = cmd
        .current_dir(tmp.path())
        .args(["-I", "-B", "-X", "utf8"])
        .arg(script)
        .arg(root)
        .stdin(input)
        .stdout(fs::File::create(&output)?)
        .stderr(Stdio::inherit())
        .spawn()?;
    match child.wait_timeout(Duration::from_secs(45)) {
        Ok(Some(status)) if status.success() => (),
        Ok(Some(_)) => return Err("offline worker failed".into()),
        _ => {
            let _ = child.kill();
            let _ = child.wait();
            return Err("worker timeout or wait failure".into());
        }
    }
    if output.metadata()?.len() > 65536 {
        return Err("oversized reply".into());
    }
    Ok(fs::read(output)?)
}
fn persist(path: &Path, data: &[u8]) -> Result<()> {
    if path.exists() {
        if fs::read(path)? != data {
            return Err("existing artifact differs, refusing overwrite".into());
        }
        return Ok(());
    }
    let mut file =
        tempfile::NamedTempFile::new_in(path.parent().ok_or("missing output directory")?)?;
    file.write_all(data)?;
    file.as_file().sync_all()?;
    file.persist_noclobber(path)?;
    Ok(())
}
fn note(src: &Source, t: &Topic, hits: &[Hit]) -> String {
    let mut md=format!("# {}\n\n**所据稿本** {} · {} · {}\n\n资料库条目名为《{}》。同一条目可以包含多份稿本，以下引句只来自上方标注的稿本。\n\n按指定词句检索，Misaka 使用模拟模型调用逐字核验工具。下列定位以去除文件头、统一换行并去除首尾空白后的阅读稿正文为准。行号从 1 起，字符区间按 Unicode 码点从 0 起，右端不含。\n",t.question,t.start_line,src.edition,src.status,src.title);
    for h in hits {
        md += &format!(
            "\n## 第{}条 · 正文第 {} 行\n\n> {}\n\n字符区间 [{}，{})\n",
            h.section,
            h.line,
            h.quote,
            h.start,
            h.start + h.quote.chars().count()
        )
    }
    md+=&format!("\n## 复核范围\n\n这里只核实字句和位置。请对照上下文、译本与原文，再判断各处用法是否相同。未核定印刷页码。\n\n- 资料库编号 `{}`\n- 阅读稿 `{}`\n- 正文 SHA-256 `{}`\n- 原件 SHA-256 `{}`\n",src.id,src.reading_path,src.body_sha256,src.sha256);
    md
}
pub fn run(args: &[String]) -> Result<()> {
    let [config, library, checkout, out, mode] = args else {
        return Err("research TOPIC.json LIBRARY MISAKA OUTPUT prepare|verify|run|replay".into());
    };
    if !matches!(mode.as_str(), "prepare" | "verify" | "run" | "replay") {
        return Err("unknown mode".into());
    }
    let t: Topic = serde_json::from_slice(&fs::read(config)?)?;
    let library = PathBuf::from(library).canonicalize()?;
    let (src, body) = load(&library, &t.document)?;
    let hits = locate(&body, &t)?;
    let run = hash(serde_json::to_vec(&("local-v2", &t, &src, PIN))?);
    let catalog: Catalog =
        serde_json::from_str(include_str!("../../model-gateway/examples/offline.json"))?;
    let req = Request {
        id: &run,
        role: "researcher",
        profile: None,
        class: Class::LocalOnly,
        required: [Capability::Tools].into(),
        max_tokens: 32,
    };
    if catalog.route(&req, &Policy::default())?.protocol != Protocol::Mock {
        return Err("offline mock required".into());
    }
    let out = PathBuf::from(out);
    let nearest = out
        .ancestors()
        .find(|p| p.exists())
        .unwrap_or(Path::new("."))
        .canonicalize()?;
    if nearest.starts_with(&library)
        || out
            .components()
            .any(|c| matches!(c, std::path::Component::ParentDir))
    {
        return Err("use an output path outside the library without parent traversal".into());
    }
    if mode != "replay" {
        fs::create_dir_all(&out)?
    }
    let out = out.canonicalize()?;
    if out.starts_with(&library) {
        return Err("output must be outside the library".into());
    }
    let dir = out.join(&run);
    let journal = out.join("runs.sqlite3");
    if dir.is_symlink() || journal.is_symlink() || dir.join("run.lock").is_symlink() {
        return Err("invalid output link".into());
    }
    if mode == "replay" && !journal.exists() {
        return Err("no existing journal".into());
    }
    let _guard = if mode != "replay" {
        fs::create_dir_all(&dir)?;
        let lock = fs::File::options()
            .write(true)
            .create(true)
            .truncate(false)
            .open(dir.join("run.lock"))?;
        lock.try_lock().map_err(|_| "research run already active")?;
        Some(lock)
    } else {
        None
    };
    let mut db = if mode == "replay" {
        Store::open_read_only(journal)?
    } else {
        Store::open(journal)?
    };
    let project = &t.project;
    let state = db.recover(project, &run)?;
    if mode == "replay" && state.phase != Phase::Finished {
        return Err("no completed matching run".into());
    }
    if mode == "prepare" && state.revision > 2 {
        return Err("already started".into());
    }
    if mode != "replay" {
        db.append(project, &run, "start", 0, Event::Start { budget_micros: 0 })?;
        db.append(project, &run, "pause", 1, Event::Pause)?;
        if mode == "prepare" {
            println!("Paused {run}");
            return Ok(());
        }
        db.append(project, &run, "resume", 2, Event::Resume)?;
    }
    let mut calls = vec![];
    let mut checked = serde_json::Map::new();
    for (i, h) in hits.iter().enumerate() {
        let id = format!("q{i}");
        calls.push(json!({"type":"toolCall","name":"verify_quote","id":id,"arguments":{"quote":h.quote,"start":h.start}}));
        checked.insert(
            id,
            json!({"start":h.start,"end":h.start+h.quote.chars().count(),"sha256":hash(&h.quote)}),
        );
    }
    let expected = json!({"version":1,"run":run,"checked":checked});
    let reply = dir.join("verified.json");
    let mut dispatched = false;
    if !reply.exists() {
        if mode == "replay" || state.revision > 4 {
            return Err("missing persisted evidence".into());
        }
        let root = PathBuf::from(checkout).canonicalize()?;
        verify_checkout(&root)?;
        // Only this zero-cost, read-only verifier may retry a missing receipt.
        db.append(
            project,
            &run,
            "reserve",
            3,
            Event::Reserve {
                call: "verified".into(),
                limit: 0,
            },
        )?;
        let job = json!({"version":1,"mode":"offline","question":t.question,"body":body,"run":run,"calls":calls});
        let result: Value = serde_json::from_slice(&worker(&root, &job)?)?;
        if result != expected {
            return Err("unverified worker output".into());
        }
        persist(&reply, &serde_json::to_vec_pretty(&result)?)?;
        dispatched = true;
    }
    if serde_json::from_slice::<Value>(&fs::read(reply)?)? != expected {
        return Err("invalid saved verification".into());
    }
    let md = note(&src, &t, &hits);
    let dest = dir.join("note.md");
    if mode == "replay" {
        if fs::read(&dest)? != md.as_bytes() {
            return Err("note has changed".into());
        }
    } else {
        if !dispatched && state.revision < 4 {
            return Err("unexpected receipt before reservation".into());
        }
        db.append(
            project,
            &run,
            "settle",
            4,
            Event::Settle {
                call: "verified".into(),
                cost: Some(0),
            },
        )?;
        if mode == "verify" && state.phase != Phase::Finished {
            println!(
                "{}",
                json!({"run":run,"verified":hits.len(),"worker_started":dispatched,"revision":5})
            );
            return Ok(());
        }
        persist(&dest, md.as_bytes())?;
        db.append(project, &run, "finish", 5, Event::Finish)?;
    }
    println!(
        "{}",
        json!({"note":dest,"verified":hits.len(),"worker_started":dispatched,"revision":db.recover(project,&run)?.revision})
    );
    Ok(())
}
