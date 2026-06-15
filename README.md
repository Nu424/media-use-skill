# media-use-skill

AI エージェントに、ローカルマシンの **カメラ・マイク・スピーカー・画面** を使わせる Agent Skill です。
写真を撮る、音声を録って文字起こしする、スクリーンショットを撮る、音声で読み上げて返答する、といった「目・耳・口」をエージェントに与えます。

キャプチャはローカルの `ffmpeg`、文字起こし・音声合成・詳細な画像認識は [aitool-iroiro](https://github.com/Nu424/aitool-iroiro) に委譲する構成です。

## インストール

```bash
npx skills add Nu424/media-use-skill
```

これでスキルがエージェントの skills ディレクトリに追加されます。あわせて以下の前提ツールが必要です（詳細は [`references/setup.md`](references/setup.md)）。

- **ffmpeg / ffplay** … キャプチャと再生に使用（`winget install Gyan.FFmpeg` / `brew install ffmpeg` / `apt install ffmpeg`）
- **aitool-iroiro** … 文字起こし・音声合成・画像認識（`uv tool install git+https://github.com/Nu424/aitool-iroiro.git`）
- **API キー** … `OPENROUTER_API_KEY` / `GEMINI_API_KEY`

## できること

| やりたいこと | コマンド | 出力 → 使い方 |
|---|---|---|
| 写真を撮る | `media.py photo` | `.jpg` → エージェントが `Read` |
| 動画を撮る | `media.py video` | `.mp4` → フレーム抽出して `Read` |
| 画面を撮る | `media.py screen` | `.png` / `.mp4` → `Read` |
| 音声を録る | `media.py audio` | `.wav` → `aitool transcribe` で文字起こし |
| 音声で返答 | `aitool tts` | `.mp3` → `media.py play` で再生 |
| 難しい画像解析 | `aitool recognize-image` | Google モデルが OCR・表・図などを解析 |

**デバイス指定は不要**です。`--device` を省略すると、最初のカメラ／マイク／主画面を自動選択します。

## 使い方

```bash
# 写真（既定カメラ）→ 撮影後に Read で確認
python scripts/media.py photo --out shot.jpg

# 音声を15秒録音 → 文字起こし
python scripts/media.py audio --seconds 15 --out memo.wav
aitool transcribe --audio memo.wav

# 音声で読み上げ（TTS → スピーカー）
aitool tts --text "準備ができました" --output reply.mp3
python scripts/media.py play reply.mp3

# 画面キャプチャ（スクショ / 10秒録画）
python scripts/media.py screen
python scripts/media.py screen --seconds 10

# 細かい文字や表など、精度が要るときは Google モデルに委譲
aitool recognize-image --text "この表をMarkdownにして" --image shot.jpg

# デバイスが複数あるとき一覧 → --device で指定
python scripts/media.py list
```

> uv が既定の環境では `python` の代わりに `uv run python scripts/media.py ...` を使ってください。

## 処理のポイント・流れ

**1. 役割を 2 つに分離**

- `scripts/media.py` … ローカル機器の I/O **のみ**（`ffmpeg`/`ffplay`）。AI 処理は持たない。
- `aitool`（aitool-iroiro）… 文字起こし・音声合成・画像認識などの **AI 処理**。

これにより「機器を叩く部分」と「賢く処理する部分」が疎結合になり、AI 側のモデルを差し替えても機器制御は変わりません。

**2. 大原則：エージェントはライブ映像・音声を直接扱えない**

すべて **キャプチャ → ファイル化 → 確認** の流れで処理します。

- 画像・画面 → ファイルを `Read` で読む
- 音声 → `aitool transcribe` でテキスト化してから読む
- 読み上げ → `aitool tts` で音声ファイル化 → `media.py play` で再生

**3. クロスプラットフォーム**

`media.py` が OS を判定し、ffmpeg の入力方式を切り替えます（Windows: dshow / macOS: avfoundation / Linux: v4l2・alsa）。デバイス名・インデックスの差異はスクリプト側で吸収します。

**4. 画像認識はモデル差を前提に委譲**

エージェント自身の画像理解力はモデルにより差があり、画像を扱えないモデルもあります。OCR・表・図・手書きなど精度が要る場面では、画像が得意な Google 系モデル（`aitool recognize-image`、既定 `google/gemini-3-flash-preview`）に解析を任せます。

## 安全・プライバシー

- 録音・撮影の前に、何をどのくらい記録するかをユーザーに伝えます。
- 人物や私的空間の撮影・録音はセンシティブです。同意を前提にしてください。
- 録画時間は短く区切り、無期限の録画は行いません。
- 作成したファイルのパスを伝え、不要なら削除します。
