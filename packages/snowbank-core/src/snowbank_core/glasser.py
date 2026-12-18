"""Glasser runs shared by market quotes and research. Discovery and replay never reserve money."""

from __future__ import annotations

import json
import re
import time
import uuid
from decimal import Decimal, InvalidOperation
from typing import Any

from filelock import FileLock

from snowbank_core.errors import SourceFetchError, SourceNotConfigured
from snowbank_core.runtime import RunContext
from snowbank_core.sources import LiveFetch, atomic_write_text

GLASSER = "https://api.glasser.ai"


def dollars(value: Any) -> Decimal | None:
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        return None
    return amount if amount.is_finite() and amount >= 0 else None


def run_policy(ctx: RunContext) -> tuple[bool, Decimal, Decimal]:
    def setting(name: str, default: str) -> str:
        value = ctx.settings.secret(f"SNOWBANK_GLASSER_{name}")
        return value.get_secret_value().strip() if value else default

    allowed = setting("ALLOW_RUNS", "0").lower() in {"1", "true", "yes"}
    cap = dollars(setting("MAX_CHARGE_USD", "0.05")) or Decimal(0)
    budget = dollars(setting("BUDGET_USD", "0.25")) or Decimal(0)
    return allowed, min(cap, Decimal("0.25")), min(budget, Decimal("1"))


class SpendLedger:
    """Reserve before dispatch. A timeout keeps its reservation until the operator reconciles it."""

    def __init__(self, ctx: RunContext) -> None:
        self.path = ctx.settings.home / ctx.product / "glasser_spend.json"
        self.lock = FileLock(str(self.path) + ".lock")

    def _read(self) -> list[dict[str, Any]]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            # Existing MarketGrid journals are bare arrays. ThesisLab uses a runs envelope.
            rows = data["runs"] if isinstance(data, dict) else data
            if isinstance(rows, list) and all(
                isinstance(r, dict) and dollars(r.get("charge_usd")) is not None for r in rows
            ):
                return rows
        except FileNotFoundError:
            return []
        except (OSError, ValueError, KeyError):
            pass
        raise SourceNotConfigured("Glasser spend ledger needs reconciliation", source="glasser")

    def _write(self, rows: list[dict[str, Any]]) -> None:
        atomic_write_text(
            self.path, json.dumps({"runs": rows} if self.path.parent.name == "thesislab" else rows, indent=1)
        )

    def check(self, amount: Decimal, budget: Decimal) -> list[dict[str, Any]]:
        rows = self._read()
        spent = sum(Decimal(str(r["charge_usd"])) for r in rows)
        if spent + amount > budget:
            raise SourceNotConfigured(f"Glasser budget exceeded (spent ${spent} of ${budget})", source="glasser")
        return rows

    def reserve(self, key: str, endpoint: str, amount: Decimal, budget: Decimal) -> None:
        with self.lock:
            rows = self.check(amount, budget)
            rows.append({"idempotency_key": key, "endpoint": endpoint, "charge_usd": str(amount), "status": "RESERVED"})
            self._write(rows)

    def settle(self, key: str, run: dict[str, Any]) -> None:
        with self.lock:
            rows = self._read()
            for row in rows:
                if row.get("idempotency_key") == key:
                    row.update(run_id=run.get("id"), status=run.get("status"), at=run.get("created_at"))
                    charge = dollars(run.get("charge_usd"))
                    if charge is not None:
                        row["charge_usd"] = str(charge)
                    self._write(rows)
                    return


def paid_run(
    ctx: RunContext,
    *,
    provider: str,
    endpoint: str,
    inputs: dict[str, Any],
    price: Decimal,
    task_id: str | None = None,
) -> LiveFetch:
    key = ctx.settings.secret("GLASSER_API_KEY")
    allowed, cap, budget = run_policy(ctx)
    if not allowed or key is None:
        raise SourceNotConfigured("Glasser needs GLASSER_API_KEY and SNOWBANK_GLASSER_ALLOW_RUNS=1", source="glasser")
    if not price.is_finite() or price <= 0 or price > cap:
        raise SourceNotConfigured(
            f"Glasser {provider}{endpoint} lists ${price}, outside the ${cap} cap", source="glasser"
        )
    auth = {"Authorization": f"Bearer {key.get_secret_value().strip()}"}
    idem = str(uuid.uuid4())
    ledger = SpendLedger(ctx)
    ledger.reserve(idem, provider + endpoint, price, budget)
    data, res = ctx.http.post_json(
        f"{GLASSER}/v1/runs",
        source="glasser",
        headers={**auth, "Idempotency-Key": idem},
        json_body={
            "provider": provider,
            "endpoint": endpoint,
            "input": inputs,
            "max_charge_usd": format(price, "f"),
            **({"task_id": task_id} if task_id else {}),
        },
        max_retries=0,
    )
    deadline = time.monotonic() + 45
    while (
        isinstance(data, dict)
        and data.get("status") in {"QUEUED", "RUNNING"}
        and data.get("id")
        and time.monotonic() < deadline
    ):
        time.sleep(2)
        data, _ = ctx.http.get_json(f"{GLASSER}/v1/runs/{data['id']}", source="glasser", headers=auth)
    if not isinstance(data, dict) or data.get("status") not in {"COMPLETED", "FAILED", "STOPPED", "TIMED_OUT"}:
        raise SourceFetchError("Glasser run unsettled, maximum charge reserved", source="glasser")
    ledger.settle(idem, data)
    response = data.get("provider_response")
    if response is not None and not isinstance(response, dict):
        raise SourceFetchError("Malformed Glasser provider response", source="glasser")
    status = (response or {}).get("http_status")
    if data["status"] != "COMPLETED" or (status is not None and not re.fullmatch(r"2[0-9]{2}", str(status))):
        raise SourceFetchError(f"Glasser run {data['status']}, provider HTTP {status}", source="glasser")
    return LiveFetch(
        {
            k: data[k]
            for k in (
                "id",
                "status",
                "provider",
                "endpoint",
                "output",
                "charge_usd",
                "charge_basis",
                "created_at",
                "completed_at",
                "run_url",
            )
            if k in data
        },
        res.url,
        res.latency_ms,
    )
