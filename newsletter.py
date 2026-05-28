"""
IT 뉴스 자동 뉴스레터 발송기
- RSS 피드에서 최신 기사 수집 → HTML 메일 포맷팅 → Gmail 발송 → 매일 자동 실행
"""

import os
import re
import time
import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import datetime

import feedparser          # RSS 파싱
import schedule            # 스케줄러
from dotenv import load_dotenv  # 환경변수 로드

# ──────────────────────────────────────────────
# 0. 초기 설정
# ──────────────────────────────────────────────

# .env 파일에서 환경변수 로드 (파일이 없으면 시스템 환경변수 사용)
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────
# 1. 설정값 (환경변수에서 읽어옴)
# ──────────────────────────────────────────────

# Gmail 계정 정보 (앱 비밀번호 사용 — 일반 비밀번호 X)
GMAIL_USER     = os.getenv("GMAIL_USER", "")        # 발신 Gmail 주소
GMAIL_APP_PW   = os.getenv("GMAIL_APP_PW", "")      # Google 앱 비밀번호 (16자리)
RECIPIENT_EMAIL = os.getenv("RECIPIENT_EMAIL", "")  # 수신 이메일 주소

# 뉴스레터 발송 시각 (24시간제, HH:MM)
SEND_TIME = os.getenv("SEND_TIME", "09:00")

# 수집할 RSS 피드 목록 (이름, URL)
RSS_FEEDS = [
    ("TechCrunch",  "https://techcrunch.com/feed/"),
    ("The Verge",   "https://www.theverge.com/rss/index.xml"),
    ("Hacker News", "https://news.ycombinator.com/rss"),
]

# 피드별 최대 수집 기사 수 (전체 합산 3~5개가 되도록 조정)
MAX_ARTICLES_PER_FEED = 2
MAX_TOTAL_ARTICLES    = 5


# ──────────────────────────────────────────────
# 2. 데이터 수집 — RSS 피드 파싱
# ──────────────────────────────────────────────

def _strip_html(text: str) -> str:
    """HTML 태그와 연속 공백을 제거해 순수 텍스트만 반환한다."""
    text = re.sub(r"<[^>]+>", "", text)   # 태그 제거
    text = re.sub(r"\s+", " ", text)      # 연속 공백 → 단일 공백
    return text.strip()


def fetch_articles() -> list[dict]:
    """
    RSS_FEEDS에 정의된 소스에서 최신 기사를 수집한다.

    Returns:
        [{"title": str, "link": str, "date": str, "source": str, "summary": str}, ...]
    """
    articles = []

    for source_name, feed_url in RSS_FEEDS:
        logger.info(f"RSS 수집 중: {source_name} ({feed_url})")
        try:
            feed = feedparser.parse(feed_url)

            # feedparser는 네트워크 오류 시 bozo=True 플래그를 세운다
            if feed.bozo and not feed.entries:
                logger.warning(f"피드 파싱 오류: {source_name} — {feed.bozo_exception}")
                continue

            for entry in feed.entries[:MAX_ARTICLES_PER_FEED]:
                # 날짜: published_parsed(struct_time) → 문자열 변환
                if hasattr(entry, "published_parsed") and entry.published_parsed:
                    pub_date = datetime(*entry.published_parsed[:6]).strftime("%Y-%m-%d")
                else:
                    pub_date = "날짜 미상"

                # 요약: summary 또는 description 필드에서 가져온 뒤 HTML 태그 제거 후 150자 截断
                raw_summary = entry.get("summary", "") or entry.get("description", "")
                clean_summary = _strip_html(raw_summary)[:150]
                if clean_summary and not clean_summary.endswith("…"):
                    clean_summary = clean_summary.rstrip() + "…"

                articles.append({
                    "title":   entry.get("title", "(제목 없음)").strip(),
                    "link":    entry.get("link",  "#"),
                    "date":    pub_date,
                    "source":  source_name,
                    "summary": clean_summary,
                })

        except Exception as e:
            # 한 소스 실패가 전체를 막지 않도록 예외를 잡고 계속 진행
            logger.error(f"피드 수집 실패: {source_name} — {e}")

    # 전체 기사 수를 MAX_TOTAL_ARTICLES 이하로 제한
    return articles[:MAX_TOTAL_ARTICLES]


