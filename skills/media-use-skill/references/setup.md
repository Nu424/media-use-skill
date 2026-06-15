# セットアップ

このスキルは **ffmpeg** と **aitool-iroiro** の2つに依存する。

## 1. ffmpeg / ffplay（ローカルのキャプチャと再生）

`media.py` が `ffmpeg`（キャプチャ）と `ffplay`（再生）を呼び出す。通常の ffmpeg を入れれば両方そろう。

| OS | インストール |
|---|---|
| Windows | `winget install Gyan.FFmpeg`（または https://ffmpeg.org からダウンロード） |
| macOS | `brew install ffmpeg` |
| Linux (Debian/Ubuntu) | `sudo apt install ffmpeg` |

確認：`ffmpeg -version` と `ffplay -version` が通ればOK。

## 2. aitool-iroiro（文字起こし / 音声合成 / 画像認識）

リポジトリ: https://github.com/Nu424/aitool-iroiro

```bash
uv tool install git+https://github.com/Nu424/aitool-iroiro.git
# 導入せず一度だけ実行する場合：
# uvx --from git+https://github.com/Nu424/aitool-iroiro.git aitool --help
```

確認：`aitool --help` が通ればOK。

### API キー

`aitool` はキーを次の優先順で解決する：`--api-key` → カレントの `.env` → `~/.env.global` → 環境変数。

使用モデルに応じて以下を設定する：

```
OPENROUTER_API_KEY=sk-or-...
GEMINI_API_KEY=...
```

モデルを変えたい場合は環境変数で上書きできる（任意）：

| 環境変数 | 用途 | 既定 |
|---|---|---|
| `AITOOL_STT_MODEL` | 文字起こし | — |
| `AITOOL_TTS_MODEL` | 音声合成 | `google/gemini-3.1-flash-tts-preview` |
| `AITOOL_IMAGE_RECOGNITION_MODEL` | 画像認識 | `google/gemini-3-flash-preview` |

## 3. OS の権限

実行するターミナル／アプリに、カメラ・マイク・画面収録のアクセス許可が必要。

- **Windows**: 設定 → プライバシーとセキュリティ → カメラ／マイク
- **macOS**: システム設定 → プライバシーとセキュリティ → カメラ／マイク／画面収録（ターミナルアプリを追加）
- **Linux**: ユーザーが `/dev/video*` を読め、オーディオバックエンドにアクセスできること
