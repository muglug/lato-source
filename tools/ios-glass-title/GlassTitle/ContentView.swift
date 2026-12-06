import SwiftUI
import UIKit

struct ContentView: View {
    @Environment(\.displayScale) private var displayScale

    @State private var pointSize: Double = 15
    @State private var ss09 = true
    @State private var nudgeQuarters = 0
    @State private var headerRenderer: TitleRenderer = .uiLabel

    @State private var source: TitleFontSource = .staticTTF
    @State private var timings: [DrawTiming] = []
    @State private var title = "blog-slack-eng-review"

    private var titleFont: UIFont {
        Lato26.title(source, size: pointSize, ss09: ss09)
    }

    /// The nudge is counted in quarters of a device pixel.
    private var nudgePixels: CGFloat { CGFloat(nudgeQuarters) / 4 }

    private var spec: TitleSpec {
        TitleSpec(text: title, font: titleFont, originNudge: nudgePixels / displayScale)
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                lab
                Messages(ss09: ss09)
            }
            .padding(.horizontal, 16)
            .padding(.top, 8)
        }
        .background(Color(white: 0.97))
        .safeAreaInset(edge: .top, spacing: 0) {
            GlassHeader(spec: spec, renderer: headerRenderer, ss09: ss09)
                .padding(.horizontal, 16)
                .padding(.bottom, 8)
        }
    }

    // MARK: Lab

    private var lab: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text("Glyph placement")
                .font(.headline)

            TextField("Text", text: $title)
                .textFieldStyle(.roundedBorder)
                .autocorrectionDisabled()
                .textInputAutocapitalization(.never)
            LabeledContent("Font") {
                Picker("Font", selection: $source) {
                    ForEach(TitleFontSource.allCases) { Text($0.rawValue).tag($0) }
                }
                .labelsHidden()
            }
            Stepper(value: $pointSize, in: 8...24, step: 1) {
                LabeledContent("Size", value: "\(Int(pointSize)) pt = \(Int(pointSize * displayScale)) px")
            }
            Stepper(value: $nudgeQuarters, in: 0...8) {
                LabeledContent("Line start", value: String(format: "+%.2f px", nudgePixels))
            }
            Text("Line start moves the first glyph inside the label's own bitmap, as centring or a leading inset would. SwiftUI Text offers no such control and stays put.")
                .font(.caption)
                .foregroundStyle(.secondary)
            Toggle("ss09", isOn: $ss09)
            LabeledContent("Header drawn by") {
                Picker("Header drawn by", selection: $headerRenderer) {
                    ForEach(TitleRenderer.allCases) { Text($0.rawValue).tag($0) }
                }
                .labelsHidden()
            }

            ForEach(TitleRenderer.allCases) { renderer in
                VStack(alignment: .leading, spacing: 4) {
                    Text(renderer.rawValue)
                        .font(.caption)
                        .foregroundStyle(.secondary)
                    TitleText(spec: spec, renderer: renderer)
                    if renderer.isUIKit {
                        TitleText(spec: spec, renderer: renderer, zoom: 5)
                    }
                }
            }

            Divider()
            metrics
            Divider()
            timing
        }
        .padding(16)
        .background(.white, in: .rect(cornerRadius: 20))
    }

    private var timing: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Cost of a redraw")
                .font(.subheadline.weight(.semibold))
            Button("Time 1,250 draws of each") {
                timings = DrawTimer.measure(source: source, ss09: ss09)
            }
            .buttonStyle(.bordered)
            ForEach(timings) { timing in
                VStack(alignment: .leading, spacing: 2) {
                    Text(timing.id)
                        .font(.caption)
                        .foregroundStyle(.secondary)
                    Text("\(timing.first, format: .number.precision(.fractionLength(0))) µs cold, \(timing.later, format: .number.precision(.fractionLength(0))) µs warm")
                        .monospacedDigit()
                    Text(timing.layer)
                        .font(.caption2)
                        .foregroundStyle(.secondary)
                }
            }
            Text("Each draw sets one of 250 channel names and redraws the layer. Cold is the first pass at a size whose glyphs are not cached yet; warm is the fastest of four more passes.")
                .font(.caption)
                .foregroundStyle(.secondary)
        }
    }

    private var metrics: some View {
        let placements = GlyphMetrics.placements(
            text: title, font: titleFont, scale: displayScale, nudgePixels: nudgePixels
        )
        let pairs = Array(GlyphMetrics.pairs(placements).prefix(5))
        return VStack(alignment: .leading, spacing: 8) {
            Text("Spacing in device pixels")
                .font(.subheadline.weight(.semibold))
            Grid(alignment: .trailing, horizontalSpacing: 12, verticalSpacing: 4) {
                GridRow {
                    Text("Pair").gridColumnAlignment(.leading)
                    Text("Step")
                    Text("Snapped")
                    Text("Gap")
                    Text("Snapped")
                }
                .font(.caption)
                .foregroundStyle(.secondary)
                ForEach(pairs) { pair in
                    GridRow {
                        Text(pair.pair).font(Font(Lato26.black(size: 15, ss09: ss09) as CTFont))
                        Text(pair.idealStep, format: .number.precision(.fractionLength(2)))
                        Text(pair.snappedStep, format: .number.precision(.fractionLength(0...1)))
                        Text(pair.idealGap, format: .number.precision(.fractionLength(2)))
                        Text(pair.snappedGap, format: .number.precision(.fractionLength(2)))
                            .fontWeight(.semibold)
                    }
                    .monospacedDigit()
                }
            }
            Text("Step is the distance from one glyph origin to the next. Gap is the white between the two letters at its narrowest, and for l it is measured from the stem, not the tail. Snapped is what UILabel and SwiftUI Text draw: each origin moved down to a whole pixel from 36 px per em up, and to half a pixel at 30 and 33.")
                .font(.caption)
                .foregroundStyle(.secondary)
        }
    }
}

