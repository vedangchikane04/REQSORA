import re
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.ai_governance import (
    AIAnalysisRun,
    ChangeRequest,
    RequirementAISuggestion,
    RiskHistory,
)
from app.models.documents import Document, DocumentChunk
from app.models.github import CICheckRun, GitHubBranch, PullRequestReview
from app.models.intelligence import (
    Approval,
    DevelopmentEvent,
    PullRequest,
    RequirementEvidence,
    RiskDetection,
    ScopeChange,
)
from app.models.jira import JiraIssue
from app.models.mixins import utcnow
from app.models.project import Project
from app.models.requirement import ProjectRequirement
from app.models.slack import SlackMessage
from app.schemas.intelligence import (
    AIAnalysisRunResponse,
    EvidenceCreateRequest,
    EvidenceReviewRequest,
    ProjectRiskDashboardResponse,
    RequirementAISuggestionResponse,
    RequirementEvidenceResponse,
    RiskDetectionResponse,
    RiskHistoryResponse,
    ScopeDriftFindingResponse,
    ScopeDriftReviewRequest,
    SuggestionReviewRequest,
    TraceabilityMatrixResponse,
    TraceabilityRequirementRow,
)
from app.services.ai_provider_service import AIProviderClient
from app.services.audit_service import AuditService
from app.services.automation_service import AutomationService
from app.services.notification_service import NotificationService

TOKEN_RE = re.compile(r"[a-z0-9]{3,}")
STOP_WORDS = {
    "the",
    "and",
    "for",
    "with",
    "that",
    "this",
    "from",
    "into",
    "must",
    "should",
    "will",
    "shall",
    "have",
    "has",
    "are",
    "was",
    "were",
    "been",
    "not",
    "can",
    "all",
    "use",
    "using",
}


def _keywords(text: str) -> set[str]:
    return {t for t in TOKEN_RE.findall(text.lower()) if t not in STOP_WORDS}