# ──────────────────────────────────────────────
# 3. 메일 본문 구성 — f-string HTML 템플릿
# ──────────────────────────────────────────────

def build_html(articles: list[dict]) -> str:
    """
    수집된 기사 목록을 보기 좋은 HTML 뉴스레터로 변환한다.

    Args:
        articles: fetch_articles() 반환값

    Returns:
        HTML 문자열
    """
    today = datetime.now().strftime("%Y년 %m월 %d일")

    # 기사 카드 블록 — 기사마다 HTML 조각을 만들어 이어붙인다
    article_blocks = ""
    for idx, art in enumerate(articles, start=1):
        article_blocks += f"""
        <tr>
          <td style="padding: 16px 0; border-bottom: 1px solid #e8e8e8;">
            <p style="margin: 0 0 4px 0; font-size: 12px; color: #888;">
              {idx}. {art['source']} &nbsp;|&nbsp; {art['date']}
            </p>
            <a href="{art['link']}"
               style="font-size: 16px; font-weight: 600; color: #1a1a2e;
                      text-decoration: none; line-height: 1.4;">
              {art['title']}
            </a>
            <p style="margin: 6px 0 8px 0; font-size: 13px; color: #555; line-height: 1.6;">
              {art['summary']}
            </p>
            <a href="{art['link']}"
               style="font-size: 12px; color: #4a90e2; display: inline-block;">
              기사 읽기 →
            </a>
          </td>
        </tr>
        """

    # 기사가 없을 때 fallback 메시지
    if not article_blocks:
        article_blocks = """
        <tr>
          <td style="padding: 24px 0; text-align: center; color: #888;">
            오늘은 수집된 기사가 없습니다.
          </td>
        </tr>
        """

    html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>IT 뉴스 다이제스트</title>
</head>
<body style="margin: 0; padding: 0; background-color: #f4f6f9; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;">

  <!-- 외부 래퍼 -->
  <table width="100%" cellpadding="0" cellspacing="0">
    <tr>
      <td align="center" style="padding: 32px 16px;">

        <!-- 메일 카드 -->
        <table width="600" cellpadding="0" cellspacing="0"
               style="background: #ffffff; border-radius: 12px;
                      box-shadow: 0 2px 8px rgba(0,0,0,0.08); overflow: hidden;">

          <!-- 헤더 -->
          <tr>
            <td style="background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
                       padding: 32px 40px; text-align: center;">
              <p style="margin: 0 0 8px 0; font-size: 12px; color: #7f8c8d; letter-spacing: 2px;">
                DAILY IT DIGEST
              </p>
              <h1 style="margin: 0; font-size: 26px; color: #ffffff; font-weight: 700;">
                오늘의 IT 뉴스
              </h1>
              <p style="margin: 8px 0 0 0; font-size: 13px; color: #a0aec0;">
                {today}
              </p>
            </td>
          </tr>

          <!-- 기사 목록 -->
          <tr>
            <td style="padding: 8px 40px 24px 40px;">
              <table width="100%" cellpadding="0" cellspacing="0">
                {article_blocks}
              </table>
            </td>
          </tr>

          <!-- 푸터 -->
          <tr>
            <td style="background: #f8f9fa; padding: 20px 40px; text-align: center;
                       border-top: 1px solid #e8e8e8;">
              <p style="margin: 0; font-size: 11px; color: #aaa;">
                이 메일은 자동으로 발송되었습니다. &nbsp;|&nbsp;
                출처: TechCrunch · The Verge · Hacker News
              </p>
            </td>
          </tr>

        </table>
      </td>
    </tr>
  </table>

