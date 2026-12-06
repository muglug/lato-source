import QuartzCore
import UIKit

struct DrawTiming: Identifiable {
    let id: String
    /// Microseconds per draw while the glyph cache for this size is empty.
    let first: Double
    /// Microseconds per draw once every string has been drawn before.
    let later: Double
    /// The layer the text lands in and the pixel format of its bitmap.
    let layer: String
}

/// Times a full redraw of one line, as the system does it: new text, then the
/// layer is told to display. Each renderer gets a point size nothing else has
/// used, so none of them starts with glyphs already cached.
enum DrawTimer {
    private static var runs = 0

    static func measure(source: TitleFontSource, ss09: Bool) -> [DrawTiming] {
        let scenes = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
        guard let window = scenes.compactMap(\.keyWindow).first else { return [] }
        runs += 1
        let names = channelNames(count: 250)
        let stage = UIView(frame: CGRect(x: -2000, y: 0, width: 400, height: 20))
        window.addSubview(stage)
        defer { stage.removeFromSuperview() }

        var results: [DrawTiming] = []
        for (index, renderer) in TitleRenderer.allCases.filter(\.isUIKit).enumerated() {
            let size = 15 + CGFloat(runs * 10 + index) * 0.001
            let font = Lato26.title(source, size: size, ss09: ss09)
            let view: UIView = renderer == .uiLabel ? UILabel() : CoreTextLineView(mode: renderer)
            view.frame = stage.bounds
            stage.addSubview(view)

            func pass() -> Double {
                let start = CACurrentMediaTime()
                for name in names {
                    if let label = view as? UILabel {
                        label.font = font
                        label.text = name
                    } else if let line = view as? CoreTextLineView {
                        line.spec = TitleSpec(text: name, font: font)
                    }
                    view.setNeedsDisplay()
                    view.layer.displayIfNeeded()
                }
                return (CACurrentMediaTime() - start) / Double(names.count) * 1_000_000
            }

            let first = pass()
            let later = (0..<4).map { _ in pass() }.min() ?? first
            let format = view.layer.contents.map { String(describing: $0) } ?? "no bitmap"
            results.append(DrawTiming(
                id: renderer.rawValue, first: first, later: later,
                layer: "\(type(of: view.layer)), \(view.layer.contentsFormat.rawValue), \(format)"
            ))
            view.removeFromSuperview()
        }
        return results
    }

    /// Made-up channel names, the same on every run.
    private static func channelNames(count: Int) -> [String] {
        let words = [
            "blog", "slack", "eng", "review", "proj", "team", "help", "design", "ios", "android",
            "web", "infra", "launch", "feed", "data", "billing", "plat", "docs", "qa", "ops",
            "mobile", "search", "growth", "sales", "support", "perf", "build", "deploy", "alerts", "zoo",
        ]
        var state: UInt64 = 0x9E37_79B9_7F4A_7C15
        func next(_ bound: Int) -> Int {
            state = state &* 6_364_136_223_846_793_005 &+ 1_442_695_040_888_963_407
            return Int((state >> 33) % UInt64(bound))
        }
        return (0..<count).map { _ in
            (0..<(2 + next(3))).map { _ in words[next(words.count)] }.joined(separator: "-")
        }
    }
}
