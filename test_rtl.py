import asyncio
from mavsdk import System

async def run():
    drone = System()
    await drone.connect(system_address="udp://:14540")

    print("드론 연결 대기 중...")
    async for state in drone.core.connection_state():
        if state.is_connected:
            print("✅ 드론 연결됨!")
            break

    print("GPS 신호 대기 중...")
    async for health in drone.telemetry.health():
        if health.is_global_position_ok and health.is_home_position_ok:
            print("✅ GPS 정상, 홈포인트 설정됨!")
            break

    print("이륙 중...")
    await drone.action.arm()
    await drone.action.takeoff()
    await asyncio.sleep(5)

    print("🚨 Failsafe 발동 → RTL 명령 전송")
    await drone.action.return_to_launch()
    print("✅ RTL 명령 전송 완료 — 드론이 홈포인트로 귀환 중")

asyncio.run(run())
