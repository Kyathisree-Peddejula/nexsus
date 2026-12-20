from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from backend.app.agents.investigator import BoundedInvestigator
from backend.app.correlation.engine import correlate_events
from backend.app.db.models import ActionLogRecord, AnalystReviewRecord, CaseRecord, IncidentRecord
from backend.app.db.session import create_db_engine, create_session_factory, init_db
from backend.app.policies.guardrails import execute_sandbox_action_with_verification
from backend.app.schemas.event import EntityRef, SharedEvent


class NEXSUSRepository:
    def __init__(self, database_url: str | None = None) -> None:
        self.engine = create_db_engine(database_url)
        init_db(self.engine)
        self.SessionLocal: sessionmaker[Session] = create_session_factory(self.engine)
        self.sandbox_state: dict[str, dict[str, Any]] = {}

    def _row_to_event(self, row: IncidentRecord) -> SharedEvent:
        return SharedEvent(
            event_id=row.event_id,
            domain=row.domain,  # type: ignore[arg-type]
            event_type=row.event_type,
            event_time=row.event_time,
            ingested_at=row.ingested_at,
            entity_refs=[EntityRef(**e) for e in (row.entity_refs or [])],
            model_name=row.model_name,
            model_version=row.model_version,
            score=row.score,
            risk_level=row.risk_level,  # type: ignore[arg-type]
            evidence_refs=list(row.evidence_refs or []),
            dataset_id=row.dataset_id,
            review_status=row.review_status,  # type: ignore[arg-type]
            extra_metadata=dict(row.extra_metadata or {}),
        )

    def _row_to_case(self, row: CaseRecord) -> dict[str, Any]:
        return {
            "case_id": row.case_id,
            "incident_ids": list(row.incident_ids or []),
            "shared_entities": list(row.shared_entities or []),
            "correlation_rule": row.correlation_rule,
            "window_minutes": row.window_minutes,
            "severity": row.severity,
            "status": row.status,
            "latest_report": row.latest_report,
        }

    def ensure_seeded_demo_data(self) -> None:
        with self.SessionLocal() as db:
            existing = db.scalars(select(IncidentRecord).limit(1)).first()
            if existing is not None:
                return
        t0 = datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)
        seeded = [
            SharedEvent(
                event_id="inc-1001",
                domain="fraud",
                event_type="suspicious_transfer",
                event_time=t0,
                entity_refs=[EntityRef(entity_type="device", canonical_value="D501", is_synthetic=True)],
                model_name="fingraph-lgb",
                model_version="v1",
                score=0.94,
                risk_level="high",
                evidence_refs=["txn-4501"],
                dataset_id="paysim-demo",
            ),
            SharedEvent(
                event_id="inc-1002",
                domain="network",
                event_type="dos_anomaly",
                event_time=t0 + timedelta(minutes=15),
                entity_refs=[EntityRef(entity_type="device", canonical_value="D501", is_synthetic=True)],
                model_name="sentinel-ae",
                model_version="v1",
                score=0.88,
                risk_level="high",
                evidence_refs=["flow-88"],
                dataset_id="sentinel-demo",
            ),
        ]
        for ev in seeded:
            self.upsert_incident(ev)
        self.recompute_cases(window_minutes=60)

    def clear_all(self) -> None:
        with self.SessionLocal() as db:
            db.query(ActionLogRecord).delete()
            db.query(AnalystReviewRecord).delete()
            db.query(CaseRecord).delete()
            db.query(IncidentRecord).delete()
            db.commit()
        self.sandbox_state.clear()

    def upsert_incident(self, event: SharedEvent) -> SharedEvent:
        with self.SessionLocal() as db:
            row = db.get(IncidentRecord, event.event_id)
            if row is None:
                row = IncidentRecord(event_id=event.event_id)
                db.add(row)
            row.domain = event.domain
            row.event_type = event.event_type
            row.event_time = event.event_time
            row.ingested_at = event.ingested_at
            row.entity_refs = [e.model_dump() for e in event.entity_refs]
            row.model_name = event.model_name
            row.model_version = event.model_version
            row.score = event.score
            row.risk_level = event.risk_level
            row.evidence_refs = list(event.evidence_refs)
            row.dataset_id = event.dataset_id
            row.review_status = event.review_status
            row.extra_metadata = dict(event.extra_metadata)
            db.commit()
            db.refresh(row)
            return self._row_to_event(row)

    def list_incidents(self, domain: str | None = None, risk_level: str | None = None) -> list[SharedEvent]:
        with self.SessionLocal() as db:
            stmt = select(IncidentRecord)
            if domain is not None:
                stmt = stmt.where(IncidentRecord.domain == domain)
            if risk_level is not None:
                stmt = stmt.where(IncidentRecord.risk_level == risk_level)
            rows = db.scalars(stmt).all()
            return [self._row_to_event(r) for r in rows]

    def recompute_cases(self, window_minutes: int = 60) -> list[dict[str, Any]]:
        events = self.list_incidents()
        correlated = correlate_events(events, window_minutes=window_minutes)
        with self.SessionLocal() as db:
            existing_rows = {r.case_id: r for r in db.scalars(select(CaseRecord)).all()}
            seen_ids: set[str] = set()
            for item in correlated:
                cid = item["case_id"]
                seen_ids.add(cid)
                prev = existing_rows.get(cid)
                if prev is None:
                    prev = CaseRecord(case_id=cid, status="open", latest_report=None)
                    db.add(prev)
                prev.incident_ids = item["incident_ids"]
                prev.shared_entities = item["shared_entities"]
                prev.correlation_rule = item["correlation_rule"]
                prev.window_minutes = item["window_minutes"]
                prev.severity = item["severity"]
            for cid, row in existing_rows.items():
                if cid not in seen_ids:
                    db.delete(row)
            db.commit()
        return self.list_cases()

    def list_cases(self) -> list[dict[str, Any]]:
        with self.SessionLocal() as db:
            rows = db.scalars(select(CaseRecord)).all()
            return [self._row_to_case(r) for r in rows]

    def get_case(self, case_id: str) -> dict[str, Any] | None:
        with self.SessionLocal() as db:
            row = db.get(CaseRecord, case_id)
            return self._row_to_case(row) if row is not None else None

    def investigate_case(self, case_id: str) -> dict[str, Any] | None:
        case = self.get_case(case_id)
        if case is None:
            return None
        incidents_dict = {ev.event_id: ev.model_dump(mode="json") for ev in self.list_incidents()}
        cases_dict = {c["case_id"]: c for c in self.list_cases()}
        report = BoundedInvestigator(cases_store=cases_dict, incidents_store=incidents_dict).investigate(case_id)
        with self.SessionLocal() as db:
            row = db.get(CaseRecord, case_id)
            if row is not None:
                row.latest_report = report
                db.commit()
        return report

    def record_review(self, case_id: str, analyst_id: str, verdict: str, notes: str = "") -> dict[str, Any] | None:
        with self.SessionLocal() as db:
            case_row = db.get(CaseRecord, case_id)
            if case_row is None:
                return None
            case_row.status = verdict
            inc_ids = list(case_row.incident_ids or [])
            for inc_id in inc_ids:
                inc_row = db.get(IncidentRecord, inc_id)
                if inc_row is not None:
                    inc_row.review_status = verdict
            entry = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "case_id": case_id,
                "analyst_id": analyst_id,
                "verdict": verdict,
                "notes": notes,
            }
            db.add(AnalystReviewRecord(**entry))
            db.commit()
            return {"case": self._row_to_case(case_row), "review": entry}

    def record_sandbox_action(
        self,
        case_id: str,
        action_type: str,
        analyst_id: str,
        analyst_approved: bool,
        payload: dict[str, Any] | None = None,
        kill_switch_active: bool = False,
    ) -> dict[str, Any] | None:
        if self.get_case(case_id) is None:
            return None
        audit = execute_sandbox_action_with_verification(
            action_type=action_type,
            case_id=case_id,
            analyst_id=analyst_id,
            analyst_approved=analyst_approved,
            sandbox_state=self.sandbox_state,
            payload=payload,
            kill_switch_active=kill_switch_active,
        )
        with self.SessionLocal() as db:
            if audit["allowed"] and action_type == "set_case_status_under_review":
                case_row = db.get(CaseRecord, case_id)
                if case_row is not None:
                    case_row.status = "under_review"
            db.add(ActionLogRecord(**audit))
            db.commit()
        return audit

    def list_audit_logs(self) -> list[dict[str, Any]]:
        with self.SessionLocal() as db:
            rows = db.scalars(select(ActionLogRecord).order_by(ActionLogRecord.id.asc())).all()
            return [
                {
                    "timestamp": r.timestamp,
                    "case_id": r.case_id,
                    "action_type": r.action_type,
                    "risk_level": r.risk_level,
                    "approved_by": r.approved_by,
                    "allowed": r.allowed,
                    "reason": r.reason,
                    "result": r.result,
                    "verified_result": r.verified_result,
                }
                for r in rows
            ]
