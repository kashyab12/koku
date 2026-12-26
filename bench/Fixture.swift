// Disposable native applications. The parent owns stdin, never the desktop.
import AppKit
import SwiftUI
import PDFKit

final class LabWindow: NSWindow {
    override var canBecomeKey: Bool { false }
    override var canBecomeMain: Bool { false }
    override func constrainFrameRect(_ frame: NSRect, to screen: NSScreen?) -> NSRect { frame }
}

let size = NSSize(width: 800, height: 500)
let bounds = NSRect(origin: .zero, size: size)
let title = CommandLine.arguments[1]
let app = NSApplication.shared
app.setActivationPolicy(.prohibited)
guard app.activationPolicy() == .prohibited else { exit(2) }
let window = LabWindow(contentRect: NSRect(origin: NSPoint(x: -5000, y: -5000), size: size),
                       styleMask: [.titled], backing: .buffered, defer: false)
window.title = title
window.animationBehavior = .none
window.ignoresMouseEvents = true
window.isRestorable = false
window.isExcludedFromWindowsMenu = true

@MainActor func safe() -> Bool {
    !app.isActive && !window.isKeyWindow && !window.isMainWindow &&
        !NSScreen.screens.contains { window.frame.intersects($0.frame) }
}
for event in [NSApplication.didBecomeActiveNotification, NSWindow.didBecomeKeyNotification,
              NSWindow.didBecomeMainNotification] {
    NotificationCenter.default.addObserver(forName: event, object: nil, queue: nil) { _ in exit(3) }
}

let first = NSTextField(frame: NSRect(x: 50, y: 350, width: 320, height: 28))
let second = NSTextField(frame: NSRect(x: 425, y: 350, width: 320, height: 28))
first.setAccessibilityLabel("Entry")
second.setAccessibilityLabel("Reserve")
let status = NSTextField(labelWithString: "")
status.frame = NSRect(x: 50, y: 400, width: 600, height: 32)

struct Board: View {
    let code: String
    let tile: Int
    var body: some View {
        VStack {
            Text(code).font(.title)
            ForEach(0..<2) { row in
                HStack {
                    ForEach(0..<3) { col in
                        RoundedRectangle(cornerRadius: 20)
                            .fill(row * 3 + col == tile ? Color.green : Color.blue)
                            .overlay(Text("Queue \(row * 3 + col)").foregroundColor(.white))
                    }
                }
            }
        }.padding(20).frame(width: 800, height: 500)
    }
}

final class Chart: NSView {
    var tile = 0
    override func draw(_ dirty: NSRect) {
        NSColor.white.setFill()
        bounds.fill()
        for i in 0..<6 {
            let x = 20 + (i % 3) * 260
            let y = 265 - (i / 3) * 240
            (i == tile ? NSColor.green : NSColor.blue).setFill()
            NSRect(x: x, y: y, width: 235, height: 205).fill()
            for j in 0..<50 {
                NSColor.white.setFill()
                NSRect(x: x + 10 + j * 4, y: y + 20, width: 2,
                       height: (i * 51 + j * 29) % 135 + 10).fill()
            }
        }
    }
}

let chart = Chart(frame: bounds)
var code = ""
var tile = -1
var deliveries = 0
#if LEDGER
let rows = (0..<40).map { i in
    let field = NSTextField(frame: NSRect(x: 20 + 195 * (i % 4), y: 20 + 46 * (i / 4),
                                          width: 170, height: 25))
    field.setAccessibilityLabel("Line\(i)")
    window.contentView!.addSubview(field)
    return field
}
#elseif PDF
let viewer = PDFView(frame: bounds)
viewer.displayMode = .singlePage
viewer.autoScales = true
window.contentView = viewer
#elseif BOARD
let host = NSHostingView(rootView: Board(code: "Loading", tile: 0))
window.contentView = host
#else
for view in [first, second, status] { window.contentView!.addSubview(view) }
#endif

