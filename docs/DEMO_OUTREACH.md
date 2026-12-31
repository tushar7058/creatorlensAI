# Hiring-focused demo and outreach

## Two-minute demo
- 0:00–0:15: Independent POC and why content-grounded discovery matters.
- 0:15–0:40: Start fixture ingestion; show persisted job state and counts. Replay to demonstrate no duplicate rows.
- 0:40–1:10: Search an example brief; show creator rank, source evidence and provider mode.
- 1:10–1:30: Simulate denial/revocation, rerun search; show guardrail working.
- 1:30–1:50: Present actual evaluation, tests, failure handling, and pipeline architecture.
- 1:50–2:00: Explain next step: authorized real multimodal ingestion and measured quality.

## Repository presentation
README should show verified local commands, actual screenshots, architecture diagram, benchmark reproduction and limitations. Keep commit history meaningful. Include one real review correction and tradeoff from DECISIONS.md. If a demo isn't deployed, say local demo; if embeddings are fake, say fixture mechanics only. Do not claim partnership, real consent, user adoption or results that have not occurred.

## Interview talking points
- Why PostgreSQL/pgvector rather than separate vector DB?
- How does an incremental ingestion remain idempotent with at-least-once workers?
- What happens if the worker crashes after commit but before acknowledgment?
- How do model output and source evidence validation work?
- How do you prevent revoked or stale content entering ranking or prompts?
- What is the tradeoff between exact and approximate search?
- How do you measure retrieval gain and cost?
- How did AI coding assistance help, and what did you independently verify or correct?

## Outreach template (send only after completing and verifying POC)
Subject: Creator intelligence POC | Founding Engineer application

Hi Megha,

I recently matched with Sparkonomy's Founding Engineer – Backend and Data role on Wellfound and was interested in the challenge of making creator information discoverable and evidence-grounded.

I built CreatorLens AI, an independent POC exploring incremental creator-content ingestion, structured AI insights, hybrid search and consent-aware retrieval using synthetic/authorized data.

GitHub: [repository]
Demo: [verified live URL or recording]
Architecture and evaluation: [documentation]

As an AI Engineer working on production agents and scalable Python backends, I wanted to demonstrate how I approach data quality, reliability and AI-native development. I'd appreciate your feedback and the opportunity to discuss where I could contribute.

Regards,
Tushar Kale

Continue the application process in parallel. Do not delay the requested screening or technical assessment while finishing this POC.
