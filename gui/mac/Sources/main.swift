import Cocoa

// Everything that is shown comes from `irspec gui FOLDER --for-app`: this program is the window around that page.
let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(Check.wanted ? .prohibited : .regular)
app.run()