</body>
</html>"""

    return html


# ──────────────────────────────────────────────
# 4. 메일 발송 — Gmail SMTP (TLS)
# ──────────────────────────────────────────────

def send_email(html_body: str, article_count: int) -> bool:
    """
    Gmail SMTP를 통해 HTML 뉴스레터를 발송한다.

    Args:
        html_body:     build_html() 반환값
        article_count: 기사 수 (제목 라인에 표시)

    Returns:
        발송 성공 여부 (bool)
    """
    if not all([GMAIL_USER, GMAIL_APP_PW, RECIPIENT_EMAIL]):
        logger.error(
            "환경변수 누락: GMAIL_USER / GMAIL_APP_PW / RECIPIENT_EMAIL를 확인하세요."
        )
        return False

    today_str = datetime.now().strftime("%Y.%m.%d")
    subject   = f"[IT 뉴스] {today_str} 오늘의 뉴스 {article_count}선"

    # MIMEMultipart("alternative") — text/plain + text/html 모두 포함
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = f"IT 뉴스레터 <{GMAIL_USER}>"
    msg["To"]      = RECIPIENT_EMAIL

    # text/plain: HTML 미지원 클라이언트 대비 폴백
    plain_text = f"{subject}\n\n이 메일을 HTML 형식으로 보려면 HTML 지원 메일 클라이언트를 사용하세요."
    msg.attach(MIMEText(plain_text, "plain", "utf-8"))
    msg.attach(MIMEText(html_body,  "html",  "utf-8"))

    try:
        # Gmail SMTP 서버: smtp.gmail.com:587 (STARTTLS)
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as server:
            server.ehlo()
            server.starttls()          # 암호화 시작
            server.ehlo()
            server.login(GMAIL_USER, GMAIL_APP_PW)
            server.sendmail(GMAIL_USER, RECIPIENT_EMAIL, msg.as_bytes())

        logger.info(f"메일 발송 완료 → {RECIPIENT_EMAIL}")
        return True

    except smtplib.SMTPAuthenticationError:
        # 가장 흔한 오류: 앱 비밀번호가 아닌 일반 비밀번호 사용 또는 2단계 인증 미설정
        logger.error(
            "Gmail 인증 실패. 앱 비밀번호(16자리)를 사용하고 있는지 확인하세요.\n"
            "  → https://myaccount.google.com/apppasswords"
        )
        return False

    except smtplib.SMTPException as e:
        logger.error(f"SMTP 오류: {e}")
        return False

    except Exception as e:
        logger.error(f"예상치 못한 오류: {e}")
        return False


# ──────────────────────────────────────────────
# 5. 파이프라인 — 수집 → 포맷 → 발송
# ──────────────────────────────────────────────

def run_newsletter_job():
    """수집·포맷·발송을 하나로 묶은 작업 단위. 스케줄러와 직접 실행 모두 이 함수를 호출."""
    logger.info("=== 뉴스레터 작업 시작 ===")

    articles = fetch_articles()
    logger.info(f"수집된 기사 수: {len(articles)}")

    if not articles:
        logger.warning("수집된 기사가 없어 발송을 건너뜁니다.")
        return

    html_body = build_html(articles)
    send_email(html_body, len(articles))

    logger.info("=== 뉴스레터 작업 완료 ===")


# ──────────────────────────────────────────────
# 6. 자동화 — schedule 라이브러리로 매일 실행
# ──────────────────────────────────────────────

def start_scheduler():
    """
    schedule 라이브러리를 사용해 매일 SEND_TIME에 run_newsletter_job을 실행한다.

    schedule은 단순 루프 기반이므로 long-running 서버/컨테이너 환경에 적합하다.
    실행 즉시 한 번 발송한 뒤 스케줄러 루프에 진입한다.
    """
    logger.info(f"스케줄러 시작 — 매일 {SEND_TIME}에 뉴스레터 발송")

    # 프로그램 시작 시 즉시 한 번 실행 (테스트 겸 첫 발송)
    run_newsletter_job()

    # 매일 지정 시각에 반복 등록
    schedule.every().day.at(SEND_TIME).do(run_newsletter_job)

    # 1분마다 pending 작업이 있는지 확인하는 루프
    while True:
        schedule.run_pending()
        time.sleep(60)


# ──────────────────────────────────────────────
# 7. 진입점
# ──────────────────────────────────────────────

if __name__ == "__main__":
    # 환경변수 누락 시 조기에 경고
    missing = [v for v in ("GMAIL_USER", "GMAIL_APP_PW", "RECIPIENT_EMAIL") if not os.getenv(v)]
    if missing:
        logger.warning(f"다음 환경변수가 설정되지 않았습니다: {', '.join(missing)}")
        logger.warning(".env 파일을 확인하거나 시스템 환경변수를 등록하세요.")

    start_scheduler()
