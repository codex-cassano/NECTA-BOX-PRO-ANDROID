# NECTA BOX PRO - Android app (Kivy)

Offline-first Android client for the NECTA BOX PRO shared library.
It reads the same public manifest as the Windows app (`codex-cassano/NECTA-BOX-CONTENT`),
downloads new materials with checksum verification into the app's private
storage, keeps announcements + alerts locally, and works fully offline afterwards.

## Features

- Materials list (PDF notes, books, exams, video lessons) synced from GitHub.
- Announcements list.
- Alerts tab with unread badge; new items create alerts automatically.
- Video lessons play inside the app (Kivy VideoPlayer).
- PDF and documents open in the phone's installed viewer (Android Intent).
- Auto sync on startup and every 10 minutes; manual SYNC button.
- Removed items in the manifest are deleted from the device on next sync.

## Files

| File | Purpose |
| --- | --- |
| `main.py` | Kivy UI (materials, announcements, alerts, video popup, Android intents) |
| `sync_core.py` | Sync engine: manifest fetch, download + SHA-256 check, local JSON library |
| `buildozer.spec` | Buildozer configuration (package `com.codexcassano.nectaboxpro`) |
| `assets/icon.png` | 512x512 app icon |
| `.github/workflows/build-apk.yml` | GitHub Actions workflow that builds the APK automatically |

## Build the APK with GitHub Actions (no Linux PC needed)

1. Create a new **Public** repository on GitHub, for example `NECTA-BOX-PRO-ANDROID`
   (do not add a README).
2. Upload every file and folder from this `android_app` folder
   (including the hidden `.github` folder).
3. Open the repo -> **Actions** tab -> **Build Android APK** -> **Run workflow**.
   The first build takes roughly 30-45 minutes.
4. When it finishes, open the workflow run and download the artifact
   **NECTA-BOX-PRO-APK** (contains `nectaboxpro-4.0-arm64-v8a-debug.apk`).
5. Copy the APK to an Android phone, allow "Install unknown apps" and install.

## Build locally (Linux / WSL2 Ubuntu)

```bash
pip3 install --user buildozer cython
sudo apt install -y git zip unzip autoconf libtool pkg-config zlib1g-dev \
  libncurses5-dev libncursesw5-dev libtinfo5 cmake libffi-dev libssl-dev
buildozer -v android debug
```

The APK is written to `bin/`.

## Run on a desktop for testing

```bash
pip install kivy certifi
python main.py
```

On desktop, PDFs open with the default system viewer and video lessons play in
the built-in player.

## Notes

- Package: `com.codexcassano.nectaboxpro` — version 4.0 (versionCode 400).
- Architectures: `arm64-v8a` (64-bit phones). Add `armeabi-v7a` in
  `buildozer.spec` if older 32-bit phones must be supported.
- Play Store release requires a signed AAB (`buildozer android release`) and a
  keystore; keep the keystore safe and never commit it to GitHub.
