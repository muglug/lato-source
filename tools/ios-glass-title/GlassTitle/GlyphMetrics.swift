import CoreText
import UIKit

/// Where CoreText wants each glyph of a line, and where it lands in a UILabel
/// or SwiftUI Text. Measured in the simulator, the origin goes down, never up,
/// to a step that depends on the size of the text in device pixels: a whole
/// pixel at 36, 39 and 45 px per em, half a pixel at 30 and 33. The switch lies
/// somewhere between 33 and 36, and sizes under 30 were not measured.
struct GlyphPlacement: Identifiable {
    let id: Int
    let character: Character
    /// Origin from the start of the line, in device pixels.
    let ideal: CGFloat
    let snapped: CGFloat
    /// Ink edges from the glyph origin, in device pixels. For `l` the right
    /// edge is the edge of the stem, not of the tail.
    let inkLeft: CGFloat
    let inkRight: CGFloat
}

struct PairSpacing: Identifiable {
    let id: Int
    let pair: String
    let idealStep: CGFloat
    let snappedStep: CGFloat
    let idealGap: CGFloat
    let snappedGap: CGFloat
}

enum GlyphMetrics {
    static func placements(text: String, font: UIFont, scale: CGFloat, nudgePixels: CGFloat) -> [GlyphPlacement] {
        let ctFont = font as CTFont
        let attributed = NSAttributedString(string: text, attributes: [
            NSAttributedString.Key(kCTFontAttributeName as String): ctFont
        ])
        let line = CTLineCreateWithAttributedString(attributed)
        let characters = Array(text.utf16)

        // The stem of l, measured on the plain l, which has no tail. The
        // character map always gives the plain l; ss09 acts only in shaping.
        var plainL: CGGlyph = 0
        var lCharacter: UniChar = 0x6C
        var stemWidth: CGFloat = 0
        if CTFontGetGlyphsForCharacters(ctFont, &lCharacter, &plainL, 1) {
            var box = CGRect.zero
            CTFontGetBoundingRectsForGlyphs(ctFont, .horizontal, &plainL, &box, 1)
            stemWidth = box.width
        }

        let step: CGFloat = font.pointSize * scale > 34.5 ? 1 : 0.5
        var result: [GlyphPlacement] = []
        for run in CTLineGetGlyphRuns(line) as! [CTRun] {
            let count = CTRunGetGlyphCount(run)
            var glyphs = [CGGlyph](repeating: 0, count: count)
            var positions = [CGPoint](repeating: .zero, count: count)
            var indices = [CFIndex](repeating: 0, count: count)
            CTRunGetGlyphs(run, CFRange(), &glyphs)
            CTRunGetPositions(run, CFRange(), &positions)
            CTRunGetStringIndices(run, CFRange(), &indices)
            let attributes = CTRunGetAttributes(run) as NSDictionary
            let runFont = (attributes[kCTFontAttributeName as String] as! CTFont?) ?? ctFont
            var boxes = [CGRect](repeating: .zero, count: count)
            CTFontGetBoundingRectsForGlyphs(runFont, .horizontal, glyphs, &boxes, count)
            for i in 0..<count {
                let unit = characters[indices[i]]
                let character = Character(UnicodeScalar(unit) ?? " ")
                let ideal = positions[i].x * scale + nudgePixels
                let right = character == "l" && stemWidth > 0 ? boxes[i].minX + stemWidth : boxes[i].maxX
                result.append(GlyphPlacement(
                    id: result.count,
                    character: character,
                    ideal: ideal,
                    snapped: (ideal / step).rounded(.down) * step,
                    inkLeft: boxes[i].minX * scale,
                    inkRight: right * scale
                ))
            }
        }
        return result
    }

    static func pairs(_ placements: [GlyphPlacement]) -> [PairSpacing] {
        zip(placements, placements.dropFirst()).enumerated().map { index, pair in
            let (a, b) = pair
            let idealGap = (b.ideal + b.inkLeft) - (a.ideal + a.inkRight)
            let snappedGap = (b.snapped + b.inkLeft) - (a.snapped + a.inkRight)
            return PairSpacing(
                id: index,
                pair: "\(a.character)\(b.character)",
                idealStep: b.ideal - a.ideal,
                snappedStep: b.snapped - a.snapped,
                idealGap: idealGap,
                snappedGap: snappedGap
            )
        }
    }
}
