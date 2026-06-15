# トラブルシューティング

症状から探して対処する。

## デバイスが一覧に出ない（`media.py list` が空）

- カメラ／マイクが未接続、または別アプリが排他ロックしている。
- Windows: デバイスマネージャーで認識・有効化されているか確認。
- OS の権限でブロックされている可能性 → [`setup.md`](setup.md) の権限を確認。

## ffmpeg が失敗する（"Could not run graph" / "I/O error" / device busy）

ほぼ **別アプリがデバイスを使用中**（Teams / Zoom / Slack ハドル / カメラアプリ / OBS）。閉じて再試行する。

## 写真が真っ黒・暗すぎる

露出調整の前に撮れてしまった状態。ウォームアップフレーム数を増やす：

```bash
python scripts/media.py photo --warmup 20
```

## デバイス名にスペースや日本語が含まれる

`media.py list` に出た文字列を **そのまま引用符で囲んで** 渡す（Windows の dshow は完全一致が必須）：

```bash
python scripts/media.py audio --device "マイク配列 (Realtek Audio)"
```

## macOS で画面キャプチャやインデックスがずれる

avfoundation のデバイスインデックスはマシンごとに異なる。`media.py list` で確認し、正しいインデックス（コロンの前）を渡す。
画面は一覧上で別の「ビデオデバイス」として出るため、`media.py screen` の既定値 `1` と違うことがある。

## `aitool: command not found`

未導入か PATH にない → [`setup.md`](setup.md)。導入せず使うなら：

```bash
uvx --from git+https://github.com/Nu424/aitool-iroiro.git aitool transcribe --audio memo.wav
```

## `aitool` が認証エラー（401）

`OPENROUTER_API_KEY` / `GEMINI_API_KEY` が未設定または無効 → [`setup.md`](setup.md) の API キーを確認。

## `media.py play` で音が出ない

- `ffplay -version` が通るか確認。
- システムの出力デバイス／音量を確認。
- `aitool tts` が失敗してファイルが空の可能性 → 中身を先に確認する。
