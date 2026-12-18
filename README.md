# Uncodemy AI SEO Guardian
Deployment candidate • 18 December 2026 • Internal engineering project

Read-only SEO monitoring for uncodemy.com. Inventories exact active and historical addresses, crawls, records technical responses, reads Search Console data, detects technical/content risks and produces a dashboard and developer issue CSV. Does not alter website, request indexing or submit reconsideration.

## Included
- Python 3.12 worker: HTTP, recursive sitemaps, links, bounded content extraction.
- MySQL 8.4 schema; SQLite fallback for development/testing.
- Google Search Console performance, rolling inspections, historical backfill.
- Deterministic rules, exact hash and approximate SimHash duplication, optional AI public-excerpt review.
- FastAPI CEO dashboard, daily JSON/CSV report and SMTP daily digest.
- Docker Compose and automated fixture tests.
- Four audit seed CSVs: 3,651 historical singular blog URLs, 134 alternative routes and 1,485 course URLs. Their exact union is 5,156 URLs. Fourth CSV records 23 historical HTTP tests for reference, not fresh scans. Historic URLs are marked REVIEW, not automatically deleted.

**Deployment candidate, not certified production-ready:** Docker/MySQL, live Uncodemy crawl, Google credentials, SMTP and OpenAI API have not been exercised in this environment. SQLite fixture tests and authenticated dashboard routes were run. No monitor has been installed in Uncodemy infrastructure.

## Quick start — Linux Docker Compose v2
    cp .env.example .env
    # Edit .env: strong unique DB and dashboard secrets; leave network features off.
    mkdir -p secrets
    chmod 700 secrets
    docker compose up -d --build
    docker compose ps
    docker compose logs init

Dashboard: http://127.0.0.1:8085 with configured username/password. DB is not published. Dashboard bound to loopback; access via SSH tunnel or HTTPS reverse proxy/VPN with SSO/MFA:
    ssh -L 8085:127.0.0.1:8085 deploy@YOUR_SERVER

Do not expose Basic auth over public cleartext HTTP. Keep .env and keys out of Git, chat and ZIPs. After staging validation set WORKER_ENABLED=1 and recreate:
    docker compose up -d --force-recreate worker
    docker compose logs -f worker

Worker starts immediately and attempts daily cycles (~24 hours from prior start, nonoverlapping). Use external scheduler if exact wall-clock time is required. For a manual run stop scheduler:
    docker compose stop worker
    docker compose run --rm worker python -m guardian.worker scan
    docker compose up -d worker

Reports in worker volume:
    docker compose exec worker ls -l /data/reports
Dashboard exports task CSV directly.

## Local development (no production access)
    python -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    python -m guardian.worker seed
    export DASHBOARD_PASSWORD='replace-with-local-long-password'
    uvicorn guardian.web:app --host 127.0.0.1 --port 8085
    python -m unittest discover -s tests -v
SQLite is single-worker development only. Local runtime does not load .env automatically: export vars or use Compose.

## Google Search Console
1. In a company-owned Google Cloud project enable Search Console API. Create restricted service account or use workload identity. If key file required, mount secrets/gsc.json read-only with restrictive permissions and grant the container UID 10001 read access using appropriate ACL/group.
2. Add service-account email to sc-domain:uncodemy.com with sufficient read rights, minimum necessary, not ownership transfer.
3. Set GSC_ENABLED=1, property, application credentials and quota default 1800/day.
4. Historical backfill (stop scheduled worker first):
    docker compose stop worker
    docker compose run --rm worker python -m guardian.worker backfill --start 2026-09-29 --end 2026-12-15
    docker compose up -d worker

Google limits URL Inspection to 2,000 per site/day. Defaults to 1,800 attempts, recorded before request, leaving headroom for other clients. Ideal rotation of 5,156 URLs takes 3 quota days, longer with failures or growth. Inspection returns stored Google index state, not live tests. Search Analytics page rows can be incomplete, anonymized or capped; absence is unknown, not zero. Property-level totals separate from page rows. Default daily ingestion finalized D-3 to D-5 Pacific dates. Backfill 14 days before 7-day visibility alerts. Manual action status is not exposed by API; check GSC UI and notification email separately. No automatic index submission.