class IntelligenceService:
    """Core REQSORA AI & governance intelligence engine."""

    def __init__(
        self,
        db: Session,
        ai_client: AIProviderClient | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.ai_client = ai_client or AIProviderClient(self.settings)
        self.audit = AuditService(db)
        self.automation = AutomationService(db, self.settings)
        self.notifications = NotificationService(db, self.settings)

    def _record_ai_run(
        self,
        *,
        organization_id: UUID,
        project_id: UUID,
        analysis_type: str,
        provider: str,
        model: str,
        input_summary: str,
        output_json: dict[str, Any],
        token_usage: dict[str, Any] | None,
        user_id: UUID,
    ) -> AIAnalysisRun:
        run = AIAnalysisRun(
            organization_id=organization_id,
            project_id=project_id,
            analysis_type=analysis_type,
            provider=provider,
            model=model,
            status="COMPLETED",
            input_summary=input_summary[:1000],
            output_json=output_json,
            token_usage=token_usage,
            created_by=user_id,
        )
        self.db.add(run)
        self.db.flush()
        return run

    # --- 1. Requirement Intelligence ---
    def analyze_requirements_or_document(
        self,
        *,
        project: Project,
        user_id: UUID,
        requirement_id: UUID | None = None,
        document_id: UUID | None = None,
    ) -> list[RequirementAISuggestionResponse]:
        org_id = project.organization_id
        created_suggestions: list[RequirementAISuggestion] = []

        if document_id is not None:
            doc = self.db.scalar(
                select(Document).where(
                    Document.id == document_id,
                    Document.organization_id == org_id,
                    Document.project_id == project.id,
                )
            )
            if doc is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Document not found."
                )
            chunks = list(
                self.db.scalars(
                    select(DocumentChunk)
                    .where(DocumentChunk.document_id == doc.id)
                    .order_by(DocumentChunk.chunk_index.asc())
                    .limit(12)
                ).all()
            )
            if not chunks:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Document has no processed chunks yet.",
                )
            excerpt = "\n\n".join(c.content for c in chunks)[:12000]

            def _doc_fallback() -> dict[str, Any]:
                items: list[dict[str, Any]] = []
                for line in excerpt.splitlines():
                    clean = line.strip(" -•*\t")
                    if len(clean) >= 20 and any(
                        kw in clean.lower()
                        for kw in ("must", "shall", "should", "require", "deliver", "support", "provide")
                    ):
                        is_nfr = any(
                            n in clean.lower()
                            for n in ("latency", "security", "uptime", "encrypt", "sla", "performance")
                        )
                        items.append(
                            {
                                "suggested_title": clean[:180],
                                "requirement_type": "NON_FUNCTIONAL" if is_nfr else "FUNCTIONAL",
                                "intent": f"Extracted commitment from {doc.title}",
                                "acceptance_criteria": f"Verify deliverable satisfies: {clean[:220]}",
                                "dependencies": [],
                                "deliverables": [doc.title],
                                "constraints": [],
                                "ambiguities": (
                                    ["Quantifiable acceptance threshold not explicitly stated."]
                                    if "fast" in clean.lower() or "secure" in clean.lower()
                                    else []
                                ),
                                "missing_information": [],
                                "conflicting_requirements": [],
                                "client_commitments": [clean[:220]],
                                "confidence_score": 0.72,
                            }
                        )
                    if len(items) >= 6:
                        break
                if not items:
                    items.append(
                        {
                            "suggested_title": f"Review scope obligations in {doc.title}",
                            "requirement_type": "FUNCTIONAL",
                            "intent": f"Primary deliverable extraction from {doc.title}",
                            "acceptance_criteria": "Confirm extracted deliverables with project stakeholders.",
                            "dependencies": [],
                            "deliverables": [doc.title],
                            "constraints": [],
                            "ambiguities": ["No explicit 'shall/must' clauses detected; manual review recommended."],
                            "missing_information": ["Acceptance criteria thresholds"],
                            "conflicting_requirements": [],
                            "client_commitments": [],
                            "confidence_score": 0.55,
                        }
                    )
                return {"suggestions": items}

            ai_resp = self.ai_client.generate_structured_json(
                system_prompt=(
                    "You are REQSORA Requirement Intelligence. Extract structured requirements from the project document. "
                    "Return JSON: {\"suggestions\": [{\"suggested_title\": str, \"requirement_type\": \"FUNCTIONAL\"|\"NON_FUNCTIONAL\", "
                    "\"intent\": str, \"acceptance_criteria\": str, \"dependencies\": [str], \"deliverables\": [str], "
                    "\"constraints\": [str], \"ambiguities\": [str], \"missing_information\": [str], "
                    "\"conflicting_requirements\": [str], \"client_commitments\": [str], \"confidence_score\": float}]}"
                ),
                user_prompt=f"Document: {doc.title} ({doc.document_type})\n\n{excerpt}",
                fallback_fn=_doc_fallback,
            )
            self._record_ai_run(
                organization_id=org_id,
                project_id=project.id,
                analysis_type="DOCUMENT_REQUIREMENT_EXTRACTION",
                provider=ai_resp.provider,
                model=ai_resp.model,
                input_summary=f"Document {doc.title} ({len(chunks)} chunks)",
                output_json=ai_resp.data,
                token_usage=ai_resp.token_usage,
                user_id=user_id,
            )
            for item in ai_resp.data.get("suggestions") or []:
                s = RequirementAISuggestion(
                    organization_id=org_id,
                    project_id=project.id,
                    source_document_id=doc.id,
                    suggested_title=str(item.get("suggested_title") or "Extracted Requirement")[:255],
                    requirement_type=str(item.get("requirement_type") or "FUNCTIONAL")[:40],
                    intent=item.get("intent"),
                    acceptance_criteria=item.get("acceptance_criteria"),
                    dependencies=item.get("dependencies") or [],
                    deliverables=item.get("deliverables") or [],
                    constraints=item.get("constraints") or [],
                    ambiguities=item.get("ambiguities") or [],
                    missing_information=item.get("missing_information") or [],
                    conflicting_requirements=item.get("conflicting_requirements") or [],
                    client_commitments=item.get("client_commitments") or [],
                    confidence_score=float(item.get("confidence_score") or 0.7),
                    review_status="PENDING_REVIEW",
                )
                self.db.add(s)
                created_suggestions.append(s)
        else:
            stmt = select(ProjectRequirement).where(
                ProjectRequirement.project_id == project.id,
                ProjectRequirement.organization_id == org_id,
            )
            if requirement_id is not None:
                stmt = stmt.where(ProjectRequirement.id == requirement_id)
            reqs = list(self.db.scalars(stmt).all())
            if not reqs:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="No requirements found to analyze.",
                )

            req_context = "\n".join(
                f"- [{r.requirement_code}] {r.title} | AC: {r.acceptance_criteria or 'NONE'} | Desc: {r.description or 'NONE'}"
                for r in reqs[:25]
            )

            def _req_fallback() -> dict[str, Any]:
                out: list[dict[str, Any]] = []
                for r in reqs[:10]:
                    ambig: list[str] = []
                    missing: list[str] = []
                    if not r.acceptance_criteria:
                        missing.append("Missing explicit acceptance criteria.")
                    if not r.description:
                        missing.append("Missing detailed functional description.")
                    text_low = f"{r.title} {r.description or ''}".lower()
                    for vague in ("fast", "easy", "robust", "scalable", "seamless", "etc"):
                        if vague in text_low:
                            ambig.append(f"Subjective term '{vague}' lacks measurable criteria.")
                    is_nfr = any(
                        n in text_low for n in ("security", "latency", "availability", "sla", "performance")
                    )
                    out.append(
                        {
                            "requirement_id": str(r.id),
                            "suggested_title": r.title,
                            "requirement_type": "NON_FUNCTIONAL" if is_nfr else "FUNCTIONAL",
                            "intent": r.description or r.title,
                            "acceptance_criteria": r.acceptance_criteria
                            or f"Automated & QA verification completed for {r.requirement_code}.",
                            "dependencies": [],
                            "deliverables": [r.title],
                            "constraints": [],
                            "ambiguities": ambig,
                            "missing_information": missing,
                            "conflicting_requirements": [],
                            "client_commitments": (
                                [r.title] if r.priority in {"HIGH", "CRITICAL"} else []
                            ),
                            "confidence_score": 0.78 if not missing else 0.62,
                        }
                    )
                return {"suggestions": out}

            ai_resp = self.ai_client.generate_structured_json(
                system_prompt=(
                    "You are REQSORA Requirement Intelligence. Analyze each requirement for intent, type, "
                    "acceptance criteria, dependencies, deliverables, constraints, ambiguities, missing info, conflicts, and client commitments. "
                    "Return JSON: {\"suggestions\": [{\"requirement_id\": str, \"suggested_title\": str, \"requirement_type\": str, "
                    "\"intent\": str, \"acceptance_criteria\": str, \"dependencies\": [str], \"deliverables\": [str], \"constraints\": [str], "
                    "\"ambiguities\": [str], \"missing_information\": [str], \"conflicting_requirements\": [str], \"client_commitments\": [str], \"confidence_score\": float}]}"
                ),
                user_prompt=f"Project: {project.name}\n\nRequirements:\n{req_context}",
                fallback_fn=_req_fallback,
            )
            self._record_ai_run(
                organization_id=org_id,
                project_id=project.id,
                analysis_type="REQUIREMENT_QUALITY_ANALYSIS",
                provider=ai_resp.provider,
                model=ai_resp.model,
                input_summary=f"Analyzed {len(reqs)} requirement(s)",
                output_json=ai_resp.data,
                token_usage=ai_resp.token_usage,
                user_id=user_id,
            )
            valid_req_ids = {str(r.id) for r in reqs}
            for item in ai_resp.data.get("suggestions") or []:
                rid_raw = item.get("requirement_id")
                rid = UUID(rid_raw) if rid_raw in valid_req_ids else (reqs[0].id if len(reqs) == 1 else None)
                s = RequirementAISuggestion(
                    organization_id=org_id,
                    project_id=project.id,
                    requirement_id=rid,
                    suggested_title=str(item.get("suggested_title") or "Requirement Analysis")[:255],
                    requirement_type=str(item.get("requirement_type") or "FUNCTIONAL")[:40],
                    intent=item.get("intent"),
                    acceptance_criteria=item.get("acceptance_criteria"),
                    dependencies=item.get("dependencies") or [],
                    deliverables=item.get("deliverables") or [],
                    constraints=item.get("constraints") or [],
                    ambiguities=item.get("ambiguities") or [],
                    missing_information=item.get("missing_information") or [],
                    conflicting_requirements=item.get("conflicting_requirements") or [],
                    client_commitments=item.get("client_commitments") or [],
                    confidence_score=float(item.get("confidence_score") or 0.75),
                    review_status="PENDING_REVIEW",
                )
                self.db.add(s)
                created_suggestions.append(s)

        self.audit.record_event(
            action="intelligence.requirements_analyzed",
            entity_type="project",
            entity_id=project.id,
            organization_id=org_id,
            project_id=project.id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"suggestions_created": len(created_suggestions)},
        )
        self.db.commit()
        for s in created_suggestions:
            self.db.refresh(s)
        return [RequirementAISuggestionResponse.model_validate(s) for s in created_suggestions]

    def list_suggestions(
        self, organization_id: UUID, project_id: UUID
    ) -> list[RequirementAISuggestionResponse]:
        rows = list(
            self.db.scalars(
                select(RequirementAISuggestion)
                .where(
                    RequirementAISuggestion.organization_id == organization_id,
                    RequirementAISuggestion.project_id == project_id,
                )
                .order_by(desc(RequirementAISuggestion.created_at))
            ).all()
        )
        return [RequirementAISuggestionResponse.model_validate(s) for s in rows]

    def review_suggestion(
        self,
        *,
        organization_id: UUID,
        suggestion_id: UUID,
        user_id: UUID,
        payload: SuggestionReviewRequest,
    ) -> RequirementAISuggestionResponse:
        s = self.db.scalar(
            select(RequirementAISuggestion).where(
                RequirementAISuggestion.id == suggestion_id,
                RequirementAISuggestion.organization_id == organization_id,
            )
        )
        if s is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="AI suggestion not found."
            )
        now = utcnow()
        s.review_status = payload.decision
        s.reviewed_by = user_id
        s.reviewed_at = now

        if payload.decision == "ACCEPTED":
            if s.requirement_id is not None:
                req = self.db.get(ProjectRequirement, s.requirement_id)
                # Guardrail: AI suggestions never silently mutate APPROVED requirements
                if req is not None and req.approval_status != "APPROVED":
                    if s.acceptance_criteria and not req.acceptance_criteria:
                        req.acceptance_criteria = s.acceptance_criteria
                    if s.intent and not req.description:
                        req.description = s.intent
            elif payload.create_requirement_if_missing:
                existing_codes = {
                    r.requirement_code
                    for r in self.db.scalars(
                        select(ProjectRequirement).where(
                            ProjectRequirement.project_id == s.project_id
                        )
                    ).all()
                }
                idx = len(existing_codes) + 1
                code = f"REQ-AI-{idx:03d}"
                while code in existing_codes:
                    idx += 1
                    code = f"REQ-AI-{idx:03d}"
                new_req = ProjectRequirement(
                    project_id=s.project_id,
                    organization_id=s.organization_id,
                    requirement_code=code,
                    title=s.suggested_title[:255],
                    description=s.intent,
                    category=s.requirement_type,
                    priority="MEDIUM",
                    acceptance_criteria=s.acceptance_criteria,
                    current_status="NOT_STARTED",
                    confidence_score=s.confidence_score,
                    approval_status="PENDING_APPROVAL",
                    source_type="AI_EXTRACTED",
                    source_document_id=s.source_document_id,
                )
                self.db.add(new_req)
                self.db.flush()
                s.requirement_id = new_req.id

        self.audit.record_event(
            action=f"intelligence.suggestion_{payload.decision.lower()}",
            entity_type="requirement_ai_suggestion",
            entity_id=s.id,
            organization_id=s.organization_id,
            project_id=s.project_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"decision": payload.decision},
        )
        self.db.commit()
        self.db.refresh(s)
        return RequirementAISuggestionResponse.model_validate(s)

    # --- 2. Evidence Intelligence & Traceability ---
    def create_manual_evidence(
        self, project: Project, user_id: UUID, payload: EvidenceCreateRequest
    ) -> RequirementEvidenceResponse:
        req = self.db.scalar(
            select(ProjectRequirement).where(
                ProjectRequirement.id == payload.requirement_id,
                ProjectRequirement.project_id == project.id,
                ProjectRequirement.organization_id == project.organization_id,
            )
        )
        if req is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Requirement not found in this project.",
            )

        ev = RequirementEvidence(
            organization_id=project.organization_id,
            project_id=project.id,
            requirement_id=req.id,
            pull_request_id=payload.pull_request_id,
            development_event_id=payload.development_event_id,
            jira_issue_id=payload.jira_issue_id,
            slack_message_id=payload.slack_message_id,
            document_chunk_id=payload.document_chunk_id,
            change_request_id=payload.change_request_id,
            evidence_type=payload.source_type.upper(),
            source_type=payload.source_type.upper(),
            source_identifier=payload.source_identifier.strip(),
            source_url=payload.source_url,
            relevant_text=payload.relevant_text,
            summary=payload.summary or f"Manual evidence link ({payload.source_type})",
            evidence_status=payload.evidence_status,
            confidence_score=payload.confidence_score,
            ai_explanation="Manually linked by team member.",
            review_status="APPROVED",
            verified_by=user_id,
            verified_at=utcnow(),
        )
        self.db.add(ev)
        self.audit.record_event(
            action="evidence.linked",
            entity_type="requirement_evidence",
            entity_id=ev.id,
            organization_id=project.organization_id,
            project_id=project.id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"requirement_code": req.requirement_code, "source": payload.source_identifier},
        )
        self.db.commit()
        self.db.refresh(ev)
        return RequirementEvidenceResponse.model_validate(ev)

    def correlate_project_evidence(
        self, project: Project, user_id: UUID
    ) -> list[RequirementEvidenceResponse]:
        org_id = project.organization_id
        reqs = list(
            self.db.scalars(
                select(ProjectRequirement)
                .where(
                    ProjectRequirement.project_id == project.id,
                    ProjectRequirement.organization_id == org_id,
                )
                .order_by(ProjectRequirement.requirement_code.asc())
            ).all()
        )
        if not reqs:
            return []

        prs = list(
            self.db.scalars(
                select(PullRequest).where(PullRequest.project_id == project.id)
            ).all()
        )
        commits = list(
            self.db.scalars(
                select(DevelopmentEvent).where(
                    DevelopmentEvent.project_id == project.id,
                    DevelopmentEvent.event_type == "COMMIT",
                )
            ).all()
        )
        jira_issues = list(
            self.db.scalars(select(JiraIssue).where(JiraIssue.project_id == project.id)).all()
        )
        slack_msgs = list(
            self.db.scalars(
                select(SlackMessage).where(SlackMessage.project_id == project.id)
            ).all()
        )
        doc_chunks = list(
            self.db.scalars(
                select(DocumentChunk).where(DocumentChunk.project_id == project.id).limit(100)
            ).all()
        )
        existing_pairs = {
            (e.requirement_id, e.source_type, e.source_identifier)
            for e in self.db.scalars(
                select(RequirementEvidence).where(
                    RequirementEvidence.project_id == project.id
                )
            ).all()
        }

        created: list[RequirementEvidence] = []

        def _maybe_link(
            *,
            req: ProjectRequirement,
            source_type: str,
            source_identifier: str,
            text_blob: str,
            source_url: str | None = None,
            pr_id: UUID | None = None,
            dev_ev_id: UUID | None = None,
            jira_id: UUID | None = None,
            slack_id: UUID | None = None,
            chunk_id: UUID | None = None,
        ) -> None:
            if (req.id, source_type, source_identifier) in existing_pairs:
                return
            req_kw = _keywords(f"{req.requirement_code} {req.title} {req.description or ''}")
            src_kw = _keywords(text_blob)
            code_hit = req.requirement_code.lower() in text_blob.lower()
            overlap = len(req_kw & src_kw)
            if not code_hit and overlap < 2:
                return
            score = min(0.95, 0.85 if code_hit else (0.45 + 0.12 * overlap))
            ev = RequirementEvidence(
                organization_id=org_id,
                project_id=project.id,
                requirement_id=req.id,
                pull_request_id=pr_id,
                development_event_id=dev_ev_id,
                jira_issue_id=jira_id,
                slack_message_id=slack_id,
                document_chunk_id=chunk_id,
                evidence_type=source_type,
                source_type=source_type,
                source_identifier=source_identifier[:200],
                source_url=source_url,
                relevant_text=text_blob[:1200],
                summary=f"Correlated {source_type} ({source_identifier}) to {req.requirement_code}",
                evidence_status="SUPPORTING" if score >= 0.65 else "PARTIAL",
                confidence_score=round(score, 2),
                ai_explanation=(
                    f"Matched requirement code {req.requirement_code}."
                    if code_hit
                    else f"Matched {overlap} domain keywords between requirement and {source_type}."
                ),
                review_status="PENDING_REVIEW",
            )
            self.db.add(ev)
            existing_pairs.add((req.id, source_type, source_identifier))
            created.append(ev)

        for req in reqs:
            for pr in prs:
                _maybe_link(
                    req=req,
                    source_type="GITHUB_PR",
                    source_identifier=f"{pr.repository_name}#{pr.external_pr_number}",
                    text_blob=f"{pr.title} {pr.head_branch or ''} {pr.base_branch or ''}",
                    source_url=pr.url,
                    pr_id=pr.id,
                )
            for c in commits:
                _maybe_link(
                    req=req,
                    source_type="GITHUB_COMMIT",
                    source_identifier=c.external_id or str(c.id),
                    text_blob=f"{c.title} {c.branch_name or ''}",
                    source_url=c.html_url,
                    dev_ev_id=c.id,
                )
            for j in jira_issues:
                _maybe_link(
                    req=req,
                    source_type="JIRA_ISSUE",
                    source_identifier=j.issue_key,
                    text_blob=f"{j.issue_key} {j.summary} {j.description or ''}",
                    source_url=j.external_url,
                    jira_id=j.id,
                )
            for sm in slack_msgs:
                _maybe_link(
                    req=req,
                    source_type="SLACK_MESSAGE",
                    source_identifier=f"#{sm.channel_name or sm.channel_id}:{sm.message_ts}",
                    text_blob=sm.text,
                    source_url=sm.permalink,
                    slack_id=sm.id,
                )
            for ch in doc_chunks:
                _maybe_link(
                    req=req,
                    source_type="DOCUMENT_CHUNK",
                    source_identifier=f"chunk:{ch.id}",
                    text_blob=ch.content,
                    chunk_id=ch.id,
                )

        self._record_ai_run(
            organization_id=org_id,
            project_id=project.id,
            analysis_type="EVIDENCE_CORRELATION",
            provider="hybrid_correlator",
            model="keyword-code-matcher-v1",
            input_summary=f"Correlated {len(reqs)} requirements against PRs={len(prs)}, Jira={len(jira_issues)}, Slack={len(slack_msgs)}, Chunks={len(doc_chunks)}",
            output_json={"new_evidence_links": len(created)},
            token_usage=None,
            user_id=user_id,
        )
        # P3: Emit EVIDENCE_MISSING deterministically when any requirement lacks non-rejected evidence
        ev_req_ids = {
            e.requirement_id
            for e in self.db.scalars(
                select(RequirementEvidence).where(
                    RequirementEvidence.organization_id == org_id,
                    RequirementEvidence.project_id == project.id,
                    RequirementEvidence.review_status != "REJECTED",
                )
            ).all()
        }
        missing_reqs = [r for r in reqs if r.id not in ev_req_ids]
        if missing_reqs:
            self.automation.emit_event(
                organization_id=org_id,
                project_id=project.id,
                event_type="EVIDENCE_MISSING",
                entity_type="project",
                entity_id=project.id,
                safe_payload={
                    "project_name": project.name,
                    "missing_count": len(missing_reqs),
                    "requirement_codes": [r.requirement_code for r in missing_reqs[:15]],
                },
                dispatch_now=False,
                idempotency_key=f"evidence_missing:{project.id}:{utcnow().strftime('%Y%m%d')}",
            )
        self.db.commit()
        for e in created:
            self.db.refresh(e)
        return [RequirementEvidenceResponse.model_validate(e) for e in created]

    def review_evidence(
        self,
        *,
        organization_id: UUID,
        evidence_id: UUID,
        user_id: UUID,
        payload: EvidenceReviewRequest,
    ) -> RequirementEvidenceResponse:
        ev = self.db.scalar(
            select(RequirementEvidence).where(
                RequirementEvidence.id == evidence_id,
                RequirementEvidence.organization_id == organization_id,
            )
        )
        if ev is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Evidence record not found."
            )
        ev.review_status = payload.review_status
        if payload.evidence_status:
            ev.evidence_status = payload.evidence_status
        ev.verified_by = user_id
        ev.verified_at = utcnow()
        self.audit.record_event(
            action=f"evidence.{payload.review_status.lower()}",
            entity_type="requirement_evidence",
            entity_id=ev.id,
            organization_id=ev.organization_id,
            project_id=ev.project_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"review_status": ev.review_status},
        )
        self.db.commit()
        self.db.refresh(ev)
        return RequirementEvidenceResponse.model_validate(ev)

    def get_traceability_matrix(
        self, organization_id: UUID, project_id: UUID
    ) -> TraceabilityMatrixResponse:
        reqs = list(
            self.db.scalars(
                select(ProjectRequirement)
                .where(
                    ProjectRequirement.organization_id == organization_id,
                    ProjectRequirement.project_id == project_id,
                )
                .order_by(ProjectRequirement.requirement_code.asc())
            ).all()
        )
        all_ev = list(
            self.db.scalars(
                select(RequirementEvidence).where(
                    RequirementEvidence.organization_id == organization_id,
                    RequirementEvidence.project_id == project_id,
                )
            ).all()
        )
        approvals = list(
            self.db.scalars(
                select(Approval).where(
                    Approval.organization_id == organization_id,
                    Approval.project_id == project_id,
                    Approval.requirement_id.is_not(None),
                )
            ).all()
        )
        ev_by_req: dict[UUID, list[RequirementEvidence]] = {}
        for e in all_ev:
            ev_by_req.setdefault(e.requirement_id, []).append(e)
        app_by_req: dict[UUID, int] = {}
        for a in approvals:
            if a.requirement_id:
                app_by_req[a.requirement_id] = app_by_req.get(a.requirement_id, 0) + 1

        rows: list[TraceabilityRequirementRow] = []
        counts = {
            "FULLY_SUPPORTED": 0,
            "PARTIALLY_SUPPORTED": 0,
            "NO_EVIDENCE": 0,
            "CONFLICTING_EVIDENCE": 0,
            "AWAITING_REVIEW": 0,
        }

        for r in reqs:
            items = ev_by_req.get(r.id, [])
            active_items = [i for i in items if i.review_status != "REJECTED"]
            approved_items = [i for i in active_items if i.review_status == "APPROVED"]
            has_conflict = any(i.evidence_status == "CONFLICTING" for i in active_items)
            has_pending = any(i.review_status == "PENDING_REVIEW" for i in active_items)

            if has_conflict:
                state = "CONFLICTING_EVIDENCE"
            elif not active_items:
                state = "NO_EVIDENCE"
            elif has_pending and not approved_items:
                state = "AWAITING_REVIEW"
            elif len(approved_items) >= 2 or (
                len(approved_items) == 1
                and any(i.evidence_status == "SUPPORTING" for i in approved_items)
                and r.approval_status == "APPROVED"
            ):
                state = "FULLY_SUPPORTED"
            else:
                state = "PARTIALLY_SUPPORTED"

            counts[state] += 1
            rows.append(
                TraceabilityRequirementRow(
                    requirement_id=r.id,
                    requirement_code=r.requirement_code,
                    title=r.title,
                    current_status=r.current_status,
                    approval_status=r.approval_status,
                    priority=r.priority,
                    traceability_state=state,
                    evidence_count=len(active_items),
                    approved_evidence_count=len(approved_items),
                    documents_count=sum(
                        1 for i in active_items if i.document_chunk_id or i.source_type == "DOCUMENT_CHUNK"
                    )
                    + (1 if r.source_document_id else 0),
                    jira_issues_count=sum(
                        1 for i in active_items if i.jira_issue_id or i.source_type == "JIRA_ISSUE"
                    ),
                    github_links_count=sum(
                        1
                        for i in active_items
                        if i.pull_request_id
                        or i.development_event_id
                        or (i.source_type or "").startswith("GITHUB")
                    ),
                    slack_links_count=sum(
                        1 for i in active_items if i.slack_message_id or i.source_type == "SLACK_MESSAGE"
                    ),
                    change_requests_count=sum(
                        1 for i in active_items if i.change_request_id or i.source_type == "CHANGE_REQUEST"
                    ),
                    approvals_count=app_by_req.get(r.id, 0),
                    evidence_items=[RequirementEvidenceResponse.model_validate(i) for i in items],
                )
            )

        return TraceabilityMatrixResponse(
            project_id=project_id,
            total_requirements=len(reqs),
            fully_supported_count=counts["FULLY_SUPPORTED"],
            partially_supported_count=counts["PARTIALLY_SUPPORTED"],
            no_evidence_count=counts["NO_EVIDENCE"],
            conflicting_evidence_count=counts["CONFLICTING_EVIDENCE"],
            awaiting_review_count=counts["AWAITING_REVIEW"],
            rows=rows,
        )

    # --- 3. Scope Drift Detection ---
    def detect_scope_drift(
        self, project: Project, user_id: UUID
    ) -> list[ScopeDriftFindingResponse]:
        org_id = project.organization_id
        reqs = list(
            self.db.scalars(
                select(ProjectRequirement).where(ProjectRequirement.project_id == project.id)
            ).all()
        )
        ev_items = list(
            self.db.scalars(
                select(RequirementEvidence).where(
                    RequirementEvidence.project_id == project.id,
                    RequirementEvidence.review_status != "REJECTED",
                )
            ).all()
        )
        prs = list(
            self.db.scalars(select(PullRequest).where(PullRequest.project_id == project.id)).all()
        )
        jira_issues = list(
            self.db.scalars(select(JiraIssue).where(JiraIssue.project_id == project.id)).all()
        )
        slack_msgs = list(
            self.db.scalars(
                select(SlackMessage).where(SlackMessage.project_id == project.id)
            ).all()
        )

        linked_pr_ids = {e.pull_request_id for e in ev_items if e.pull_request_id}
        linked_jira_ids = {e.jira_issue_id for e in ev_items if e.jira_issue_id}
        reqs_with_ev = {e.requirement_id for e in ev_items}

        existing_titles = {
            sc.title
            for sc in self.db.scalars(
                select(ScopeChange).where(ScopeChange.project_id == project.id)
            ).all()
        }

        created: list[ScopeChange] = []

        def _add_finding(
            *,
            title: str,
            description: str,
            change_type: str,
            severity: str,
            source: str,
            req_ids: list[str],
            refs: list[dict[str, Any]],
            confidence: float,
            recommended_action: str,
        ) -> None:
            if title in existing_titles:
                return
            sc = ScopeChange(
                organization_id=org_id,
                project_id=project.id,
                title=title[:255],
                description=description,
                change_type=change_type,
                impact_level=severity,
                severity=severity,
                status="DETECTED",
                review_status="PENDING_REVIEW",
                detected_source=source,
                affected_requirement_ids=req_ids,
                evidence_refs=refs,
                confidence_score=confidence,
                recommended_action=recommended_action,
            )
            self.db.add(sc)
            existing_titles.add(title)
            created.append(sc)

        # Unlinked GitHub PRs
        unlinked_prs = [p for p in prs if p.id not in linked_pr_ids]
        for pr in unlinked_prs[:5]:
            _add_finding(
                title=f"Unmapped Pull Request {pr.repository_name}#{pr.external_pr_number}",
                description=f"Pull request '{pr.title}' has no linked approved requirement.",
                change_type="UNMAPPED_DEV_WORK",
                severity="MEDIUM",
                source="GITHUB",
                req_ids=[],
                refs=[{"type": "pull_request", "identifier": f"{pr.repository_name}#{pr.external_pr_number}", "url": pr.url}],
                confidence=0.68,
                recommended_action="Link PR to an existing requirement or create a Change Request for review.",
            )

        # Unlinked Jira issues
        for issue in [j for j in jira_issues if j.id not in linked_jira_ids][:5]:
            _add_finding(
                title=f"Unmapped Jira Issue {issue.issue_key}",
                description=f"Jira issue '{issue.summary}' ({issue.issue_type}) is not mapped to any project requirement.",
                change_type="UNMAPPED_JIRA_WORK",
                severity="MEDIUM",
                source="JIRA",
                req_ids=[],
                refs=[{"type": "jira_issue", "identifier": issue.issue_key, "url": issue.external_url}],
                confidence=0.70,
                recommended_action="Verify whether this Jira item belongs to approved scope or requires a Change Request.",
            )

        # Requirements marked VERIFIED without evidence, or missing formal approval
        for req in reqs:
            if req.current_status == "VERIFIED" and req.id not in reqs_with_ev:
                _add_finding(
                    title=f"Verified Requirement Without Evidence: {req.requirement_code}",
                    description=f"Requirement '{req.title}' is marked VERIFIED but has zero supporting evidence links.",
                    change_type="MISSING_EVIDENCE",
                    severity="HIGH",
                    source="REQUIREMENTS",
                    req_ids=[str(req.id)],
                    refs=[{"type": "requirement", "identifier": req.requirement_code}],
                    confidence=0.92,
                    recommended_action="Attach PR, Jira, or test check evidence before keeping VERIFIED status.",
                )
            elif (prs or jira_issues) and req.id not in reqs_with_ev:
                _add_finding(
                    title=f"Requirement Missing Implementation Evidence: {req.requirement_code}",
                    description=f"Requirement '{req.title}' currently has no linked development or issue evidence.",
                    change_type="EVIDENCE_GAP",
                    severity="MEDIUM",
                    source="REQUIREMENTS",
                    req_ids=[str(req.id)],
                    refs=[{"type": "requirement", "identifier": req.requirement_code}],
                    confidence=0.75,
                    recommended_action="Correlate engineering tasks or review delivery timeline.",
                )

        # Client-requested change signals in Slack
        for sm in slack_msgs:
            low = sm.text.lower()
            if any(k in low for k in ("add ", "change ", "scope", "client asked", "new feature", "urgent request")):
                _add_finding(
                    title=f"Potential Client Scope Signal in #{sm.channel_name or sm.channel_id}",
                    description=f"Slack discussion by {sm.user_name or 'team member'}: {sm.text[:300]}",
                    change_type="CLIENT_REQUEST_SIGNAL",
                    severity="MEDIUM",
                    source="SLACK",
                    req_ids=[],
                    refs=[{"type": "slack_message", "identifier": sm.message_ts, "url": sm.permalink}],
                    confidence=0.60,
                    recommended_action="Review Slack context and raise a formal Change Request if scope changes (Slack never counts as formal approval).",
                )

        if created:
            self.automation.emit_event(
                organization_id=org_id,
                project_id=project.id,
                event_type="SCOPE_DRIFT_DETECTED",
                entity_type="project",
                entity_id=project.id,
                safe_payload={
                    "project_name": project.name,
                    "findings_count": len(created),
                    "top_finding": created[0].title,
                },
            )
        self.db.commit()
        return self.list_scope_drift(org_id, project.id)

    def list_scope_drift(
        self, organization_id: UUID, project_id: UUID
    ) -> list[ScopeDriftFindingResponse]:
        rows = list(
            self.db.scalars(
                select(ScopeChange)
                .where(
                    ScopeChange.organization_id == organization_id,
                    ScopeChange.project_id == project_id,
                )
                .order_by(desc(ScopeChange.detected_at))
            ).all()
        )
        return [ScopeDriftFindingResponse.model_validate(r) for r in rows]

    def review_scope_drift(
        self,
        *,
        organization_id: UUID,
        finding_id: UUID,
        user_id: UUID,
        payload: ScopeDriftReviewRequest,
    ) -> ScopeDriftFindingResponse:
        sc = self.db.scalar(
            select(ScopeChange).where(
                ScopeChange.id == finding_id,
                ScopeChange.organization_id == organization_id,
            )
        )
        if sc is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Scope drift finding not found."
            )
        sc.review_status = payload.review_status
        sc.status = "CONFIRMED" if payload.review_status == "CONFIRMED" else "DISMISSED"
        sc.reviewed_by = user_id
        sc.reviewed_at = utcnow()
        self.audit.record_event(
            action=f"scope_drift.{payload.review_status.lower()}",
            entity_type="scope_change",
            entity_id=sc.id,
            organization_id=sc.organization_id,
            project_id=sc.project_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"title": sc.title, "review_status": sc.review_status},
        )
        self.db.commit()
        self.db.refresh(sc)
        return ScopeDriftFindingResponse.model_validate(sc)

    # --- 4. Risk Intelligence ---
    def analyze_project_risks(
        self, project: Project, user_id: UUID
    ) -> ProjectRiskDashboardResponse:
        org_id = project.organization_id
        reqs = list(
            self.db.scalars(
                select(ProjectRequirement).where(ProjectRequirement.project_id == project.id)
            ).all()
        )
        ev_items = list(
            self.db.scalars(
                select(RequirementEvidence).where(
                    RequirementEvidence.project_id == project.id,
                    RequirementEvidence.review_status != "REJECTED",
                )
            ).all()
        )
        drift_items = list(
            self.db.scalars(
                select(ScopeChange).where(
                    ScopeChange.project_id == project.id,
                    ScopeChange.review_status != "DISMISSED",
                )
            ).all()
        )
        pending_approvals = list(
            self.db.scalars(
                select(Approval).where(
                    Approval.project_id == project.id,
                    Approval.status == "PENDING",
                )
            ).all()
        )
        failed_checks = list(
            self.db.scalars(
                select(CICheckRun).where(
                    CICheckRun.project_id == project.id,
                    CICheckRun.conclusion.in_(["FAILURE", "TIMED_OUT"]),
                )
            ).all()
        )

        reqs_with_ev = {e.requirement_id for e in ev_items}
        missing_ev_reqs = [r for r in reqs if r.id not in reqs_with_ev]
        blocked_reqs = [r for r in reqs if r.current_status == "BLOCKED"]
        unapproved_reqs = [r for r in reqs if r.approval_status != "APPROVED"]
        ambiguous_reqs = [r for r in reqs if not r.acceptance_criteria]

        factors: dict[str, float] = {
            "SCOPE": min(100.0, len(drift_items) * 18.0),
            "EVIDENCE_GAP": (
                round((len(missing_ev_reqs) / len(reqs)) * 100.0, 1) if reqs else 0.0
            ),
            "BLOCKER": min(100.0, len(blocked_reqs) * 35.0),
            "APPROVAL_DELAY": min(100.0, (len(pending_approvals) + len(unapproved_reqs)) * 10.0),
            "AMBIGUITY": (
                round((len(ambiguous_reqs) / len(reqs)) * 100.0, 1) if reqs else 0.0
            ),
            "DEV_MISMATCH": min(100.0, len(failed_checks) * 25.0),
        }
        overall_score = round(
            0.25 * factors["EVIDENCE_GAP"]
            + 0.25 * factors["SCOPE"]
            + 0.20 * factors["BLOCKER"]
            + 0.15 * factors["APPROVAL_DELAY"]
            + 0.10 * factors["AMBIGUITY"]
            + 0.05 * factors["DEV_MISMATCH"],
            1,
        )
        if overall_score >= 75:
            risk_level = "CRITICAL"
        elif overall_score >= 50:
            risk_level = "HIGH"
        elif overall_score >= 25:
            risk_level = "MEDIUM"
        else:
            risk_level = "LOW"

        existing_open_titles = {
            r.title
            for r in self.db.scalars(
                select(RiskDetection).where(
                    RiskDetection.project_id == project.id,
                    RiskDetection.status == "OPEN",
                )
            ).all()
        }

        def _upsert_risk(
            *,
            risk_type: str,
            category: str,
            severity: str,
            score: float,
            title: str,
            description: str,
            mitigation: str,
            is_blocker: bool = False,
            req_id: UUID | None = None,
        ) -> None:
            if title in existing_open_titles:
                return
            risk_row = RiskDetection(
                organization_id=org_id,
                project_id=project.id,
                requirement_id=req_id,
                risk_type=risk_type,
                category=category,
                severity=severity,
                risk_score=score,
                title=title[:255],
                description=description,
                contributing_factors=[{"factor": category, "score": score}],
                evidence_refs=[],
                recommended_mitigation=mitigation,
                is_blocker=is_blocker,
                status="OPEN",
            )
            self.db.add(risk_row)
            self.db.flush()
            existing_open_titles.add(title)
            if is_blocker:
                self.automation.emit_event(
                    organization_id=org_id,
                    project_id=project.id,
                    event_type="BLOCKER_CREATED",
                    entity_type="risk_detection",
                    entity_id=risk_row.id,
                    safe_payload={
                        "project_name": project.name,
                        "title": risk_row.title,
                        "severity": risk_row.severity,
                    },
                    dispatch_now=False,
                    idempotency_key=f"blocker_created:{project.id}:{risk_row.id}",
                )

        if missing_ev_reqs:
            _upsert_risk(
                risk_type="EVIDENCE_GAP",
                category="EVIDENCE_GAP",
                severity="HIGH" if len(missing_ev_reqs) > 2 else "MEDIUM",
                score=factors["EVIDENCE_GAP"],
                title=f"{len(missing_ev_reqs)} Requirement(s) Without Implementation Evidence",
                description="Requirements exist without linked PR, commit, Jira, or document evidence.",
                mitigation="Run evidence correlation and link engineering artifacts.",
            )
        if drift_items:
            _upsert_risk(
                risk_type="SCOPE_DRIFT",
                category="SCOPE",
                severity="HIGH" if len(drift_items) >= 3 else "MEDIUM",
                score=factors["SCOPE"],
                title=f"{len(drift_items)} Active Scope Drift Signal(s)",
                description="Unmapped development/Jira work or unapproved scope changes detected.",
                mitigation="Review Scope Intelligence findings and issue formal Change Requests where valid.",
            )
        if blocked_reqs:
            _upsert_risk(
                risk_type="BLOCKER",
                category="BLOCKER",
                severity="CRITICAL",
                score=factors["BLOCKER"],
                title=f"{len(blocked_reqs)} Blocked Requirement(s) Threatening Delivery",
                description="One or more project requirements are marked BLOCKED.",
                mitigation="Escalate blocked requirements and assign owners immediately.",
                is_blocker=True,
                req_id=blocked_reqs[0].id,
            )
        if failed_checks:
            _upsert_risk(
                risk_type="CI_FAILURE",
                category="DEV_MISMATCH",
                severity="MEDIUM",
                score=factors["DEV_MISMATCH"],
                title=f"{len(failed_checks)} Failing CI Check Run(s)",
                description="Failing GitHub checks reduce delivery verification confidence.",
                mitigation="Resolve failing CI checks on mapped repositories.",
            )

        prev_history = self.db.scalar(
            select(RiskHistory)
            .where(
                RiskHistory.organization_id == org_id,
                RiskHistory.project_id == project.id,
            )
            .order_by(desc(RiskHistory.recorded_at))
            .limit(1)
        )
        self.db.add(
            RiskHistory(
                organization_id=org_id,
                project_id=project.id,
                overall_risk_score=overall_score,
                risk_level=risk_level,
                factor_breakdown=factors,
            )
        )
        if prev_history is not None and prev_history.risk_level != risk_level:
            self.automation.emit_event(
                organization_id=org_id,
                project_id=project.id,
                event_type="PROJECT_HEALTH_CHANGED",
                entity_type="project",
                entity_id=project.id,
                safe_payload={
                    "project_name": project.name,
                    "previous_risk_level": prev_history.risk_level,
                    "new_risk_level": risk_level,
                    "overall_risk_score": overall_score,
                },
                dispatch_now=False,
                idempotency_key=f"health_changed:{project.id}:{prev_history.risk_level}:{risk_level}:{utcnow().strftime('%Y%m%d%H')}",
            )

        if risk_level in {"HIGH", "CRITICAL"}:
            ev_name = (
                "CRITICAL_RISK_DETECTED" if risk_level == "CRITICAL" else "HIGH_RISK_DETECTED"
            )
            self.automation.emit_event(
                organization_id=org_id,
                project_id=project.id,
                event_type=ev_name,
                entity_type="project",
                entity_id=project.id,
                safe_payload={
                    "project_name": project.name,
                    "overall_risk_score": overall_score,
                    "risk_level": risk_level,
                },
            )
            self.notifications.notify_organization_members(
                organization_id=org_id,
                project_id=project.id,
                event_type=ev_name,
                title=f"{risk_level} Delivery Risk Detected in {project.name}",
                message=f"Overall risk score reached {overall_score}/100 ({risk_level}).",
                severity=risk_level,
                entity_type="project",
                entity_id=project.id,
                dedup_key=f"{ev_name}:{project.id}:{utcnow().strftime('%Y%m%d%H')}",
            )

        self.audit.record_event(
            action="intelligence.risks_analyzed",
            entity_type="project",
            entity_id=project.id,
            organization_id=org_id,
            project_id=project.id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"overall_risk_score": overall_score, "risk_level": risk_level},
        )
        self.db.commit()
        return self.get_project_risk_dashboard(org_id, project.id)

    def get_project_risk_dashboard(
        self, organization_id: UUID, project_id: UUID
    ) -> ProjectRiskDashboardResponse:
        risks = list(
            self.db.scalars(
                select(RiskDetection)
                .where(
                    RiskDetection.organization_id == organization_id,
                    RiskDetection.project_id == project_id,
                )
                .order_by(desc(RiskDetection.detected_at))
            ).all()
        )
        history = list(
            self.db.scalars(
                select(RiskHistory)
                .where(
                    RiskHistory.organization_id == organization_id,
                    RiskHistory.project_id == project_id,
                )
                .order_by(desc(RiskHistory.recorded_at))
                .limit(20)
            ).all()
        )
        latest = history[0] if history else None
        open_risks = [r for r in risks if r.status in {"OPEN", "MITIGATING"}]
        return ProjectRiskDashboardResponse(
            project_id=project_id,
            overall_risk_score=latest.overall_risk_score if latest else None,
            risk_level=latest.risk_level if latest else None,
            open_risks_count=len(open_risks),
            blockers_count=sum(1 for r in open_risks if r.is_blocker),
            risks=[RiskDetectionResponse.model_validate(r) for r in risks],
            history=[RiskHistoryResponse.model_validate(h) for h in reversed(history)],
        )

    def update_risk_status(
        self,
        *,
        organization_id: UUID,
        risk_id: UUID,
        user_id: UUID,
        new_status: str,
    ) -> RiskDetectionResponse:
        risk = self.db.scalar(
            select(RiskDetection).where(
                RiskDetection.id == risk_id,
                RiskDetection.organization_id == organization_id,
            )
        )
        if risk is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Risk record not found."
            )
        prev_status = risk.status
        risk.status = new_status
        if new_status == "RESOLVED":
            risk.resolved_at = utcnow()
        if (
            risk.is_blocker
            and prev_status in {"OPEN", "MITIGATING"}
            and new_status in {"RESOLVED", "DISMISSED"}
        ):
            self.automation.emit_event(
                organization_id=risk.organization_id,
                project_id=risk.project_id,
                event_type="BLOCKER_RESOLVED",
                entity_type="risk_detection",
                entity_id=risk.id,
                safe_payload={
                    "title": risk.title,
                    "previous_status": prev_status,
                    "new_status": new_status,
                },
                dispatch_now=False,
                idempotency_key=f"blocker_resolved:{risk.id}:{new_status}",
            )
        self.audit.record_event(
            action="risk.status_updated",
            entity_type="risk_detection",
            entity_id=risk.id,
            organization_id=risk.organization_id,
            project_id=risk.project_id,
            actor_type="USER",
            actor_id=user_id,
            metadata={"status": new_status},
        )
        self.db.commit()
        self.db.refresh(risk)
        return RiskDetectionResponse.model_validate(risk)

    def list_ai_runs(
        self, organization_id: UUID, project_id: UUID | None = None
    ) -> list[AIAnalysisRunResponse]:
        stmt = select(AIAnalysisRun).where(
            AIAnalysisRun.organization_id == organization_id
        )
        if project_id is not None:
            stmt = stmt.where(AIAnalysisRun.project_id == project_id)
        rows = list(self.db.scalars(stmt.order_by(desc(AIAnalysisRun.created_at)).limit(30)).all())
        return [AIAnalysisRunResponse.model_validate(r) for r in rows]
