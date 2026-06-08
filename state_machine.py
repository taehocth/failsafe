# state_machine.py
# NORMAL → DEGRADED → ABORT 상태 전이 관리

import time
from config import HYSTERESIS_SEC

class SafetyState:
    NORMAL   = "NORMAL"
    DEGRADED = "DEGRADED"
    ABORT    = "ABORT"

class StateMachine:
    def __init__(self, drone_id: str):
        self.drone_id        = drone_id
        self.state           = SafetyState.NORMAL
        self.warnings        = []
        self.criticals       = []
        self._downgrade_since = None

    def add_warning(self, source: str, msg: str):
        entry = {"source": source, "msg": msg}
        if entry not in self.warnings:
            self.warnings.append(entry)
            print(f"⚠️  [WARNING][{self.drone_id}] {source}: {msg}")

    def add_critical(self, source: str, msg: str):
        entry = {"source": source, "msg": msg}
        if entry not in self.criticals:
            self.criticals.append(entry)
            print(f"🚨 [CRITICAL][{self.drone_id}] {source}: {msg}")

    def clear(self):
        self.warnings.clear()
        self.criticals.clear()

    def update(self) -> str:
        """
        매 루프마다 호출.
        경고/위험 목록 기반으로 상태 전이.
        단계 하락 시 히스테리시스 적용.
        """
        if self.criticals:
            new_state = SafetyState.ABORT
        elif self.warnings:
            new_state = SafetyState.DEGRADED
        else:
            new_state = SafetyState.NORMAL

        order = {
            SafetyState.NORMAL:   0,
            SafetyState.DEGRADED: 1,
            SafetyState.ABORT:    2,
        }

        if order[new_state] >= order[self.state]:
            # 상향 또는 유지 → 즉각 반영
            self.state            = new_state
            self._downgrade_since = None
        else:
            # 하락 → 히스테리시스 유예
            if self._downgrade_since is None:
                self._downgrade_since = time.monotonic()
            elapsed = time.monotonic() - self._downgrade_since
            if elapsed >= HYSTERESIS_SEC:
                self.state            = new_state
                self._downgrade_since = None

        return self.state

    def is_abort(self) -> bool:
        return self.state == SafetyState.ABORT

    def is_degraded(self) -> bool:
        return self.state == SafetyState.DEGRADED

    def status_str(self) -> str:
        w = len(self.warnings)
        c = len(self.criticals)
        return f"상태: {self.state} | 경고: {w}건 | 위험: {c}건"