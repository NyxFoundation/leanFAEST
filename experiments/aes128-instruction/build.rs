use std::{env, path::PathBuf, process::Command};

fn main() {
    for path in [
        "tools/paired_source.py",
        "../em128f/dsl/aes_paired.py",
        "../em128f/dsl/key_schedule_paired.py",
        "../em128f/dsl/prg.py",
        "../em128f/tools/prepare_prg_guest.py",
    ] {
        println!("cargo:rerun-if-changed={path}");
    }
    let output =
        PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory")).join("paired.py");
    let status = Command::new("python3")
        .args(["tools/paired_source.py", output.to_str().unwrap()])
        .status()
        .expect("python3 is required to prepare the existing paired-row guest");
    assert!(
        status.success(),
        "paired-row preparation failed; install requirements.txt"
    );
}
