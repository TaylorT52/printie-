import Cocoa

final class ReceiptPrinter: NSObject, NSApplicationDelegate {
    let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 520, height: 390), styleMask: [.titled, .closable, .miniaturizable], backing: .buffered, defer: false)
    let message = NSTextView(frame: .zero)
    let queue = NSTextField(string: "STMicroelectronics_POS58_Printer_USB")
    let status = NSTextField(wrappingLabelWithString: "Ready. Type a message, then press Send to printer.")
    let send = NSButton(title: "Send to printer", target: nil, action: nil)
    let cancel = NSButton(title: "Cancel last job", target: nil, action: nil)
    var jobID: String?

    func applicationDidFinishLaunching(_ notification: Notification) {
        let menu = NSMenu()
        let appItem = NSMenuItem()
        let appMenu = NSMenu()
        appMenu.addItem(withTitle: "Quit Receipt Printer", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appItem.submenu = appMenu
        menu.addItem(appItem)
        let editItem = NSMenuItem()
        let editMenu = NSMenu(title: "Edit")
        for (title, action, key) in [("Cut", "cut:", "x"), ("Copy", "copy:", "c"), ("Paste", "paste:", "v"), ("Select All", "selectAll:", "a")] {
            editMenu.addItem(withTitle: title, action: Selector(action), keyEquivalent: key)
        }
        editItem.submenu = editMenu
        menu.addItem(editItem)
        NSApp.mainMenu = menu
        window.title = "Receipt Printer"
        window.center()
        let content = window.contentView!
        let title = NSTextField(labelWithString: "Print a little message")
        title.font = .boldSystemFont(ofSize: 22)
        title.frame = NSRect(x: 24, y: 340, width: 470, height: 30)
        let label = NSTextField(labelWithString: "Printer queue")
        label.frame = NSRect(x: 24, y: 310, width: 470, height: 20)
        queue.frame = NSRect(x: 24, y: 280, width: 472, height: 26)
        let scroll = NSScrollView(frame: NSRect(x: 24, y: 115, width: 472, height: 150))
        scroll.borderType = .bezelBorder
        scroll.hasVerticalScroller = true
        message.isRichText = false
        message.font = .monospacedSystemFont(ofSize: 15, weight: .regular)
        message.textContainerInset = NSSize(width: 10, height: 10)
        message.isVerticallyResizable = true
        message.isHorizontallyResizable = false
        message.autoresizingMask = [.width]
        message.textContainer?.widthTracksTextView = true
        message.frame = scroll.contentView.bounds
        message.string = "hi Taylor"
        scroll.documentView = message
        send.frame = NSRect(x: 320, y: 72, width: 176, height: 32)
        send.bezelStyle = .rounded
        send.target = self
        send.action = #selector(printMessage)
        cancel.frame = NSRect(x: 24, y: 72, width: 155, height: 32)
        cancel.bezelStyle = .rounded
        cancel.target = self
        cancel.action = #selector(cancelJob)
        cancel.isEnabled = false
        status.frame = NSRect(x: 24, y: 16, width: 472, height: 48)
        status.font = .systemFont(ofSize: 12)
        for view in [title, label, queue, scroll, send, cancel, status] { content.addSubview(view) }
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    func run(_ executable: String, _ arguments: [String], input: Data? = nil, completion: @escaping (Int32, String) -> Void) {
        send.isEnabled = false
        cancel.isEnabled = false
        DispatchQueue.global(qos: .userInitiated).async {
            let process = Process()
            process.executableURL = URL(fileURLWithPath: executable)
            process.arguments = arguments
            process.environment = ProcessInfo.processInfo.environment.merging(["LC_ALL": "C"]) { _, new in new }
            let output = Pipe()
            let stdin = Pipe()
            process.standardOutput = output
            process.standardError = output
            process.standardInput = stdin
            var code: Int32 = -1
            var result = ""
            do {
                try process.run()
                if let input = input { try stdin.fileHandleForWriting.write(contentsOf: input) }
                try stdin.fileHandleForWriting.close()
                result = String(decoding: output.fileHandleForReading.readDataToEndOfFile(), as: UTF8.self)
                process.waitUntilExit()
                code = process.terminationStatus
            } catch { result = error.localizedDescription }
            let finalCode = code
            let finalResult = result
            DispatchQueue.main.async {
                completion(finalCode, finalResult)
                self.send.isEnabled = true
                self.cancel.isEnabled = self.jobID != nil
            }
        }
    }

    @objc func printMessage() {
        let text = message.string.replacingOccurrences(of: "\r\n", with: "\n")
        let destination = queue.stringValue.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !destination.isEmpty, !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
            status.stringValue = "Enter a printer queue and a message."
            return
        }
        guard text.utf8.count <= 4096, text.unicodeScalars.allSatisfy({ $0.value == 10 || (32...126).contains($0.value) }) else {
            status.stringValue = "Use plain English letters, numbers, punctuation and line breaks (up to 4,096 bytes). Emoji are not supported."
            return
        }
        var data = Data([0x1b, 0x40])
        data.append(Data(text.utf8))
        data.append(contentsOf: [10, 10, 10])
        status.stringValue = "Sending…"
        run("/usr/bin/lp", ["-d", destination, "-o", "raw", "-t", "Receipt message"], input: data) { code, output in
            if code == 0 {
                let words = output.split(whereSeparator: { $0.isWhitespace })
                self.jobID = words.count > 3 && words.prefix(3).joined(separator: " ") == "request id is" ? String(words[3]) : nil
                self.status.stringValue = "Queued (printing is not confirmed). " + output.trimmingCharacters(in: .whitespacesAndNewlines)
            } else {
                self.status.stringValue = "Send failed: " + output.trimmingCharacters(in: .whitespacesAndNewlines)
            }
        }
    }

    @objc func cancelJob() {
        guard let id = jobID else { return }
        status.stringValue = "Canceling \(id)…"
        run("/usr/bin/cancel", [id]) { code, output in
            if code == 0 {
                self.jobID = nil
                self.status.stringValue = "Canceled \(id)."
            } else { self.status.stringValue = "Cancel failed: " + output }
        }
    }
}

let app = NSApplication.shared
app.setActivationPolicy(.regular)
let delegate = ReceiptPrinter()
app.delegate = delegate
app.run()
