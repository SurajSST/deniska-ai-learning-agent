# Academic Goal Achievement System

## Learner journey

1. **Set a goal:** programme/exam, target date, current grade/stream, selected curriculum, available weekly study time and learner-defined constraints.
2. **Baseline diagnosis:** short subject/topic diagnostic; distinguish demonstrated knowledge from self-reported confidence.
3. **Map the route:** map the goal to the correct, versioned school curriculum and/or official entrance syllabus; identify prerequisites and coverage gaps.
4. **Build milestones:** define dated, measurable milestones from the target date backwards, including topic mastery, practice and mock assessments.
5. **Create a realistic routine:** weekly and daily study blocks that account for school/college hours, commute, responsibilities, sleep, breaks, device/internet access and the learner's preferred schedule.
6. **Teach and practise:** tutor, word-level explainer, question coach, revision and assessment agents work from the same verified topic map.
7. **Record evidence:** practice attempts, duration, scores, confidence and learner reflections are recorded separately; time spent alone is not mastery.
8. **Adapt:** revise the next plan using demonstrated mastery, forgetting/revision needs, available time and learner feedback. Explain why the plan changed.
9. **Review the goal:** show remaining time, completed milestones, mastery gaps and a transparent readiness estimate with uncertainty.

## Agent responsibilities

- **Goal & Profile Agent:** clarify the learner's goal, target date, current level, available hours and constraints; ask for missing essentials.
- **Curriculum Mapper:** map only to the selected official CDC/NEB or MEC syllabus version; surface missing source coverage.
- **Diagnostic Agent:** measure starting knowledge by topic and identify prerequisites.
- **Academic Planner:** create milestone, weekly and daily plans using verified topic estimates and learner availability.
- **Personal Tutor / Word Explainer:** teach a selected curriculum concept at the learner's level and cite source passages.
- **Practice & Assessment Agent:** create clearly labelled original practice mapped to verified topics; mark using transparent rubrics.
- **Revision Agent:** schedule active recall and spaced revision based on learner performance.
- **Progress Analyst:** report demonstrated mastery, accuracy, retention checks and completion; never invent progress.
- **Wellbeing & Motivation Coach:** encourage, check learner-reported energy/stress and suggest manageable adjustments. It is not a therapist or medical professional.
- **Teacher Assistant:** with the learner's explicit sharing consent and a verified teacher role, show relevant academic evidence and suggested interventions.

Agents share structured goal, curriculum and evidence data, but do not claim to have performed actions another agent did not actually execute.

## Daily routine and wellbeing guardrails

The learner chooses or confirms wake/sleep preferences, timezone, class/college timetable, commute and study availability. The app persists timezone, preferred wake/sleep times, recurring fixed commitments, preferred study windows, break length and maximum study-block length only when the learner supplies them (`GET/POST /api/v1/student/study-preferences`). If these constraints are absent, the planner must ask rather than infer them. Deniska may suggest a balanced routine with breaks, sleep consistency, hydration and ordinary balanced meals, but must not prescribe a diet, supplements, medication or health treatment. It must not infer health conditions or emotion from passive monitoring. The learner can reject or edit any recommendation. Plans should avoid unrealistic hours and adapt when the learner reports illness, family responsibilities, fatigue or schedule changes.

## Progress, readiness and rank

The primary measure is individual learning growth and topic mastery. Show evidence, date, sample size and confidence for each metric. A readiness estimate must explain its basis and uncertainty; it is not a promise of admission or exam success.

Do not create a public leaderboard or rank students by screen time, streaks, money, device use or number of chats. A comparative rank may be shown only when:
- the learner opts in;
- the assessment is common, valid, age/grade/program comparable and sufficiently sampled;
- cohort, date, score basis and sample size are disclosed;
- identity is protected and withdrawal is available;
- accommodations and access differences are considered;
- the rank is supplementary, never the primary measure of ability or worth.

Until those conditions are met, show a private mastery/progress percentile only if statistically defensible, otherwise show individual progress and milestone completion instead of a fabricated rank.

## Teacher access and privacy

- A teacher sees only the learner's explicitly shared academic records and assessments.
- Private AI chats, emotional check-ins and personal reflections are not exposed by default.
- Teacher identity and school/class association must be verified before granting access.
- Every share and access event is auditable and revocable.
- Students can inspect what is shared and withdraw future access.
- Group/class comparisons use de-identified aggregates and minimum cohort sizes.

## Evaluation

Validate with students and subject teachers. Measure pre/post concept understanding, delayed recall, transfer to new questions, topic coverage, plan feasibility and learner-reported confidence. Do not optimize for screen time or app retention.
