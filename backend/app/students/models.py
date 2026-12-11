from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
import uuid


def new_id() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class StudentAccount(Base):
    __tablename__ = "student_accounts"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    display_name: Mapped[str] = mapped_column(String(60), nullable=False)
    grade: Mapped[str] = mapped_column(String(80), nullable=False, default="Grade 11 Science")
    target: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    subjects_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    daily_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class StudentSession(Base):
    __tablename__ = "student_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("student_accounts.id", ondelete="CASCADE"), index=True, nullable=False)
    csrf_token: Mapped[str] = mapped_column(String(96), nullable=False)
    expires_at: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    created_at: Mapped[int] = mapped_column(Integer, nullable=False)


class StudentDailyUsage(Base):
    __tablename__ = "student_daily_usage"
    __table_args__ = (UniqueConstraint("user_id", "usage_date", name="uq_student_usage_day"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("student_accounts.id", ondelete="CASCADE"), index=True, nullable=False)
    usage_date: Mapped[date] = mapped_column(Date, nullable=False)
    ai_requests: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    estimated_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class StudentLoginAttempt(Base):
    __tablename__ = "student_login_attempts"
    ip_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    window_started_at: Mapped[int] = mapped_column(Integer, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)



class StudentGoal(Base):
    __tablename__ = "student_goals"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("student_accounts.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    pathway: Mapped[str] = mapped_column(String(80), nullable=False)
    target_program: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    target_exam: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    target_date: Mapped[date] = mapped_column(Date, nullable=False)
    weekly_study_hours: Mapped[int] = mapped_column(Integer, nullable=False)
    baseline_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    plan_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    plan_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class StudentLearningRecord(Base):
    __tablename__ = "student_learning_records"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("student_accounts.id", ondelete="CASCADE"), index=True, nullable=False)
    goal_id: Mapped[str] = mapped_column(ForeignKey("student_goals.id", ondelete="CASCADE"), index=True, nullable=False)
    subject: Mapped[str] = mapped_column(String(80), nullable=False)
    topic: Mapped[str] = mapped_column(String(180), nullable=False)
    activity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    score_percent: Mapped[int | None] = mapped_column(Integer, nullable=True)
    confidence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reflection: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)



