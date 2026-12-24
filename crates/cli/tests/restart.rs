#[test]
fn rerunning_demo_does_not_resubmit() {
    let dir = tempfile::tempdir().unwrap();
    for count in [1, 0] {
        let output = std::process::Command::new(env!("CARGO_BIN_EXE_scriptorium-cli"))
            .arg("demo")
            .arg(dir.path().join("demo.db"))
            .output()
            .unwrap();
        assert!(output.status.success(), "{:?}", output.stderr);
        let value: serde_json::Value = serde_json::from_slice(&output.stdout).unwrap();
        assert_eq!(value["mock_calls_this_invocation"], count);
        assert_eq!(value["run"]["phase"], "Finished");
        assert_eq!(value["run"]["revision"], 6);
    }
}
