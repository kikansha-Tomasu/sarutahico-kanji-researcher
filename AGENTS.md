# SARUTAHICO 漢字解析アプリ - 開発メモ

## 目的
- 画像・手書きから中国語漢字を読み取り、意味・ピンイン・例文を表示する。
- 基本動作は API 不要（ブラウザ内 OCR + 内蔵辞書 + 音声合成）。
- API モード（ローカル OpenAI 互換 API）は任意機能として残す。

## 現在の構成
- `main.html`: 唯一のアプリ本体（単一 HTML ファイル、ビルド不要）。
- `examples/aivisspeech_auto_demo.html.txt`: AivisSpeech API の参考デモ（API モードの参考のみ、Pages で実行されないよう `.txt` 化）。
- `sarutahico_logo.png`: ヘッダーロゴ。
- `backups/main_before_piper_20261127.html.txt`: Piper 導入前のバックアップ。
- `vendor/`: OCR / Piper / ONNX Runtime の同梱アセット。`tools/fetch-assets.py` で再取得可能。
- `tools/serve.py`: `.mjs` を正しい MIME で配信する開発用ローカルサーバー。
- `tools/fetch-assets.py`: `vendor/` のアセットを取得・サイズ検証するスクリプト。
- `THIRD_PARTY_NOTICES.md`: 同梱アセットのライセンスと注意事項。
- 初期版の名残だった `silent.mp3` は未使用のため削除済み。

## 設計判断
- 重複していた `main.html` / `main_2.html` は統合し、`main.html` に統一した。
- `speechSynthesis.speak()` の戻り値を `src` に代入するバグを廃止し、
  `SpeechSynthesisUtterance` + 再生/停止ボタン方式に変更した。
- OCR は Tesseract.js@5 を動的読み込みし、Otsu 二値化 + コントラストストレッチ +
  複数 PSM（10/8/13）で精度を改善した。ワーカーは永続化する。
- 辞書は `KANJI_DICT` に内蔵。キー重複に注意。
- TTS は `SpeechSynthesis` に加え、Piper/VITS（ONNX Runtime Web/WASM）をブラウザ内で動かすオプションを追加済み。
  Piper が失敗した場合は `SpeechSynthesis` へ自動フォールバックする。
- 中国語 Piper 音声は学習データ CC0 の `zh_CN-chaowen-medium` のみ同梱する。
  `phoneme_type: pinyin` のため espeak phonemizer は不要。`pinyin-pro` で
  声母・韻母・声調のシンボル列を作り、`phoneme_id_map` で ID 化する。
  BOS/EOS/pad も同マップから取得し、未対応音素は `console.warn` に記録する。
- 音素系列は上流 `OHF-Voice/piper1-gpl` の `phonemize_chinese.py` に厳密に合わせる。
  旧 espeak ボイスの方式（`BOS,pad,...` と全音素後に pad）を流用すると学習時と
  異なる系列になり発音が崩れる。正しくは BOS の後に pad を入れず、
  `GROUP_END_PHONEMES`（声調 1〜5 と句読点・空白）の後のみ pad を入れる。
- 零声母は `Ø`（ID 3）を明示する。`爱` は `['Ø','ai','4']`、`中` は
  `['zh','ong','1']`、対応 ID はそれぞれ `[1,3,30,67,0,2]` / `[1,18,38,64,0,2]`。
- pinyin-pro は軽声を `de0` / `ma0` と出力するが chaowen の地図には `0` が無く
  `5` が軽声なので `0`→`5` に変換する。上流は `u:` / `ü` のみを `v` に変える。
  pinyin-pro の j/q/x/y 後の韻母は既に上流 g2pW と同じ plain `u` なので
  **追加で `v` 化しない**（`ju1`→`j,u,1`、`quan2`→`q,uan,2`）。
  上流テスト `test_phonemize` も `语`→`['y','u','3']` を期待する。
  上流 docstring の `ju:an3`→`jvan3` は g2pW が `u:` を返した場合の
  defensive な例であり、実際の g2pW 辞書は `ㄐㄩ`→`ju` を返す。
  一方 n/l 後の `ü` は `nü` / `lüe` として入力されるため `v` / `ve` へ変換する
  （`女`→`n,v,3`、`略`→`l,ve,4`）。これは上流の `ㄋㄩ`→`nv` / `ㄌㄩㄝ`→`lve` と一致する。
  `jiu` / `you` の `iu` / `ou` も保持し、`iv` / `ov` のような未定義音素を
  出さない（`九`→`j,iu,3`、`右`→`y,ou,4`）。
