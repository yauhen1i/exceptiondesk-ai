import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .fixtures import seed_cases
from .models import AnalysisResult, AuditEvent, CaseStatus, ProcurementCase

FINAL_CASE_STATUSES = {CaseStatus.APPROVED, CaseStatus.REJECTED, CaseStatus.ESCALATED}


class CaseFinalizedError(ValueError):
    pass


class AnalysisRequiredError(ValueError):
    pass


class DecisionNotAllowedError(ValueError):
    pass


class Repository:
    def __init__(self, database_path: Path):
        self.database_path = database_path
        self._lock = threading.RLock()
        self._initialise()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    @contextmanager
    def _session(self):
        connection = self._connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialise(self) -> None:
        with self._lock, self._session() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS cases (
                    id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS analyses (
                    id TEXT PRIMARY KEY,
                    case_id TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(case_id) REFERENCES cases(id)
                );
                CREATE TABLE IF NOT EXISTS audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    case_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(case_id) REFERENCES cases(id)
                );
                CREATE INDEX IF NOT EXISTS idx_analyses_case_created
                    ON analyses(case_id, created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_audit_case_created
                    ON audit_events(case_id, created_at DESC);
                """
            )
            existing = connection.execute("SELECT COUNT(*) AS count FROM cases").fetchone()["count"]
            if existing == 0:
                for case in seed_cases():
                    connection.execute(
                        "INSERT INTO cases(id, status, payload, updated_at) VALUES (?, ?, ?, ?)",
                        (
                            case.id,
                            case.status.value,
                            case.model_dump_json(),
                            case.updated_at.isoformat(),
                        ),
                    )
                    connection.execute(
                        """INSERT INTO audit_events(case_id, event_type, actor, payload, created_at)
                           VALUES (?, ?, ?, ?, ?)""",
                        (
                            case.id,
                            "case_created",
                            "system",
                            json.dumps({"source": "synthetic_demo_data"}),
                            case.created_at.isoformat(),
                        ),
                    )

    def reset_demo_data(self) -> None:
        with self._lock, self._session() as connection:
            connection.execute("DELETE FROM audit_events")
            connection.execute("DELETE FROM analyses")
            connection.execute("DELETE FROM cases")
        self._initialise()

    def list_cases(self) -> list[ProcurementCase]:
        with self._session() as connection:
            rows = connection.execute(
                "SELECT payload FROM cases ORDER BY updated_at DESC, id ASC"
            ).fetchall()
        return [ProcurementCase.model_validate_json(row["payload"]) for row in rows]

    def get_case(self, case_id: str) -> ProcurementCase | None:
        with self._session() as connection:
            row = connection.execute(
                "SELECT payload FROM cases WHERE id = ?", (case_id,)
            ).fetchone()
        return ProcurementCase.model_validate_json(row["payload"]) if row else None

    def save_analysis(self, result: AnalysisResult, actor: str) -> None:
        with self._lock, self._session() as connection:
            case_row = connection.execute(
                "SELECT payload FROM cases WHERE id = ?", (result.case_id,)
            ).fetchone()
            if not case_row:
                raise KeyError(result.case_id)
            case = ProcurementCase.model_validate_json(case_row["payload"])
            if case.status in FINAL_CASE_STATUSES:
                raise CaseFinalizedError(f"{case.id} already has a final human decision")
            case.status = CaseStatus.ANALYZED
            case.updated_at = result.created_at
            connection.execute(
                "UPDATE cases SET status = ?, payload = ?, updated_at = ? WHERE id = ?",
                (
                    case.status.value,
                    case.model_dump_json(),
                    case.updated_at.isoformat(),
                    case.id,
                ),
            )
            connection.execute(
                "INSERT INTO analyses(id, case_id, payload, created_at) VALUES (?, ?, ?, ?)",
                (
                    result.id,
                    result.case_id,
                    result.model_dump_json(),
                    result.created_at.isoformat(),
                ),
            )
            connection.execute(
                """INSERT INTO audit_events(case_id, event_type, actor, payload, created_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    result.case_id,
                    "analysis_completed",
                    actor,
                    json.dumps(
                        {
                            "analysis_id": result.id,
                            "risk_score": result.risk_score,
                            "recommendation": result.recommendation,
                            "provider": result.provider,
                            "prompt_version": result.prompt_version,
                        }
                    ),
                    result.created_at.isoformat(),
                ),
            )

    def latest_analysis(self, case_id: str) -> AnalysisResult | None:
        with self._session() as connection:
            row = connection.execute(
                """SELECT payload FROM analyses WHERE case_id = ?
                   ORDER BY created_at DESC LIMIT 1""",
                (case_id,),
            ).fetchone()
        return AnalysisResult.model_validate_json(row["payload"]) if row else None

    def list_latest_analyses(self) -> list[AnalysisResult]:
        with self._session() as connection:
            rows = connection.execute(
                """
                SELECT a.payload
                FROM analyses a
                INNER JOIN (
                    SELECT case_id, MAX(created_at) AS latest
                    FROM analyses GROUP BY case_id
                ) latest ON latest.case_id = a.case_id AND latest.latest = a.created_at
                ORDER BY a.created_at DESC
                """
            ).fetchall()
        return [AnalysisResult.model_validate_json(row["payload"]) for row in rows]

    def record_decision(
        self, case_id: str, decision: str, actor: str, comment: str
    ) -> tuple[CaseStatus, datetime]:
        status_map = {
            "approve": CaseStatus.APPROVED,
            "reject": CaseStatus.REJECTED,
            "escalate": CaseStatus.ESCALATED,
        }
        decided_at = datetime.now(UTC)
        with self._lock, self._session() as connection:
            row = connection.execute(
                "SELECT payload FROM cases WHERE id = ?", (case_id,)
            ).fetchone()
            if not row:
                raise KeyError(case_id)
            case = ProcurementCase.model_validate_json(row["payload"])
            if case.status in FINAL_CASE_STATUSES:
                raise CaseFinalizedError(f"{case.id} already has a final human decision")
            analysis_row = connection.execute(
                """SELECT payload FROM analyses WHERE case_id = ?
                   ORDER BY created_at DESC LIMIT 1""",
                (case_id,),
            ).fetchone()
            if not analysis_row:
                raise AnalysisRequiredError("Run analysis before recording a decision")
            analysis = AnalysisResult.model_validate_json(analysis_row["payload"])
            if analysis.recommendation == "block" and decision == "approve":
                raise DecisionNotAllowedError(
                    "A blocked case cannot be approved; reject or escalate it for verification"
                )
            case.status = status_map[decision]
            case.updated_at = decided_at
            connection.execute(
                "UPDATE cases SET status = ?, payload = ?, updated_at = ? WHERE id = ?",
                (
                    case.status.value,
                    case.model_dump_json(),
                    decided_at.isoformat(),
                    case_id,
                ),
            )
            connection.execute(
                """INSERT INTO audit_events(case_id, event_type, actor, payload, created_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    case_id,
                    "human_decision",
                    actor,
                    json.dumps({"decision": decision, "comment": comment}),
                    decided_at.isoformat(),
                ),
            )
        return case.status, decided_at

    def audit_events(self, case_id: str, limit: int = 50) -> list[AuditEvent]:
        with self._session() as connection:
            rows = connection.execute(
                """SELECT * FROM audit_events WHERE case_id = ?
                   ORDER BY created_at DESC LIMIT ?""",
                (case_id, limit),
            ).fetchall()
        return [
            AuditEvent(
                id=row["id"],
                case_id=row["case_id"],
                event_type=row["event_type"],
                actor=row["actor"],
                payload=json.loads(row["payload"]),
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        ]

    def decision_stats(self) -> tuple[int, int]:
        with self._session() as connection:
            rows = connection.execute(
                """SELECT payload FROM audit_events
                   WHERE event_type = 'human_decision'"""
            ).fetchall()
        decisions = [json.loads(row["payload"]) for row in rows]
        approvals = sum(item.get("decision") == "approve" for item in decisions)
        return len(decisions), approvals

    def append_audit(
        self, case_id: str, event_type: str, actor: str, payload: dict[str, Any]
    ) -> None:
        timestamp = datetime.now(UTC)
        with self._lock, self._session() as connection:
            connection.execute(
                """INSERT INTO audit_events(case_id, event_type, actor, payload, created_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (case_id, event_type, actor, json.dumps(payload), timestamp.isoformat()),
            )
