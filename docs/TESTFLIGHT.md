# Building to TestFlight

Status (2026-12-07): wired up, **never run to completion**. The first run was cancelled on purpose.
The fork itself is on hold, because the App Store app "Mumble New" covers what we need.

## How a build gets to a phone
1. Push to the `fork` branch.
2. Go to **Actions → TestFlight → Run workflow** (`.github/workflows/testflight.yml`, manual only).
3. A GitHub macOS runner archives the app. It signs with Apple's **cloud-managed certificates**, using an
   App Store Connect API key (no Mac, no .p12 or profile files), then uploads to App Store Connect.
4. Apple processes the build (10–30 min). It then shows up in the **TestFlight** app for internal testers.
   No review is needed for internal testers.

The build number is the workflow run number. The bundle ID is `com.kernfama.mumble`.

## Apple side
- Apple Developer Program: approved 2026-12-07 (individual).
- App ID `com.kernfama.mumble` is registered (done through the API).
- **Still to do before the first upload:** create the App Store Connect app record
  (Apps → + → New App, iOS, bundle ID above, SKU `mumble-kernfama`). The API can't do this step.
- After the first upload: answer the export-compliance question once in App Store Connect,
  or set `ITSAppUsesNonExemptEncryption` in `Source/Info.plist`.

## GitHub side
These repository secrets are set: `ASC_KEY_P8` (the .p8 contents), `ASC_KEY_ID`, `ASC_ISSUER_ID`, `APPLE_TEAM_ID`.
The API key has the Admin role, which cloud signing requires. The .p8 is also kept off-repo on the workstation.

## What changed in the project for this
- `Resources/Images.xcassets` holds a single 1024px AppIcon, made from `iTunesArtwork.png`.
- `Resources/LaunchScreen.storyboard` was added, because a launch storyboard is required for uploads.
- `Source/Info.plist` now uses `CFBundleIconName` and `UILaunchStoryboardName`; the legacy icon keys were removed.
- The workflow overrides team, bundle ID and signing style on the command line, so the upstream
  settings in the xcconfigs are left alone.

## Expect on the first real run
Possible upload-validation complaints: a minimum iOS version below what Xcode 26 accepts (the project
targets 12.0), and the `voip` background mode with no PushKit. Fix them when they come up.
