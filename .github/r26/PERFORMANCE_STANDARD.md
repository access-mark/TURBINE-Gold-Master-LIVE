# R26 — Performance Excellence and Search Launch Readiness

Baseline: live R25 merge 52acd21ee4d9f9c137bdd9f98f001078275d12e4, exact tree b2f45f6803ad9b1b7a00894483ee212a2e69c169. R25 full automated desktop and mobile accessibility qualification passed 392/392 scans with zero violations. Manual conformance and prior CSS equivalence remain unqualified.

## Admission and method

No changes to customer-facing source. No indexing, domain, provider, registration, billing, analytics or deployment action. Run only on a dedicated branch using standard public GitHub-hosted runners, read-only repository permissions, pinned test dependencies, bounded timeouts and retained artifacts.

Compare 8 representative page types, 2 device/network/CPU profiles, 3 cold repetitions per candidate and baseline: 96 navigations. Baseline is the checked-out live source. Scratch candidate moves the existing DM Sans Google Fonts stylesheet from CSS @import to an early HTML stylesheet link on all 98 pages and relocates the two existing preconnect hints earlier; same font family, weights and display behavior. All bodies, canonical URLs, registration and indexing restrictions preserved. Source is not changed; temporary candidate is deleted. No new external origin. Separate lossless asset experiment checks 7 WebP assets with exact decoded RGBA equality, dimensions and relevant metadata preservation. Larger or nonidentical candidates rejected; original full-size PNG artwork remains untouched. No binary or font substitution is automatically adopted.

Record LCP, FCP, load, TTFB, load-window CLS, long-task blocking, font discovery, response-encoded transfer bytes and request failures. Alternating trial order; cold isolated browser contexts. Synthetic profiles: desktop 20ms latency/10Mbps down/2Mbps up/1x CPU; mobile 80ms latency/1.6Mbps down/0.75Mbps up/4x CPU. These are editorial laboratory conditions, not verified South African network distributions. Loopback server with gzip text compression, allowed existing Google Fonts hosts, no other external browser traffic, no form submission. Server/network differences and third-party font timing limit comparison. Use medians and raw repeats, do not equate lab sample median with field 75th percentile or declare long-task metrics to be INP.

## Permanent quality standard

Field Core Web Vitals targets at the 75th percentile: LCP <= 2.5s, INP <= 200ms, CLS <= 0.1, for desktop and mobile. Aspirational internal laboratory targets: median LCP <= 1.2s desktop and <= 2.0s throttled mobile, load-window CLS <= 0.05, no broken visible assets, no horizontal overflow, no font/HTTP/JS failures. Require actual measurements; these are targets, not current achievements. Treat any consistent degradation or visual difference as a blocker for the optimisation, compare against original source and retain evidence. Field metrics require actual eligible real-user data; no live data collection authorised.

Verify current public R25 source identity, all 98 page metadata/links, and the remaining eight viewport configurations (1,568 states, 128 sampled axe scans, 128 reviewable screenshots). R25 existing 392 full axe scans preserved. Automated scans are not a complete WCAG conformance certificate. Manual keyboard/reflow/zoom, typography, clipping, focus visibility, contrast and sampled screenshot review still required; earlier CSS-equivalence failures not waived. No claim of best-in-class ranking without competitive benchmarks measured on the same methodology.

Sources: https://web.dev/articles/vitals ; https://web.dev/articles/font-best-practices ; https://developer.chrome.com/docs/crux/guides/pagespeed-insights .

Search Console/Bing ownership, measured organic demand, and explicit indexing release remain outstanding. Registration and trials remain closed.
