import Cocoa
import UniformTypeIdentifiers
import WebKit

/// The window of one folder: the page of its `irspec gui`, or the reason why there is none.
final class FolderWindow: NSWindowController, NSWindowDelegate, WKNavigationDelegate, WKUIDelegate {
    static var all: [FolderWindow] = []
    /// The colour of the page's left side (`--side` in app.css), for the title bar above it.
    private static let side = NSColor(name: nil) { look in
        look.bestMatch(from: [.aqua, .darkAqua]) == .darkAqua ? NSColor(srgbRed: 0x1b / 255, green: 0x18 / 255, blue: 0x17 / 255, alpha: 1)
            : NSColor(srgbRed: 0xf5 / 255, green: 0xf2 / 255, blue: 0xef / 255, alpha: 1)
    }

    let folder: URL
    let web: WKWebView
    private(set) var server: Server?
    private var page: URL?
    private(set) var loaded = false
    private(set) var failure: String?
    private var first: String?                  // a spectrum to show once the page is there
    private var closing = false
    private let message = NSTextField(wrappingLabelWithString: ""), again = NSButton(title: "Try Again", target: nil, action: nil)
    private let command = NSButton(title: "Command…", target: nil, action: nil), spinner = NSProgressIndicator()
    private let notice: NSStackView

    /// The window that shows `folder` already, else a new one.
    @discardableResult static func open(_ folder: URL, file: String? = nil) -> FolderWindow {
        let folder = folder.resolvingSymlinksInPath().standardizedFileURL
        let window = all.first { $0.folder == folder } ?? FolderWindow(folder)
        if let file { window.show(file: file) }
        if !Check.wanted {
            window.showWindow(nil)
            window.window?.makeKeyAndOrderFront(nil)
            NSDocumentController.shared.noteNewRecentDocumentURL(folder)
        }
        return window
    }

