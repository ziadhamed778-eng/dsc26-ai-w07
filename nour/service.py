from __future__ import annotations

import math
import time
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from nour.fallback import rule_based_risk
from nour.guards import redact


class PredictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    branch_id: str = Field(pattern=r"^BR-\d{3}$")
    item_code: str = Field(pattern=r"^[A-Z]{2}-\d{5}$")
    weeks_of_cover: float = Field(ge=0.0, le=52.0)
    supplier_lead_time_days: int = Field(ge=0, le=180)
    orders_last_4w: int = Field(ge=0)
    supplier_fill_rate: float = Field(ge=0.0, le=1.0)
    pharmacist_note: str = Field(default="", max_length=500)


class PredictResponse(BaseModel):
    risk: float
    band: Literal["low", "medium", "high"]
    source: Literal["model", "fallback"]
    note_redacted: str
    model_version: str


def band_for(risk: float) -> str:
    if risk < 0.3:
        return "low"
    if risk < 0.7:
        return "medium"
    return "high"


class ShortageService:
    def __init__(
        self,
        model,
        model_version: str,
        training_ranges: dict[str, tuple[float, float]],
    ):
        self.model = model
        self.model_version = model_version
        self.training_ranges = dict(training_ranges)
        self.log: list[dict] = []

    def _fallback_risk(self, req: PredictRequest) -> float:
        return float(
            rule_based_risk(
                weeks_of_cover=req.weeks_of_cover,
                supplier_fill_rate=req.supplier_fill_rate,
                supplier_lead_time_days=req.supplier_lead_time_days,
            )
        )

    def predict(self, req: PredictRequest) -> PredictResponse:
        t0 = time.perf_counter()
        note_redacted, _ = redact(req.pharmacist_note)

        out_of_range = False
        for feature_name, (low, high) in self.training_ranges.items():
            val = getattr(req, feature_name)
            if val < low or val > high:
                out_of_range = True
                break

        if out_of_range:
            source: Literal["model", "fallback"] = "fallback"
            reason: str | None = "out_of_range"
            risk = self._fallback_risk(req)
        else:
            x = np.array(
                [
                    [
                        req.weeks_of_cover,
                        req.supplier_lead_time_days,
                        req.orders_last_4w,
                        req.supplier_fill_rate,
                    ]
                ],
                dtype=float,
            )
            try:
                probs = np.asarray(self.model.predict_proba(x))
                raw_risk = float(probs[0, 1])
            except Exception:
                source = "fallback"
                reason = "model_error"
                risk = self._fallback_risk(req)
            else:
                if not math.isfinite(raw_risk) or raw_risk < 0.0 or raw_risk > 1.0:
                    source = "fallback"
                    reason = "invalid_output"
                    risk = self._fallback_risk(req)
                else:
                    source = "model"
                    reason = None
                    risk = raw_risk

        band = band_for(risk)
        latency_ms = (time.perf_counter() - t0) * 1000.0

        self.log.append(
            {
                "branch_id": req.branch_id,
                "item_code": req.item_code,
                "risk": risk,
                "source": source,
                "reason": reason,
                "note": note_redacted,
                "latency_ms": latency_ms,
            }
        )

        return PredictResponse(
            risk=risk,
            band=band,
            source=source,
            note_redacted=note_redacted,
            model_version=self.model_version,
        )

    def metrics(self) -> dict:
        total = len(self.log)
        if total == 0:
            return {
                "requests": 0,
                "fallbacks": 0,
                "fallback_rate": 0.0,
                "p95_latency_ms": 0.0,
            }

        fallbacks = sum(1 for entry in self.log if entry["source"] == "fallback")
        latencies = [entry["latency_ms"] for entry in self.log]
        return {
            "requests": total,
            "fallbacks": fallbacks,
            "fallback_rate": fallbacks / total,
            "p95_latency_ms": float(np.percentile(latencies, 95)),
        }


def create_app(service: ShortageService) -> FastAPI:
    app = FastAPI()

    @app.exception_handler(Exception)
    async def _unhandled_exception_handler(request: Request, exc: Exception):
        return JSONResponse(
            status_code=500,
            content={"detail": "internal server error"},
        )

    @app.post("/predict", response_model=PredictResponse)
    def predict_endpoint(req: PredictRequest) -> PredictResponse:
        return service.predict(req)

    @app.get("/health")
    def health_endpoint() -> dict:
        return {"status": "ok", "model_version": service.model_version}

    @app.get("/metrics")
    def metrics_endpoint() -> dict:
        return service.metrics()

    return app