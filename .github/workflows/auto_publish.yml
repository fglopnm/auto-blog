name: Daily Auto Revenue Publisher

on:
  schedule:
    # 매일 한국시간 오전 7시, 낮 12시, 오후 6시, 밤 10시 자동 실행 (하루 12건)
    - cron: "0 22,3,9,13 * * *"
  workflow_dispatch:

permissions:
  contents: write

jobs:
  publish:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - name: Run Auto Revenue Bot
        env:
          GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
          ADSENSE_CLIENT_ID: ${{ secrets.ADSENSE_CLIENT_ID }}
          ADSENSE_SLOT_ID: ${{ secrets.ADSENSE_SLOT_ID }}
          AFFILIATE_LINK: ${{ secrets.AFFILIATE_LINK }}
          AFFILIATE_TITLE: ${{ secrets.AFFILIATE_TITLE }}
          COUPANG_BANNER_HTML: ${{ secrets.COUPANG_BANNER_HTML }}
          TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
          TELEGRAM_CHAT_ID: ${{ secrets.TELEGRAM_CHAT_ID }}
          SITE_NAME: "오늘의 품절·실전꿀팁 포털"
          SITE_URL: ${{ vars.SITE_URL }}
        run: python3 auto_revenue_bot.py --limit 3

      - name: Commit & Push generated site
        run: |
          git config user.name "auto-revenue-bot"
          git config user.email "bot@users.noreply.github.com"
          git add site data
          git diff --staged --quiet || git commit -m "chore: auto-publish multi-category posts"
          git push
