import Cocoa
import WebKit

/// `irspec-app --check FOLDER [--command COMMAND] [--picture FILE.png] [--dark]`: opens FOLDER without a window on the screen, goes through what the app adds
/// to the page, and ends with 0 when all of it works. FOLDER is changed (titles are set and undone, a file is exported), so give it a copy.
enum Check {
    static let wanted = CommandLine.arguments.contains("--check")
    private static var failed = 0, asked = 0, files: [URL?] = []

    static func option(_ name: String) -> String? {
        let words = CommandLine.arguments
        return wanted ? words.firstIndex(of: name).flatMap { $0 + 1 < words.count ? words[$0 + 1] : nil } : nil
    }
    static func opened(_ file: URL?) { files.append(file) }

    private static var last: FolderWindow?

    /// The end of the walk: the app is about to quit, with one window open.
    static func quit() {
        say("quitting ends irspec", last?.server?.isRunning == false)
        say("the folder is opened again next time", Settings.store.stringArray(forKey: "openFolders") == [last?.folder.path ?? ""])
        Settings.store.removePersistentDomain(forName: "io.github.aliperdehan.irspec.check")
        exit(failed == 0 ? 0 : 1)
    }

    private static func say(_ what: String, _ good: Bool, _ detail: Any = "") {
        if !good { failed += 1 }
        print(good ? "ok    " : "FAILED", what, detail)
    }

    static func run() {
        guard let path = option("--check") else { print("--check needs a folder"); exit(2) }
        if CommandLine.arguments.contains("--dark") { NSApp.appearance = NSAppearance(named: .darkAqua) }
        setvbuf(stdout, nil, _IOLBF, 0)
        Task { @MainActor in
            let folder = URL(fileURLWithPath: path)
            await walk(FolderWindow.open(folder))
            let again = FolderWindow.open(folder)
            _ = await until(60) { again.loaded || again.failure != nil }
            _ = try? await again.web.evaluateJavaScript("window.appSettled = () => new Promise(() => {}); 0")         // a page that hangs must not hold the app
            last = again
            NSApp.terminate(nil)
            await pause(20)
            say("the app quits", false)
            exit(1)
        }
    }

    @MainActor private static func pause(_ seconds: Double = 0.1) async { try? await Task.sleep(nanoseconds: UInt64(seconds * 1e9)) }
    @MainActor private static func until(_ limit: Double = 30, _ done: () async -> Bool) async -> Bool {
        let end = Date().addingTimeInterval(limit)
        while Date() < end { if await done() { return true }; await pause() }
        return false
    }

    /// As AppKit does it: the window first, then the menu; WebKit itself gives back what the page did not use.
    @MainActor private static func press(_ key: String, _ window: NSWindow) {
        window.makeFirstResponder((window.windowController as? FolderWindow)?.web)
        guard let event = NSEvent.keyEvent(with: .keyDown, location: .zero, modifierFlags: .command, timestamp: ProcessInfo.processInfo.systemUptime, windowNumber: window.windowNumber,
                                           context: nil, characters: key, charactersIgnoringModifiers: key, isARepeat: false, keyCode: 6) else { return }
        if !window.performKeyEquivalent(with: event) { _ = NSApp.mainMenu?.performKeyEquivalent(with: event) }
    }

