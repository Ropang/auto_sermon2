# YouTube API 설정 가이드 (최초 1회)

## 1. 의존성 설치

```bash
pip install -r requirements.txt
```

ffmpeg도 필요합니다:
- Windows: https://ffmpeg.org/download.html 에서 다운로드 후 PATH 추가
- 또는 `winget install ffmpeg`

## 2. Google Cloud Console 설정

1. https://console.cloud.google.com 접속
2. 새 프로젝트 생성 (예: `church-sermon`)
3. 좌측 메뉴 → **API 및 서비스** → **라이브러리**
4. `YouTube Data API v3` 검색 후 **사용 설정**

## 3. OAuth 클라이언트 발급

1. **API 및 서비스** → **사용자 인증 정보**
2. **사용자 인증 정보 만들기** → **OAuth 클라이언트 ID**
3. 애플리케이션 유형: **데스크톱 앱**
4. 생성 후 **JSON 다운로드**
5. 다운로드한 파일을 `credentials/client_secret.json` 으로 저장

```
auto_sermon2/
└── credentials/
    └── client_secret.json  ← 여기에 저장
```

## 4. OAuth 동의 화면 설정 (테스트 사용자 추가)

1. **API 및 서비스** → **OAuth 동의 화면**
2. 앱 게시 상태가 **테스트** 인 경우
3. **테스트 사용자** 섹션에서 본인 구글 계정 이메일 추가

## 5. 실행

```bash
python process.py --csv sermons.csv
```

처음 실행 시 브라우저가 열리며 Google 계정 로그인 요청 → 허용하면 `credentials/token.json` 이 자동 저장됩니다. 이후 실행부터는 자동 인증됩니다.

## 6. sermons.csv 작성

```csv
youtube_url,sermon_title,scripture,start_time,end_time,status
https://www.youtube.com/watch?v=영상ID,설교제목,성경구절,00:35:00,01:10:00,pending
```

- `start_time` / `end_time` 형식: `HH:MM:SS`
- 처리 완료된 행은 자동으로 `status`가 `done`으로 바뀜
- 오류가 발생한 행은 `pending` 유지 → 수정 후 재실행 가능
