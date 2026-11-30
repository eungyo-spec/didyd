from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import requests
import streamlit as st

st.set_page_config(page_title="서울 기상청 단기예보", page_icon="🌤️", layout="wide")

KST = ZoneInfo("Asia/Seoul")
BASE_TIMES = ["0200", "0500", "0800", "1100", "1400", "1700", "2000", "2300"]
TARGET_SLOTS = [("0600", "아침 (06시)"), ("1200", "정오 (12시)"), ("1800", "저녁 (18시)")]

# 서울 대표 격자 좌표 (서울특별시청 부근)
SEOUL_GRID = {"nx": 60, "ny": 127}

SKY_MAP = {
    "1": ("☀️", "맑음"),
    "3": ("⛅", "구름많음"),
    "4": ("☁️", "흐림"),
}

PTY_MAP = {
    "0": None,
    "1": ("🌧️", "비"),
    "2": ("🌨️", "비/눈"),
    "3": ("❄️", "눈"),
    "4": ("🌦️", "소나기"),
}


def get_latest_base_datetime(now_kst: datetime) -> tuple[str, str]:
    """단기예보 발표시각(매시 10분 이후 조회 가능 기준) 중 가장 최근 base_date, base_time 계산"""
    effective = now_kst - timedelta(minutes=15)
    today_str = effective.strftime("%Y%m%d")
    current_hhmm = effective.strftime("%H%M")

    valid_times = [t for t in BASE_TIMES if t <= current_hhmm]
    if valid_times:
        return today_str, valid_times[-1]

    prev_day_str = (effective - timedelta(days=1)).strftime("%Y%m%d")
    return prev_day_str, "2300"


def format_weather_status(sky: str | None, pty: str | None) -> str:
    if pty and pty in PTY_MAP and PTY_MAP[pty] is not None:
        icon, label = PTY_MAP[pty]
        return f"{icon} {label}"
    if sky and sky in SKY_MAP:
        icon, label = SKY_MAP[sky]
        return f"{icon} {label}"
    return "🌡️ 예보 확인"


@st.cache_data(ttl=600)
def fetch_vilage_forecast(service_key: str, base_date: str, base_time: str, nx: int, ny: int) -> list[dict]:
    url = "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst"
    normalized_key = requests.utils.unquote(service_key.strip())
    params = {
        "serviceKey": normalized_key,
        "pageNo": "1",
        "numOfRows": "1000",
        "dataType": "JSON",
        "base_date": base_date,
        "base_time": base_time,
        "nx": str(nx),
        "ny": str(ny),
    }
    response = requests.get(url, params=params, timeout=15)
    response.raise_for_status()
    payload = response.json()

    header = payload.get("response", {}).get("header", {})
    result_code = header.get("resultCode")
    if result_code != "00":
        result_msg = header.get("resultMsg", "알 수 없는 오류")
        raise RuntimeError(f"기상청 API 오류 [{result_code}]: {result_msg}")

    items = payload.get("response", {}).get("body", {}).get("items", {}).get("item", [])
    return items if isinstance(items, list) else []


def parse_forecasts(items: list[dict]) -> dict[tuple[str, str], dict[str, str]]:
    parsed: dict[tuple[str, str], dict[str, str]] = {}
    for row in items:
        fcst_date = row.get("fcstDate", "")
        fcst_time = row.get("fcstTime", "")
        category = row.get("category", "")
        val = row.get("fcstValue", "")
        if category in {"TMP", "SKY", "PTY", "POP"}:
            parsed.setdefault((fcst_date, fcst_time), {})[category] = val
    return parsed


st.title("🌤️ 서울 기상청 단기예보")
st.caption("공공데이터포털 기상청 단기예보 API(`getVilageFcst`) 연동 · 오늘 기온 및 3일(아침·정오·저녁) 예보")

if "kma_api" not in st.secrets or not str(st.secrets["kma_api"]).strip():
    st.error("Streamlit Secrets에 `kma_api` 키가 설정되어 있지 않습니다. 앱 Settings → Secrets에서 `kma_api`를 입력해 주세요.")
    st.stop()

region = st.selectbox("지역 선택", ["서울"])

now_kst = datetime.now(KST)
today_str = now_kst.strftime("%Y%m%d")
current_hhmm = now_kst.strftime("%H%M")
base_date, base_time = get_latest_base_datetime(now_kst)

