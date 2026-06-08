# detectors/sensor.py
# 센서 동작 불능 감지
# 화점 탐지 센서 + IMU + 자세 센서 상태 감시

from config import ATTITUDE_WARNING, ATTITUDE_CRITICAL


class SensorDetector:
    """
    센서 동작 불능 감지기

    감지 항목:
      1. 화점 탐지 센서 (열화상/광학) 동작 불능
      2. IMU 센서 (가속도계/자이로) 불능
      3. 자세 센서 이상 (pitch/roll 과도)
      4. 기압계 이상

    사용법:
        detector = SensorDetector()
        results  = detector.check(
            is_accel_ok        = health.is_accelerometer_calibration_ok,
            is_gyro_ok         = health.is_gyroscope_calibration_ok,
            is_mag_ok          = health.is_magnetometer_calibration_ok,
            is_baro_ok         = health.is_local_altitude_ok,
            pitch_deg          = euler.pitch_deg,
            roll_deg           = euler.roll_deg,
            fire_sensor_active = True,
        )
    """

    def __init__(self):
        self._accel_fail_count    = 0
        self._gyro_fail_count     = 0
        self._mag_fail_count      = 0
        self._baro_fail_count     = 0
        self._fire_fail_count     = 0
        self._fail_thresh         = 5    # 연속 N회 불량 시 CRITICAL

    # ── 내부 체크 메서드 ──────────────────────────────

    def _check_imu(
        self,
        is_accel_ok: bool,
        is_gyro_ok:  bool,
    ) -> list[dict]:
        results = []

        if not is_accel_ok:
            self._accel_fail_count += 1
            level = (
                "critical"
                if self._accel_fail_count >= self._fail_thresh
                else "warning"
            )
            results.append({
                "level": level,
                "msg":   f"가속도계 센서 불량 "
                         f"({self._accel_fail_count}회 연속)",
            })
        else:
            self._accel_fail_count = 0

        if not is_gyro_ok:
            self._gyro_fail_count += 1
            level = (
                "critical"
                if self._gyro_fail_count >= self._fail_thresh
                else "warning"
            )
            results.append({
                "level": level,
                "msg":   f"자이로 센서 불량 "
                         f"({self._gyro_fail_count}회 연속)",
            })
        else:
            self._gyro_fail_count = 0

        return results

    def _check_mag(self, is_mag_ok: bool) -> dict | None:
        if not is_mag_ok:
            self._mag_fail_count += 1
            level = (
                "critical"
                if self._mag_fail_count >= self._fail_thresh
                else "warning"
            )
            return {
                "level": level,
                "msg":   f"자력계 센서 불량 "
                         f"({self._mag_fail_count}회 연속)",
            }
        self._mag_fail_count = 0
        return None

    def _check_baro(self, is_baro_ok: bool) -> dict | None:
        if not is_baro_ok:
            self._baro_fail_count += 1
            level = (
                "critical"
                if self._baro_fail_count >= self._fail_thresh
                else "warning"
            )
            return {
                "level": level,
                "msg":   f"기압계 센서 불량 "
                         f"({self._baro_fail_count}회 연속)",
            }
        self._baro_fail_count = 0
        return None

    def _check_attitude(
        self,
        pitch_deg: float,
        roll_deg:  float,
    ) -> dict | None:
        pitch = abs(pitch_deg)
        roll  = abs(roll_deg)

        if pitch >= ATTITUDE_CRITICAL or roll >= ATTITUDE_CRITICAL:
            return {
                "level": "critical",
                "msg":   f"자세 위험 — "
                         f"pitch {pitch:.1f}° / roll {roll:.1f}° "
                         f"(기준 {ATTITUDE_CRITICAL}°)",
                "pitch": round(pitch, 2),
                "roll":  round(roll,  2),
            }
        elif pitch >= ATTITUDE_WARNING or roll >= ATTITUDE_WARNING:
            return {
                "level": "warning",
                "msg":   f"자세 불안정 — "
                         f"pitch {pitch:.1f}° / roll {roll:.1f}° "
                         f"(기준 {ATTITUDE_WARNING}°)",
                "pitch": round(pitch, 2),
                "roll":  round(roll,  2),
            }
        return None

    def _check_fire_sensor(
        self,
        fire_sensor_active: bool,
    ) -> dict | None:
        """
        화점 탐지 센서 동작 불능 감지.
        fire_sensor_active: 센서로부터 정상 신호 수신 중이면 True
        """
        if not fire_sensor_active:
            self._fire_fail_count += 1
            level = (
                "critical"
                if self._fire_fail_count >= self._fail_thresh
                else "warning"
            )
            return {
                "level": level,
                "msg":   f"화점 탐지 센서 불능 "
                         f"({self._fire_fail_count}회 연속)",
            }
        self._fire_fail_count = 0
        return None

    # ── 통합 체크 ─────────────────────────────────────

    def check(
        self,
        is_accel_ok:        bool,
        is_gyro_ok:         bool,
        is_mag_ok:          bool  = True,
        is_baro_ok:         bool  = True,
        pitch_deg:          float = 0.0,
        roll_deg:           float = 0.0,
        fire_sensor_active: bool  = True,
    ) -> list[dict]:
        """
        전체 센서 통합 체크.
        반환: 이상 항목 리스트 (없으면 빈 리스트)
        """
        results = []

        results += self._check_imu(is_accel_ok, is_gyro_ok)

        mag_result = self._check_mag(is_mag_ok)
        if mag_result:
            results.append(mag_result)

        baro_result = self._check_baro(is_baro_ok)
        if baro_result:
            results.append(baro_result)

        att_result = self._check_attitude(pitch_deg, roll_deg)
        if att_result:
            results.append(att_result)

        fire_result = self._check_fire_sensor(fire_sensor_active)
        if fire_result:
            results.append(fire_result)

        return results