// MARK: - Header

/// The channel header: a round glass back button and a glass capsule that
/// carries the lock, the channel name and the member count.
struct GlassHeader: View {
    let spec: TitleSpec
    let renderer: TitleRenderer
    let ss09: Bool

    var body: some View {
        GlassEffectContainer(spacing: 12) {
            HStack(spacing: 12) {
                Button(action: {}) {
                    Image(systemName: "chevron.left")
                        .font(.system(size: 19, weight: .medium))
                        .frame(width: 44, height: 44)
                        .contentShape(.circle)
                }
                .buttonStyle(.plain)
                .glassEffect(.regular.interactive(), in: .circle)

                HStack(spacing: 11) {
                    Image(systemName: "lock.fill")
                        .font(.system(size: 15, weight: .semibold))
                        .frame(width: 14)
                    VStack(alignment: .leading, spacing: 0) {
                        TitleText(spec: spec, renderer: renderer)
                        Text("11 members • 1 update")
                            .font(Font(Lato26.regular(size: 13, ss09: ss09) as CTFont))
                            .foregroundStyle(Color(white: 0.22))
                            .lineLimit(1)
                    }
                    Spacer(minLength: 0)
                }
                .padding(.leading, 11)
                .padding(.trailing, 16)
                .frame(maxWidth: .infinity, minHeight: 44, maxHeight: 44)
                .glassEffect(.regular, in: .capsule)
            }
        }
    }
}

// MARK: - Messages

/// Filler conversation, so the glass has something to sit over when scrolled.
private struct Messages: View {
    let ss09: Bool

    private let lines: [(String, String)] = [
        ("Priya", "Draft two is up. I tightened the opening and moved the benchmark table below the fold."),
        ("Tomás", "The section on glyph caches reads well. Should we link the earlier post or just leave it as is?"),
        ("Priya", "Leave it as is, I think. The link sends people away before they reach the point."),
        ("Ingrid", "One small thing: the second code sample still uses the old flag name."),
        ("Tomás", "Fixed. I also swapped the screenshot for one taken on a phone."),
        ("Ingrid", "Looks good to me. Shall we call it reviewed and hand it to comms?"),
        ("Priya", "Yes. I will post in the launch channel once legal has had a look."),
        ("Tomás", "Thanks both. That was the quickest review we have had this quarter."),
    ]

    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            ForEach(Array(lines.enumerated()), id: \.offset) { _, line in
                HStack(alignment: .top, spacing: 10) {
                    RoundedRectangle(cornerRadius: 8)
                        .fill(Color(white: 0.8))
                        .frame(width: 36, height: 36)
                    VStack(alignment: .leading, spacing: 2) {
                        Text(line.0)
                            .font(Font(Lato26.black(size: 15, ss09: ss09) as CTFont))
                        Text(line.1)
                            .font(Font(Lato26.regular(size: 15, ss09: ss09) as CTFont))
                    }
                }
            }
        }
        .padding(.bottom, 40)
    }
}

#Preview {
    ContentView()
}
