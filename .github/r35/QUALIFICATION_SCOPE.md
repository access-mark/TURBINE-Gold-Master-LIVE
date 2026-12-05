# R35 — Google and Bing search activation readiness

Exact deployed website predecessor: dde5ed022a01e4ab225f0224cabf0483bff784ba (R34). This branch reuses the accepted R23 rehearsal, verifies each proposed page hash against R34, seals a review-only target for the 91 informational pages and four sitemap files, and checks the current public site using the existing bounded HTTP/TLS verifier. No public files are modified. The target is evidence, not a deployment patch or authorisation.

## Required external evidence

- In Google Search Console, verify the Domain property turbine-os.com using the exact DNS record supplied by Google. In Bing Webmaster Tools, verify the corresponding site or approved import. Use the official consoles; an inactive intermediary subscription is not evidence of ownership. No verification tokens or credentials in GitHub.
- Review the exact proposed indexable/held inventory, current product availability and final public rendering. The seven held URLs remain excluded, including Founding 500. The other 91 remain noindex until an explicit release decision.
- Bind a separate indexing authorisation to the current accepted source and exact review target. Re-qualify any later source changes. Only then prepare and independently qualify an atomic change to the 91 meta directives and four sitemap files. Do not merge scratch output or evidence.
- After an authorised release, verify the live source and sitemap and submit through the verified consoles. Do not claim guaranteed indexation, rankings, data or traffic. Registration, advertising, telemetry and provisioning remain separate holds.

The proposed target is generated outside the repository by a read-only workflow; no DNS, account, search submission, paid spend or deployment capability exists in this workflow.