enum Lab {
    @MainActor static func render() {
        guard safe() else { exit(3) }
        #if PDF || BOARD
        let begin = DispatchTime.now().uptimeNanoseconds
        let image: CGImage
        #if PDF
        guard let page = viewer.document?.page(at: 0),
              let bitmap = page.thumbnail(of: size, for: .mediaBox)
                .cgImage(forProposedRect: nil, context: nil, hints: nil) else { exit(7) }
        image = bitmap
        #elseif BOARD
        guard let bitmap = ImageRenderer(content: host.rootView).cgImage else { exit(7) }
        image = bitmap
        #endif
        let drawn = DispatchTime.now().uptimeNanoseconds
        let png = NSBitmapImageRep(cgImage: image).representation(using: .png, properties: [:])!
        let encoded = DispatchTime.now().uptimeNanoseconds
        let data: [String: Any] = ["render": Double(drawn - begin) / 1e6,
                                   "png": Double(encoded - drawn) / 1e6,
                                   "bytes": png.count]
        let out = FileHandle.standardOutput
        out.write(try! JSONSerialization.data(withJSONObject: data) + Data([10]))
        out.write(png)
        #else
        exit(7)
        #endif
    }

    @MainActor static func prepare(_ seed: Int) {
        deliveries = 0
        tile = seed % 6
        code = "Batch\(seed)"
        #if UNICODE
        first.stringValue = "🧭東京\(seed)"
        #else
        first.stringValue = "Start\(seed)"
        #endif
        second.stringValue = "Other\(seed)"
        status.stringValue = code
        #if LEDGER
        for (i, field) in rows.enumerated() {
            field.stringValue = String((seed + i * 197) % 10007)
        }
        #elseif PDF
        chart.tile = tile
        viewer.document = PDFDocument(data: chart.dataWithPDF(inside: bounds))
        #elseif BOARD
        host.rootView = Board(code: code, tile: tile)
        #endif
        window.contentView!.layoutSubtreeIfNeeded()
        window.display()
        CATransaction.flush()
    }

    // A test-only application action. It cannot send desktop input.
    @MainActor static func advance(_ choice: Int) {
        #if BOARD
        guard safe(), deliveries == 0, tile == choice else { exit(8) }
        deliveries += 1
        tile = (tile + 1) % 6
        host.rootView = Board(code: code, tile: tile)
        #else
        exit(8)
        #endif
    }

    @MainActor static func reply(_ audit: Bool) {
        guard safe() else { exit(3) }
        var data: [String: Any] = ["window_id": window.windowNumber, "safe": true]
        if audit {
            data["Entry"] = first.stringValue
            data["Reserve"] = second.stringValue
            data["code"] = code
            data["tile"] = tile
            data["deliveries"] = deliveries
            #if LEDGER
            data["largest"] = rows.indices.max { rows[$0].intValue < rows[$1].intValue }!
            #endif
        }
        FileHandle.standardOutput.write(try! JSONSerialization.data(withJSONObject: data) + Data([10]))
    }
}
window.setFrameOrigin(NSPoint(x: -5000, y: -5000))
guard safe() else { exit(5) }
window.orderBack(nil)
window.setFrameOrigin(NSPoint(x: -5000, y: -5000))
guard window.isVisible && safe() else { exit(6) }
DispatchQueue.main.async { Lab.reply(false) }
DispatchQueue.global().async {
    while let cmd = readLine() {
        DispatchQueue.main.sync {
            if cmd == "render" { Lab.render(); return }
            if let seed = Int(cmd), seed >= 0 { Lab.prepare(seed) }
            else if cmd.hasPrefix("advance "), let choice = Int(cmd.dropFirst(8)) {
                Lab.advance(choice)
            }
            else if cmd != "audit" { exit(4) }
            Lab.reply(cmd == "audit")
        }
    }
    exit(0)
}
app.run()
