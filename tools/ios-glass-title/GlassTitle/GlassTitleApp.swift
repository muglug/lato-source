import SwiftUI

@main
struct GlassTitleApp: App {
    var body: some Scene {
        WindowGroup {
            // The reference screenshot is of the light appearance.
            ContentView()
                .preferredColorScheme(.light)
        }
    }
}
