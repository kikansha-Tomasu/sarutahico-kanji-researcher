# Sarutahiko Kanji Researcher

日本語はこちら: [README.ja.md](README.ja.md)

Sarutahiko Kanji Researcher is a browser app for recognizing Chinese characters from images or handwritten input, then showing meanings, pinyin, and example sentences.

Basic OCR and dictionary features require no external API or build step.

## Quick start

```bash
python tools/serve.py
```

Open <http://127.0.0.1:8123/main.html>.

The development server exposes only the files required by the app, including `vendor/`, `examples/`, `index.html`, `main.html`, and `sarutahico_logo.png`. Private or development-only paths such as `.git/`, `backups/`, and `tools/` are not served.

`file://` opening is not recommended because of Cache API and ES module restrictions. Use the local server for development and GitHub Pages for hosting.

## GitHub Pages

GitHub Pages can publish this public repository directly from the `main` branch:

1. Open **Settings → Pages → Build and deployment**.
2. Select **Deploy from a branch**.
3. Choose `main` and `/(root)`, then save.

The repository includes `.nojekyll`, so Jekyll conversion is disabled. No build step is required.

The live site is:

<https://kikansha-tomasu.github.io/sarutahico-kanji-researcher/>

The root `index.html` redirects to `main.html`. The app also works when `main.html` is opened directly.

The `vendor/` assets enable OCR and Piper speech without external network access. If a primary asset is missing, the app falls back to an SRI-verified CDN. If the Piper model or configuration is missing, it falls back to an integrity-verified Hugging Face download and otherwise to browser speech synthesis.

GitHub Pages does not provide the local server's CSP or MIME overrides, so `main.html` includes a `<meta http-equiv="Content-Security-Policy">` entry for hosted use. Pages uses its standard MIME database.

## Features

- Chinese-character recognition from a handwriting canvas or image files
- Image selection, drag-and-drop, paste, and OCR preprocessing
- Keyboard-accessible canvas drawing with undo and cursor controls
- Built-in dictionary, simplified/traditional fallback, and pinyin estimation
- Manual search, search history, and result copying
- Cancelable analysis with stale-result protection
- Piper neural TTS in the browser, with browser speech synthesis fallback
- Optional local OpenAI-compatible API mode with loopback-only URL validation

## Assets

OCR, Piper, ONNX Runtime, and pinyin assets are bundled under `vendor/`. They allow the app to run without external network access.

To refresh or restore the assets:

```bash
python tools/fetch-assets.py
```

Primary scripts use Subresource Integrity even when loaded from the bundled `vendor/` directory. CDN fallbacks also require matching SRI hashes. Secondary assets such as Tesseract workers and ONNX WebAssembly files always use local paths, and missing assets fail closed instead of loading unverified code.

The Piper model cache is integrity-verified, including remote downloads and fallback URLs. Only fully verified bytes are cached.

Asset licenses are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Verification

Extract and syntax-check the inline script:

```bash
node -e "const fs=require('fs');const c=fs.readFileSync('main.html','utf-8');const s=c.split('<script>')[1].split('</script>')[0];fs.writeFileSync('check.js',s)" && node --check check.js
```

Browser verification covers OCR, Piper inference, browser-speech fallback, cancellation, numeric expansion, asset integrity, external-network isolation, keyboard and pointer drawing, responsive layout, and accessibility.

## Files

```text
main.html                    Main single-file app
index.html                   GitHub Pages redirect
.nojekyll                    Disables Jekyll conversion
AGENTS.md                    Project design notes and verification findings
LICENSE                      MIT license for the app
README.md                    English documentation
README.ja.md                 Japanese documentation
SECURITY.md                  Vulnerability reporting policy
THIRD_PARTY_NOTICES.md       Third-party asset licenses
tools/serve.py               Local development server
tools/fetch-assets.py        Vendor asset downloader and verifier
vendor/                      OCR, Piper, ONNX Runtime, and pinyin assets
examples/                    Reference demos
backups/                     Pre-change backups
sarutahico_logo.png          Header logo
```

## Limitations

- API mode accepts only `127.0.0.1`, `localhost`, or `::1` HTTP(S) URLs. LAN and other remote hosts are rejected.
- The first Piper model load can take several seconds; bundled assets avoid downloads but still require local parsing and initialization.
- Speech quality requires subjective listening evaluation beyond automated WAV metrics.
- Browser speech fallback is not verifiable in every headless environment.
