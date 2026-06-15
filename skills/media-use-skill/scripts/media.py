#!/usr/bin/env python3
"""media.py - AI エージェント向けローカルメディアデバイス I/O（クロスプラットフォーム ffmpeg ラッパー）。

このスクリプトは ffmpeg/ffplay 経由のローカルハードウェア I/O のみを扱う：
  list  | photo | video | audio | screen | screen-record | play

AI 処理（文字起こし / TTS / 画像認識）は意図的にここには含めない。
それらは `aitool` CLI（aitool-iroiro）に委譲する。SKILL.md を参照。

デバイス ID はどこでも省略可能。省略時はデフォルトデバイスを使用
（列挙された最初のカメラ／マイク、または OS のデフォルト画面）。
"""

import argparse
import datetime as _dt
import platform
import re
import shutil
import subprocess
import sys

SYS = platform.system()  # 'Windows' | 'Darwin' | 'Linux'


# --------------------------------------------------------------------------- #
# ヘルパー
# --------------------------------------------------------------------------- #
def _die(msg: str, code: int = 1):
    print(f"[media.py] ERROR: {msg}", file=sys.stderr)
    sys.exit(code)


def _need(binary: str):
    if shutil.which(binary) is None:
        _die(
            f"`{binary}` が PATH に見つかりません。ffmpeg をインストールしてください "
            f"(https://ffmpeg.org/download.html)。ffmpeg と ffplay が含まれます。"
        )


def _ts(prefix: str, ext: str) -> str:
    return f"{prefix}_{_dt.datetime.now():%Y%m%d_%H%M%S}.{ext}"