try:
    with st.spinner("기상청 예보 데이터를 불러오는 중..."):
        items = fetch_vilage_forecast(
            service_key=str(st.secrets["kma_api"]),
            base_date=base_date,
            base_time=base_time,
            nx=SEOUL_GRID["nx"],
            ny=SEOUL_GRID["ny"],
        )
except Exception as exc:
    st.error(f"데이터를 불러오지 못했습니다: {exc}")
    st.info("공공데이터포털에서 '기상청_단기예보 조회서비스' 활용신청 승인 여부와 `kma_api` 값을 확인해 주세요.")
    st.stop()

parsed = parse_forecasts(items)

# 1. 오늘 날짜 기준 가장 가까운(또는 현재 시각 이후) 예보 기온 찾기
today_slots = sorted(
    [(t, v) for (d, t), v in parsed.items() if d == today_str and "TMP" in v],
    key=lambda x: x[0],
)
upcoming_today = [(t, v) for t, v in today_slots if t >= current_hhmm]
hero_time, hero_data = upcoming_today[0] if upcoming_today else (today_slots[-1] if today_slots else ("--00", {}))

hero_temp = hero_data.get("TMP", "-")
hero_pop = hero_data.get("POP", "-")
hero_status = format_weather_status(hero_data.get("SKY"), hero_data.get("PTY"))
hero_hour_label = f"{hero_time[:2]}:{hero_time[2:]}" if len(hero_time) == 4 else hero_time

st.divider()
st.subheader(f"📍 {region} · 오늘 ({now_kst.strftime('%Y년 %m월 %d일')})")

c1, c2, c3 = st.columns([1.4, 1, 1])
with c1:
    st.markdown(
        f"""
        <div style="padding: 18px 22px; border-radius: 14px; background-color: rgba(128,128,128,0.08);">
            <div style="font-size: 0.95rem; opacity: 0.8;">예보 시각 {hero_hour_label} 기준 기온</div>
            <div style="font-size: 3.4rem; font-weight: 700; line-height: 1.15; margin: 6px 0;">{hero_temp}°C</div>
            <div style="font-size: 1.1rem;">{hero_status}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with c2:
    st.metric("강수확률", f"{hero_pop}%" if hero_pop != "-" else "-")
with c3:
    st.metric("발표 기준", f"{base_date[4:6]}/{base_date[6:8]} {base_time[:2]}:{base_time[2:]}")

# 2. 지금부터 3일간 아침(06시) / 정오(12시) / 저녁(18시) 예보
st.divider()
st.subheader("🗓️ 3일간 예보 (아침 06시 · 정오 12시 · 저녁 18시)")

day_offsets = [0, 1, 2]
for offset in day_offsets:
    target_dt = now_kst + timedelta(days=offset)
    target_date_str = target_dt.strftime("%Y%m%d")
    day_title = f"{target_dt.strftime('%m월 %d일 (%a)')}" + (" · 오늘" if offset == 0 else "")

    st.markdown(f"**{day_title}**")
    cols = st.columns(3)

    for idx, (slot_hhmm, slot_label) in enumerate(TARGET_SLOTS):
        slot_dt = datetime.strptime(f"{target_date_str}{slot_hhmm}", "%Y%m%d%H%M").replace(tzinfo=KST)
        slot_info = parsed.get((target_date_str, slot_hhmm), {})

        with cols[idx]:
            if slot_dt < now_kst - timedelta(minutes=30) and offset == 0:
                # 이미 지난 오늘의 시간대도 값이 있으면 보여주되 '지난 시간' 표시
                if slot_info:
                    temp_val = slot_info.get("TMP", "-")
                    pop_val = slot_info.get("POP", "-")
                    status_val = format_weather_status(slot_info.get("SKY"), slot_info.get("PTY"))
                    st.metric(
                        label=f"{slot_label} (지남)",
                        value=f"{temp_val}°C" if temp_val != "-" else "-",
                        delta=f"강수확률 {pop_val}%" if pop_val != "-" else None,
                        delta_color="off",
                    )
                    st.caption(status_val)
                else:
                    st.info(f"{slot_label}: 지난 시간대")
            elif slot_info:
                temp_val = slot_info.get("TMP", "-")
                pop_val = slot_info.get("POP", "-")
                status_val = format_weather_status(slot_info.get("SKY"), slot_info.get("PTY"))
                st.metric(
                    label=slot_label,
                    value=f"{temp_val}°C" if temp_val != "-" else "-",
                    delta=f"강수확률 {pop_val}%" if pop_val != "-" else None,
                    delta_color="off",
                )
                st.caption(status_val)
            else:
                st.warning(f"{slot_label}: 예보 데이터 없음")
