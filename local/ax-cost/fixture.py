"""Vary the existing private fixture without copying its safety harness."""
from pathlib import Path

source = Path("bench/Fixture.swift").read_text()
start = source.index("let rows =")
end = source.index("#elseif PDF", start)
print(source[:start] + r"""
let count = Int(CommandLine.arguments[2])!
let grouped = CommandLine.arguments[3] == "grouped"
let columns = 8
let height = 450 / ((count + columns - 1) / columns)
var parents: [NSView] = []
for column in 0..<columns {
    if grouped {
        let box = NSBox(frame: NSRect(x: column * 98, y: 0, width: 98, height: 490))
        box.title = "Group\(column)"
        window.contentView!.addSubview(box)
        parents.append(box.contentView!)
    } else {
        parents.append(window.contentView!)
    }
}
let rows = (0..<count).map { i in
    let field = NSTextField(frame: NSRect(x: grouped ? 0 : (i % columns) * 98,
        y: height * (i / columns), width: 75, height: 24))
    field.setAccessibilityLabel("Line\(i)")
    field.isEnabled = i != 0
    parents[i % columns].addSubview(field)
    return field
}
""" + source[end:].replace('data["largest"] =', r'''
            data["fields"] = rows.map { [$0.stringValue, $0.isEnabled ? "1" : "0"] }
            data["largest"] ='''))
