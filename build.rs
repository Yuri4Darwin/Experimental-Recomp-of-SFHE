fn main() {
    let object = std::env::var("OUT_DIR").unwrap() + "/ui.o";
    assert!(std::process::Command::new("clang")
        .args([
            "-fobjc-arc",
            "-Wall",
            "-Werror",
            "-O2",
            "-c",
            "ui.m",
            "-o",
            &object
        ])
        .status()
        .unwrap()
        .success());
    println!("cargo:rustc-link-arg={object}");
    println!("cargo:rustc-link-lib=framework=AppKit");
    println!("cargo:rustc-link-lib=framework=QuartzCore");
    println!("cargo:rerun-if-changed=ui.m");
    println!("cargo:rerun-if-changed=debug.h");
    println!("cargo:rerun-if-changed=settings.h");
    println!("cargo:rerun-if-changed=controls.h");
}
