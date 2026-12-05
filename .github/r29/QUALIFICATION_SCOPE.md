# R29 - Responsive Image Delivery
Exact deployed baseline: 954fe59f25773aefd4ed79d2645695a0f1fb97bf.
Reproduce only three measured responsive derivatives (360w logos, 720w Today). SHA-256 pinned to R27 results. Keep all originals; add only 396 srcset/sizes pairs to 98 pages. No 960w asset; no CSS, JS, link, layout, metadata, registration, indexing, DNS or telemetry changes.

Acceptance: exact source proof and existing SEO checks; 72 actual cold-load samples with 3 repeats per page/theme/source/profile; median mobile Home and Founding 500 LCP <2000ms; >=40% image-transfer saving on all three priority families; median CLS <=0.05 and no increase >0.005 (laboratory noise guard). Capture selected images and shift sources. Automated image geometry/selection, repeatable screenshots, DPR1/2/3 comparison; <=1 CSS px intrinsic rounding allowance only. Manual inspection of brand/product crops for legibility, colour and transparency required before merge. Resampled pixels are not original pixels. Full automated desktop/mobile render/axe and interaction regressions. Preserve registration and indexing holds. No automatic merge or production authority.

One-time materialisation uses a fixed staging branch only. The final qualification candidate must exclude the staging write workflow. R30-R34 remain sequential, gated work packages.
