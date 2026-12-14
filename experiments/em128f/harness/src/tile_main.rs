extern crate stable_lean_vm_core as lean_vm_core;
extern crate stable_pcs as pcs;
extern crate stable_primitives as primitives;

mod recursion;

fn main() {
    if std::env::var_os("FAEST_TRACE").is_some() {
        tracing_subscriber::fmt()
            .with_writer(std::io::stderr)
            .with_ansi(false)
            .with_timer(tracing_subscriber::fmt::time::Uptime::default())
            .with_span_events(
                tracing_subscriber::fmt::format::FmtSpan::NEW
                    | tracing_subscriber::fmt::format::FmtSpan::CLOSE,
            )
            .init();
    }
    if let Err(error) = recursion::run() {
        eprintln!("{error}");
        std::process::exit(1);
    }
}