- 句読点は `phoneme_id_map` の実シンボルとして保持し、数字は pinyin 変換前に
  漢字へ展開する。一般数値は上流 `unicode_rbnf` の `zh` spellout に合わせ、
  `105` → `一百〇五`、`2026` → `二千〇二十六` とする。
- **年の漢数字は桁読みで `〇` を使う**（`2026年` → `二〇二六年`）。
  `零` は年表記に使わず、既存の `二零二六年` も `〇` へ正規化する。
  一般数値の `〇` と温度の `零下` は上流準拠で併存する。
- 数字展開は `unicode-rbnf==2.4.0` を一時ディレクトリへ導入し、8,178 ケースと
  上位ギャップ集中ケースの期待値を `main.html` の純粋関数と照合済み
  （`FAIL: 0`）。整数は文字列の 4 桁グループで処理し、`Number` による丸めを
  避ける。RBNF に合わせ、`〇` は最下位グループの直前の空グループ、または
  小さい末尾グループの前にだけ 1 つ入れる（上位の途中の空グループでは
  入れない）。（`100001000` → `一亿〇一千`）。正の小数は末尾が全て `0`
  なら省略し、負の小数は丸ごと省略する
  （`-7.5` → `负七`、`-0.5` → `负`、`-0` → `〇`）。
- 数値トークンは `replaceNumericRuns()` で 1 回スキャンする。非数字文字の
  分岐で `i` を進めないと無限ループになり、ブラウザ検証全体がハングする。
  「非数字をコピーしたら必ず `i++`」を守り、64 桁超を含む純粋関数テストを
  先に実行してからブラウザ回帰へ進む。
- 上流 Python の `\d` は全角数字も一致するため、`expandChineseNumbers()` の
  冒頭で `０-９` を NFKC 正規化して ASCII 数字へ変換する。変換しない場合
  `７７%` / `２０２６年` / `７℃` の数字が音素化前に捨てられる。
- 温度・パーセント・漢数字年の regex に `\d{1,64}` のような桁数上限を付けると、
  65 桁目から部分一致して単位変換が壊れる（`1`.repeat(65)+'%'` など）。
  上限を外した `\d+(?:\.\d+)?\s*単位` も単位が無い long run で二乗時間
  になるため、**数値単位は regex を使わず `replaceNumericRuns()` の
  1 回スキャンで処理する**。`matchNumericUnit()` で先読みし、単位が無ければ
  空白を消費しない。4 桁の年は符号を保ったまま桁読みする。
- 漢字の連続に対する `[漢字]+年` / `[漢字]+%` も単位が無い long text で
  全開始位置から再走査となり二乗時間になる。`expandChineseUnitRuns()` で
  1 回スキャンする。年は旧 regex と同じく run の**末尾側だけ**を
  `[〇零一二三四五六七八九]` として `零`→`〇` にし（`十三 年`→`十三年`、
  `一百零一年`→`一百〇一年`）、% は `[零〇一二三四五六七八九十百千万亿两点]+`
  の run 全体を対象にする。`replaceNumericRuns()` も非数字の塊を
  `slice()` でまとめてコピーし、1 文字ずつ連結しない。
- Unicode のマイナス `−` は `%` の前でも ASCII `-` と同じく
  `百分之负…` として扱う（温度は従来どおり `零下…度`）。
- 上流 RBNF / CLDR の大数単位は `京`（10^16）まで。20 桁超で単位が欠けて
  不正な読みになるため、`CHINESE_GROUP_UNITS` に古典的な単位
  （`垓` 10^20 〜 `极` 10^48）を追加する。この拡張部分は上流と照合できない
  が、`123456789012345678901` のような入力でも桁グループが欠落しない。
  名前の付いた単位を超える（10^52 以上）場合は桁読みへフォールバックし、
  単位を黙って消さない。桁区切りカンマは数字展開の前に取り除く
  （`1,000` → `一千`）。
- 年の正規化は `replaceNumericRuns()` が数字 run の長さで判定する。4 桁なら
  符号を保ったまま桁読みし、5 桁以上は一般数値として読み上げる
  （`12026年` → `一万二千〇二十六年`）。末尾に `(?!\d)` を付けると
  `2026年9月` / `2026年2027年` を桁読みできないので使わない。
- 複数の符号が続く場合、% / ℃ では最後の符号だけを負の読みに使い、
  それ以前はそのまま残す（`--1%` → `-百分之负一`、`--1℃` → `-零下一度`）。
  4 桁の年と裸の数値は旧挙動どおり全符号をそのまま残し、絶対値を読む
  （`--2026年` → `--二〇二六年`、`--5` → `--五`）。
- 検証は一時的な Playwright スクリプトで実施する（リポジトリには含めない）。
  起動は `python tools/serve.py`、`http://127.0.0.1:8123/main.html` に対して
  `piperSession.phonemize()` と ID 化結果を上記期待値と突き合わせる。
