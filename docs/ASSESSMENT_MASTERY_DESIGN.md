# Assessment and Topic Mastery Design

## Learning evidence principles

- Questions must map to a versioned, published curriculum source and a verified topic node.
- Every verified question must cite a verified page passage.
- Imported questions remain unreviewed until an authorized curriculum reviewer verifies them.
- Student answers are scored on the server; correct answers are not sent before submission.
- One assessment is evidence, not proof of mastery.
- Study duration, chat volume, streaks, self-reported confidence and learner reflections are not used as mastery scores or comparative ranks.

## Implemented question bank

Supported objective formats are single-answer multiple choice and true/false. Each question stores its source version, topic node, page passage, difficulty, options, correct option, explanation and reviewer audit record. The admin workflow can create, list and verify questions. Verification is blocked unless the source version, topic node and cited passage are all verified.

## Student assessment workflow

1. A learner selects a verified curriculum topic and starts a baseline, practice or delayed-recall attempt.
2. The backend returns 5–20 questions only when enough verified questions exist for that topic.
3. The exact question set is stored with the attempt; answers are accepted only for that set.
4. The server scores the answers and prevents a second submission or cross-student access.
5. After submission, the learner receives their score, per-question feedback and source context.
6. The topic mastery record is recalculated from the learner's most recent completed attempts.

Endpoints:
- POST /api/v1/student/diagnostics/attempts
- POST /api/v1/student/diagnostics/attempts/{attempt_id}/submit
- GET /api/v1/student/diagnostics/mastery
- POST /api/v1/admin/curriculum/questions
- GET /api/v1/admin/curriculum/questions
- POST /api/v1/admin/curriculum/questions/{question_id}/verify

## Mastery calculation v1

The backend considers at most the latest 10 completed, server-scored attempts for the same student and topic. Scores are combined using a 30-day exponential recency weighting. Mastery status follows these rules:

- Fewer than 3 completed attempts: insufficient_evidence.
- Weighted score below 60 after sufficient evidence: needs_review.
- Weighted score from 60 to below 70: learning.
- Weighted score from 70 to below 85: developing.
- Mastered: at least 3 completed attempts, weighted score at least 85, and at least one delayed-recall attempt scoring 80 or above.

The next review is scheduled approximately 1 day for insufficient evidence/needs review, 2 days for learning, 3 days for developing, and 7 days for mastered. These are initial scheduling defaults, not medical or wellbeing advice. The algorithm version is stored with each mastery record so it can be recalibrated transparently.

## Important limitations

- The question bank is empty until an administrator imports and verifies questions; the app must not fabricate curriculum questions and present them as verified.
- The first release supports objective scoring only. Written answers, oral explanations, practical work, teacher rubrics and partial-credit marking are not yet supported.
- The recency-weighted score is a first evidence model, not a psychometrically validated assessment. It must be evaluated with subject teachers before it is used for high-stakes decisions.
- Comparative ranking is disabled. Topic mastery is private personal progress evidence. Any future ranking needs common assessments, comparable conditions, sufficient sample size, learner opt-in and transparent cohort/basis disclosure.
- Teacher dashboards and learner-consented sharing remain separate future work.
