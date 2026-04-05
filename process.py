import argparse
import csv
import os
import subprocess
import tempfile

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
CREDENTIALS_FILE = os.path.join(os.path.dirname(__file__), "credentials", "client_secret.json")
TOKEN_FILE = os.path.join(os.path.dirname(__file__), "credentials", "token.json")


# ── YouTube Auth ──────────────────────────────────────────────────────────────

def get_youtube_client():
    creds = None
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_FILE, "w") as f:
            f.write(creds.to_json())
    return build("youtube", "v3", credentials=creds)


# ── CSV ───────────────────────────────────────────────────────────────────────

def load_csv(path):
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            rows.append({"index": i, **row})
    return rows


def mark_done(path, target_index):
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        for i, row in enumerate(reader):
            if i == target_index:
                row["status"] = "done"
            rows.append(row)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


# ── Download ──────────────────────────────────────────────────────────────────

def download_video(url, tmp_dir):
    output_template = os.path.join(tmp_dir, "%(id)s.%(ext)s")
    result = subprocess.run(
        ["yt-dlp", "-f", "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
         "--merge-output-format", "mp4",
         "-o", output_template, url],
        stderr=subprocess.PIPE, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(f"yt-dlp 실패:\n{result.stderr}")

    # 다운로드된 mp4 파일 찾기
    for f in os.listdir(tmp_dir):
        if f.endswith(".mp4"):
            return os.path.join(tmp_dir, f)
    raise RuntimeError("다운로드된 mp4 파일을 찾을 수 없습니다.")


# ── Cut ───────────────────────────────────────────────────────────────────────

def cut_video(input_path, start_time, end_time, output_path):
    result = subprocess.run(
        ["ffmpeg", "-y",
         "-i", input_path,
         "-ss", start_time,
         "-to", end_time,
         "-c", "copy",
         output_path],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg 실패:\n{result.stderr}")


# ── Upload ────────────────────────────────────────────────────────────────────

def upload_to_youtube(youtube, video_path, title, description):
    body = {
        "snippet": {
            "title": title,
            "description": description,
            "categoryId": "29",  # Nonprofits & Activism
        },
        "status": {
            "privacyStatus": "private",
        },
    }
    media = MediaFileUpload(video_path, mimetype="video/mp4", resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    print(f"  업로드 중: {title}")
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"  진행률: {int(status.progress() * 100)}%")

    video_id = response["id"]
    print(f"  완료: https://youtu.be/{video_id} (private)")
    return video_id


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="설교 영상 자동 추출 및 업로드")
    parser.add_argument("--csv", default="sermons.csv", help="CSV 파일 경로")
    args = parser.parse_args()

    csv_path = args.csv
    rows = load_csv(csv_path)
    pending = [r for r in rows if r.get("status", "").strip().lower() == "pending"]

    if not pending:
        print("처리할 항목이 없습니다. (모두 done)")
        return

    print(f"처리할 영상: {len(pending)}개\n")
    youtube = get_youtube_client()

    for row in pending:
        url = row["youtube_url"].strip()
        sermon_title = row["sermon_title"].strip()
        scripture = row["scripture"].strip()
        start_time = row["start_time"].strip()
        end_time = row["end_time"].strip()
        idx = row["index"]

        title = f"{sermon_title} | {scripture}"
        description = f"{scripture}\n\n{sermon_title}"

        print(f"[{idx + 1}] {title}")
        print(f"  URL: {url}")
        print(f"  구간: {start_time} ~ {end_time}")

        with tempfile.TemporaryDirectory() as tmp_dir:
            try:
                print("  다운로드 중...")
                raw_path = download_video(url, tmp_dir)

                cut_path = os.path.join(tmp_dir, "sermon.mp4")
                print("  영상 자르는 중...")
                cut_video(raw_path, start_time, end_time, cut_path)

                upload_to_youtube(youtube, cut_path, title, description)
                mark_done(csv_path, idx)
                print("  CSV 업데이트 완료\n")

            except Exception as e:
                print(f"  오류 발생 (건너뜀): {e}\n")


if __name__ == "__main__":
    main()
