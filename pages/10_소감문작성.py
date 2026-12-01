import time
import streamlit as st
from google import genai
from google.genai import types
from google.genai.errors import APIError

# 30개 단어 데이터 (카테고리 및 뜻풀이 포함)
WORD_DATA = {
    "배움과 깨달음": {
        "성찰": "자신의 마음이나 행동을 깊이 반성하고 살핌",
        "통찰": "예리한 관찰력으로 사물이나 현상의 본질을 꿰뚫어 봄",
        "함양": "능력이나 품성 등을 기르고 닦음",
        "시야": "사물을 보고 판단하는 범위",
        "내면화": "외부의 지식이나 가치를 자신의 것으로 깊이 받아들임",
        "지평": "생각이나 활동의 범위",
        "자각": "스스로 깨달아 앎"
    },
    "성장과 변화": {
        "도약": "더 높은 단계로 발전함",
        "원동력": "어떤 일을 해나가는 데 근본이 되는 힘",
        "변곡점": "생각이나 태도가 크게 바뀌는 전환점",
        "밑거름": "앞으로의 발전에 바탕이 되는 경험",
        "체득": "몸소 체험하여 알아냄",
        "한계": "사물이나 능력의 끝",
        "탈피": "기존의 틀이나 상태에서 벗어남",
        "성숙": "몸과 마음이 자라 어른스러워지거나 깊어짐"
    },
    "협력과 관계": {
        "연대": "여럿이 함께 뜻을 같이하여 서로 도움",
        "헌신": "몸과 마음을 바쳐 애씀",
        "공감": "남의 감정이나 생각에 자기도 그렇다고 느낌",
        "소통": "뜻이 서로 통하여 오해가 없음",
        "배려": "도와주거나 보살펴 주려고 마음을 씀",
        "시너지": "여럿이 힘을 합쳐 더 큰 효과를 냄",
        "이타심": "남을 위하고 배려하는 마음"
    },
    "감동과 감사": {
        "울림": "마음에 깊이 와닿는 감동이나 여운",
        "뜻깊다": "의미나 가치가 매우 크다",
        "벅차다": "감격이나 기쁨이 마음에 가득 차오르다",
        "귀감": "본보기가 될 만한 모범",
        "여운": "일이 끝난 뒤에도 길게 남아 있는 느낌"
    },
    "다짐과 미래": {
        "정진": "목표를 향해 꾸준히 힘써 나아감",
        "발판": "어떤 일을 이루기 위한 기초나 기회",
        "이정표": "앞으로 나아갈 방향을 알려주는 기준"
    }
}

# 드롭다운 표시용 옵션 리스트 생성 ("단어 (카테고리) - 뜻풀이")
options = []
option_to_word = {}
for category, words in WORD_DATA.items():
    for word, desc in words.items():
        label = f"{word} ({category}) - {desc}"
        options.append(label)
        option_to_word[label] = word

# 앱 헤더
st.title("✍️ 맞춤형 소감문 작성기")
st.markdown("교육명과 핵심 단어를 선택하면 **단정하고 격식 있는 문체**의 소감문을 완성해 드립니다.")
st.divider()

# 1. 교육명 입력
education_name = st.text_input(
    "1. 어떤 교육(활동)에 대한 소감문인가요? *",
    placeholder="예: 2026 청소년 리더십 캠프, 인공지능 기초 직무 교육 등"
)

# 2. 단어 선택 (드롭다운 검색)
selected_labels = st.multiselect(
    "2. 소감문에 포함할 단어를 선택하세요 (최소 5개 ~ 최대 20개) *",
    options=options,
    max_selections=20,
    placeholder="단어 또는 카테고리를 검색하여 선택하세요..."
)
selected_words = [option_to_word[label] for label in selected_labels]

# 선택 개수 안내 표시
count = len(selected_words)
if count < 5:
    st.caption(f"현재 **{count}개** 선택됨 (최소 **{5 - count}개** 더 선택해 주세요)")
else:
    st.caption(f"현재 **{count}개** 선택됨 (선택 조건 충족)")

# 3. 분량 선택 (100자 ~ 400자)
target_length = st.slider(
    "3. 희망하는 소감문 분량을 선택하세요 (공백 포함 글자 수) *",
    min_value=100,
    max_value=400,
    value=250,
    step=10
)

