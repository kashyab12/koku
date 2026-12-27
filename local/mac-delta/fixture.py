"""Reuse bench's never-key window and safety interlocks."""
from pathlib import Path

source = Path("bench/Fixture.swift").read_text()
start = source.index("let rows =")
end = source.index("#elseif PDF", start)
print(source[:start] + r"""
let count = Int(CommandLine.arguments[2])!
let sparse = CommandLine.arguments.last == "sparse"
let columns = count > 192 ? 16 : 8
let width = count > 192 ? 48 : 90
#if HOSTED
struct GridBoard: View {
    let seed: Int
    var body: some View {
        VStack(spacing: 0) {
            ForEach(0..<(count / columns), id: \.self) { row in
                HStack(spacing: 0) {
                    ForEach(0..<columns, id: \.self) { col in
                        let i = row * columns + col
                        let value = (sparse && i != count - 1 ? 0 : seed) + i
                        Text(String(value))
                            .accessibilityLabel("Line\(i)")
                            .accessibilityValue(String(value))
                            .frame(width: CGFloat(width), height: 14)
                    }
                }
            }
        }
    }
}
let grid = NSHostingView(rootView: GridBoard(seed: 0))
window.contentView = grid
#else
let rows = (0..<count).map { i in
    let x = (count > 192 ? width : 98) * (i % columns)
    let y = 14 * (i / columns)
    let field = NSTextField(frame: NSRect(x: x, y: y, width: width, height: 14))
    field.setAccessibilityLabel("Line\(i)")
    window.contentView!.addSubview(field)
    return field
}
#endif
""" + source[end:].replace('for (i, field) in rows.enumerated() {', '''
        #if HOSTED
        grid.rootView = GridBoard(seed: seed)
        #else
        for (i, field) in rows.enumerated() {
            if sparse && i != count - 1 { continue }''').replace(
    'String((seed + i * 197) % 10007)\n        }', '''String(seed + i)
        }
        #endif''').replace(
    'data["largest"] = rows.indices.max { rows[$0].intValue < rows[$1].intValue }!', '''
            #if HOSTED
            data["last"] = String(grid.rootView.seed + count - 1)
            #else
            data["last"] = rows.last!.stringValue
            #endif'''))
