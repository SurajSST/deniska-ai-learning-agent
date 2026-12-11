# Student Progress Profile

## Purpose

Give each learner a private, understandable view of their own progress without turning time spent or chat volume into a score or ranking.

## Current API

GET /api/v1/student/progress/overview returns:
- Active and historical goals, target date, days remaining, weekly study-hour target and current plan status.
- Last-seven-day learning activity: session count, minutes, activity-type breakdown and latest activity.
- Last-seven-day completed assessments and average server-scored result.
- Topic-level mastery records, evidence counts, status and next-review dates.
- Whether the learner has configured routine preferences.

The seven-day reporting window and days remaining use the learner's saved IANA timezone when available; UTC is used only when no valid timezone has been supplied.

## Interpretation and safeguards

- Study duration is activity evidence only; it is never treated as mastery.
- Topic mastery is derived from verified, server-scored assessments and delayed recall.
- A learner sees their own profile; there is no comparative rank or public leaderboard.
- A goal remains awaiting_verified_curriculum until the full curriculum source and topic mapping needed for a plan are verified.
- Self-reported confidence/reflection can guide a tutor's next explanation but does not increase mastery score.
- Teacher sharing is not part of this endpoint. Future teacher access requires verified teacher identity, explicit learner consent, revocation and access audit logs.

## Remaining work

A student-facing visual dashboard, progress charts, validated milestones, full-goal diagnostics and learner-consented teacher reports remain pending. The API is the data foundation, not a finished dashboard UI.
