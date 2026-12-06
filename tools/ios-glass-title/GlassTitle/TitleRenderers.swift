import CoreText
import SwiftUI
import UIKit

/// The ways the same line of text can reach the screen.
enum TitleRenderer: String, CaseIterable, Identifiable {
    case uiLabel = "UILabel"
    case swiftUIText = "SwiftUI Text"
    case coreTextDefault = "CoreText, context as UIKit hands it over"
    case coreTextSubpixel = "CoreText, subpixel positions"
    case coreTextQuantized = "CoreText, subpixel positions, quantized"

    var id: String { rawValue }
    var isUIKit: Bool { self != .swiftUIText }
}

struct TitleSpec: Equatable {
    var text: String
    var font: UIFont
    var color: UIColor = .label
    /// Moves the start of the line inside its own bitmap, in points.
    var originNudge: CGFloat = 0
}

/// One line of text drawn by the chosen renderer, optionally magnified pixel for pixel.
struct TitleText: View {
    let spec: TitleSpec
    let renderer: TitleRenderer
    var zoom: CGFloat = 1

    var body: some View {
        if renderer == .swiftUIText {
            Text(spec.text)
                .font(Font(spec.font as CTFont))
                .foregroundStyle(Color(spec.color))
                .lineLimit(1)
                .fixedSize()
        } else {
            HostedTitle(spec: spec, renderer: renderer, zoom: zoom)
        }
    }
}

private struct HostedTitle: UIViewRepresentable {
    let spec: TitleSpec
    let renderer: TitleRenderer
    let zoom: CGFloat

    func makeUIView(context: Context) -> TitleHostView {
        TitleHostView()
    }

    func updateUIView(_ view: TitleHostView, context: Context) {
        view.zoom = zoom
        view.configure(renderer: renderer, spec: spec)
    }

    func sizeThatFits(_ proposal: ProposedViewSize, uiView: TitleHostView, context: Context) -> CGSize? {
        let natural = uiView.naturalSize
        if zoom == 1 { return natural }
        return CGSize(width: proposal.width ?? natural.width * zoom, height: natural.height * zoom)
    }
}

/// Holds the real text view at its natural size and scales its layer, so the
/// magnified picture is the very bitmap the system drew, with no resampling.
final class TitleHostView: UIView {
    var zoom: CGFloat = 1 { didSet { setNeedsLayout() } }
    private var child: UIView?
    private var renderer: TitleRenderer?

    override init(frame: CGRect) {
        super.init(frame: frame)
        clipsToBounds = true
    }

    required init?(coder: NSCoder) { fatalError() }

    func configure(renderer: TitleRenderer, spec: TitleSpec) {
        if self.renderer != renderer {
            child?.removeFromSuperview()
            let view: UIView = renderer == .uiLabel ? UILabel() : CoreTextLineView(mode: renderer)
            view.layer.anchorPoint = .zero
            view.layer.magnificationFilter = .nearest
            addSubview(view)
            child = view
            self.renderer = renderer
        }
        if let label = child as? UILabel {
            if spec.originNudge == 0 {
                label.attributedText = nil
                label.text = spec.text
                label.font = spec.font
                label.textColor = spec.color
            } else {
                let paragraph = NSMutableParagraphStyle()
                paragraph.firstLineHeadIndent = spec.originNudge
                label.attributedText = NSAttributedString(string: spec.text, attributes: [
                    .font: spec.font, .foregroundColor: spec.color, .paragraphStyle: paragraph,
                ])
            }
        } else if let line = child as? CoreTextLineView {
            line.spec = spec
        }
        setNeedsLayout()
    }

    var naturalSize: CGSize {
        if let label = child as? UILabel { return label.intrinsicContentSize }
        if let line = child as? CoreTextLineView { return line.naturalSize }
        return .zero
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        guard let child else { return }
        child.transform = .identity
        child.bounds = CGRect(origin: .zero, size: naturalSize)
        child.center = .zero
        child.transform = CGAffineTransform(scaleX: zoom, y: zoom)
    }
}

/// Draws the line with CTLineDraw so the glyph-placement switches of the
/// graphics context can be set by hand.
final class CoreTextLineView: UIView {
    let mode: TitleRenderer
    var spec = TitleSpec(text: "", font: .systemFont(ofSize: 15)) {
        didSet { if spec != oldValue { setNeedsDisplay() } }
    }

    init(mode: TitleRenderer) {
        self.mode = mode
        super.init(frame: .zero)
        isOpaque = false
        backgroundColor = .clear
        contentMode = .redraw
    }

    required init?(coder: NSCoder) { fatalError() }

    private var line: CTLine {
        CTLineCreateWithAttributedString(NSAttributedString(string: spec.text, attributes: [
            NSAttributedString.Key(kCTFontAttributeName as String): spec.font as CTFont,
            NSAttributedString.Key(kCTForegroundColorAttributeName as String):
                spec.color.resolvedColor(with: traitCollection).cgColor,
        ]))
    }

    private var pixel: CGFloat { 1 / max(traitCollection.displayScale, 1) }

    var naturalSize: CGSize {
        let width = CTLineGetTypographicBounds(line, nil, nil, nil) + spec.originNudge
        return CGSize(
            width: (width / pixel).rounded(.up) * pixel,
            height: (spec.font.lineHeight / pixel).rounded(.up) * pixel
        )
    }

    override func draw(_ rect: CGRect) {
        guard let context = UIGraphicsGetCurrentContext() else { return }
        let baseline = (spec.font.ascender / pixel).rounded() * pixel
        context.textMatrix = .identity
        context.translateBy(x: 0, y: bounds.height)
        context.scaleBy(x: 1, y: -1)
        // Subpixel positioning lets each glyph keep the fraction of a pixel
        // its position asks for. The contexts UIKit draws into leave it off,
        // and setting it in a UILabel subclass's drawText(in:) changes nothing.
        // Quantizing limits the fractions to a few steps, so that the glyph
        // cache holds a few pictures of each glyph and not one per position.
        switch mode {
        case .coreTextSubpixel:
            context.setAllowsFontSubpixelPositioning(true)
            context.setShouldSubpixelPositionFonts(true)
            context.setAllowsFontSubpixelQuantization(false)
            context.setShouldSubpixelQuantizeFonts(false)
        case .coreTextQuantized:
            context.setAllowsFontSubpixelPositioning(true)
            context.setShouldSubpixelPositionFonts(true)
            context.setAllowsFontSubpixelQuantization(true)
            context.setShouldSubpixelQuantizeFonts(true)
        default:
            break
        }
        context.textPosition = CGPoint(x: spec.originNudge, y: bounds.height - baseline)
        CTLineDraw(line, context)
    }
}
