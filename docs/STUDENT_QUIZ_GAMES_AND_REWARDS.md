# Student Quiz Games and Sweet Reward Integration

## Student mobile experience
- The student opens `/student-games.html` from the Learning Hub and signs in using the existing student account.
- The page loads only published curriculum topics and starts an existing server-owned assessment attempt.
- Question text and options are returned without correct-answer data. The browser only collects selected options.
- The server scores the single-submit attempt and returns the result and answer review.
- The 10-question Reward Challenge is eligible only when the server confirms 10/10. Browser-side scores are never trusted.
- The existing public `quiz-game.html` remains a separate local-only practice demo; it must not authorize a physical reward.

## Reward authorization contract (next implementation milestone)
1. A completed, server-scored 10/10 attempt may create one reward entitlement tied to the student, assessment attempt, and registered student device.
2. Enforce a unique entitlement per assessment attempt and a unique dispense operation ID. Never create a second entitlement for a replayed submit request.
3. Require a claimed, non-revoked device owned by that student. Do not accept a device ID supplied by the browser as proof of ownership.
4. The Raspberry Pi application authenticates the reward operation through the backend/local trusted service. No AI/provider key or student password is exposed to a peripheral or browser.
5. Commands are short-lived, one-time, acknowledged, and idempotent. The Pi records a command ID before actuating so a retry cannot dispense twice.
6. The backend records pending, delivered, acknowledged, expired, and failed states. A perfect score alone is not represented as a physical dispense.
7. Do not let the student browser call a motor endpoint directly. The backend is the sole reward authority.

## Safety and integrity boundaries
- The browser never receives correct answers before submission.
- Student attempts and results are owner-bound.
- Reward requires exactly ten questions and ten correct answers.
- No global leaderboard is introduced by this feature.
- Mechanical timing, servo angle, motor driver, and candy handling are outside this software milestone.
- Public device commands require HTTPS, per-device credential rotation/revocation, rate limiting, and audit logging.

## Current implementation boundary
The mobile student quiz page is connected to the existing authenticated assessment API. The page reports reward eligibility but explicitly states that automatic dispenser activation awaits the separate secure device reward-command service and matching Raspberry Pi hardware-control support.


## Android-first student experience
The student game is presented as a premium mobile-first app UI with Home, Play, and Profile navigation, touch-friendly controls, and a focused full-screen quiz flow. The page includes a web app manifest and a static-shell service worker so supported Android browsers can offer installation. Only the app shell is cached; authenticated student API responses are never cached. Installability requires HTTPS and browser verification. The UI does not claim a physical dispense until a separate backend/device command acknowledgement exists.
