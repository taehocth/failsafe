# recovery.py
# Failsafe 발동 시 복귀 방식 결정 및 실행
# GPS 정상 → RTL
# GPS 이상 → Offboard 직접 복귀

import asyncio
from mavsdk import System
from mavsdk.offboard import OffboardError, VelocityNedYaw
from config import RTL_BASE_ALTITUDE, RTL_ALT_STEP, DRONE_IDS


def get_rtl_altitude(drone_id: str) -> float:
    """
    기체 ID 기반 귀환 고도 계산.
    편대 내 기체별 고도 분리로 충돌 방지.

    drone-001 → 70m
    drone-002 → 80m
    drone-003 → 90m
    """
    try:
        idx = DRONE_IDS.index(drone_id)
    except ValueError:
        idx = 0
    return RTL_BASE_ALTITUDE + (idx * RTL_ALT_STEP)


class RecoveryManager:
    """
    복귀 실행 관리자

    사용법:
        manager = RecoveryManager(drone, drone_id="drone-001")
        await manager.execute(reason="편대 간격 이탈", gps_ok=True)
    """

    def __init__(self, drone: System, drone_id: str):
        self.drone       = drone
        self.drone_id    = drone_id
        self._triggered  = False
        self._rtl_alt    = get_rtl_altitude(drone_id)

    @property
    def triggered(self) -> bool:
        return self._triggered

    async def execute(self, reason: str, gps_ok: bool = True):
        """
        복귀 실행 메인 함수.
        한 번 발동되면 중복 실행 방지.
        """
        if self._triggered:
            return
        self._triggered = True

        print(f"🔴 [RTL][{self.drone_id}] Failsafe 발동")
        print(f"🔴 [RTL][{self.drone_id}] 원인: {reason}")
        print(f"🔴 [RTL][{self.drone_id}] 귀환 고도: {self._rtl_alt}m")

        if gps_ok:
            await self._rtl(reason)
        else:
            await self._offboard_return(reason)

    async def _rtl(self, reason: str):
        """
        GPS 정상 시 PX4 내장 RTL 사용.
        가장 안전하고 검증된 귀환 방식.
        """
        try:
            # 1. 귀환 고도 설정
            await self.drone.action.set_return_to_launch_altitude(
                self._rtl_alt
            )

            # 2. RTL 명령 전송
            await self.drone.action.return_to_launch()

            print(f"✅ [RTL][{self.drone_id}] "
                  f"RTL 명령 전송 완료 — 홈포인트 귀환 중")

        except Exception as e:
            print(f"⚠️  [RTL][{self.drone_id}] RTL 실패: {e}")
            print(f"⚠️  [RTL][{self.drone_id}] Offboard 복귀로 전환")
            await self._offboard_return(reason)

    async def _offboard_return(self, reason: str):
        """
        GPS 이상 시 Offboard 모드로 직접 복귀.
        현재 위치에서 제자리 호버링 후 하강.
        실제 운용 시 홈포인트 방향 벡터 계산 추가 필요.
        """
        print(f"📋 [OFFBOARD][{self.drone_id}] "
              f"Offboard 복귀 시작 — GPS 이상")

        try:
            # 1. Offboard 초기 setpoint (제자리 호버링)
            await self.drone.offboard.set_velocity_ned(
                VelocityNedYaw(0.0, 0.0, 0.0, 0.0)
            )

            # 2. Offboard 모드 시작
            await self.drone.offboard.start()
            print(f"✅ [OFFBOARD][{self.drone_id}] Offboard 모드 시작")

            # 3. 제자리 호버링 3초 유지
            await asyncio.sleep(3)

            # 4. 하강 (0.5m/s 속도로 천천히)
            print(f"📋 [OFFBOARD][{self.drone_id}] 하강 시작")
            await self.drone.offboard.set_velocity_ned(
                VelocityNedYaw(0.0, 0.0, 0.5, 0.0)
            )

            # 5. 착륙 대기
            await asyncio.sleep(30)

            # 6. Offboard 종료 후 착륙 명령
            await self.drone.offboard.stop()
            await self.drone.action.land()
            print(f"✅ [OFFBOARD][{self.drone_id}] 착륙 완료")

        except OffboardError as e:
            print(f"🚨 [OFFBOARD][{self.drone_id}] "
                  f"Offboard 오류: {e} — 강제 착륙")
            await self._force_land()

        except Exception as e:
            print(f"🚨 [OFFBOARD][{self.drone_id}] "
                  f"복귀 실패: {e} — 강제 착륙")
            await self._force_land()

    async def _force_land(self):
        """최후 수단 — 강제 착륙"""
        try:
            await self.drone.action.land()
            print(f"🔴 [FORCE LAND][{self.drone_id}] 강제 착륙 명령 전송")
        except Exception as e:
            print(f"🚨 [FORCE LAND][{self.drone_id}] 착륙 명령 실패: {e}")

    def reset(self):
        """테스트 재실행용 초기화"""
        self._triggered = False
        print(f"📋 [RTL][{self.drone_id}] 복귀 관리자 초기화 완료")