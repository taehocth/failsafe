# detectors/formation.py
# 편대 간격 이상 감지
# 3대 기체 간 거리 실시간 계산
# 기준 초과 시 WARNING 또는 CRITICAL 반환

import math
from config import FORMATION_WARNING, FORMATION_CRITICAL

def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """두 GPS 좌표 간 수평 거리 계산 (m)"""
    R = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = (math.sin(dphi / 2) ** 2
         + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2)
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


class FormationDetector:
    """
    편대 간격 이상 감지기

    사용법:
        detector = FormationDetector(my_drone_id="drone-001")
        detector.update_peer("drone-002", lat, lon)
        detector.update_peer("drone-003", lat, lon)
        result = detector.check(my_lat, my_lon)
    """

    def __init__(self, my_drone_id: str):
        self.my_id       = my_drone_id
        self._peers: dict = {}   # drone_id → (lat, lon)

    def update_peer(self, drone_id: str, lat: float, lon: float):
        """다른 기체의 위치 업데이트"""
        self._peers[drone_id] = (lat, lon)

    def check(self, my_lat: float, my_lon: float) -> list[dict]:
        """
        내 위치 기준으로 모든 편대 기체와의 거리 계산.
        반환: [{"drone_id": ..., "dist": ..., "level": "warning"/"critical"}]
        """
        results = []

        for drone_id, (lat, lon) in self._peers.items():
            dist = haversine(my_lat, my_lon, lat, lon)

            if dist >= FORMATION_CRITICAL:
                results.append({
                    "drone_id": drone_id,
                    "dist":     round(dist, 2),
                    "level":    "critical",
                    "msg":      f"편대 간격 위험 — {drone_id} 까지 {dist:.1f}m (기준 {FORMATION_CRITICAL}m)",
                })
            elif dist >= FORMATION_WARNING:
                results.append({
                    "drone_id": drone_id,
                    "dist":     round(dist, 2),
                    "level":    "warning",
                    "msg":      f"편대 간격 경고 — {drone_id} 까지 {dist:.1f}m (기준 {FORMATION_WARNING}m)",
                })

        return results

    def peer_count(self) -> int:
        """현재 위치 정보가 있는 편대 기체 수"""
        return len(self._peers)