def _run(cmd: list, capture_stderr: bool = False) -> str:
    """ffmpeg を実行する。

    capture_stderr=False（既定・キャプチャ系）:
      - 成功時: 終了コード 0。stderr はほぼ空（-loglevel error のため）。
        成果物はコマンド末尾の出力ファイルパスに書き込まれる。
      - 失敗時: 終了コード非 0 → stderr を表示して終了。

    capture_stderr=True（デバイス列挙専用）:
      - dummy 入力のため ffmpeg は常に終了コード非 0 だが、デバイス名は stderr に
        載るので returncode は見ない。パース対象の stderr 文字列を返す。
    """
    proc = subprocess.run(
        cmd,
        stdout=subprocess.DEVNULL if not capture_stderr else subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if capture_stderr:
        return proc.stderr or ""
    if proc.returncode != 0:
        _die(
            "ffmpeg が失敗しました。よくある原因：\n"
            "  - デバイスが別アプリ（Teams/Zoom/カメラアプリ）で使用中\n"
            "  - デバイス名/ID が間違っている（`python media.py list` を実行）\n"
            "  - カメラ/マイク/画面録画の OS 権限がない\n\n"
            f"コマンド: {' '.join(cmd)}\n\n"
            f"ffmpeg の出力:\n{proc.stderr}"
        )
    return proc.stderr or ""


# --------------------------------------------------------------------------- #
# デバイス列挙
# --------------------------------------------------------------------------- #
def list_devices() -> dict:
    """{'video': [...], 'audio': [...]} を返す。--device に使えるデバイス識別子の一覧。"""
    _need("ffmpeg")
    if SYS == "Windows":
        return _list_windows()
    if SYS == "Darwin":
        return _list_macos()
    return _list_linux()


def _list_windows() -> dict:
    """DirectShow デバイス一覧を stderr からパースする。

    想定 stderr（新しい ffmpeg・インラインタグ付き）::

        [dshow @ ...] "Iriun Webcam" (video)
        [dshow @ ...]   Alternative name "@device_pnp_\\?\\root#camera#..."
        [dshow @ ...] "OBS Virtual Camera" (none)
        [dshow @ ...] "マイク (Iriun Webcam)" (audio)
        [dshow @ ...]   Alternative name "@device_cm_..."
        Error opening input file dummy.

    想定 stderr（古い ffmpeg・セクションヘッダー付き）::

        [dshow @ ...] DirectShow video devices
        [dshow @ ...]  "Integrated Camera"
        [dshow @ ...] DirectShow audio devices
        [dshow @ ...]  "Microphone Array (Realtek Audio)"
        Error opening input file dummy.

    パース方針:
      - "Alternative name" 行はデバイス ID ではなく内部パスなのでスキップ。
      - 引用符内の文字列が -i video= / audio= に渡す表示名。
      - (video)/(audio)/(none) タグがあればそれで分類；なければ直前の
        "video devices" / "audio devices" セクションで分類。
      - (none) は映像にも音声にも使えない仮想デバイス（例: OBS Virtual Camera）。
    """
    out = _run(
        ["ffmpeg", "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"],
        capture_stderr=True,
    )
    video, audio, section = [], [], None
    # ---出力を行ごとに確認していく
    for line in out.splitlines():
        low = line.lower()
        # ---デバイスのセクションの判別
        if "video devices" in low:
            section = "video"
            continue
        if "audio devices" in low:
            section = "audio"
            continue
        if "alternative name" in low:
            continue
        # ---デバイス名の抽出(""で囲まれた部分を抽出)
        m = re.search(r'"([^"]+)"', line)
        if not m:
            continue
        name = m.group(1)
        # 新しい ffmpeg は各デバイスにインラインタグを付ける: (video) / (audio) / (none)。
        # 古い ffmpeg にはタグがなく、上記のセクションヘッダーに依存する。
        if "(video)" in low:
            video.append(name)
        elif "(audio)" in low:
            audio.append(name)
        elif "(none)" in low:
            continue  # 例: カメラでもマイクでもない仮想カメラ
        elif section == "video":
            video.append(name)
        elif section == "audio":
            audio.append(name)
    return {"video": video, "audio": audio}


def _list_macos() -> dict:
    """AVFoundation デバイス一覧を stderr からパースする。

    想定 stderr::

        [AVFoundation indev @ ...] AVFoundation video devices:
        [AVFoundation indev @ ...] [0] FaceTime HD Camera
        [AVFoundation indev @ ...] [1] Capture screen 0
        [AVFoundation indev @ ...] AVFoundation audio devices:
        [AVFoundation indev @ ...] [0] MacBook Pro Microphone
        [AVFoundation indev @ ...] [1] External Microphone
        [in#0 @ ...] Error opening input: ...

    パース方針:
      - "[N] 名前" 行からインデックスと表示名を取り、``"N:名前"`` 形式で保持。
      - ffmpeg への入力にはインデックスのみ渡す（_av_index）。
      - 直前の "video devices" / "audio devices" 見出しで video / audio を振り分け。
    """
    out = _run(
        ["ffmpeg", "-hide_banner", "-f", "avfoundation", "-list_devices", "true", "-i", ""],
        capture_stderr=True,
    )
    video, audio, section = [], [], None
    for line in out.splitlines():
        low = line.lower()
        if "video devices" in low:
            section = "video"
            continue
        if "audio devices" in low:
            section = "audio"
            continue
        m = re.search(r"\[(\d+)\]\s+(.+)$", line)
        if m:
            entry = f"{m.group(1)}:{m.group(2).strip()}"  # "index:name"
            (video if section == "video" else audio).append(entry)
    return {"video": video, "audio": audio}


def _list_linux() -> dict:
    """Linux デバイス一覧。ffmpeg ではなく OS 経由で列挙する。

    video: /dev/video0, /dev/video1, ... （v4l2 入力にそのまま渡すパス）

    audio: arecord -l の stdout をパース（ffmpeg 非使用）::

        **** List of CAPTURE Hardware Devices ****
        card 1: PCH [HDA Intel PCH], device 0: ALC892 Analog [ALC892 Analog]
          Subdevices: 1/1
          Subdevice #0: subdevice #0

    パース方針:
      - ``card N:... device M:`` から ``hw:N,M`` を生成（alsa 入力用）。
      - arecord が無い／デバイス無しのときは ``["default"]`` にフォールバック。
    """
    import glob

    video = sorted(glob.glob("/dev/video*"))
    audio = []
    if shutil.which("arecord"):
        out = subprocess.run(
            ["arecord", "-l"], stdout=subprocess.PIPE, text=True, errors="replace"
        ).stdout
        for m in re.finditer(r"card (\d+):.*device (\d+):", out):
            audio.append(f"hw:{m.group(1)},{m.group(2)}")
    if not audio:
        audio = ["default"]
    return {"video": video, "audio": audio}


# --------------------------------------------------------------------------- #
# デフォルトデバイスの解決
# --------------------------------------------------------------------------- #
def _resolve(kind: str, given):
    """kind は {'video','audio'}。デバイス ID を返す。given が None ならデフォルトを自動選択。"""
    if given:
        return given
    devs = list_devices().get(kind, [])
    if not devs:
        _die(f"{kind} デバイスが見つかりません。`python media.py list` で確認してください。")
    chosen = devs[0]
    print(f"[media.py] --{kind} 未指定; デフォルトを使用: {chosen}", file=sys.stderr)
    return chosen


def _av_index(entry: str) -> str:
    """macOS のエントリは 'index:name' 形式。ffmpeg にはインデックスのみ渡す。"""
    return entry.split(":", 1)[0]


# --------------------------------------------------------------------------- #
# キャプチャコマンド
# デバイス設定・OSにあわせて、ひたすらコマンドを組み立てていく感じ
# いずれも _run(capture_stderr=False): 成功時は終了コード 0 + 出力ファイル生成。
# 失敗時の stderr 例: "Could not find video device", "I/O error", "Permission denied"
# --------------------------------------------------------------------------- #
def cmd_photo(out: str, device, warmup: int):
    """静止画キャプチャ。成功時は out に JPEG が1ファイル書き込まれる。"""
    _need("ffmpeg")
    out = out or _ts("photo", "jpg")
    dev = _resolve("video", device)
    base = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    if SYS == "Windows":
        inp = ["-f", "dshow", "-i", f"video={dev}"]
    elif SYS == "Darwin":
        inp = ["-f", "avfoundation", "-framerate", "30", "-i", f"{_av_index(dev)}:none"]
    else:
        inp = ["-f", "v4l2", "-i", dev]
    # -frames:v warmup + -update 1 で最後のフレームを保持（暗いウォームアップフレームをスキップ）。
    _run(base + inp + ["-frames:v", str(max(1, warmup)), "-update", "1", out])
    print(out)


def cmd_audio(out: str, device, seconds: int):
    """マイク録音。成功時は out に PCM WAV が書き込まれる（-t で長さ制限）。"""
    _need("ffmpeg")
    out = out or _ts("audio", "wav")
    dev = _resolve("audio", device)
    base = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-t", str(seconds)]
    if SYS == "Windows":
        inp = ["-f", "dshow", "-i", f"audio={dev}"]
    elif SYS == "Darwin":
        inp = ["-f", "avfoundation", "-i", f"none:{_av_index(dev)}"]
    else:
        inp = ["-f", "alsa", "-i", dev]
    _run(base + inp + [out])
    print(out)


def cmd_video(out: str, device, audio_device, seconds: int, no_audio: bool):
    """動画録画。成功時は out に MP4（yuv420p）が書き込まれる。"""
    _need("ffmpeg")
    out = out or _ts("video", "mp4")
    vdev = _resolve("video", device)
    base = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-t", str(seconds)]
    if SYS == "Windows":
        spec = f"video={vdev}"
        if not no_audio:
            spec += f":audio={_resolve('audio', audio_device)}"
        inp = ["-f", "dshow", "-i", spec]
    elif SYS == "Darwin":
        a = "none" if no_audio else _av_index(_resolve("audio", audio_device))
        inp = ["-f", "avfoundation", "-framerate", "30", "-i", f"{_av_index(vdev)}:{a}"]
    else:
        inp = ["-f", "v4l2", "-i", vdev]
        if not no_audio:
            inp += ["-f", "alsa", "-i", _resolve("audio", audio_device)]
    _run(base + inp + ["-pix_fmt", "yuv420p", out])
    print(out)


def cmd_screen(out: str, seconds: int):
    """画面キャプチャ。seconds=0 なら PNG 1枚、>0 なら MP4 録画。"""
    _need("ffmpeg")
    record = seconds and seconds > 0
    out = out or _ts("screen", "mp4" if record else "png")
    base = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    if SYS == "Windows":
        inp = ["-f", "gdigrab", "-i", "desktop"]
    elif SYS == "Darwin":
        # 画面は avfoundation デバイスとして表示される。インデックスはマシンごとに異なり、"1" がよくあるデフォルト。
        inp = ["-f", "avfoundation", "-framerate", "30", "-i", "1:none"]
    else:
        inp = ["-f", "x11grab", "-i", ":0.0"]
    if record:
        _run(base + inp + ["-t", str(seconds), "-pix_fmt", "yuv420p", out])
    else:
        _run(base + inp + ["-frames:v", "1", out])
    print(out)


def cmd_play(path: str):
    """音声ファイルをデフォルトスピーカーで再生する（TTS 出力など）。"""
    if shutil.which("ffplay"):
        subprocess.run(
            ["ffplay", "-nodisp", "-autoexit", "-loglevel", "error", path], check=False
        )
        return
    if SYS == "Darwin" and shutil.which("afplay"):
        subprocess.run(["afplay", path], check=False)
        return
    if SYS == "Windows":
        subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             f"(New-Object Media.SoundPlayer '{path}').PlaySync();"],
            check=False,
        )
        return
    if shutil.which("aplay"):
        subprocess.run(["aplay", path], check=False)
        return
    _die("音声プレーヤーが見つかりません（ffplay 付きの ffmpeg をインストールしてください）。")


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def main():
    p = argparse.ArgumentParser(description="ffmpeg 経由のローカルメディアデバイス I/O。")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="利用可能なカメラ/マイクデバイスを一覧表示")

    sp = sub.add_parser("photo", help="カメラから静止画を1枚キャプチャ")
    sp.add_argument("--device", help="カメラ ID（デフォルト: 最初のカメラ）")
    sp.add_argument("--out", help="出力ファイル（デフォルト: photo_<ts>.jpg）")
    sp.add_argument("--warmup", type=int, default=8,
                    help="保存前にスキップするフレーム数（暗い最初のフレームを避ける）")

    sa = sub.add_parser("audio", help="マイクから音声を録音")
    sa.add_argument("--device", help="マイク ID（デフォルト: 最初のマイク）")
    sa.add_argument("--seconds", type=int, default=10)
    sa.add_argument("--out", help="出力ファイル（デフォルト: audio_<ts>.wav）")

    sv = sub.add_parser("video", help="動画クリップを録画（デフォルトで音声付き）")
    sv.add_argument("--device", help="カメラ ID（デフォルト: 最初のカメラ）")
    sv.add_argument("--audio", dest="audio_device", help="マイク ID（デフォルト: 最初のマイク）")
    sv.add_argument("--seconds", type=int, default=10)
    sv.add_argument("--no-audio", action="store_true")
    sv.add_argument("--out", help="出力ファイル（デフォルト: video_<ts>.mp4）")

    ss = sub.add_parser("screen", help="スクリーンショット（デフォルト）または画面録画")
    ss.add_argument("--seconds", type=int, default=0,
                    help="0 より大きい場合、単一スクリーンショットの代わりに N 秒録画")
    ss.add_argument("--out", help="出力ファイル（スクリーンショットは png、録画は mp4）")

    spl = sub.add_parser("play", help="スピーカーで音声ファイルを再生")
    spl.add_argument("file")

    args = p.parse_args()

    if args.cmd == "list":
        d = list_devices()
        print("カメラ (video):")
        for v in d["video"] or ["  (見つかりません)"]:
            print(f"  {v}")
        print("マイク (audio):")
        for a in d["audio"] or ["  (見つかりません)"]:
            print(f"  {a}")
    elif args.cmd == "photo":
        cmd_photo(args.out, args.device, args.warmup)
    elif args.cmd == "audio":
        cmd_audio(args.out, args.device, args.seconds)
    elif args.cmd == "video":
        cmd_video(args.out, args.device, args.audio_device, args.seconds, args.no_audio)
    elif args.cmd == "screen":
        cmd_screen(args.out, args.seconds)
    elif args.cmd == "play":
        cmd_play(args.file)


if __name__ == "__main__":
    main()
