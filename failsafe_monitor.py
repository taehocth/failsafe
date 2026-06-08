# failsafe_monitor.py
# 메인 실행 파일 — 전체 Failsafe 시스템 조율
#
# 실행 방법:
#   source ~/failsafe_env/bin/activate
#   python3 failsafe_monitor.py
#
# 종료:
#   Ctrl + C

import asyncio
from mavsdk import System
from mavsdk.offboard import OffboardError, PositionNedYaw

from config import DRONE_IDS, FLEET_MIN
from state_machine import StateMachine, SafetyState
from recovery import RecoveryManager
from detectors.formation import FormationDetector
from detectors.gnss import GnssDetector
from detectors.motor import MotorDetector
from detectors.communication import CommunicationDetector
from detectors.sensor import SensorDetector
from detectors.payload import PayloadDetector

# ── 드론 ID 설정 ─────────────────────────────────────
MY_DRONE_ID = "drone-001"

# ── 연결 주소 ─────────────────────────────────────────
# SITL 시뮬레이션
CONNECT_ADDR = "udp://:14540"
# 실제 기체 NX 탑재 시
# CONNECT_ADDR = "serial:///dev/ttyTHS1:921600"


# ════════════════════════════════════════════════════
# 감시 태스크
# ════════════════════════════════════════════════════

async def monitor_formation(drone, sm, formation_det, recovery):
    """편대 간격 감시"""
    async for pos in drone.telemetry.position():
        results = formation_det.check(
            pos.latitude_deg,
            pos.longitude_deg,
        )
        for r in results:
            if r["level"] == "critical":
                sm.add_critical("편대간격", r["msg"])
            else:
                sm.add_warning("편대간격", r["msg"])
        if recovery.triggered:
            break
        await asyncio.sleep(0.1)


async def monitor_gnss(drone, sm, gnss_det, recovery):
    """GNSS 단절 감시"""
    async for gps in drone.telemetry.gps_info():
        async for health in drone.telemetry.health():
            results = gnss_det.check(
                gps.num_satellites,
                health.is_global_position_ok,
            )
            for r in results:
                if r["level"] == "critical":
                    sm.add_critical("GNSS", r["msg"])
                else:
                    sm.add_warning("GNSS", r["msg"])
            break
        if recovery.triggered:
            break


async def monitor_motor(drone, sm, motor_det, recovery):
    """모터 RPM / 진동 감시"""
    async for imu in drone.telemetry.imu():
        results = motor_det.check(
            accel_x=imu.acceleration_frd.forward_m_s2,
            accel_y=imu.acceleration_frd.right_m_s2,
            accel_z=imu.acceleration_frd.down_m_s2,
        )
        for r in results:
            if r["level"] == "critical":
                sm.add_critical("모터", r["msg"])
            else:
                sm.add_warning("모터", r["msg"])
        if recovery.triggered:
            break


async def monitor_communication(sm, comm_det, recovery):
    """편대 기체 간 통신 두절 감시"""
    while not recovery.triggered:
        results = comm_det.check()
        for r in results:
            if r["level"] == "critical":
                sm.add_critical("통신", r["msg"])
            else:
                sm.add_warning("통신", r["msg"])
        await asyncio.sleep(0.5)


async def monitor_sensor(drone, sm, sensor_det, recovery):
    """센서 동작 불능 감시"""
    async for health in drone.telemetry.health():
        async for euler in drone.telemetry.attitude_euler():
            results = sensor_det.check(
                is_accel_ok        = health.is_accelerometer_calibration_ok,
                is_gyro_ok         = health.is_gyroscope_calibration_ok,
                is_mag_ok          = health.is_magnetometer_calibration_ok,
                is_baro_ok         = health.is_local_altitude_ok,
                pitch_deg          = euler.pitch_deg,
                roll_deg           = euler.roll_deg,
                fire_sensor_active = True,
            )
            for r in results:
                if r["level"] == "critical":
                    sm.add_critical("센서", r["msg"])
                else:
                    sm.add_warning("센서", r["msg"])
            break
        if recovery.triggered:
            break


async def monitor_payload(drone, sm, payload_det, recovery):
    """소화탄 투하 이상 감시"""
    while not recovery.triggered:
        async for pos in drone.telemetry.position():
            results = payload_det.check(
                pos.latitude_deg,
                pos.longitude_deg,
            )
            for r in results:
                if r["level"] == "critical":
                    sm.add_critical("소화탄", r["msg"])
                else:
                    sm.add_warning("소화탄", r["msg"])
            break
        await asyncio.sleep(0.1)


async def state_manager(sm, recovery, drone):
    """상태머신 판단 루프 — ABORT 시 복귀 실행"""
    gps_ok = True
    while not recovery.triggered:
        state = sm.update()
        if state == SafetyState.ABORT:
            async for health in drone.telemetry.health():
                gps_ok = health.is_global_position_ok
                break
            reasons = [c["msg"] for c in sm.criticals]
            reason  = reasons[0] if reasons else "이상 감지"
            await recovery.execute(reason=reason, gps_ok=gps_ok)
            break
        sm.clear()
        await asyncio.sleep(0.5)


async def status_printer(sm, recovery):
    """3초마다 현재 상태 출력"""
    while not recovery.triggered:
        print(f"📋 [STATUS][{MY_DRONE_ID}] {sm.status_str()}")
        await asyncio.sleep(3)


