# detectors/motor.py
# 모터 RPM 이상 감지
# MAVSDK에서 직접 RPM을 제공하지 않으므로
# 진동(가속도) + PWM 편차 기반으로 모터 이상 감지

from config import (
    RPM_DIFF_WARNING,
    RPM_DIFF_CRITICAL,
    VIBRATION_WARNING,
    VIBRATION_CRITICAL,
)


class MotorDetector:
    """
    모터 이상 감지기

    감지 방법 2가지:
      1. 진동 감지 — IMU 가속도 기반
      2. PWM 편차 감지 — 4개 모터 출력 불균형

    사용법:
        detector = MotorDetector()
        results = detector.check_vibration(accel_x, accel_y, accel_z)
        results = detector.check_pwm(pwm1, pwm2, pwm3, pwm4)
    """

    def __init__(self):
        self._vib_warn_count  = 0
        self._pwm_warn_count  = 0
        self._warn_thresh     = 3    # 연속 N회 초과 시 반환 (오탐 방지)

    def check_vibration(
        self,
        accel_x: float,
        accel_y: float,
        accel_z: float,
    ) -> dict | None:
        """
        IMU 가속도 기반 진동 감지.
        정상 호버링 시 Z축 약 -9.8m/s².
        X/Y 진동 또는 Z 편차가 크면 모터 이상.
        """
        vib_xy = (accel_x ** 2 + accel_y ** 2) ** 0.5
        z_dev  = abs(accel_z - (-9.8))

        vib = max(vib_xy, z_dev)

        if vib >= VIBRATION_CRITICAL:
            self._vib_warn_count += 1
            if self._vib_warn_count >= self._warn_thresh:
                return {
                    "level": "critical",
                    "msg":   f"모터 진동 위험 — {vib:.2f}m/s² "
                             f"(기준 {VIBRATION_CRITICAL}m/s²)",
                    "value": round(vib, 4),
                }
        elif vib >= VIBRATION_WARNING:
            self._vib_warn_count += 1
            return {
                "level": "warning",
                "msg":   f"모터 진동 경고 — {vib:.2f}m/s² "
                         f"(기준 {VIBRATION_WARNING}m/s²)",
                "value": round(vib, 4),
            }
        else:
            self._vib_warn_count = 0

        return None

    def check_pwm(
        self,
        pwm1: float,
        pwm2: float,
        pwm3: float,
        pwm4: float,
    ) -> dict | None:
        """
        PWM 4개 편차 기반 모터 불균형 감지.
        정상 범위: 1000~2000μs
        편차 비율 = (max - min) / mean
        """
        pwms = [pwm1, pwm2, pwm3, pwm4]

        # 단일 모터 한계값 체크
        for i, p in enumerate(pwms, 1):
            if p > 1900 or p < 1100:
                return {
                    "level": "critical",
                    "msg":   f"모터 {i}번 PWM 한계 초과 — {p:.0f}μs",
                    "value": p,
                }

        # 편차 비율 계산
        mean   = sum(pwms) / 4
        spread = max(pwms) - min(pwms)
        ratio  = spread / mean if mean > 0 else 0

        if ratio >= RPM_DIFF_CRITICAL:
            self._pwm_warn_count += 1
            if self._pwm_warn_count >= self._warn_thresh:
                return {
                    "level": "critical",
                    "msg":   f"모터 RPM 불균형 위험 — 편차 {ratio*100:.1f}% "
                             f"(기준 {RPM_DIFF_CRITICAL*100:.0f}%)",
                    "value": round(ratio, 4),
                }
        elif ratio >= RPM_DIFF_WARNING:
            self._pwm_warn_count += 1
            return {
                "level": "warning",
                "msg":   f"모터 RPM 불균형 경고 — 편차 {ratio*100:.1f}% "
                         f"(기준 {RPM_DIFF_WARNING*100:.0f}%)",
                "value": round(ratio, 4),
            }
        else:
            self._pwm_warn_count = 0

        return None

    def check(
        self,
        accel_x: float,
        accel_y: float,
        accel_z: float,
        pwm1: float = None,
        pwm2: float = None,
        pwm3: float = None,
        pwm4: float = None,
    ) -> list[dict]:
        """
        진동 + PWM 통합 체크.
        반환: 이상 항목 리스트 (없으면 빈 리스트)
        """
        results = []

        vib_result = self.check_vibration(accel_x, accel_y, accel_z)
        if vib_result:
            results.append(vib_result)

        if all(p is not None for p in [pwm1, pwm2, pwm3, pwm4]):
            pwm_result = self.check_pwm(pwm1, pwm2, pwm3, pwm4)
            if pwm_result:
                results.append(pwm_result)

        return results