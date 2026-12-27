"""Build a grouped order ledger inside the existing offscreen safety envelope."""
from pathlib import Path

src = Path("bench/Fixture.swift").read_text()
start = src.index("let rows =")
end = src.index("#elseif PDF", start)
src = src[:start] + r"""
let count = Int(CommandLine.arguments[2])!
let sparse = CommandLine.arguments[3] == "sparse"
let groups = count / 8
func label(_ i: Int) -> String { "Order\(i / 8)Item\(i % 8)" }
func amounts(_ seed: Int) -> [String] {
    (0..<count).map { i in
        let base = sparse && i != count - 1 ? 100 : seed
        return String((base + 197 * i) % 10007)
    }
}
#if HOSTED
struct Ledger: View {
    let values: [String]
    var body: some View {
        VStack(spacing: 0) {
            ForEach(0..<groups, id: \.self) { order in
                HStack(spacing: 0) {
                    ForEach(0..<8, id: \.self) { col in
                        let i = order * 8 + col
                        Text(values[i])
                            .accessibilityLabel(label(i))
                            .accessibilityValue(values[i])
                            .frame(width: 90, height: 24)
                    }
                }
                .accessibilityElement(children: .contain)
                .accessibilityLabel("Order\(order)")
            }
        }
    }
}
let grid = NSHostingView(rootView: Ledger(values: amounts(0)))
window.contentView = grid
#else
let rows = (0..<groups).flatMap { order in
    let box = NSBox(frame: NSRect(x: 5, y: 5 + 40 * order, width: 790, height: 40))
    box.titlePosition = .noTitle
    box.setAccessibilityLabel("Order\(order)")
    window.contentView!.addSubview(box)
    return (0..<8).map { col in
        let field = NSTextField(frame: NSRect(x: 94 * col, y: 0, width: 90, height: 22))
        field.setAccessibilityLabel(label(order * 8 + col))
        box.contentView!.addSubview(field)
        return field
    }
}
#endif
""" + src[end:]
start = src.index("for (i, field)")
end = src.index("#elseif PDF", start)
print(src[:start] + """
        let values = amounts(seed)
        #if HOSTED
        grid.rootView = Ledger(values: values)
        #else
        for (field, value) in zip(rows, values) where field.stringValue != value {
            field.stringValue = value
        }
        #endif
        """ + src[end:].replace('data["largest"] = rows.indices.max { rows[$0].intValue < rows[$1].intValue }!', r"""
            #if HOSTED
            data["amounts"] = grid.rootView.values
            #else
            data["amounts"] = rows.map(\.stringValue)
            #endif"""))
