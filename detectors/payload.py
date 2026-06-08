# detectors/payload.py
# 소화탄 투하 이상 감지
# 1. 투하 실패 — 명령 후 N초 내 완료 신호 없음
# 2. 오투하   — 허용 구역 외 투하 신호 감지

import time
import math
from config import PAYLOAD_DROP_TIMEOUT, PAYLOAD_ZONE_RADIUS


def haversine(lat1: float, lon1: float,
              lat2: float, lon2: float) -> float:
    """두 GPS 좌표 간 수평 거리 계산 (m)"""
    R = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = (math.sin(dphi / 2) ** 2
         + math.cos(phi1) * math.cos(phi2)
         * math.sin(dlam / 2) ** 2)
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


class PayloadDetector:
    """
    소화탄 투하 이상 감지기

    상태 흐름:
      IDLE
        ↓ command_drop() 호출
      WAITING  ← N초 내 완료 신호 없으면 FAILED
        ↓ confirm_drop() 호출
      COMPLETED or MISDROP

    사용법:
        detector = PayloadDetector()

        # 투하 구역 사전 등록
        detector.set_drop_zone(lat=37.123, lon=126.456)

        # 투하 명령 시
        detector.command_drop()

        # 매 루프마다 상태 체크
        results = detector.check(current_lat, current_lon)

        # 투하 완료 신호 수신 시
        detector.confirm_drop(current_lat, current_lon)
    """

    # 내부 상태
    _STATE_IDLE      = "IDLE"
    _STATE_WAITING   = "WAITING"
    _STATE_COMPLETED = "COMPLETED"
    _STATE_FAILED    = "FAILED"
    _STATE_MISDROP   = "MISDROP"

    def __init__(self):
        self._state            = self._STATE_IDLE
        self._command_time     = None   # 투하 명령 시각
        self._drop_zone        = None   # (lat, lon)
        self._drop_result      = None   # 최종 결과 dict

    def set_drop_zone(self, lat: float, lon: float):
        """투하 허용 구역 중심 좌표 등록"""
        self._drop_zone = (lat, lon)

    def command_drop(self):
        """
        투하 명령 발령.
        IDLE 상태에서만 호출 가능.
        """
        if self._state != self._STATE_IDLE:
            return
        self._state        = self._STATE_WAITING
        self._command_time = time.monotonic()
        self._drop_result  = None
        print("📋 [PAYLOAD] 소화탄 투하 명령 발령 — 완료 신호 대기 중")

    def confirm_drop(self, current_lat: float, current_lon: float):
        """
        투하 완료 신호 수신 시 호출.
        투하 위치가 허용 구역 내인지 확인.
        """
        if self._state != self._STATE_WAITING:
            return

        if self._drop_zone is None:
            # 투하 구역 미설정 → 위치 검증 없이 완료 처리
            self._state = self._STATE_COMPLETED
            print("✅ [PAYLOAD] 소화탄 투하 완료 (구역 미설정)")
            return

        zone_lat, zone_lon = self._drop_zone
        dist = haversine(current_lat, current_lon, zone_lat, zone_lon)

        if dist <= PAYLOAD_ZONE_RADIUS:
            self._state = self._STATE_COMPLETED
            self._drop_result = {
                "level": "ok",
                "msg":   f"소화탄 투하 완료 — "
                         f"구역 중심으로부터 {dist:.1f}m",
                "dist":  round(dist, 2),
            }
            print(f"✅ [PAYLOAD] 투하 완료 — 구역 내 {dist:.1f}m")
        else:
            self._state = self._STATE_MISDROP
            self._drop_result = {
                "level": "critical",
                "msg":   f"오투하 감지 — 허용 구역 외 {dist:.1f}m "
                         f"(허용 반경 {PAYLOAD_ZONE_RADIUS}m)",
                "dist":  round(dist, 2),
            }
            print(f"🚨 [PAYLOAD] 오투하 — 구역 외 {dist:.1f}m")

    def check(
        self,
        current_lat: float,
        current_lon: float,
    ) -> list[dict]:
        """
        매 루프마다 호출.
        투하 실패 타임아웃 + 오투하 결과 반환.
        반환: 이상 항목 리스트 (없으면 빈 리스트)
        """
        results = []

        # WAITING 상태 — 타임아웃 체크
        if self._state == self._STATE_WAITING:
            elapsed = time.monotonic() - self._command_time
            if elapsed >= PAYLOAD_DROP_TIMEOUT:
                self._state = self._STATE_FAILED
                results.append({
                    "level": "critical",
                    "msg":   f"소화탄 투하 실패 — "
                             f"{elapsed:.1f}초 내 완료 신호 없음 "
                             f"(기준 {PAYLOAD_DROP_TIMEOUT}초)",
                })

        # MISDROP 상태 — 오투하 결과 반환
        elif self._state == self._STATE_MISDROP:
            if self._drop_result:
                results.append(self._drop_result)
                self._drop_result = None    # 중복 방지

        # FAILED 상태 — 투하 실패 결과 유지
        elif self._state == self._STATE_FAILED:
            results.append({
                "level": "critical",
                "msg":   "소화탄 투하 실패 — RTL 권고",
            })

        return results

    def reset(self):
        """다음 투하를 위해 상태 초기화"""
        self._state        = self._STATE_IDLE
        self._command_time = None
        self._drop_result  = None
        print("📋 [PAYLOAD] 투하 감지기 초기화 완료")

    @property
    def state(self) -> str:
        return self._state

    @property
    def is_completed(self) -> bool:
        return self._state == self._STATE_COMPLETED

    @property
    def is_failed(self) -> bool:
        return self._state in (self._STATE_FAILED, self._STATE_MISDROP)