# detectors/communication.py
# 편대 기체 간 통신 두절 감지
# 각 기체의 마지막 heartbeat 수신 시각 기반

import time
from config import HEARTBEAT_TIMEOUT, COMM_LOSS_TIMEOUT, DRONE_IDS


class CommunicationDetector:
    """
    통신 두절 감지기

    사용법:
        detector = CommunicationDetector(my_drone_id="drone-001")

        # 다른 기체로부터 heartbeat 수신 시 호출
        detector.update_heartbeat("drone-002")

        # 매 루프마다 통신 상태 체크
        results = detector.check()
    """

    def __init__(self, my_drone_id: str):
        self.my_id = my_drone_id

        # 내 기체 제외한 편대 기체 목록
        self._peers = [d for d in DRONE_IDS if d != my_drone_id]

        # 마지막 heartbeat 수신 시각
        # 초기값: 지금 시각 (시작 시 즉각 오탐 방지)
        self._last_heartbeat: dict[str, float] = {
            drone_id: time.monotonic()
            for drone_id in self._peers
        }

        # 두절 확정 카운트 (노이즈 오탐 방지)
        self._loss_count: dict[str, int] = {
            drone_id: 0
            for drone_id in self._peers
        }
        self._loss_thresh = 3    # 연속 N회 확인 시 CRITICAL

    def update_heartbeat(self, drone_id: str):
        """
        다른 기체로부터 heartbeat 수신 시 호출.
        시각 갱신 + 두절 카운트 초기화.
        """
        if drone_id in self._last_heartbeat:
            self._last_heartbeat[drone_id] = time.monotonic()
            self._loss_count[drone_id]     = 0

    def check(self) -> list[dict]:
        """
        모든 편대 기체의 통신 상태 확인.
        반환: 이상 항목 리스트 (없으면 빈 리스트)
        """
        results = []
        now     = time.monotonic()

        for drone_id in self._peers:
            elapsed = now - self._last_heartbeat[drone_id]

            if elapsed >= COMM_LOSS_TIMEOUT:
                self._loss_count[drone_id] += 1
                if self._loss_count[drone_id] >= self._loss_thresh:
                    results.append({
                        "level":    "critical",
                        "drone_id": drone_id,
                        "elapsed":  round(elapsed, 1),
                        "msg":      f"통신 두절 — {drone_id} "
                                    f"{elapsed:.1f}초 응답 없음 "
                                    f"(기준 {COMM_LOSS_TIMEOUT}초)",
                    })

            elif elapsed >= HEARTBEAT_TIMEOUT:
                results.append({
                    "level":    "warning",
                    "drone_id": drone_id,
                    "elapsed":  round(elapsed, 1),
                    "msg":      f"통신 지연 — {drone_id} "
                                f"{elapsed:.1f}초 지연 "
                                f"(기준 {HEARTBEAT_TIMEOUT}초)",
                })
            else:
                # 정상 수신 시 카운트 초기화
                self._loss_count[drone_id] = 0

        return results

    def active_peers(self) -> list[str]:
        """
        현재 정상 통신 중인 편대 기체 목록 반환.
        """
        now = time.monotonic()
        return [
            drone_id for drone_id in self._peers
            if (now - self._last_heartbeat[drone_id]) < HEARTBEAT_TIMEOUT
        ]

    def lost_peers(self) -> list[str]:
        """
        현재 통신 두절 기체 목록 반환.
        """
        now = time.monotonic()
        return [
            drone_id for drone_id in self._peers
            if (now - self._last_heartbeat[drone_id]) >= COMM_LOSS_TIMEOUT
        ]