    private init(_ folder: URL) {
        self.folder = folder
        let settings = WKWebViewConfiguration()
        settings.websiteDataStore = .nonPersistent()       // the key's cookie is of no use to anyone after this window
        web = WKWebView(frame: .zero, configuration: settings)
        notice = NSStackView(views: [spinner, message, again, command])
        let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1280, height: 820), styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: true)
        super.init(window: window)
        window.title = folder.lastPathComponent
        window.representedURL = folder
        window.contentMinSize = NSSize(width: 760, height: 480)
        window.titlebarAppearsTransparent = true
        window.backgroundColor = FolderWindow.side
        window.isReleasedWhenClosed = false
        window.tabbingIdentifier = "folder"
        window.center()
        if !Check.wanted {
            window.setFrameAutosaveName("Folder")
            if let last = FolderWindow.all.last?.window { window.setFrameTopLeftPoint(last.cascadeTopLeft(from: NSPoint(x: last.frame.minX, y: last.frame.maxY))) }
        }
        window.delegate = self
        web.navigationDelegate = self
        web.uiDelegate = self
        layOut(in: window)
        FolderWindow.all.append(self)
        start()
    }

    required init?(coder: NSCoder) { fatalError() }

    private func layOut(in window: NSWindow) {
        let content = NSView()
        window.contentView = content
        spinner.style = .spinning
        message.alignment = .center
        message.isSelectable = true
        message.preferredMaxLayoutWidth = 460
        again.target = self; again.action = #selector(tryAgain(_:))
        command.target = NSApp.delegate; command.action = #selector(AppDelegate.askCommand(_:))
        notice.orientation = .vertical
        notice.spacing = 14
        for view in [web, notice] {
            view.translatesAutoresizingMaskIntoConstraints = false
            content.addSubview(view)
        }
        NSLayoutConstraint.activate([
            web.topAnchor.constraint(equalTo: content.topAnchor), web.bottomAnchor.constraint(equalTo: content.bottomAnchor),
            web.leadingAnchor.constraint(equalTo: content.leadingAnchor), web.trailingAnchor.constraint(equalTo: content.trailingAnchor),
            notice.centerXAnchor.constraint(equalTo: content.centerXAnchor), notice.centerYAnchor.constraint(equalTo: content.centerYAnchor),
            message.widthAnchor.constraint(lessThanOrEqualToConstant: 460),
        ])
    }

    // MARK: the server

    private func start() {
        loaded = false
        failure = nil
        tell("Starting irspec…", busy: true)
        let server = Server()
        self.server = server
        server.start(folder: folder, command: Settings.command, ready: { [weak self, weak server] result in
            guard let self, let server, self.server === server, !closing else { return }
            switch result {
            case .success(let url): page = url; web.load(URLRequest(url: url))
            case .failure(let why): fail(why.message)
            }
        }, ended: { [weak self, weak server] in
            guard let self, self.server === server, !closing else { return }
            fail("irspec has stopped. What was changed is saved.")
        })
    }

    @objc func tryAgain(_ sender: Any?) { server?.stop(); start() }

    private func fail(_ why: String) { loaded = false; failure = why; tell(why, busy: false) }

    private func tell(_ text: String, busy: Bool) {
        message.stringValue = text
        again.isHidden = busy
        command.isHidden = busy
        spinner.isHidden = !busy
        busy ? spinner.startAnimation(nil) : spinner.stopAnimation(nil)
        notice.isHidden = false
        web.isHidden = true
    }

    // MARK: the page

    /// One of the page's commands (`window.appCommand`); `done` hears whether there was something to do it to.
    func send(_ name: String, _ file: String? = nil, done: ((Bool) -> Void)? = nil) {
        guard loaded else { done?(false); return }
        web.callAsyncJavaScript("return await window.appCommand(name, file)", arguments: ["name": name, "file": file as Any? ?? NSNull()], in: nil, in: .page) { result in
            if case .success(let value) = result { done?(value as? Bool ?? false) } else { done?(false) }
        }
    }

    func show(file: String) { if loaded { send("open", file) } else { first = file } }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        // the page has its folder only after its first answer
        webView.callAsyncJavaScript("while (!document.querySelector('#folder').textContent) await new Promise(done => setTimeout(done, 50))", arguments: [:], in: nil, in: .page) { [weak self] result in
            guard let self, !closing, failure == nil else { return }
            if case .failure(let error) = result { fail(error.localizedDescription); return }
            loaded = true
            notice.isHidden = true
            web.isHidden = false
            window?.makeFirstResponder(web)
            if let file = first { first = nil; send("open", file) }
        }
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) { fail(error.localizedDescription) }
    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) { fail(error.localizedDescription) }
    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) { if loaded { loaded = false; webView.reload() } }

    /// Only the page itself is shown here. A link to anywhere else opens in the browser.
    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url, isOwn(url) else {
            if let url = action.request.url, action.navigationType == .linkActivated, ["http", "https"].contains(url.scheme) { NSWorkspace.shared.open(url) }
            return decisionHandler(.cancel)
        }
        decisionHandler(.allow)
    }

    private func isOwn(_ url: URL) -> Bool { url.scheme == "http" && url.host == page?.host && url.port == page?.port }

    /// The links to exported files ask for a window of their own; here the file opens in its program.
    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration, for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let url = action.request.url, let file = made(url) {
            if Check.wanted { Check.opened(file) } else { NSWorkspace.shared.open(file) }
        }
        return nil
    }

    /// The file of the folder that a link of the page names; nil for anything outside the folder.
    func made(_ url: URL) -> URL? {
        guard isOwn(url), url.path == "/made", let name = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems?.first(where: { $0.name == "file" })?.value else { return nil }
        let file = folder.appendingPathComponent(name).resolvingSymlinksInPath().standardizedFileURL
        return file.path.hasPrefix(folder.path + "/") && FileManager.default.fileExists(atPath: file.path) ? file : nil
    }

    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters, initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        if Check.wanted { Check.opened(nil); return completionHandler(nil) }
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = parameters.allowsMultipleSelection
        panel.beginSheetModal(for: window!) { completionHandler($0 == .OK ? panel.urls : nil) }
    }

    // MARK: closing

    /// Saves what is still on its way and asks when an export is running; `done(true)`: the window may go. A page that does not answer
    /// within `stopTimeout` cannot hold it.
    func settle(_ done: @escaping (Bool) -> Void) {
        guard loaded else { return done(true) }
        var answered = false
        DispatchQueue.main.asyncAfter(deadline: .now() + Settings.seconds("stopTimeout")) { if !answered { answered = true; done(true) } }
        web.callAsyncJavaScript("return await window.appSettled()", arguments: [:], in: nil, in: .page) { [self] result in
            guard !answered else { return }
            answered = true
            guard case .success(let value) = result, value as? Bool == true else { return done(true) }
            let ask = NSAlert()
            ask.messageText = "irspec is still exporting “\(folder.lastPathComponent)”."
            ask.informativeText = "Closing stops it. Some files may be written already."
            ask.addButton(withTitle: "Keep Open")
            ask.addButton(withTitle: "Stop and Close")
            ask.beginSheetModal(for: window!) { done($0 == .alertSecondButtonReturn) }
        }
    }

    func windowShouldClose(_ sender: NSWindow) -> Bool {
        settle { [self] in if $0 { window?.close() } }
        return false
    }

    func windowWillClose(_ notification: Notification) {
        closing = true
        server?.stop()
        FolderWindow.all.removeAll { $0 === self }
    }
}