- 再生停止・音声エラー時は `setTtsStatus('')` で状態表示もクリアする。
- UI 文言は「オフライン」ではなく「API不要」に統一する。実行時は `vendor/` の
  同梱アセットを優先し、無い場合のみ CDN へフォールバックする。
- CDN フォールバックの主要スクリプトには SRI（`CDN_SRI`）を付ける。ハッシュは
  `vendor/` の SHA-256 と同じバイト列なので、`tools/fetch-assets.py` の更新時に
  必ず `CDN_SRI` も更新する。同スクリプトは `CDN_SRI` と `PIPER_ASSET_SRI` の
  キー集合と `main.html` 内の全 `sha256-*` リテラルまで照合し、古い/余分な
  ハッシュを検出する。さらに `resolveAsset()` の全呼び出しサイトを解析し、
   CDN URL が `CDN_SRI` に無ければビルド時にも失敗させる（実行時は例外）。
   `PIPER_ASSET_SRI` で別途検証する音声モデルだけ `{ requireSri: false }` を
   明示する。二次アセット配列（`TESSERACT_LOCAL_ASSETS` /
   `ORT_LOCAL_ASSETS`）も MANIFEST と完全一致するよう照合する。Git リポジトリでは `vendor/` の全ファイルが追跡済みかも
  確認する。`worker.min.js` / `core/` / `lang/` / ORT の `.wasm` / `.mjs` は
  ライブラリ内部で読み込まれ SRI を付けられないため、主要スクリプトが CDN
  フォールバックしても**常にローカル同梱のパスを指定する**。存在確認は
  `requireLocalAssets()` で行い、欠落時は未検証コードを実行せずエラーにする
  （fail-closed）。`tesseractOptions` と `ort.env.wasm.wasmPaths` は
  `*.local` の値で分岐させず、常に `vendor/` を指すこと。
- 音声モデルだけが欠けた場合の Hugging Face フォールバックも未検証のまま
  実行しない。`PIPER_ASSET_SRI`（同梱 model / config の SHA-256）で
  `cachedFetch()` のダウンロードを検証し、不一致ならキャッシュに保存せず
  ブラウザ音声へフォールバックする。キャッシュキーには SRI を含め、
  起動時に旧 `sarutahico-piper-v*` キャッシュを削除する（`v3` 以降）。
  同梱ファイルは `tools/fetch-assets.py` が検証するため、ローカル読み込みでは
  毎回のハッシュ計算は行わない。
- `vendor/` が揃っていれば外部通信ゼロで OCR / Piper が動くことを
  Playwright で確認済み（`external: []`）。
- Tesseract.js の言語データは既定の `4.0.0_best_int` を同梱する。`4.0.0` では
  「中」を「十」と誤認識したため置換した。
- ONNX Runtime Web 1.22 の `.mjs` は MIME が `text/javascript` で必要。
  `python -m http.server` では `text/plain` になるため `tools/serve.py` を使う。
- ライセンス不明の huayan 音声は削除済み。同梱アセットのライセンスは
  `THIRD_PARTY_NOTICES.md` に集約する。
