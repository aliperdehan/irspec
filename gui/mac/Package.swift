// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "irspec-app",
    platforms: [.macOS(.v13)],
    targets: [.executableTarget(name: "irspec-app", path: "Sources")]
)
