# === AETF-Agent GitHub 一键上传脚本 ===
# 在你的 PowerShell 终端中执行此脚本

cd K:\desktop\ETF-stock\aetf-agent

Write-Host "=== Step 1: 初始化 Git ===" -ForegroundColor Cyan
git init
git add -A
git commit -m "feat: AETF-Agent v3.0 - AI ETF Research Platform

- Multi-source data: Sina/EastMoney/THS/Tencent/Xueqiu with auto-fallback
- Parallel ETF holdings + stock data fetching (4-6 threads)
- Real-time progress visualization with ETA
- Editorial design style frontend (Streamlit)
- Hot stock picking with ETF holdings penetration
- Score summary with 3-layer scoring (quant/agent/sentiment)
- Individual stock analysis with technical indicators
- Backtest engine with HS300 benchmark comparison
- HTML export with CC-Design styling
- History record persistence and replay
- Memory cache fallback (Redis-free deployment)
- Comprehensive test suite (52 tests)"

Write-Host "`n=== Step 2: 认证 GitHub ===" -ForegroundColor Cyan
gh auth login -h github.com -p https -w
# 浏览器中完成授权

Write-Host "`n=== Step 3: 创建仓库并推送 ===" -ForegroundColor Cyan
gh repo create aetf-agent --public --source=. --remote=origin --push --description "AI-driven A-share ETF research & strategy validation platform"

Write-Host "`n=== 完成! ===" -ForegroundColor Green
Write-Host "仓库地址: https://github.com/EasonQuantico/aetf-agent" -ForegroundColor Yellow