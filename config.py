# config.py
# 모든 임계값을 한 곳에서 관리

# ── 편대 설정 ──────────────────────────────────────────
FLEET_SIZE             = 3       # 편대 기체 수
FLEET_MIN              = 2       # 임무 유지 최소 기체 수
DRONE_IDS              = ["drone-001", "drone-002", "drone-003"]

# ── GPS / GNSS ─────────────────────────────────────────
GPS_SAT_WARNING        = 25      # 위성 수 경고
GPS_SAT_CRITICAL       = 20      # 위성 수 위험 → RTL

# ── 모터 RPM ───────────────────────────────────────────
RPM_DIFF_WARNING       = 0.10    # 편차 10% → 경고
RPM_DIFF_CRITICAL      = 0.20    # 편차 20% → RTL
VIBRATION_WARNING      = 5.0     # m/s² → 경고
VIBRATION_CRITICAL     = 9.8     # m/s² → RTL

# ── 편대 간격 ──────────────────────────────────────────
FORMATION_WARNING      = 5.0     # m → 경고
FORMATION_CRITICAL     = 10.0    # m → RTL

# ── 통신 두절 ──────────────────────────────────────────
HEARTBEAT_TIMEOUT      = 3.0     # 초 → 경고
COMM_LOSS_TIMEOUT      = 5.0     # 초 → RTL

# ── 배터리 ─────────────────────────────────────────────
BATTERY_WARNING        = 30.0    # %
BATTERY_CRITICAL       = 20.0    # %

# ── 자세 ───────────────────────────────────────────────
ATTITUDE_WARNING       = 30.0    # degree
ATTITUDE_CRITICAL      = 45.0    # degree

# ── 소화탄 투하 ────────────────────────────────────────
PAYLOAD_DROP_TIMEOUT   = 3.0     # 초 → 투하 실패 판정
PAYLOAD_ZONE_RADIUS    = 5.0     # m → 허용 투하 구역 반경

# ── 히스테리시스 ───────────────────────────────────────
HYSTERESIS_SEC         = 10.0    # 초 → 단계 하락 유예 시간

# ── RTL 고도 ───────────────────────────────────────────
RTL_BASE_ALTITUDE      = 70.0    # m → 기본 귀환 고도
RTL_ALT_STEP           = 10.0    # m → 기체별 고도 간격
# drone-001 → 70m / drone-002 → 80m / drone-003 → 90m