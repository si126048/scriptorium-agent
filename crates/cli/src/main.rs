use scriptorium_model_gateway::{Capability, Catalog, Class, Policy, Request};
use scriptorium_storage::{Event, Store};
use std::error::Error;
mod ipc;
mod research;
mod search;
mod workspace;

fn main() -> Result<(), Box<dyn Error>> {
    let args = std::env::args().skip(1).collect::<Vec<_>>();
    if args.first().is_some_and(|s| s == "ipc-probe") {
        return ipc::cli_probe(&args[1..]);
    }
    if let [cmd, path] = args.as_slice() {
        if cmd == "workspace" {
            return workspace::execute(path);
        }
    }
    if args.first().is_some_and(|s| s == "research") {
        return research::run(&args[1..]);
    }
    let [cmd, path] = args.as_slice() else {
        return Err("usage: scriptorium-cli demo DB | check PROFILE.json".into());
    };
    match cmd.as_str() {
        "check" => {
            let catalog = Catalog::load(path)?;
            println!("validated {} offline profiles", catalog.profiles.len());
        }
        "demo" => demo(path)?,
        _ => return Err("unknown command".into()),
    }
    Ok(())
}

fn demo(path: &str) -> Result<(), Box<dyn Error>> {
    let catalog: Catalog =
        serde_json::from_str(include_str!("../../model-gateway/examples/offline.json"))?;
    let policy = Policy::default();
    let req = Request {
        id: "call1",
        role: "researcher",
        profile: None,
        class: Class::Synthetic,
        required: [Capability::Text].into(),
        max_tokens: 32,
    };
    catalog.route(&req, &policy)?;
    let mut db = Store::open(path)?;
    let (project, run) = ("synthetic", "demo-v1");
    db.append(project, run, "start", 0, Event::Start { budget_micros: 0 })?;
    db.append(project, run, "pause", 1, Event::Pause)?;
    drop(db);
    let mut db = Store::open(path)?;
    db.append(project, run, "resume", 2, Event::Resume)?;
    let receipt = db.append(
        project,
        run,
        "request",
        3,
        Event::Reserve {
            call: req.id.into(),
            limit: 0,
        },
    )?;
    if receipt.applied {
        let reply = catalog.mock(&req, &policy)?;
        db.append(
            project,
            run,
            "result",
            4,
            Event::Settle {
                call: req.id.into(),
                cost: reply.cost_micros,
            },
        )?;
    }
    if receipt.state.pending.is_some() && !receipt.applied {
        return Err("pending call requires reconciliation, not retried".into());
    }
    db.append(project, run, "finish", 5, Event::Finish)?;
    let state = db.recover(project, run)?;
    println!(
        "{}",
        serde_json::json!({"synthetic":true,"mock_calls_this_invocation":u8::from(receipt.applied),"run":state})
    );
    Ok(())
}