- axe-core で WCAG 2.1 AA を検証済み（Chromium / Firefox とも `violations: []`,
  `incomplete: []`）。背景はグラデーションをやめ単色にし、`--purple` は `#75608F`
  以上に暗くして `#fcfcfc` に対して 4.5:1 を確保する。`--red` / `--gold` / `--green` は
  白文字で 4.5:1 以上になる暗めの色を維持する。範囲入力には `aria-label` を付ける。
- 再生状態の競合対策: `playbackToken` と `activeUtterance` を用い、再生中に別ボタンを
  押したら旧音声を停止してから開始する。Audio の `onended` / `onerror` は
  `activeAudio === audio` を確認してから状態を変更する。準備中のステータス表示は
  `activeButton` と選択音声で判定し、停止後の古い進捗表示が残らないようにする。
- pinyin-pro は同期変換のためタイムアウト不要。再生中に別音声へ切り替えた場合は
  `playbackToken` で古い生成結果を破棄する。
- ブラウザ音声の `cancel()` で発火する `canceled` / `interrupted` エラーは
  「再生に失敗しました」と表示しない。

## 編集時の注意
- 2026-11-28 に Git 管理を開始し、private リポジトリ
  `kikansha-Tomasu/sarutahico-kanji-researcher` へ push 済み（初期コミット `1f6bb20`）。
- 大きな変更前に `backups/` へコピーを残す運用は継続する。
- 変更後は必ず `<script>` を抽出して `node --check` を実行する。
- 外部 API 呼び出しは API モード時のみ。API不要モードでは行わない。
- Piper モデルの初回ダウンロードは大きいため、進捗表示とキャッシュを必ず設ける。
  リモート取得は完全性検証後にのみキャッシュする（キャッシュキーに SRI を含む）。

## 2026-11-28 追加修正の知見
- キーボード描画は progressive enhancement。`role="application"` のキャンバスに
  フォーカスすると可視カーソルを表示し、矢印（Shift で 4 倍）/ Space・Enter /
  Home / Esc / Ctrl+Z を描画 primitive へ接続する。支援技術向けの操作説明と
  `aria-live="polite"` の状態を `.visually-hidden` で併設し、pointer と同じ
  `drawLine()` / undo スタックを再利用する。blur 時は描画を終了させる。
- 解析競合は `analysisGeneration` と `cancelAnalysis()` で制御する。モード切替、
  キャンバス初期化、undo、pointer/keyboard 描画、画像選択、手動検索で実行中解析を
  破棄し、古い generation の結果・finally 処理を捨てる。空キャンバスの早期 return は
  generation を進めない（polite 状態が「完了」と誤報しないようにするため）。
  focus 復元は generation が同じで、かつ利用者が別コントロールへ移動していない
  場合だけ行う。成否は `completed` フラグで分け、失敗時は「解析に失敗しました」と
  通知する。
- pointer と keyboard のストロークは同時に進行させない。`startDrawing()` の前に
  `setKeyPen(false)` を呼ばないと、Esc が pointer 側の undo 状態を取り消し、
  keyboard 側の undo スタックが残る。
- メッセージは `lastMessageText` に正規の文言を保持する。`showMessage()` の再通知
  では DOM を一時的に空にするが、他コードが `messageBox.textContent` を読むと
  空文字を拾うため、そこでは `lastMessageText` を使う。非表示時は `visibility:hidden`
  とし、`textContent` も消す（opacity だけだと a11y tree に古い alert が残る）。
- API URL は `http:` / `https:` かつ `127.0.0.1` / `localhost` / `::1` のみ許可し、
  embedded credentials を拒否する。2 箇所の fetch は `AbortController` +
  15 秒タイムアウト（`API_TIMEOUT_MS`）を付け、レスポンス本体の消費が終わるまで
  外側の `finally` でタイマーを維持する（ヘッダ到達時に解除するとボディ読み取りが
  無期限にハングする）。
- `tools/serve.py` は path confinement に加え allowlist を適用する
  （`vendor/` / `examples/` / `main.html` / `sarutahico_logo.png` のみ）。
  `--bind 0.0.0.0` でも `.git` / `backups` / `tools` / ドキュメントを配信しない。
  古いサーバープロセスが残っていると修正が見えないため、 curl 検証前に
  プロセスを確認して再起動する。