# 4. 간단한 소감 입력 (선택사항)
user_thoughts = st.text_area(
    "4. 특별히 담고 싶은 내용이나 느낀 점이 있다면 적어주세요 (선택사항)",
    placeholder="예: 조별 발표를 준비하며 팀원들과 의견을 조율했던 과정이 가장 기억에 남습니다.",
    height=100
)

st.divider()

# 소감문 생성 버튼 및 로직
if st.button("✨ 소감문 생성하기", type="primary", use_container_width=True):
    # 입력값 유효성 검사
    if not education_name.strip():
        st.warning("교육(활동) 이름을 입력해 주세요.")
    elif len(selected_words) < 5:
        st.warning(f"단어를 최소 5개 이상 선택해야 합니다. (현재 {len(selected_words)}개 선택됨)")
    else:
        # API 키 확인
        if "gemini_api" not in st.secrets:
            st.error("Streamlit Secrets에 `gemini_api` 키가 설정되어 있지 않습니다.")
        else:
            with st.spinner("선택하신 단어를 자연스럽게 엮어 소감문을 작성하고 있습니다..."):
                try:
                    # Gemini 클라이언트 초기화
                    client = genai.Client(api_key=st.secrets["gemini_api"])

                    min_chars = max(80, target_length - 30)
                    max_chars = min(450, target_length + 30)

                    # 프롬프트 구성
                    prompt = f"""
당신은 한국어 글쓰기 전문가입니다. 아래 조건을 철저히 지켜 교육 소감문을 작성해 주세요.

[작성 조건]
1. 대상 교육/활동명: {education_name}
2. 필수 포함 단어 ({len(selected_words)}개): {', '.join(selected_words)}
   - 위 단어들이 문맥 속에서 억지스럽지 않고 자연스럽게 녹아들도록 모두 사용하세요. (형용사나 동사형 단어는 문맥에 맞게 자연스러운 어미로 활용 가능)
3. 분량: 공백 포함 약 {target_length}자 내외 ({min_chars}자~{max_chars}자 사이로 맞추세요. 선택한 단어가 많을 경우 간결한 문장으로 압축해 분량을 지키세요.)
4. 문체: 단정하고 격식 있는 합쇼체(~했습니다, ~되었습니다, ~하겠습니다)를 일관되게 사용하세요.
5. 사용자 추가 메모: {user_thoughts if user_thoughts.strip() else "없음 (교육명과 선택한 단어의 의미를 중심으로 자연스럽게 구성)"}
6. 출력 형식: 인사말이나 부가 설명 없이 **소감문 본문만** 깔끔하게 출력하세요.
"""

                    models_to_try = ["gemini-3.8-flash", "gemini-2.5-flash"]
                    response = None
                    last_error = None

                    for model_name in models_to_try:
                        for attempt in range(3):
                            try:
                                response = client.models.generate_content(
                                    model=model_name,
                                    contents=prompt,
                                    config=types.GenerateContentConfig(
                                        temperature=0.7,
                                    )
                                )
                                break
                            except APIError as e:
                                last_error = e
                                if e.code == 503 and attempt < 2:
                                    time.sleep(1.5 * (attempt + 1))
                                    continue
                                break
                        if response is not None:
                            break

                    if response is None:
                        raise last_error or RuntimeError("소감문 생성 응답을 받지 못했습니다.")

                    result_text = (response.text or "").strip()

                    if not result_text:
                        st.warning("응답 텍스트가 비어 있습니다. 다시 시도해 주세요.")
                    else:
                        # 결과 출력 영역
                        st.subheader("📝 완성된 소감문")

                        # 읽기 편한 본문 박스
                        st.info(result_text)

                        # 글자 수 계산 및 표시
                        char_with_space = len(result_text)
                        char_without_space = len(result_text.replace(" ", "").replace("\n", ""))

                        col1, col2 = st.columns(2)
                        col1.metric("공백 포함 글자 수", f"{char_with_space}자")
                        col2.metric("공백 제외 글자 수", f"{char_without_space}자")

                        # 원클릭 복사 기능 제공 (우측 상단 복사 아이콘 활용)
                        st.caption("📋 아래 박스 우측 상단의 **복사 아이콘**을 클릭하면 한 번에 복사됩니다.")
                        st.code(result_text, language=None)

                except Exception as e:
                    st.error(f"소감문 생성 중 오류가 발생했습니다: {e}")
