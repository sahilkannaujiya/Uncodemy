# Manual action recovery runbook

## Baseline
Manual action November 7, rejection December 5, user reports deletion December 6 and three fresh blogs. Prior read-only audit: 12 tested removal pages returned 200 while displaying 410, one old article served C data-type content, 2 alternative Hindi routes recorded indexed. 3,651 historical singular blog URLs; earlier 50-page provider audit capped. Not live results from this project. Actual spam trigger unknown.

## Day 1–2
- Export every active/retired public CMS route and language/host aliases. Approve intended state per URL. Preserve evidence.
- Crawl in stages; reconcile CMS, XML sitemap, linked and GSC inventory. Separate failed from successful attempts.
- Correct genuinely deleted routes at origin/CDN to real HTTP 404 or 410; not a 200 error template. Preserve the three active articles and legitimate equivalent redirects.
- Remove retired URLs from sitemap and internal navigation; allow Google to crawl removals. Confirm active pages respond 200 and correct canonicals/robots directives.
- Test staging before deploy, then live GET response and independent browser check. Keep commit, date, evidence.

| Issue | Developer action | Acceptance |
|---|---|---|
| SOFT_REMOVAL | Fix router/controller/CDN fallback | Real 404/410 on GET |
| DELETED_URL_LIVE | Approve intended state then fix | Status and destination recorded |
| SITEMAP_CONFLICT | Rebuild sitemap | Only approved canonical active pages |
| CANONICAL_REVIEW | Check equivalence | HTML/rendered metadata verified |
| HISTORICAL_CONTENT_LIVE | Confirm editorial retention | Approved review decision |
| DELETED_INDEXED | Compare last Google crawl/live status | Inspect after re-crawl |
| EXACT_DUPLICATE / NEAR_DUPLICATE | Compare page purpose and evidence | Reviewer decision |
| GSC_VISIBILITY_DROP | Check queries, content, demand and index | Period evidence, attribution uncertainty |
| FETCH_UNVERIFIED | Diagnose robots/WAF/network | Independent retest |

## Day 3–7
Review three new posts for tested code, original work, evidence, trainer expertise. Review tools, syllabus, employer interview and city landing-page groups for actual functional benefit and distinct content. Verify local delivery claims. Do not delete legitimate pages indiscriminately; preserve content and use relevant redirects only. Similarity/risk is not proof of policy violation.

## Reconsideration evidence pack
Document exact manual action and latest pending status, original issue and remediation, approved URL disposition manifest, live before/after evidence, sitemap and link changes, Git commit/test date, content review policies and examples, remaining unknowns. Confirm all violations resolved; wait for latest decision before another request. No fixed blog-count or guaranteed recovery. Guardian never submits reconsideration.

## Management KPIs
Inventory, 24h attempts vs successful fetches, blocked/unknown, issue count by priority, GSC stored state and last crawl date, course clicks separately from tools and blog. Check business-relevant search and admissions (GA4/admissions attribution separate, not included). Human SEO lead approves content and changes. Pause bulk publication while remediation unresolved.
