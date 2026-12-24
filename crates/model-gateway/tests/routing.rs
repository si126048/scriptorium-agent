use scriptorium_model_gateway::*;
fn fixture() -> Catalog {
    serde_json::from_str(include_str!("../examples/offline.json")).unwrap()
}
fn request() -> Request<'static> {
    Request {
        id: "r",
        role: "researcher",
        profile: None,
        class: Class::Synthetic,
        required: [Capability::Text].into(),
        max_tokens: 10,
    }
}
#[test]
fn config_roundtrip_and_alias() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("profiles.json");
    fixture().save(&path).unwrap();
    let cat = Catalog::load(path).unwrap();
    assert_eq!(
        cat.mock(&request(), &Policy::default()).unwrap().deployment,
        "fixture-v1"
    );
    let mut bad = cat.clone();
    bad.profiles[0].aliases.push("demo".into());
    assert!(matches!(
        bad.route(&request(), &Policy::default()),
        Err(Error::Conflict)
    ));
}
#[test]
fn fail_closed() {
    let c = fixture();
    let p = Policy::default();
    let mut r = request();
    r.max_tokens = 129;
    assert!(matches!(c.route(&r, &p), Err(Error::Unsupported)));
    r.max_tokens = 1;
    r.required.insert(Capability::Json);
    assert!(matches!(c.route(&r, &p), Err(Error::Unsupported)));
    r.profile = Some("unknown");
    assert!(matches!(c.route(&r, &p), Err(Error::Missing)));
}
#[test]
fn cloud_needs_explicit_policy_and_credential_reference() {
    let mut c = fixture();
    let model = &mut c.profiles[0];
    model.protocol = Protocol::Responses;
    model.credential_env = Some("SCRIPTORIUM_UNITTEST_MISSING_API_KEY".into());
    assert_eq!(model.check_credential(), Err(Error::Credential));
    let mut policy = Policy::default();
    let mut r = request();
    for url in [
        "http://example.org",
        "https://u:p@example.org",
        "https://example.org/?key=redacted",
        "https://10.1.1.1",
        "file:///tmp/x",
    ] {
        c.profiles[0].endpoint = Some(url.into());
        assert!(matches!(c.route(&r, &policy), Err(Error::Invalid)));
    }
    let url = "https://example.org/v1";
    c.profiles[0].endpoint = Some(url.into());
    assert!(matches!(c.route(&r, &policy), Err(Error::Denied)));
    policy.allowed.insert((
        "offline".into(),
        "fixture-v1".into(),
        "local".into(),
        url.into(),
    ));
    r.class = Class::LocalOnly;
    assert!(matches!(c.route(&r, &policy), Err(Error::Denied)));
    r.class = Class::ApprovedForCloud;
    assert!(c.route(&r, &policy).is_ok());
    assert!(matches!(c.mock(&r, &policy), Err(Error::Offline)));
}
#[test]
fn reject_inline_secret_without_echo() {
    let dir = tempfile::tempdir().unwrap();
    let path = dir.path().join("p.json");
    let mut j = serde_json::to_value(fixture()).unwrap();
    j["profiles"][0]["api_key"] = "sentinel".into();
    std::fs::write(&path, j.to_string()).unwrap();
    assert_eq!(
        Catalog::load(path).unwrap_err().to_string(),
        "invalid catalog or endpoint"
    );
}
