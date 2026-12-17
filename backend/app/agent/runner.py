"""Tool execution wrapper: timeouts, bounded retries with jittered backoff,
a hard step budget, and a sanitized trace row for every attempt."""

from __future__ import annotations

import logging
import random
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from typing import Any, TypeVar

from sqlalchemy.orm import Session

from app.models import Run, RunEvent
from app.providers.base import ProviderError

log = logging.getLogger("recruitright.agent")
T = TypeVar("T")

_executor = ThreadPoolExecutor(max_workers=8, thread_name_prefix="tool")


class StepLimitExceeded(RuntimeError):
    pass


class ToolFailed(RuntimeError):
    def __init__(self, tool: str, message: str) -> None:
        super().__init__(f"{tool}: {message}")
        self.tool = tool
        self.message = message


class ToolRunner:
    def __init__(
        self,
        db: Session,
        run: Run,
        *,
        timeout_s: float,
        max_retries: int,
        base_backoff_s: float = 0.5,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.db = db
        self.run = run
        self.timeout_s = timeout_s
        self.max_retries = max_retries
        self.base_backoff_s = base_backoff_s
        self._sleep = sleep
        self._seq = len(run.events)

    def _record(self, **fields: Any) -> None:
        self._seq += 1
        self.db.add(RunEvent(run_id=self.run.id, seq=self._seq, **fields))
        self.db.commit()

    def note(self, node: str, status: str, output: dict[str, Any] | None = None, error: str | None = None) -> None:
        """Record a non-tool graph event (e.g. node skipped, run finalized)."""
        self._record(
            node=node,
            tool=None,
            status=status,
            attempt=1,
            duration_ms=0,
            input_summary={},
            output_summary=output or {},
            error=error,
        )

    def call(
        self,
        node: str,
        tool: str,
        fn: Callable[[], T],
        *,
        input_summary: dict[str, Any],
        summarize: Callable[[T], dict[str, Any]],
    ) -> T:
        attempt = 0
        while True:
            attempt += 1
            if self.run.steps >= self.run.max_steps:
                self._record(
                    node=node,
                    tool=tool,
                    status="error",
                    attempt=attempt,
                    duration_ms=0,
                    input_summary=input_summary,
                    output_summary={},
                    error="Step budget exhausted; workflow stopped safely.",
                )
                raise StepLimitExceeded(f"max_steps={self.run.max_steps} reached")
            self.run.steps += 1
            started = time.perf_counter()
            future = _executor.submit(fn)
            try:
                result = future.result(timeout=self.timeout_s)
            except FutureTimeout:
                future.cancel()
                err, retryable = f"Timed out after {self.timeout_s:g}s", True
            except ProviderError as exc:
                err, retryable = str(exc), exc.retryable
            except ToolFailed as exc:
                err, retryable = exc.message, False
            except Exception as exc:  # noqa: BLE001 - recorded and surfaced as a tool failure
                log.exception("tool_unexpected_error", extra={"tool": tool, "run_id": self.run.id})
                err, retryable = f"Unexpected {type(exc).__name__}", False
            else:
                self._record(
                    node=node,
                    tool=tool,
                    status="ok",
                    attempt=attempt,
                    duration_ms=int((time.perf_counter() - started) * 1000),
                    input_summary=input_summary,
                    output_summary=summarize(result),
                )
                return result

            duration = int((time.perf_counter() - started) * 1000)
            will_retry = retryable and attempt <= self.max_retries
            self._record(
                node=node,
                tool=tool,
                status="retry" if will_retry else "error",
                attempt=attempt,
                duration_ms=duration,
                input_summary=input_summary,
                output_summary={},
                error=err[:500],
            )
            if not will_retry:
                raise ToolFailed(tool, err)
            backoff = self.base_backoff_s * (2 ** (attempt - 1))
            self._sleep(backoff + random.uniform(0, backoff))  # noqa: S311  # nosec B311 - jitter, not crypto