- pinyin-pro は `。 ` や `！！` のような連続記号を 1 トークンにまとめることがある。
  `Array.from()` で 1 文字ずつに分割し、既知シンボルだけを順に保持する。
- Piper は文末記号（`。？！….`）で phoneme group を切り、各 group に
  BOS/EOS を設定して `session.run()` を実行し、PCM を連結する。旧方式の
  1 回推論では複数文の句間が学習時と異なった。音素グループが空白だけの
  場合は推論しない。上流 `stream_to_sentences()` は連続する文末記号を
  1 つの境界として扱うため、`！！！` のような連続記号で即座に分割すると
  BOS/EOS/pad が重複して余分な推論と不正な ID 列になる。連続 run の
  末尾（次の非文末音素の直前）で分割する。
- `cachedFetch()` は integrity 付き remote ダウンロードのみキャッシュする。
  ローカル同梱アセットはビルド時に検証済みで、キャッシュすると更新後に古い
  バイト列が残るためキャッシュしない（`PIPER_LOCAL_CACHE_VERSION` は削除）。
- `resolveAsset()` はローカル同梱の主要スクリプトにも `CDN_SRI` のハッシュを
  返し、`loadScript()` が SRI 属性を付ける。同梱ファイルは CDN 版とバイト列が
  同じなので、追加ダウンロードなしで実行時の改ざんを検出できる。音声モデルは
  HF フォールバック用の `PIPER_ASSET_SRI` を別途使うため対象外。

## 2026-11-28 残存レビュー対応の知見
- OCR の初回初期化は `tesseractInitPromise` で in-flight を共有する。
  `cancelAnalysis()` は `createWorker()` を中断できないため、キャンセル直後の
  再解析が 2 個目の worker を作らないようにする。logger は進捗バーが表示中
  だけ更新する。OCR の `catch` も generation を確認し、キャンセル後の古い
  失敗通知で「解析をキャンセルしました」を上書きしない。
- pointer 描画中の Esc は `undo()` で現在の線を取り消す。Ctrl+Z も `undo()`
  内で `drawing = false` にし、保存済み状態を pop した後に古い座標から
  描画が再開しないようにする。
- 手動入力の Enter は `isComposing` / `keyCode === 229` を無視する。IME の
  確定キーで未確定文字を検索しないため。
- 通知は `messageBox`（`aria-hidden`）と `messageLive`（`aria-live`）に分ける。
  `role="alert"` と `aria-live` の重複を避け、同一文言の再通知でも可視側を
  一瞬空にせずスクリーンリーダーへ再アナウンスする。正文は `lastMessageText`
  に残す。
- リモート Piper 取得は `PIPER_FETCH_TIMEOUT_MS`（60 秒）と
  `piperFetchControllers` で締め切る。`stopSpeaking()` が AbortController を
  abort し、`cachedFetch()` は cache hit / verify / stream の各待機後も
  signal を確認する。停止操作で準備中の状態が残らないようにする。
  同じタスク内で Stop→別再生すると aborted promise を `piperLoading` から
  再利用して誤フォールバックするため、`stopSpeaking()` で `piperLoading` も
  同期的に null にする。
- Piper 失敗時のブラウザ音声切替は `fallbackToBrowser()` に一本化し、その再生
  のみブラウザ音声へ切り替えて完了後に元の音声へ戻す（ユーザーが別音声を
  選んでいた場合は尊重する）。`fallbackVoiceRestore` に保存し、通常終了だけで
  なく停止・別再生の `stopSpeaking()` でも復元する。完了コールバックは
  `playbackToken` が一致する場合だけ呼ばれるため、停止後の二重復元は起きない。
  `audio.onerror` が先にフォールバックを開始し、`await audio.play()` の reject は
  `audioErrorHandled` で抑止するため、同じ再生で二重に通知・切替しない。
  通常終了時は復元後に `setTtsStatus('')` し、再生終了後のステータス残留を防ぐ。
- 声調の無い `nü` / `lüe` のような入力はシンボル分割時に `ü` → `v` へ正規化
  する。通常の声調付きピンインは従来どおり上流 g2pW 準拠。
