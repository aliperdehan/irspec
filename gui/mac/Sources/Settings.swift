import Foundation

/// What can be set, with `defaults write io.github.aliperdehan.irspec NAME VALUE` (the command also in the menu irspec > Command…).
enum Settings {
    static let store = Check.wanted ? UserDefaults(suiteName: "io.github.aliperdehan.irspec.check")! : UserDefaults.standard
    static let defaults: [String: Any] = [
        "command": "irspec",       // as a terminal runs it: a name, a path, an alias of zsh
        "startTimeout": 60.0,      // seconds to wait for the page's address; 0: as long as it takes
        "stopTimeout": 5.0,        // seconds a closing page gets to save, and then irspec to clear up
        "openFolders": [String](), // open at the last quit, opened again at the next start
    ]

    static var command: String {
        get { Check.option("--command") ?? store.string(forKey: "command") ?? "irspec" }
        set { newValue.isEmpty ? store.removeObject(forKey: "command") : store.set(newValue, forKey: "command") }
    }
    static func seconds(_ name: String) -> Double { max(0, store.double(forKey: name)) }
}
