# Architecture
    CMS export + historical GSC page inventory + recursive sitemap + internal links
         -> exact URL inventory (hash, intended state, family)
         -> bounded HTTP worker -> immutable scan records
         -> technical rules, duplicate clusters, optional AI public-excerpt review
    Search Console Analytics -> page/date and domain/date metrics -> visibility alerts
    Search Console Inspection -> quota-aware rotation -> stored Google index observations
    MySQL -> authenticated CEO dashboard + daily JSON/CSV + SMTP digest

## Components
urls.py: exact variants, allowlist and page-family classification.
db.py: MySQL storage, SQLite tests, upserts and worker advisory lock.
ingest.py: approved CSV state overrides, historical inventory.
crawler.py: robots, recursive sitemap, body cap, redirect checks, main-text fingerprint.
rules.py: factual evidence, corrective action, issue deduplication and confirmed resolution.
gsc.py: final page and property data, historical backfill, rotation and quota ledger, conservative visibility alerts.
ai.py: explicit opt-in public excerpt triage, bounded batch, no website access or direct actions.
worker.py: serialized run, attempts/fetches, sitemap coverage notes, scheduler.
web.py: dashboard, filters, CSV, authenticated data endpoint.
report.py: completion digest and report files.

## Schema
urls 1:N scans, scans N:1 runs. urls 1:N inspections, urls 1:N issues (unique URL/code), urls 1:N daily performance (unique URL/day). Separate property totals, ingestion state and quota ledger. UTC operational timestamps; Pacific GSC reporting/quota dates.

## Priority mapping
P0: true server errors, removal message with 200, explicitly deleted route returning unexpected code, explicitly active non-200/redirect/noindex. P1: verification unknown, sitemap conflict, canonical review, historical content live, thin/unrendered, exact/near duplicate, deleted-but-indexed or visibility deterioration. P2: missing title and lower-priority AI review. Rule counts are issues not sites or pages. Word count is a heuristic, not ranking policy.

## Capacity
5,156 seed addresses; 1 request/sec implies at least ~86 minutes for an ideal one-request-per-URL cycle, in addition to robots/sitemap, redirects and extraction. Oldest-first per run; new links queued. 20k per-run cap, 100k discovery cap. Google inspection 1,800 attempts/site/operational day, 3 ideal days for seed inventory. Daily final page metrics; backfill 14 days to get period comparison. Model batch default 20 public excerpts. Daily SMTP digest if configured; run state partial on incomplete work. Alert thresholds are proposed operating defaults.

## Security and reliability
Private DB, loopback dashboard, TLS/VPN, no customer data, explicit allowlisted public hosts, robots compliance, rate throttles, response cap and no executable content. Use infrastructure egress policy to prevent DNS rebinding/private addresses. Rotate secrets, separate web read account, backup/restore, add heartbeat and SMTP alerts. Single scheduler. Human approval for all content or website actions. Model findings and index state are not proof of spam. Production validation pending actual stack and credentials. No live SERP check, JS renderer, inbox integration or comprehensive plagiarism database included.
