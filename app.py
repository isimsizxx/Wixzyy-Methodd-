
import os
import json
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone

import gradio as gr


def run_command(cmd):
    result = subprocess.run(
        cmd, capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr[-3000:])
    return result.stdout


def probe_video(path):
    return json.loads(run_command([
        "ffprobe", "-v", "error",
        "-show_streams", "-show_format",
        "-of", "json", path
    ]))


def video_packet_pts(path):
    data = json.loads(run_command([
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_packets", "-show_entries",
        "packet=pts", "-of", "json", path
    ]))
    return [p.get("pts") for p in data.get("packets", [])]


def frame_hashes(path):
    output = run_command([
        "ffmpeg", "-v", "error", "-i", path,
        "-map", "0:v:0", "-f", "framemd5", "-"
    ])
    return [
        line.split(",")[-1].strip()
        for line in output.splitlines()
        if line and not line.startswith("#")
    ]


def audio_hashes(path):
    data = json.loads(run_command([
        "ffprobe", "-v", "error",
        "-select_streams", "a:0",
        "-show_packets",
        "-show_entries", "packet=data_hash",
        "-show_data_hash", "sha256",
        "-of", "json", path
    ]))
    return [
        p.get("data_hash")
        for p in data.get("packets", [])
    ]

def decode_check(path):
    run_command([
        "ffmpeg", "-v", "error", "-i", path,
        "-map", "0:a?", "-f", "null", "-"
    ])
    return True
    return True
def analyze_video(input_file):
    if not input_file or not os.path.isfile(input_file):
        raise ValueError("Geçerli bir video seç.")

    source = probe_video(input_file)

    if not any(s.get("codec_type") == "video"
               for s in source["streams"]):
        raise ValueError("Video akışı bulunamadı.")

    temp_dir = tempfile.mkdtemp(prefix="wixzyy_")
    output = os.path.join(temp_dir, "Wixzyy_Preserved.mp4")
    report_path = os.path.join(temp_dir, "Wixzyy_Report.json")

    run_command([
        "ffmpeg", "-y", "-i", input_file,
        "-map", "0:v?", "-map", "0:a?",
        "-c", "copy", "-map_metadata", "0",
        "-movflags", "+faststart", output
    ])

    result = probe_video(output)

    source_frames = frame_hashes(input_file)
    output_frames = frame_hashes(output)
    source_audio = audio_hashes(input_file)
    output_audio = audio_hashes(output)

    checks = {
        "resolution_match": [
            (s.get("width"), s.get("height"))
            for s in source["streams"]
            if s.get("codec_type") == "video"
        ] == [
            (s.get("width"), s.get("height"))
            for s in result["streams"]
            if s.get("codec_type") == "video"
        ],
        "video_pts_match": (
            video_packet_pts(input_file) ==
            video_packet_pts(output)
        ),
        "frame_hashes_match": source_frames == output_frames,
        "audio_packet_hashes_match": source_audio == output_audio,
        "frame_count_match": len(source_frames) == len(output_frames),
        "full_decode_check": (
    decode_check(input_file) and decode_check(output)
),
    }

    report = {
        "method": "Wixzyy Method",
        "version": "10.1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "checks": checks,
        "overall": "PASS" if all(checks.values()) else "FAIL",
        "notes": [
            "FFmpeg stream copy kullanıldı.",
            "Video yeniden kodlanmadı.",
            "Platformların yükleme sonrası işlemleri garanti edilmez."
        ]
    }

    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)

    return output, report_path, report


def run_wixzyy(video):
    output, report_file, report = analyze_video(video)
    return output, output, report_file, report


with gr.Blocks() as demo:
    gr.HTML("""
    <div style="text-align:center;padding:25px">
      <h1 style="letter-spacing:5px">WIXZYY METHOD</h1>
      <p>PRESERVE EVERY FRAME</p>
    </div>
    """)

    video_input = gr.File(
        label="VIDEO YÜKLE",
        file_types=["video"],
        type="filepath"
    )

    analyze_button = gr.Button("ANALİZ ET")

    preview = gr.Video(label="VİDEO ÖNİZLEME")
    download_video = gr.File(label="MP4 İNDİR")
    download_report = gr.File(label="JSON RAPORU")
    results = gr.JSON(label="DOĞRULAMA SONUÇLARI")

    analyze_button.click(
        fn=run_wixzyy,
        inputs=video_input,
        outputs=[
            preview,
            download_video,
            download_report,
            results
        ]
    )

demo.launch(
    server_name="0.0.0.0",
    server_port=int(os.environ.get("PORT", "7860"))
)