async def fly_mission(drone, recovery):
    """
    사각형 비행 경로 (Offboard)
    이륙 후 → 북 20m → 동 20m → 남 20m → 원점
    비행 중 GPS 실패 주입 대기
    """
    print("📋 [MISSION] 비행 경로 시작")
    try:
        # Offboard 초기 setpoint (현재 위치 고도 10m 유지)
        await drone.offboard.set_position_ned(
            PositionNedYaw(0.0, 0.0, -10.0, 0.0)
        )
        await drone.offboard.start()
        print("✅ [MISSION] Offboard 모드 시작 — 고도 10m")

        # 북쪽 20m
        print("📋 [MISSION] 북쪽 20m 이동 중...")
        await drone.offboard.set_position_ned(
            PositionNedYaw(20.0, 0.0, -10.0, 0.0)
        )
        await asyncio.sleep(6)
        if recovery.triggered:
            return

        # 동쪽 20m
        print("📋 [MISSION] 동쪽 20m 이동 중...")
        await drone.offboard.set_position_ned(
            PositionNedYaw(20.0, 20.0, -10.0, 90.0)
        )
        await asyncio.sleep(6)
        if recovery.triggered:
            return

        # 남쪽 20m
        print("📋 [MISSION] 남쪽 20m 이동 중...")
        await drone.offboard.set_position_ned(
            PositionNedYaw(0.0, 20.0, -10.0, 180.0)
        )
        await asyncio.sleep(6)
        if recovery.triggered:
            return

        # 원점 복귀
        print("📋 [MISSION] 원점 복귀 중...")
        await drone.offboard.set_position_ned(
            PositionNedYaw(0.0, 0.0, -10.0, 270.0)
        )
        await asyncio.sleep(6)

    except OffboardError as e:
        print(f"⚠️  [MISSION] Offboard 오류: {e}")
    except Exception as e:
        print(f"⚠️  [MISSION] 비행 오류: {e}")


async def inject_test_failure(sm, recovery):
    """
    비행 중 GPS 실패 강제 주입 — 테스트 전용
    타이밍: 이륙(5초) + Offboard 시작(2초) + 북쪽 이동 중(6초)
    → 북쪽 이동 중간쯤 GPS 실패 발생
    """
    await asyncio.sleep(13)
    if not recovery.triggered:
        print("─" * 50)
        print("🧪 [TEST] 비행 중 GPS 실패 강제 주입")
        print("🧪 [TEST] 현재 위치: 북쪽 이동 중 (약 10m 지점)")
        sm.add_critical("GNSS", "GNSS 단절 위험 — 위성 3개 (비행 중 테스트)")


# ════════════════════════════════════════════════════
# 메인
# ════════════════════════════════════════════════════

async def run():
    # ── 드론 연결 ────────────────────────────────────
    drone = System()
    await drone.connect(system_address=CONNECT_ADDR)

    print(f"📋 [INFO] 드론 연결 대기 중... ({MY_DRONE_ID})")
    async for state in drone.core.connection_state():
        if state.is_connected:
            print(f"✅ [INFO] 드론 연결됨! ({MY_DRONE_ID})")
            break

    print("📋 [INFO] GPS 및 홈포인트 대기 중...")
    async for health in drone.telemetry.health():
        if health.is_global_position_ok and health.is_home_position_ok:
            print("✅ [INFO] GPS 정상, 홈포인트 설정됨!")
            break

    # ── 이륙 ─────────────────────────────────────────
    print("📋 [INFO] 이륙 중...")
    await drone.action.arm()
    await drone.action.takeoff()
    await asyncio.sleep(5)
    print("✅ [INFO] 이륙 완료 — Failsafe 감시 시작")
    print("─" * 50)

    # ── 감지기 초기화 ─────────────────────────────────
    sm            = StateMachine(MY_DRONE_ID)
    recovery      = RecoveryManager(drone, MY_DRONE_ID)
    formation_det = FormationDetector(MY_DRONE_ID)
    gnss_det      = GnssDetector()
    motor_det     = MotorDetector()
    comm_det      = CommunicationDetector(MY_DRONE_ID)
    sensor_det    = SensorDetector()
    payload_det   = PayloadDetector()

    # ── 테스트용 편대 위치 주입 (B단계에서 활성화) ───
    # formation_det.update_peer("drone-002", 47.3978, 8.5456)
    # formation_det.update_peer("drone-003", 47.3979, 8.5457)

    # ── 전체 감시 태스크 병렬 실행 ───────────────────
    await asyncio.gather(
        fly_mission(drone, recovery),
        # monitor_formation(drone, sm, formation_det, recovery),
        monitor_gnss(drone, sm, gnss_det, recovery),
        monitor_motor(drone, sm, motor_det, recovery),
        # monitor_communication(sm, comm_det, recovery),
        monitor_sensor(drone, sm, sensor_det, recovery),
        monitor_payload(drone, sm, payload_det, recovery),
        state_manager(sm, recovery, drone),
        status_printer(sm, recovery),
        inject_test_failure(sm, recovery),
        return_exceptions=True,
    )

    print("─" * 50)
    print(f"✅ [INFO] Failsafe 모니터 종료 ({MY_DRONE_ID})")


if __name__ == "__main__":
    asyncio.run(run())