class StudentPersonalAgent(Base):
    """A learner-owned personal agent definition; no tools are granted by default."""
    __tablename__ = "student_personal_agents"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("student_accounts.id", ondelete="CASCADE"), index=True, nullable=False)
    goal_id: Mapped[str | None] = mapped_column(ForeignKey("student_goals.id", ondelete="CASCADE"), index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    purpose: Mapped[str] = mapped_column(String(1200), nullable=False)
    tone: Mapped[str] = mapped_column(String(24), nullable=False, default="friendly")
    memory_scope: Mapped[str] = mapped_column(String(16), nullable=False, default="goal")
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class StudentPersonalAgentMessage(Base):
    """Private, optional conversation memory owned by one learner and agent."""
    __tablename__ = "student_personal_agent_messages"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("student_accounts.id", ondelete="CASCADE"), index=True, nullable=False)
    agent_id: Mapped[str] = mapped_column(ForeignKey("student_personal_agents.id", ondelete="CASCADE"), index=True, nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class StudentMission(Base):
    """A learner-owned daily, weekly or monthly mission and its ordered steps."""
    __tablename__ = "student_missions"
    __table_args__ = (UniqueConstraint("user_id", "goal_id", "mission_type", "period_start", name="uq_student_mission_period"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("student_accounts.id", ondelete="CASCADE"), index=True, nullable=False)
    goal_id: Mapped[str | None] = mapped_column(ForeignKey("student_goals.id", ondelete="CASCADE"), index=True, nullable=True)
    mission_type: Mapped[str] = mapped_column(String(12), nullable=False)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    focus_note: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    tasks_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    reflection: Mapped[str] = mapped_column(String(1000), nullable=False, default="")
    mood: Mapped[str] = mapped_column(String(24), nullable=False, default="")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class StudentNotificationPreference(Base):
    """Per-student local-time reminders; actual delivery requires push infrastructure."""
    __tablename__ = "student_notification_preferences"
    user_id: Mapped[str] = mapped_column(ForeignKey("student_accounts.id", ondelete="CASCADE"), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    timezone: Mapped[str] = mapped_column(String(80), nullable=False, default="Asia/Kathmandu")
    morning_time: Mapped[str] = mapped_column(String(5), nullable=False, default="06:30")
    evening_time: Mapped[str] = mapped_column(String(5), nullable=False, default="20:30")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class CurriculumSource(Base):
    """Versioned authoritative or reviewed supporting curriculum document."""

    __tablename__ = "curriculum_sources"
    __table_args__ = (UniqueConstraint("source_key", "version_label", name="uq_curriculum_source_version"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    source_key: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    issuer: Mapped[str] = mapped_column(String(160), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    source_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    framework: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    version_label: Mapped[str] = mapped_column(String(80), nullable=False)
    published_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    language: Mapped[str] = mapped_column(String(20), nullable=False, default="ne")
    document_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    storage_uri: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    ingestion_status: Mapped[str] = mapped_column(String(24), nullable=False, default="identified")
    verification_status: Mapped[str] = mapped_column(String(24), nullable=False, default="unverified")
    reviewer: Mapped[str | None] = mapped_column(String(160), nullable=True)
    review_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    supersedes_id: Mapped[str | None] = mapped_column(ForeignKey("curriculum_sources.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class CurriculumNode(Base):
    """A source-linked curriculum hierarchy node; never a free-floating AI topic."""

    __tablename__ = "curriculum_nodes"
    __table_args__ = (
        UniqueConstraint("source_id", "node_code", name="uq_curriculum_node_source_code"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    source_id: Mapped[str] = mapped_column(ForeignKey("curriculum_sources.id", ondelete="CASCADE"), index=True, nullable=False)
    parent_id: Mapped[str | None] = mapped_column(ForeignKey("curriculum_nodes.id", ondelete="CASCADE"), index=True, nullable=True)
    node_code: Mapped[str] = mapped_column(String(120), nullable=False)
    node_type: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    grade_level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    stream: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    subject_code: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    section_key: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    page_start: Mapped[int | None] = mapped_column(Integer, nullable=True)
    page_end: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_section: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    learning_outcome: Mapped[str] = mapped_column(Text, nullable=False, default="")
    extracted_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    extraction_confidence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    verification_status: Mapped[str] = mapped_column(String(24), nullable=False, default="unreviewed")
    reviewer: Mapped[str | None] = mapped_column(String(160), nullable=True)
    review_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class StudentStudyPreferences(Base):
    """Learner-confirmed routine constraints; never inferred from profile defaults."""

    __tablename__ = "student_study_preferences"
    user_id: Mapped[str] = mapped_column(ForeignKey("student_accounts.id", ondelete="CASCADE"), primary_key=True)
    timezone: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    preferred_wake_time: Mapped[str] = mapped_column(String(5), nullable=False, default="")
    preferred_sleep_time: Mapped[str] = mapped_column(String(5), nullable=False, default="")
    fixed_commitments_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    preferred_study_windows_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    preferred_break_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    max_study_block_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    learner_notes: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class CurriculumPassage(Base):
    """Page-addressable source text used for curriculum-grounded retrieval."""

    __tablename__ = "curriculum_passages"
    __table_args__ = (
        UniqueConstraint("source_id", "content_sha256", name="uq_curriculum_passage_hash"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    source_id: Mapped[str] = mapped_column(ForeignKey("curriculum_sources.id", ondelete="CASCADE"), index=True, nullable=False)
    node_id: Mapped[str | None] = mapped_column(ForeignKey("curriculum_nodes.id", ondelete="SET NULL"), index=True, nullable=True)
    page_start: Mapped[int] = mapped_column(Integer, nullable=False)
    page_end: Mapped[int] = mapped_column(Integer, nullable=False)
    section_label: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    language: Mapped[str] = mapped_column(String(20), nullable=False, default="ne")
    content_text: Mapped[str] = mapped_column(Text, nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(24), nullable=False, default="unreviewed")
    reviewer: Mapped[str | None] = mapped_column(String(160), nullable=True)
    review_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class CurriculumTerm(Base):
    """Curated vocabulary entry linked to a reviewed source passage."""

    __tablename__ = "curriculum_terms"
    __table_args__ = (
        UniqueConstraint("source_id", "normalized_term", "language", name="uq_curriculum_term_source_language"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    source_id: Mapped[str] = mapped_column(ForeignKey("curriculum_sources.id", ondelete="CASCADE"), index=True, nullable=False)
    node_id: Mapped[str | None] = mapped_column(ForeignKey("curriculum_nodes.id", ondelete="SET NULL"), index=True, nullable=True)
    passage_id: Mapped[str | None] = mapped_column(ForeignKey("curriculum_passages.id", ondelete="SET NULL"), index=True, nullable=True)
    term: Mapped[str] = mapped_column(String(240), nullable=False)
    normalized_term: Mapped[str] = mapped_column(String(240), index=True, nullable=False)
    language: Mapped[str] = mapped_column(String(20), nullable=False, default="en")
    definition: Mapped[str] = mapped_column(Text, nullable=False)
    equivalents_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    verification_status: Mapped[str] = mapped_column(String(24), nullable=False, default="unreviewed")
    reviewer: Mapped[str | None] = mapped_column(String(160), nullable=True)
    review_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)



class CurriculumCoverageSection(Base):
    """An audited table-of-contents entry required for source completeness."""

    __tablename__ = "curriculum_coverage_sections"
    __table_args__ = (
        UniqueConstraint("source_id", "section_key", name="uq_curriculum_coverage_section"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    source_id: Mapped[str] = mapped_column(ForeignKey("curriculum_sources.id", ondelete="CASCADE"), index=True, nullable=False)
    section_key: Mapped[str] = mapped_column(String(120), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    page_start: Mapped[int | None] = mapped_column(Integer, nullable=True)
    page_end: Mapped[int | None] = mapped_column(Integer, nullable=True)
    manifest_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reviewer: Mapped[str | None] = mapped_column(String(160), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class CurriculumIngestionIssue(Base):
    """A persisted extraction gap that must be resolved before publication."""

    __tablename__ = "curriculum_ingestion_issues"
    __table_args__ = (
        UniqueConstraint("source_id", "issue_type", "page_number", name="uq_curriculum_ingestion_issue"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    source_id: Mapped[str] = mapped_column(ForeignKey("curriculum_sources.id", ondelete="CASCADE"), index=True, nullable=False)
    issue_type: Mapped[str] = mapped_column(String(40), nullable=False)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    detail: Mapped[str] = mapped_column(String(500), nullable=False)
    resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reviewer: Mapped[str | None] = mapped_column(String(160), nullable=True)
    review_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)



class CurriculumQuestion(Base):
    """Teacher-reviewed objective question mapped to a verified curriculum node."""

    __tablename__ = "curriculum_questions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    source_id: Mapped[str] = mapped_column(ForeignKey("curriculum_sources.id", ondelete="CASCADE"), index=True, nullable=False)
    node_id: Mapped[str] = mapped_column(ForeignKey("curriculum_nodes.id", ondelete="CASCADE"), index=True, nullable=False)
    passage_id: Mapped[str | None] = mapped_column(ForeignKey("curriculum_passages.id", ondelete="SET NULL"), index=True, nullable=True)
    question_type: Mapped[str] = mapped_column(String(24), nullable=False, default="mcq_single")
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    options_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    correct_option: Mapped[str] = mapped_column(String(120), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    difficulty: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    verification_status: Mapped[str] = mapped_column(String(24), nullable=False, default="unreviewed")
    reviewer: Mapped[str | None] = mapped_column(String(160), nullable=True)
    review_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class StudentAssessmentAttempt(Base):
    """One server-scored diagnostic, practice or delayed-recall attempt."""

    __tablename__ = "student_assessment_attempts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("student_accounts.id", ondelete="CASCADE"), index=True, nullable=False)
    goal_id: Mapped[str | None] = mapped_column(ForeignKey("student_goals.id", ondelete="SET NULL"), index=True, nullable=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("curriculum_sources.id", ondelete="CASCADE"), index=True, nullable=False)
    node_id: Mapped[str] = mapped_column(ForeignKey("curriculum_nodes.id", ondelete="CASCADE"), index=True, nullable=False)
    assessment_type: Mapped[str] = mapped_column(String(24), nullable=False, default="practice")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="open")
    question_count: Mapped[int] = mapped_column(Integer, nullable=False)
    question_ids_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    correct_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score_percent: Mapped[int | None] = mapped_column(Integer, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class StudentAssessmentAnswer(Base):
    __tablename__ = "student_assessment_answers"
    __table_args__ = (
        UniqueConstraint("attempt_id", "question_id", name="uq_assessment_attempt_question"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    attempt_id: Mapped[str] = mapped_column(ForeignKey("student_assessment_attempts.id", ondelete="CASCADE"), index=True, nullable=False)
    question_id: Mapped[str] = mapped_column(ForeignKey("curriculum_questions.id", ondelete="CASCADE"), index=True, nullable=False)
    selected_option: Mapped[str] = mapped_column(String(120), nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    answered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class StudentTopicMastery(Base):
    __tablename__ = "student_topic_mastery"
    __table_args__ = (
        UniqueConstraint("user_id", "node_id", name="uq_student_topic_mastery"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("student_accounts.id", ondelete="CASCADE"), index=True, nullable=False)
    node_id: Mapped[str] = mapped_column(ForeignKey("curriculum_nodes.id", ondelete="CASCADE"), index=True, nullable=False)
    mastery_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    evidence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    delayed_recall_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="insufficient_evidence")
    last_assessed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_review_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    algorithm_version: Mapped[str] = mapped_column(String(32), nullable=False, default="recency-recall-v1")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class StudentDevice(Base):
    """One physical Deniska assistant bundle owned by exactly one student account."""
    __tablename__ = "student_devices"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_student_device_owner"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("student_accounts.id", ondelete="CASCADE"), index=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(80), nullable=False, default="Deniska AI Assistant")
    device_family: Mapped[str] = mapped_column(String(40), nullable=False, default="raspberry-pi-4")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    pairing_code_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    pairing_expires_at: Mapped[int | None] = mapped_column(Integer, nullable=True)
    device_token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)
    firmware_version: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    wifi_rssi: Mapped[int | None] = mapped_column(Integer, nullable=True)
    hostname: Mapped[str] = mapped_column(String(63), nullable=False, default="")
    uptime_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    modules_json: Mapped[str] = mapped_column(Text, nullable=False, default='["raspberry_pi_4"]')
    hardware_status_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class StudentDeviceCommand(Base):
    """Allowlisted, auditable command queued for one claimed Deniska device."""
    __tablename__ = "student_device_commands"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    device_id: Mapped[str] = mapped_column(ForeignKey("student_devices.id", ondelete="CASCADE"), index=True, nullable=False)
    command: Mapped[str] = mapped_column(String(40), nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="queued")
    result_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