Official references:
- https://developers.google.com/webmaster-tools/limits
- https://developers.google.com/webmaster-tools/v1/urlInspection.index/inspect
- https://developers.google.com/webmaster-tools/v1/searchanalytics/query
- https://developers.google.com/webmaster-tools/v1/how-tos/all-your-data
- https://support.google.com/webmasters/answer/9044175
- https://developers.google.com/search/docs/essentials/spam-policies
- https://developers.google.com/search/docs/crawling-indexing/troubleshoot-crawling-errors

## Optional AI review
AI_ENABLED=0 by default. Enable only after budget/privacy approval. Set OPENAI_API_KEY, OPENAI_MODEL to a model your project supports, AI_MAX_PER_RUN default 20 (hard cap 200). Only public excerpts (3,000 characters), URL, title, family and word count; no credentials or student records. Treat model output as untrusted suggestions; never auto-modify. store=false does not guarantee zero provider retention. Verify data terms and API charges. This is bounded triage, not full plagiarism detection or Google spam verdict.

## Existing MySQL & GitHub integration
Keep monitoring database separate from production LMS/CRM. Export actual URL manifest from a read-only CMS view or CI job. File columns url,intended. Intended values: active, deleted, review, historical_review. Example:
    url,intended
    https://uncodemy.com/blog/old-article,deleted
    https://uncodemy.com/course/example,active

Map real table/column names after source review. Mount approved CSV in container and run python -m guardian.worker import --file /path/urls.csv with scheduler stopped. Explicit state overrides default review. Preserve case, slashes, languages, host/protocol aliases. Exclude arbitrary session/tracking parameters and logout, cart, admin routes. GitHub CI exports URL manifest, runs tests, checks staging status/canonical and requires review prior to release. Actual private source and schema have not been supplied; no custom adapter to them yet.

## Operational monitoring
Dashboard and daily report show inventory, attempted URLs, stored Google inspections, issue counts, run state and evidence. An unsuccessful request is not healthy. Reports write daily JSON+CSV and SMTP authenticated STARTTLS digest once per cycle if configured, with P0 highlights. Send errors are logged; add independent delivery/heartbeat alerting before production. A daily digest is not instantaneous paging. Manual action notifications need separate verified inbox monitoring; never follow untrusted email links automatically.

## Crawl safety and completeness
Identified user agent, host allowlist, public DNS address checks, bounded HTTP and redirects, robots.txt and conservative rate; slows on 429/503. Deploy egress restrictions excluding private/metadata addresses: DNS pre-check alone is not a complete rebind defense. One worker; monitor server latency, stop on incident, use off-peak schedule. GET only; no form/transaction actions. Raw HTML parser does not execute JS or check calculator behavior; add separately sandboxed browser rendering when needed. Capped sitemap traversal and up to 500 links/page, inventory and per-run caps; reconcile CMS + route manifest + GSC to measure coverage. All possible dynamic URLs cannot be guaranteed. Incomplete crawl is reported, not declared healthy.

## DB, backups and deployment gates
Schema in sql/mysql.sql. URL hash preserves exact variants; scans immutable per run; current issue status and last evidence retained; Google inspection historical observations separate from HTTP. Back up private MySQL daily, encrypt and test restore. Keep seeds/reports private. Set approved retention, e.g. 90 days raw scans and 13 months aggregate; no automatic purge implemented. CREATE IF NOT EXISTS is initialization, add versioned migrations for future schema upgrades. Sample dashboard shares DB credentials; deploy separate read-only user in hardening. Pin dependencies/image digests and vulnerability scan; sample uses version ranges.
Before go-live:
- Verify all tests, MySQL schema and container runtime; backup/restore and non-overlap lock.
- Run controlled staging fixture site and production low-rate sample; check 404/410 vs 200 removal, redirects, robots, WAF, errors and JS placeholders.
- Export production URL manifest; confirm completeness and intended disposition; no blanket removal.
- Verify GSC quota, service account, sample stored inspection and aggregate dates, SMTP and API cost/privacy.
- HTTPS or VPN, secrets rotation, access logs, worker heartbeat, disk/CPU alerts and failure delivery.
- Human review of risk flags and manual action status. Never submit another appeal before fixing violations and checking pending decision.

See docs/ARCHITECTURE.md and docs/RECOVERY_RUNBOOK.md.