- API エラー文言には CORS 確認を追加する。サーバーが起動していても preflight
  が拒否されるケースがあるため。
- `tools/serve.py` は CSP ヘッダーを付与する。単一 HTML の inline script と
  Tesseract/Piper の blob URL を許可するため `'unsafe-inline'` / `blob:` が
  必要。SRI 付き CDN フォールバックは `script-src` の対象なので、
  `https://cdn.jsdelivr.net` も明示的に許可する（`connect-src` だけでは
  読み込み前にブロックされる）。`connect-src` は self・`http:`・`https:` の
  scheme source を使う。CSP の host grammar は IPv6 literal を表現できず、
  `http://[::1]:*` は Chromium で無効な source として警告されるため使わない。
  loopback 制限はアプリ側の `getApiUrl()` が担う。

## GitHub Pages 対応の知見
- ルートに空の `.nojekyll` を置き、Jekyll 変換を無効化する。`main.html` に
  Liquid 記法は無いが、Pages 側の変換に依存しないようにするため。
- `index.html` は `main.html` への<meta refresh>とリンクだけを持つリダイレクト
  ページで、アプリ本体は引き続き `main.html` 一枚だけ。プロジェクトサイトの
  `https://<owner>.github.io/<repo>/` でも、ユーザーサイトのルートでも相対
  リダイレクトで開ける。開発サーバーの allowlist にも `index.html` を追加し、
  `/` も許可して `index.html` を配信する（ディレクトリ一覧は 404 のまま）。
- `main.html` のアセット参照はすべて相対、`new URL('vendor/...', location.href)`
  も現在の document URL 基準なのでリポジトリ名のサブパスでも解決する。
  `<base>` を追加すると SRI/二次アセットの基準が変わるため追加しない。
- Pages の MIME は mime-db 由来で、`.mjs` は `text/javascript`、`.wasm` は
  `application/wasm`、`.gz` は `application/gzip`。`tools/serve.py` の
  MIME 上書きや CSP・allowlist は Pages には反映されない。CI やカスタム
  ヘッダーを前提にせず、通常の branch 公開（main / ルート）で動く構成にする。
- GitHub Free では public リポジトリからのみ Pages を公開できる。private からの
  公開には Pro / Team / Enterprise 等が必要（このリポジトリは public）。
- Pages サイト自体は公開されるため、`backups/` や `tools/`、`AGENTS.md` を含む
  リポジトリ全体が配信対象になる点に注意する。API モードは loopback 制限の
  ままなので、Pages 版は API不要モードで使う。
- Pages の有効化は本来 GitHub 側の設定操作であり、push だけでは公開されない。
  このリポジトリでは API で作成済み（`POST /pages`、`build_type=legacy`、
  branch `main`、path `/`）。公開 URL は
  `https://kikansha-tomasu.github.io/sarutahico-kanji-researcher/` である。
  新規作成は `POST /pages`、既存設定の更新は `PUT /pages` を使う。未作成の
  サイトへ `PUT` すると 404 になる。
- 実 Pages の live 検証済み。ルートは `main.html` へリダイレクトし、
  `.mjs` / `.wasm` / `.onnx` / `.gz` を含む全 `vendor/` アセットが 200 で、
  MIME は mime-db 由来の値。`external: []`、`badResponses: []`、`errors: []`、
  OCR `中` → `zhōng`、Piper 音素生成と SRI 付与を確認した。
  CDN / Hugging Face の実レスポンスも SRI・CORS・完全性が一致する。
- 実 Pages のクロスブラウザ E2E は Edge（Chromium 系）/ Firefox / WebKit で成功。
  Firefox / WebKit でもルート リダイレクト、OCR `中` → `zhōng`、音素生成、
  `external` / `badResponses` / `errors` が空であることを確認した。
  実 Pages の axe-core も Firefox / WebKit で `violations: []`、
  `incomplete: []`。WebKit ヘッドレスには `speechSynthesis` が無いため
  ブラウザ音声フォールバックは未検証のまま。

## 2026-11-28 第2次残存対応の知見
- Pages は branch-root なので `backups/` / `examples/` も公開される。旧 HTML を
  `.html.txt` へリネームし、実行可能なアプリとして配信されないようにした。
  参考デモも同様に `.txt` 化する。ロールバック時はローカルで拡張子を戻す。