    @MainActor private static func walk(_ window: FolderWindow) async {
        func js(_ body: String) async -> Any? { try? await window.web.callAsyncJavaScript(body, arguments: [:], in: nil, contentWorld: .page) }
        func command(_ name: String, _ file: String? = nil) async -> Bool { await withCheckedContinuation { c in window.send(name, file) { c.resume(returning: $0) } } }
        _ = await until(90) { window.loaded || window.failure != nil }
        say("the page is there", window.loaded, window.failure ?? "")
        guard window.loaded, let server = window.server else { return }
        say("a trace is drawn", await until { await js("return Boolean(document.querySelector('#plot .trace'))") as? Bool == true })
        say("the page may use the clipboard", await js("return isSecureContext && Boolean(navigator.clipboard?.write)") as? Bool == true)

        let title = "return document.querySelector('#title').value"
        let before = await js(title) as? String ?? ""
        _ = await js("const t = document.querySelector('#title'); t.focus(); t.value = 'Checked by the app'; t.dispatchEvent(new Event('change')); t.blur()")
        func saved(_ text: String) -> Bool { ((try? String(contentsOf: window.folder.appendingPathComponent("manifest.json"), encoding: .utf8)) ?? "").contains(text) }
        say("a change is saved", await until {
            _ = await js("document.querySelector('#ask[open] button[value=yes]')?.click()")       // loose files are sorted first
            return saved("Checked by the app")
        })
        _ = await js("await window.appSettled()")
        let undone = await command("undo")
        let back = await until { await js(title) as? String == before }
        say("Undo of the menu", undone && back)
        // Both the page and the menu know Command-Z: one press must be one step.
        for text in ["one", "two"] {
            _ = await js("const t = document.querySelector('#title'); t.focus(); t.value = '\(text)'; t.dispatchEvent(new Event('change')); t.blur()")
            _ = await until { saved("\"\(text)\"") }
            _ = await js("await window.appSettled()")
        }
        press("z", window.window!)
        _ = await until(10) { await js(title) as? String != "two" }
        await pause(0.5)
        _ = await js("await window.appSettled()")                 // a second step would have come by now
        let once = await js(title) as? String ?? "?"
        say("Command-Z is one step back", once == "one", once)
        press("z", window.window!)
        _ = await until(10) { await js(title) as? String == before }

        for tab in ["compare", "figure", "edit"] {
            let went = await command(tab), now = await js("return document.querySelector('#tabs input:checked').value") as? String
            say("View > \(tab)", went && now == tab)
        }
        say("Zoom In", await command("in"))
        say("an unknown command is refused", !(await command("nonsense")))
        let last = await js("return [...document.querySelectorAll('#list button')].at(-1).dataset.file") as? String ?? ""
        let shown = await command("open", last)
        say("a spectrum opened from the Finder", shown, last)

        let own = await js("const r = await fetch('/api/picture?file=' + encodeURIComponent(document.querySelector('#list button').dataset.file) + '&as=svg', {method: 'POST', headers: {'Content-Type': 'application/octet-stream'}, body: '<?xml version=\"1.0\" encoding=\"UTF-8\"?><svg xmlns=\"http://www.w3.org/2000/svg\"/>'}); const told = await r.json(); return told.files?.[0]?.name ?? told.error") as? String ?? "no answer"
        for (name, right) in [(own, true), ("../outside.svg", false)] {
            files = []
            _ = await js("const a = document.createElement('a'); a.href = '/made?id=x&n=0&file=' + encodeURIComponent('\(name)'); a.target = '_blank'; document.body.append(a); a.click(); a.remove()")
            await pause(0.5)
            say(right ? "a link to an export opens the file" : "a link out of the folder opens nothing", ((files.first ?? nil) != nil) == right, name)
        }
        files = []
        _ = await command("add")
        say("Add Files asks for files", await until(3) { files.count == 1 })
        _ = await js("location.href = 'https://example.com/'")
        await pause(0.5)
        say("the page cannot leave", window.web.url?.host == "127.0.0.1")

        if let to = option("--picture") {
            window.window?.setFrameOrigin(NSPoint(x: -5000, y: 0))      // shown, but on no screen
            window.window?.orderFrontRegardless()
            await pause(1)
            let camera = Process()
            camera.executableURL = URL(fileURLWithPath: "/usr/sbin/screencapture")
            camera.arguments = ["-x", "-o", "-l", String(window.window?.windowNumber ?? 0), to]
            try? camera.run()
            camera.waitUntilExit()
            say("a picture", camera.terminationStatus == 0, to)
        }
        window.window?.performClose(nil)
        window.settle { _ in window.window?.close() }
        say("closing the window ends irspec", await until(10) { !server.isRunning })
    }
}
