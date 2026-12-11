# Multi-user voice identity and personalised learning

Status: implementation specification. This document does not claim that speaker recognition is currently implemented or that the microphone/audio pipeline is operational.

## Product goal

Deniska should support two connected capabilities:

1. **Voice identity:** after a person deliberately activates push-to-talk, Deniska may estimate whether the voice matches an enrolled profile and use the person's chosen display name.
2. **Personalised learning:** when a match is sufficiently confident and the person has an account/profile, Deniska loads that person's own learning preferences, chapter progress, revision history and quiz performance.

Both capabilities are optional. Unknown or uncertain speakers remain guests until they choose to identify themselves.

## Important distinction

- Speech-to-text answers: "What words were spoken?"
- Speaker recognition answers: "Does this voice resemble an enrolled voice profile?"
- Account authentication answers: "Is this person authorised to access this account?"

Speaker recognition is probabilistic. It must not be treated as secure authentication, proof of identity, or permission to reveal private account information. For sensitive account actions, require the normal account sign-in or another approved verification step.

## Proposed interaction

### Enrolment

1. A person selects **Add my voice** while signed in or with a guardian/teacher-approved setup appropriate to the deployment.
2. Deniska explains what voice matching does, what data is created, how it is protected, and how to delete it.
3. The person actively agrees before recording. Friends must enrol themselves; one person must not enrol another person's voice without their permission.
4. The person records several short prompted phrases through a deliberate push-to-talk action. Do not enable background or always-on recording.
5. A server-side speaker-embedding provider creates a voice representation. Store only the minimum representation required, encrypted at rest and linked to that person's profile. Do not keep the original enrolment clips by default.
6. The person can test the match, rename the display label, disable matching, or delete the voice profile.

### Everyday use

1. The user presses the physical push-to-talk control.
2. The ESP32-S3 sends a bounded audio clip to the authenticated backend using the existing planned audio transport.
3. The backend runs speech recognition and, if the feature is enabled and consent exists, speaker matching.
4. If confidence is above a calibrated threshold, the backend returns the profile's display name and a limited profile context for personalisation.
5. If confidence is low, conflicting, or no profile matches, Deniska treats the speaker as **Unknown** and asks what name to use. It must not guess.
6. Deniska responds aloud and updates only the active user's learning record after the user confirms or is reliably associated with that session.

## Profile data

A profile may contain:
- stable internal profile ID;
- chosen display name;
- voice-match enabled/disabled state and consent timestamp/version;
- encrypted speaker representation and provider/model version;
- learning preferences selected by the student;
- chapter progress, quiz attempts and revision history;
- created/updated timestamps and deletion status.

Do not store raw audio by default. Do not expose embeddings to the ESP32, browser, logs, analytics, or other students. Never put provider secrets or device credentials in firmware.

## Matching and fallback rules

- Use a provider/library that supports speaker verification or speaker identification and document its model, thresholds, and limitations.
- Calibrate thresholds using consenting test speakers in the actual device environment; do not invent a universal confidence score.
- Use an **unknown** result when confidence is below threshold, audio quality is poor, or more than one profile is plausible.
- Provide a simple spoken correction: "That's not me" / "I'm [name]". A correction should not silently overwrite an enrolled voice representation; offer a deliberate re-enrolment flow.
- Test with different distances, background noise, ordinary changes in speaking style, and similar-sounding voices.
- Do not use voice matching for access control, attendance discipline, grading, or other consequential decisions.

## Privacy and safeguards

- Explicit, informed, revocable opt-in is required for every enrolled person.
- Because the intended users may include minors, deployment must follow applicable local privacy requirements and obtain appropriate parent/guardian or school approval where required.
- Push-to-talk only; no continuous listening, hidden recording, or ambient identification.
- Show a clear recording indicator while capturing audio.
- Encrypt voice representations in storage and in transit; enforce account-level access controls.
- Keep raw audio ephemeral and out of application logs. Define short-lived processing buffers and deletion behaviour.
- Allow users to disable voice matching and request deletion of their voice profile and associated biometric representation.
- Do not reveal one student's profile, learning history, or personal data to another speaker.
- Keep guest mode available.

## Integration with the existing Deniska architecture

- **ESP32-S3:** remains a push-to-talk audio client. It does not run the speaker-identification model and does not store voiceprints.
- **FastAPI backend:** coordinates authenticated audio requests, speech recognition, speaker matching, profile selection, and the existing learning-agent response.
- **Student profile layer:** owns profile permissions, consent state, learning preferences, and progress.
- **Provider adapter:** isolates the chosen speaker-recognition engine so the provider can be changed without changing firmware.
- **Website:** offers enrolment, consent explanation, profile list, matching toggle, correction, and deletion controls.

## Suggested API contract (design only)

- `POST /api/voice-profiles/enrolment-sessions` — create a short-lived, authenticated enrolment session after consent.
- `POST /api/voice-profiles/{profile_id}/samples` — submit a bounded prompted sample for processing; never persist the raw clip by default.
- `GET /api/voice-profiles` — list only the signed-in user's own profiles/status.
- `PATCH /api/voice-profiles/{profile_id}` — update display name or enabled state.
- `DELETE /api/voice-profiles/{profile_id}` — delete the voice representation and profile link.
- The existing device audio endpoint may return `speaker_status`, `profile_id` (only when authorised), and `display_name`; it must return `unknown` when matching is uncertain.

These routes are proposed contracts, not existing endpoints.

## Implementation phases

1. Confirm the existing account/profile ownership and consent model.
2. Complete and test the existing push-to-talk audio pipeline first; it is currently a design target, not a verified working feature.
3. Add a provider-neutral speaker-matching interface with a deterministic mock for automated tests.
4. Add consent-aware profile storage, encryption, access checks, and deletion.
5. Add enrolment and profile-management UI.
6. Integrate matching into voice sessions with unknown/low-confidence fallback.
7. Connect the selected profile to separate learning progress and preferences.
8. Test with consenting volunteers and teacher/guardian oversight before enabling it on the physical device.

## Acceptance criteria

- Two consenting test users can enrol separate profiles and receive separate profile IDs.
- A matching voice can receive the chosen display name when confidence is sufficient.
- An unenrolled or uncertain voice is treated as Unknown rather than being assigned a guessed identity.
- Each user sees only their own learning history and profile controls.
- Disabling or deleting a voice profile prevents future matching against it.
- Raw audio is not retained by default and no continuous recording is introduced.
- Automated tests cover consent missing, unauthorised profile access, low confidence, unknown speakers, deletion, and profile separation.
- Hardware pinout, microphone capture, and audio transport are verified separately; this feature must not bypass those checks.