- 結果の漢字・ピンイン・意味・例文と手動入力には `lang="zh-CN"` を設定し、
  スクリーンリーダーが中国語として読み上げるようにした。結果要約は
  `#resultLive`（`aria-live="polite"`）で通知し、画面上の通知は通常 `polite`、
  エラー時のみ `assertive` に切り替える（文言は `lastMessageText` に残す）。
- `@media (prefers-reduced-motion: reduce)` でトランジションとアニメーションを
  無効化する。検証では `prefers-reduced-motion` のエミュレーションで確認した。
- API URL の検証失敗は `aria-invalid` と `#apiUrlError` のフィールドエラーで
  表示する。`aria-describedby` にヘルプとエラーを両方含める。
- 解析中にモード切替などでキャンセルすると `analysisController.abort()` で
  実行中の fetch も中断する。fetch の controller は `createAnalysisFetchController()`
  で generation と紐付け、古い generation の catch/finally は捨てる。
- Tesseract.js の `setParameters()` / `recognize()` には `ocrJobCounter` の
  ID を渡し、`ocrQueue` で 1 ジョブずつ直列化する。進捗通知はスロットルし、
  cancel 後の古い job の進捗で上書きしない。
- `getPiperSession()` は `requestToken = playbackToken` を持ち、準備完了時に
  古い token なら `session.release()` して `Superseded Piper preparation` で
  失敗させる。古い準備の完了が audio 要素を作ったり、ブラウザ音声へ
  フォールバックしたりしないようにする。
- pointer 描画中にキーボード描画を開始するときは `setKeyPen(true)` が
  `stopDrawing()` を呼び、両方の undo スタックが食い違わないようにする。
- `tools/fetch-assets.py` は `loadScript()` / `resolveAsset()` の通常呼び出し
  も走査して SRI を確認する。`{ requireSri: false }` は音声モデルだけに
  限定し、ダウンロード時は `Content-Length` と実書き込み bytes が期待値を
  超えたら即失敗、最終サイズも常に一致を要求する。
- 独立レビューで見つかった低優先度の問題も修正した。例文は「中国語 / 日本語」
  なので `setExampleText()` で textContent を変えずに両方を `<span lang>` へ分け、
  日本語側は `lang="ja"` にする。OCR 初期化の `setProgress(100, false)` は
  進捗バーの表示は維持しつつ polite 状態へは通知しない（OCR 後の 90% が
  スロットルで捨てられないようにするため）。`showMessage()` は `aria-live`
  を切り替える前に live ノードを空にし、`clearResult()` は `#resultLive` の
  トークンを進めて古い要約を a11y tree から消す。
- 検証済み: 残存 round2 ブラウザテスト `RC=0`（17 チェックすべて OK:
  `lang`、二言語例文、結果要約とクリア、polite/assertive 切替、100% 通知抑制、
  reduced motion、フィールドエラー、fetch abort、OCR ID 直列化、古い Piper
  セッションの release、外部通信なし）、axe-core `violations: []` /
  `incomplete: []`、RBNF 8,178 ケース + ギャップ 86 ケース `fails 0`、
  数値ファズ 20,000 ケース `FAILURES 0`。

## 検証コマンド（Windows bash）
```bash
cd "C:\Users\ryosk\OneDrive\ドキュメント\App_CN_character_researcher"
node -e "const fs=require('fs');const c=fs.readFileSync('main.html','utf-8');const s=c.split('<script>')[1].split('</script>')[0];fs.writeFileSync('C:/Users/ryosk/AppData/Local/Temp/opencode/check.js',s)"
node --check C:/Users/ryosk/AppData/Local/Temp/opencode/check.js
```

RBNF 照合の一時スクリプトは `unicode-rbnf` を別ディレクトリに展開して使うため、
`PYTHONPATH=C:/Users/ryosk/AppData/Local/Temp/opencode/unicode-rbnf` と
`PYTHONIOENCODING=utf-8` を付ける。`review_cases.json` を共有する
`review_diff_fixed.py` と `review_gaps.py` は並列実行せず、逐次実行する。

