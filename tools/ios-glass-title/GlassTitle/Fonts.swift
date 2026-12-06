import CoreText
import UIKit

/// Which build of the Black weight draws the title.
enum TitleFontSource: String, CaseIterable, Identifiable {
    case staticTTF = "Static TTF"
    case staticOTF = "Static OTF"
    case variable = "Variable, 900"
    /// Lato 1.104 Black, the 2011 release, kept in `reference/` for comparison.
    /// It has no ss09, so the toggle does nothing to it.
    case lato1 = "Lato 1.104"
    case system = "System Black"

    var id: String { rawValue }
}

/// The Lato26 fonts are copied into the bundle straight from `build/`, so
/// rebuilding the fonts and then the app is enough to test a change. They are
/// opened by file, not registered, because the static TTF, the static OTF and
/// the variable font would otherwise answer to the same names.
enum Lato26 {
    static func title(_ source: TitleFontSource, size: CGFloat, ss09: Bool) -> UIFont {
        switch source {
        case .staticTTF: return font(file: "Lato26-Black.ttf", size: size, ss09: ss09)
        case .staticOTF: return font(file: "Lato26-Black.otf", size: size, ss09: ss09)
        case .variable: return font(file: "Lato26-Variable.ttf", size: size, ss09: ss09, weight: 900)
        case .lato1: return font(file: "Lato-Black.ttf", size: size, ss09: ss09)
        case .system: return .systemFont(ofSize: size, weight: .black)
        }
    }

    static func black(size: CGFloat, ss09: Bool) -> UIFont {
        font(file: "Lato26-Black.ttf", size: size, ss09: ss09)
    }

    static func regular(size: CGFloat, ss09: Bool) -> UIFont {
        font(file: "Lato26-Regular.ttf", size: size, ss09: ss09)
    }

    private static var descriptors: [String: CTFontDescriptor] = [:]

    private static func descriptor(_ file: String) -> CTFontDescriptor? {
        if let known = descriptors[file] { return known }
        let name = file as NSString
        guard
            let url = Bundle.main.url(forResource: name.deletingPathExtension, withExtension: name.pathExtension),
            let found = CTFontManagerCreateFontDescriptorsFromURL(url as CFURL) as? [CTFontDescriptor],
            let first = found.first
        else { return nil }
        descriptors[file] = first
        return first
    }

    private static func font(file: String, size: CGFloat, ss09: Bool, weight: CGFloat? = nil) -> UIFont {
        guard let base = descriptor(file) else { return .systemFont(ofSize: size) }
        var attributes: [CFString: Any] = [:]
        if ss09 {
            attributes[kCTFontFeatureSettingsAttribute] = [[
                kCTFontOpenTypeFeatureTag: "ss09",
                kCTFontOpenTypeFeatureValue: 1,
            ] as [CFString: Any]]
        }
        if let weight {
            let wght = 0x7767_6874 as NSNumber
            attributes[kCTFontVariationAttribute] = [wght: weight]
        }
        let descriptor = CTFontDescriptorCreateCopyWithAttributes(base, attributes as CFDictionary)
        return CTFontCreateWithFontDescriptor(descriptor, size, nil) as UIFont
    }
}
