fn main() {
    println!("cargo:rerun-if-changed=onbeat.ico");
    if std::env::var("CARGO_CFG_WINDOWS").is_ok() {
        let mut res = winresource::WindowsResource::new();
        res.set_icon("onbeat.ico").set("ProductName", "Onbeat").set("FileDescription", "Onbeat");
        res.compile().expect("the icon and version could not be added");
    }
}
