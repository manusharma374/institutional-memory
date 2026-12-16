# Production Access Policy - Update v5.1

**Effective:** 2026-06-10
**Policy owner:** Maya Singh, Head of Security
**Approved by:** Carlos Mendes, Head of SRE
**Reference:** SEC-CHG-2026-0610 (supersedes policy-update-2026-05-15, v5.0)

## Summary

Following the June 2026 access audit (finding AUD-26-014), the just-in-time
IAM flow introduced on 2026-05-15 is suspended pending a SOC2 re-review.
Read-only production access reverts to the manual process.

## Changes

- Read-only eligibility: 4 weeks of tenure (was 3 working days).
- The Prod Access Foundations course no longer grants access by itself.
- Requests go to `#sre-access-requests`; the on-call SRE schedules a pairing
  session and provisions access through Okta.
- The urgent 24-hour path is not reinstated.
- Existing JIT grants expire on 2026-06-30 and must be re-requested.

Questions: security@bts-synthetic.example