## 2026-11-28 UX・辞書拡充・描画・OCR 改善の知見
- 内蔵辞書 `KANJI_DICT` を 367 → 620 一意キーへ拡充（HSK 基本漢字の大幅追加）し、既存エントリの不自然な訳・例文（`高`/`低`/`先`/`质`/`装`/`丧`/`乐`）を修正した。
- 辞書未登録の漢字でも同梱 `vendor/pinyin/pinyin-pro.js` をオンデマンド読み込み（`ensurePinyinPro()`、SRI 検証付き・外部通信ゼロ）して声調付きピンインを自動推定・表示する。表示時は `setPinyinText()` でピンイン（`lang="zh-CN"`）と `（自動推定）`（`lang="ja"`）を分割する。
- 手書き描画: `startDrawing()` で単一点を描画して「丶」などのタップ筆画を反映し、右クリック・マルチタッチ副ポインタを除外する。消しゴムは `destination-out` ではなく `source-over` + `#ffffff` で塗り、PNG 出力に透過ピクセル（VLM/OCR での黒化原因）を残さない。
- 画像入力: `loadImageFile()` に統合し、`imageLoadToken` で非同期上書き競合を防止、ドラッグ＆ドロップと `Ctrl+V` 貼り付け（テキスト入力欄のテキスト貼り付けを保護）に対応した。サイズ 0 画像（SVG 等）での `NaN` 描画も防止する。
- OCR 前処理: `preprocessCanvas()` で Otsu 二値化後にインク領域のバウンディングボックスを検出し、最大拡大率 4 倍の上限付きで白余白を付けて中央配置・正規化する。
- UI/a11y: `manualKanjiInput` の `maxlength` を 16 にして IME 変換を妨げないようにし、先頭漢字を抽出する。API 連携モード時の手動検索は API 連携で詳細生成（ローディング・ボタン無効化・キャンセル連動）。結果コピーボタンと最近の検索履歴チップ（`44×44px`、ボタンに `lang="zh-CN"` を付けず内側 `<span aria-hidden="true">` で分離）を追加。通知バナーは通常/エラーで色分けし、`Escape` キーとフォーカス可能な閉じるボタン（`#messageCloseBtn`）でキーボードからも閉じられるようにした。
- `tools/serve.py`: `ThreadingHTTPServer` へ移行し、並列アセット配信と `allow_reuse_address` による再起動安定性を改善した。
- A類残存対応: 履歴は CJK 漢字のみを記録し、API 連携モードで未登録キャッシュの履歴チップを押した場合は API 検索を再実行する。未登録漢字の初回ピンイン自動推定時は `enrichMissingPinyin()` の `finally` で 1 回だけ `announceResultSummary()` を呼び、二重読み上げを防止する。`preprocessCanvas()` は全面単色（`max === min`）時に Otsu 黒ベタ化をスキップする。`tools/serve.py` は `BoundedThreadingHTTPServer`（同時 32 スレッド上限・`daemon_threads = True`）にした。Chromium の Playwright E2E＋axe-core WCAG 2.1 AA（初期・履歴＆通常バナー・エラーバナーの 3 状態すべて `violations: []`, `incomplete: []`、外部通信 0）を確認済み。
- 追加強化（繁体字・多音字・meta CSP・B類自動検証）: `TRAD_TO_SIMP` による主要繁体字→簡体字フォールバックと主要多音字（`长`/`好`/`教`/`乐`/`少`/`为`/`中`/`重`/`觉`/`得`/`发`/`行`/`还`/`便`/`干`）の複数読み併記を追加。`main.html` に `<meta http-equiv="Content-Security-Policy">` を追加し、GitHub Pages 上でも CSP を有効化（警告ゼロ確認済み）。ローカル OpenAI 互換モック API（CORS + preflight）で API 連携モードの実通信・URL 検証・未登録履歴再検索、モバイルビューポート（`390×844`・タッチ描画・axe-core 0 違反）、Piper 実推論 WAV 音響メトリクス（`22050Hz`, `1.37s`, `peak 0.6958`, `rms 0.1157`, `nonFinite 0`）をすべて検証済み。GitHub Pages branch-root 配信で Git LFS 移行するとポインタ配信でモデルが壊れるため、63MB モデルは非 LFS 維持とする。
