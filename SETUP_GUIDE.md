# 뉴스레터 프로젝트 셋업 가이드

## 1. 라이브러리 설치

```bash
pip install feedparser schedule python-dotenv
```

> `smtplib` · `email` · `datetime` · `logging` · `os` · `time` 은 파이썬 표준 라이브러리라 별도 설치 불필요

---

## 2. Google 앱 비밀번호 발급 (필수)

Gmail은 일반 비밀번호로 SMTP 로그인을 **차단**합니다.  
반드시 **앱 비밀번호(App Password)** 를 발급받아야 합니다.

### 단계별 안내

1. [https://myaccount.google.com](https://myaccount.google.com) 접속 → 로그인
2. 좌측 메뉴 **"보안"** 클릭
3. **"Google에 로그인"** 섹션에서 **"2단계 인증"** 활성화  
   *(앱 비밀번호는 2단계 인증이 켜져 있어야 생성 가능)*
4. 다시 보안 페이지로 돌아와 **"앱 비밀번호"** 클릭  
   (또는 직접 이동: [https://myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords))
5. **앱 선택** → "메일", **기기 선택** → "Windows 컴퓨터" (또는 임의 선택)
6. **"생성"** 클릭 → 노란 상자 안의 **16자리 비밀번호** 복사
7. 이 비밀번호를 `GMAIL_APP_PW` 에 입력 (공백 포함 또는 제거 모두 가능)

---

## 3. 환경변수 파일 설정

```bash
# 프로젝트 루트에서 실행
cp .env.example .env
```

`.env` 파일을 열고 실제 값으로 수정:

```
GMAIL_USER=your_address@gmail.com
GMAIL_APP_PW=abcdefghijklmnop   # 발급받은 16자리 (공백 없이)
RECIPIENT_EMAIL=recipient@example.com
SEND_TIME=09:00                  # 매일 발송할 시각 (24시간제)
```

> ⚠️ `.env` 파일은 **절대 Git에 커밋하지 마세요**. `.gitignore`에 추가 필수!

```bash
echo ".env" >> .gitignore
```

---

## 4. 실행

```bash
python newsletter.py
```

- 실행 즉시 **첫 번째 발송이 한 번 수행**됩니다 (정상 동작 확인용)
- 이후 매일 `SEND_TIME`에 자동으로 발송됩니다
- 터미널을 닫으면 스케줄러도 종료되므로, 서버에서 실행할 경우 `nohup` 또는 `systemd` 사용 권장

```bash
# 백그라운드 실행 (Linux/Mac)
nohup python newsletter.py &

# Windows에서 백그라운드 실행
Start-Process python -ArgumentList "newsletter.py" -WindowStyle Hidden
```

---

## 5. 주요 오류 해결

| 오류 메시지 | 원인 | 해결 |
|---|---|---|
| `SMTPAuthenticationError` | 앱 비밀번호가 아닌 일반 비밀번호 사용 | 앱 비밀번호 재발급 |
| `환경변수 누락` | `.env` 파일 미작성 또는 위치 오류 | 프로젝트 루트에 `.env` 생성 |
| 기사가 수집 안 됨 | RSS 서버 일시 장애 | 잠시 후 재시도, 피드 URL 확인 |
| `Connection refused` | 방화벽이 587 포트 차단 | IT팀에 아웃바운드 587 포트 허용 요청 |

---

## 6. RSS 피드 변경 방법

`newsletter.py` 상단의 `RSS_FEEDS` 리스트를 수정하세요:

```python
RSS_FEEDS = [
    ("TechCrunch",  "https://techcrunch.com/feed/"),
    ("The Verge",   "https://www.theverge.com/rss/index.xml"),
    ("Hacker News", "https://news.ycombinator.com/rss"),
    # 원하는 피드 추가 →
    ("YourFeed",    "https://example.com/rss"),
]
```
