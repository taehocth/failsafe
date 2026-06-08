# detectors/gnss.py
# GNSS 단절 이상 감지
# 위성 수 + EKF 상태 동시 감시

from config import GPS_SAT_WARNING, GPS_SAT_CRITICAL


class GnssDetector:
    """
    GNSS 이상 감지기

    사용법:
        detector = GnssDetector()
        result = detector.check(num_satellites, is_global_position_ok)
    """

    def __init__(self):
        self._last_sat_count  = None
        self._ekf_fail_count  = 0
        self._ekf_fail_thresh = 5    # 연속 5회 EKF 불량 시 CRITICAL

    def check_satellites(self, num_satellites: int) -> dict | None:
        """
        위성 수 기반 GNSS 상태 확인.
        반환: {"level": "warning"/"critical", "msg": ...} or None
        """
        self._last_sat_count = num_satellites

        if num_satellites <= GPS_SAT_CRITICAL:
            return {
                "level": "critical",
                "msg":   f"GNSS 단절 위험 — 위성 {num_satellites}개 "
                         f"(기준 {GPS_SAT_CRITICAL}개 이하)",
            }
        elif num_satellites <= GPS_SAT_WARNING:
            return {
                "level": "warning",
                "msg":   f"GNSS 신호 약함 — 위성 {num_satellites}개 "
                         f"(기준 {GPS_SAT_WARNING}개 이하)",
            }
        return None

    def check_ekf(self, is_global_position_ok: bool) -> dict | None:
        """
        EKF 위치 추정 상태 확인.
        연속 N회 불량 시 CRITICAL 반환 (순간 노이즈 오탐 방지).
        """
        if not is_global_position_ok:
            self._ekf_fail_count += 1
            if self._ekf_fail_count >= self._ekf_fail_thresh:
                return {
                    "level": "critical",
                    "msg":   f"EKF 위치 추정 불량 "
                             f"({self._ekf_fail_count}회 연속)",
                }
            return {
                "level": "warning",
                "msg":   f"EKF 위치 추정 불안정 "
                         f"({self._ekf_fail_count}회)",
            }
        else:
            self._ekf_fail_count = 0
            return None

    def check(
        self,
        num_satellites: int,
        is_global_position_ok: bool,
    ) -> list[dict]:
        """
        위성 수 + EKF 통합 체크.
        반환: 이상 항목 리스트 (없으면 빈 리스트)
        """
        results = []

        sat_result = self.check_satellites(num_satellites)
        if sat_result:
            results.append(sat_result)

        ekf_result = self.check_ekf(is_global_position_ok)
        if ekf_result:
            results.append(ekf_result)

        return results

    @property
    def last_sat_count(self) -> int | None:
        return self._last_sat_count