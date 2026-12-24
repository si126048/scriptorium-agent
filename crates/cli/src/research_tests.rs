use super::*;

fn topic() -> Topic {
    Topic {
        project: "p".into(),
        document: "d".into(),
        question: "demo".into(),
        terms: vec!["相同".into()],
        start_line: "乙稿".into(),
        stop_line: "注释".into(),
    }
}
const BODY: &str = "甲稿\n一\n相同甲。\n乙稿\n一\n😀相同乙。\n注释\n相同注。";

#[test]
fn restrict_offsets_to_one_witness() {
    let hits = locate(BODY, &topic()).unwrap();
    assert_eq!(hits.len(), 1);
    let h = &hits[0];
    assert_eq!((h.line, h.quote.as_str()), (6, "😀相同乙。"));
    assert_eq!(
        BODY.chars()
            .skip(h.start)
            .take(h.quote.chars().count())
            .collect::<String>(),
        h.quote
    );
}
#[test]
fn reject_duplicate_markers_and_absent_terms() {
    let mut t = topic();
    t.start_line = "一".into();
    assert!(locate(BODY, &t).is_err());
    t = topic();
    t.terms.push("相同甲".into());
    assert!(locate(BODY, &t).is_err());
}
#[test]
fn check_both_digests_and_refuse_path_escape() {
    let temp = tempfile::tempdir().unwrap();
    let root = temp.path().canonicalize().unwrap();
    fs::create_dir(root.join("00 文献总目录")).unwrap();
    let manifest = root.join("00 文献总目录/manifest.json");
    let row = json!({"id":"d","title":"t","edition":"e","status":"pending","source_path":"raw","reading_path":"read","sha256":hash("source"),"body_sha256":hash(BODY)});
    fs::write(&manifest, json!([row]).to_string()).unwrap();
    fs::write(root.join("raw"), "source").unwrap();
    fs::write(root.join("read"), format!("---\ntitle: note\n---\n{BODY}")).unwrap();
    assert_eq!(load(&root, "d").unwrap().1, BODY);
    assert!(read(&root, "..", 1000).is_err());
    fs::write(root.join("raw"), "different").unwrap();
    assert!(load(&root, "d").is_err());
    fs::write(root.join("raw"), "source").unwrap();
    fs::write(root.join("read"), "---\ntitle: note\n---\nmodified").unwrap();
    assert!(load(&root, "d").is_err());
}
#[test]
fn durable_artifact_never_overwrites_edits() {
    let temp = tempfile::tempdir().unwrap();
    let path = temp.path().join("note.md");
    persist(&path, b"first").unwrap();
    persist(&path, b"first").unwrap();
    assert!(persist(&path, b"second").is_err());
    assert_eq!(fs::read(path).unwrap(), b"first");
}
