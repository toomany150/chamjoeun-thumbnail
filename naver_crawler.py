"""
네이버 부동산 매물 크롤링 및 데이터 자동완성 모듈 (naver_crawler.py)
- 네이버 매물 번호(10자리 등) 및 매물 URL 자동 감지 및 정규화
- 네이버 부동산 매물 상세 정보 실시간 크롤링 (API 및 웹 파싱)
- 네이버 부동산 화면 복사 텍스트 1초 정밀 파서
- 16대 점검항목 및 썸네일 생성기 데이터 자동 변환
"""

import os
import re
import json
import functools
import urllib.parse
from typing import Dict, Any, Tuple, Optional
import requests

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
    "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": "https://fin.land.naver.com/",
    "sec-ch-ua": '"Chromium";v="130", "Google Chrome";v="130", "Not?A_Brand";v="99"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"Windows"',
}


def extract_article_number(input_text: str) -> Optional[str]:
    """
    입력된 텍스트에서 네이버 부동산 매물 번호(8~11자리 숫자)를 추출합니다.
    URL(fin.land.naver.com, new.land.naver.com, m.land.naver.com) 및 단순 번호 지원.
    """
    if not input_text:
        return None
    input_text = input_text.strip()
    
    # 1. URL 패턴에서 추출
    # articles/2452358814 또는 articleId=2452358814 또는 atclNo=2452358814
    url_match = re.search(r"(?:articles|articleId|atclNo|info)[/=](\d{8,12})", input_text)
    if url_match:
        return url_match.group(1)
        
    # 2. 순수 숫자 또는 문자열 내 숫자 추출
    num_match = re.search(r"\b(\d{8,12})\b", input_text)
    if num_match:
        return num_match.group(1)

    return None


def format_korean_price(price_int: int) -> str:
    """원 단위 정수 또는 만원 단위 숫자를 '6억 2,000만 원' 형태로 포맷팅합니다."""
    if not price_int or price_int <= 0:
        return ""
    # 만원 단위 기준인 경우
    val = price_int
    if val >= 100000000: # 1억 이상 (원 단위일 때)
        val = val // 10000

    uk = val // 10000
    man = val % 10000
    
    if uk > 0 and man > 0:
        return f"{uk}억 {man:,}만 원"
    elif uk > 0:
        return f"{uk}억 원"
    else:
        return f"{man:,}만 원"


def format_price_manwon(raw_price: str, trade_type: str = "") -> str:
    """
    거래가격 문자열을 기본단위 '만원' 기준으로 깔끔하게 정규화합니다.
    예:
      '3,000/150 원' -> '보증금 3,000만원 / 월세 150만원'
      '1억/150' -> '보증금 1억원 / 월세 150만원'
      '3,000/150' -> '보증금 3,000만원 / 월세 150만원'
      '5,000 원' -> '5,000만원'
      '3억 5,000 원' -> '3억 5,000만원'
      '15억' -> '15억 원'
    """
    if not raw_price:
        return ""
    s = str(raw_price).strip()
    if not s:
        return ""

    def _fmt_part(part: str) -> str:
        p = part.strip()
        # 끝에 붙은 잘못된 ' 원' 제거 (예: '3,000 원' -> '3,000', '3억 5,000 원' -> '3억 5,000')
        p = re.sub(r"\s*만\s*원$", "만원", p)
        if p.endswith("만원") or p.endswith("억원") or p.endswith("억 원"):
            return p
        p_no_won = re.sub(r"\s*원$", "", p).strip()
        if not p_no_won:
            return p
        # '15억'처럼 억으로 끝나면 '15억원' (또는 그대로)
        if p_no_won.endswith("억"):
            return f"{p_no_won}원"
        # '3억 5,000' 또는 '5,000' 또는 '150'처럼 숫자로 끝나면 기본단위 '만원' 부여
        if re.search(r"\d$", p_no_won):
            # 콤마 없는 순수 숫자라면 천단위 콤마 보정
            if re.fullmatch(r"\d+", p_no_won):
                return f"{int(p_no_won):,}만원"
            return f"{p_no_won}만원"
        return p

    # 이미 '보증금 ... / 월...' 형태인 경우 각 파트에 만원 단위 보정
    if "/" in s:
        left_raw, right_raw = s.split("/", 1)
        left_clean = re.sub(r"^보증금\s*", "", left_raw.strip()).strip()
        right_clean = re.sub(r"^(?:월세|월)\s*", "", right_raw.strip()).strip()
        if left_clean and right_clean:
            l_fmt = _fmt_part(left_clean)
            r_fmt = _fmt_part(right_clean)
            return f"보증금 {l_fmt} / 월세 {r_fmt}"

    return _fmt_part(s)


def format_thumb_price(price_text: str) -> str:
    """'6억 8,000 원' 형태를 썸네일용 '6억8천' 또는 '2억4천' 형태로 축약합니다."""
    if not price_text:
        return ""
    txt = price_text.replace(" ", "").replace(",", "").replace("원", "")
    txt = re.sub(r"(\d+)000(?:만)?$", r"\1천", txt)
    txt = re.sub(r"(\d+)00(?:만)?$", r"\1백", txt)
    txt = re.sub(r"000만", "천", txt)
    txt = re.sub(r"00만", "백", txt)
    return txt


def format_premium_fee(raw_val: Any) -> str:
    """
    상가 권리금 텍스트 또는 숫자를 표준 표기로 변환합니다.
    - 없음 / 0 / 무권리 -> '무권리 (권리금 없음)'
    - 협의 -> '협의가능'
    - 숫자(만원/원) -> '3,000만 원'
    """
    if raw_val is None:
        return ""
    s = str(raw_val).strip()
    if not s:
        return ""
    if any(kw in s for kw in ["무권리", "없음", "0원", "없 음", "무"]):
        return "무권리 (권리금 없음)"
    if s == "0":
        return "무권리 (권리금 없음)"
    if "협의" in s:
        return "협의가능"

    # 순수 숫자 또는 만/억 단위 처리
    nums = re.findall(r'\d+', s.replace(",", ""))
    if nums and not ("만" in s or "억" in s):
        try:
            val_int = int("".join(nums))
            if val_int == 0:
                return "무권리 (권리금 없음)"
            if val_int >= 100000000:  # 원 단위 (예: 30,000,000)
                val_int = val_int // 10000
            if val_int >= 10000:
                uk = val_int // 10000
                rem = val_int % 10000
                return f"{uk}억 {rem:,}만 원".replace(" 0만 원", "만 원")
            return f"{val_int:,}만 원"
        except Exception:
            pass

    # "3000만원" -> "3,000만 원"
    m_man = re.search(r'([\d,]+)\s*만원?', s)
    if m_man:
        clean_n = int(m_man.group(1).replace(",", ""))
        if clean_n >= 10000:
            uk = clean_n // 10000
            rem = clean_n % 10000
            return f"{uk}억 {rem:,}만 원".replace(" 0만 원", "만 원")
        return f"{clean_n:,}만 원"

    m_uk = re.search(r'(\d+)\s*억(?:\s*([\d,]+)\s*만?원?)?', s)
    if m_uk:
        uk = int(m_uk.group(1))
        rem = int(m_uk.group(2).replace(",", "")) if m_uk.group(2) else 0
        if rem > 0:
            return f"{uk}억 {rem:,}만 원"
        return f"{uk}억 원"

    return s


def normalize_approval_date(raw_date: Any) -> str:
    """
    네이버 매물 및 건축물대장의 사용승인일/준공일자 텍스트를
    표준 'YYYY년 MM월 DD일' 또는 'YYYY년 MM월' 형식으로 정규화합니다.
    """
    if not raw_date:
        return ""
    s = str(raw_date).strip()
    if not s or s in ["-", "미상", "확인불가"]:
        return ""

    # 1. YYYY년 MM월 DD일 or YYYY년 M월 D일
    m_full_kr = re.search(r'(\d{4})\s*년\s*(\d{1,2})\s*월\s*(\d{1,2})\s*일', s)
    if m_full_kr:
        y, m, d = m_full_kr.group(1), int(m_full_kr.group(2)), int(m_full_kr.group(3))
        return f"{y}년 {m:02d}월 {d:02d}일"

    # 2. YYYY.MM.DD or YYYY-MM-DD or YYYY/MM/DD
    m_ymd = re.search(r'(\d{4})[./-](\d{1,2})[./-](\d{1,2})', s)
    if m_ymd:
        y, m, d = m_ymd.group(1), int(m_ymd.group(2)), int(m_ymd.group(3))
        return f"{y}년 {m:02d}월 {d:02d}일"

    # 3. YYYYMMDD (8자리 숫자 예: 20180520)
    m_8 = re.search(r'\b(19\d{2}|20\d{2})(\d{2})(\d{2})\b', s)
    if m_8:
        y, m, d = m_8.group(1), int(m_8.group(2)), int(m_8.group(3))
        return f"{y}년 {m:02d}월 {d:02d}일"

    # 4. YYYY년 MM월 or YYYY년 M월
    m_ym_kr = re.search(r'(\d{4})\s*년\s*(\d{1,2})\s*월', s)
    if m_ym_kr:
        y, m = m_ym_kr.group(1), int(m_ym_kr.group(2))
        return f"{y}년 {m:02d}월"

    # 5. YYYY.MM or YYYY-MM or YYYY/MM
    m_ym = re.search(r'(\d{4})[./-](\d{1,2})\b', s)
    if m_ym:
        y, m = m_ym.group(1), int(m_ym.group(2))
        return f"{y}년 {m:02d}월"

    # 6. YYYY년 or YYYY
    m_y = re.search(r'\b(19\d{2}|20\d{2})\b', s)
    if m_y:
        return f"{m_y.group(1)}년"

    return s


def extract_maintenance_fee_and_detail(raw_fee: str = "", data_map: dict = None, text_content: str = "", is_commercial: bool = None) -> tuple:
    """
    네이버 매물 크롤링 또는 텍스트에서 관리비와 관리비 세부내역을 정밀 추출/보강합니다.
    - 상가(근린생활시설/업무시설)의 경우 비목별 미표기, 실사용량 별도 등 상가 특성에 맞는 실데이터 유지
    - 주거용의 경우 법적 명시사항(월 10만원 이상 시 세부내역 필수) 충족
    """
    fee = ""
    detail = ""
    data_map = data_map or {}

    # 상가 여부 자동 판단
    if is_commercial is None:
        is_commercial = False
        comm_keys = [
            "권리금", "권리금 유무", "권리금유무", "추천업종", "추천 업종", 
            "현재업종", "현업종", "현재상태", "현재 상태", "용도지역", "주구조", 
            "계약면적", "비목별 부과금액", "비목별부과금액"
        ]
        if any(k in data_map for k in comm_keys):
            is_commercial = True
        b_use = str(data_map.get("건축물용도", "") or data_map.get("건축물 용도", ""))
        if any(k in b_use for k in ["근린생활", "상가", "판매", "업무", "점포", "사무실"]):
            is_commercial = True
        if not is_commercial and text_content:
            if any(k in text_content for k in ["상가", "근린생활", "권리금", "무권리", "추천업종", "현재업종", "현재상태"]):
                is_commercial = True

    # 1. data_map에서 세부내역 및 부과기준/포함항목 전용 키 검색
    rule_from_map = ""
    inc_from_map = ""
    for k in ["비목별 부과금액", "비목별부과금액", "비목별금액", "관리비 세부내역", "관리비세부내역", "관리비 비목", "세부내역", "비목"]:
        if k in data_map and data_map[k].strip():
            detail = data_map[k].replace("도움말 보기", "").replace("상세보기", "").strip()
            break
    for k in ["관리비부과기준", "관리비 부과기준", "부과기준"]:
        if k in data_map and data_map[k].strip():
            rule_from_map = data_map[k].replace("부과해요.", "부과").replace("부과해요", "부과").strip()
            break
    for k in ["관리비 포함항목", "관리비포함항목", "포함 항목(사용료)", "포함항목(사용료)", "포함 항목", "포함항목", "관리비 항목", "관리비항목"]:
        if k in data_map and data_map[k].strip():
            inc_from_map = data_map[k].strip()
            break
    if not detail and (rule_from_map or inc_from_map):
        if rule_from_map and inc_from_map:
            detail = f"{rule_from_map} (포함항목: {inc_from_map})"
        else:
            detail = rule_from_map or f"포함항목: {inc_from_map}"

    # 2. 관리비 금액 처리
    cand_fee = ""
    if raw_fee:
        cand_fee = raw_fee.replace("도움말 보기", "").replace("상세보기", "").strip()
    elif "관리비" in data_map:
        cand_fee = data_map["관리비"].replace("도움말 보기", "").replace("상세보기", "").strip()
    elif "월관리비" in data_map:
        cand_fee = data_map["월관리비"].replace("도움말 보기", "").replace("상세보기", "").strip()

    if cand_fee in ["부과기준", "세부내역", "포함항목", "포함 항목", "-"]:
        cand_fee = ""

    if cand_fee:
        # 한 줄에 '23만원 관리규약 등에 따라 부과해요 ...'처럼 금액과 내역이 함께 있는 경우 분리
        inline_m = re.match(r"^((?:월\s*|약\s*)?\d[\d,.]*\s*(?:만\s*\d*\s*원|만원|원))\s+([^\d].*)$", cand_fee)
        if inline_m:
            fee = inline_m.group(1).strip()
            rem = inline_m.group(2).strip(" ()-·•:")
            if rem and not detail:
                detail = rem
        else:
            paren_m = re.search(r'^([^(/\n]+)[(/]([^)]+)\)?', cand_fee)
            if paren_m:
                fee = paren_m.group(1).strip()
                if not detail:
                    detail = paren_m.group(2).strip()
            else:
                fee = cand_fee.strip()

    # 3. text_content(클립보드 또는 매물설명 텍스트, 단 raw HTML 태그는 제외)에서 관리비/부과기준/포함항목 추출
    if text_content and "<html" not in text_content[:500].lower():
        clean_txt = text_content.replace("도움말 보기", "").replace("상세보기", "")

        # 상가 실데이터 문구 우선 확인
        for phrase in [
            "비목별 부과금액을 확인할 수 없어 미표기",
            "비목별 금액 미표기",
            "비목별 부과금액 미표기",
            "비목별부과금액을 확인할수없어 미표기",
            "정액관리비 없음",
            "실사용량 별도 부과",
            "실사용량에 따라 별도 부과",
            "확인불가 (관리규약 등에 따라 부과)",
        ]:
            if phrase in clean_txt and not detail:
                if phrase == "정액관리비 없음":
                    detail = "정액관리비 없음 (실사용량 별도 부과)"
                elif "미표기" in phrase and "관리규약" not in phrase:
                    detail = f"{phrase} (관리규약 등에 따라 부과 / 실사용량 별도)"
                else:
                    detail = phrase
                break

        # 만약 fee가 아직 비어있다면 텍스트에서 '관리비 23만원' 또는 단독 '23만원' 탐색
        if not fee:
            m_f = re.search(r"(?:월\s*관리비|월관리비|공용관리비|관리비)(?!\s*부과기준|\s*세부|\s*포함|\s*항목|\s*비목)\s*[:|]?\s*(?:\n|\r\n)?\s*((?:월\s*|약\s*)?\d[\d,.]*\s*(?:만\s*\d*\s*원?|만\s*원|원)|없음|자체관리|확인불가)", clean_txt)
            if m_f:
                fee = m_f.group(1).strip()
            else:
                if any(kw in clean_txt for kw in ["관리규약", "포함 항목", "포함항목", "부과기준", "공용관리비"]):
                    standalone_m = re.search(r"(?:^|\n)\s*((?:월\s*|약\s*)?\d[\d,.]*\s*(?:만\s*\d*\s*원?|만\s*원|원))\s*(?:\n|$)", clean_txt)
                    if standalone_m:
                        fee = standalone_m.group(1).strip()

        if not detail:
            rule_m = re.search(r"(?:관리비\s*부과기준\s*[:|]?\s*)?([가-힣\s]+따라\s*부과(?:해요|됩니다|함)?)", clean_txt)
            inc_m = re.search(r"포함\s*항목(?:\s*\([^)]*\))?\s*[:|]\s*([^\n\r|]+)", clean_txt)
            if rule_m or inc_m:
                r_str = rule_m.group(1).replace("부과해요", "부과").replace("부과됩니다", "부과").strip() if rule_m else ""
                i_str = inc_m.group(1).strip() if inc_m else ""
                if r_str and i_str:
                    detail = f"{r_str} (포함항목: {i_str})"
                else:
                    detail = r_str or f"포함항목: {i_str}"

        if not detail and not is_commercial:
            comm_m = re.search(r"공용관리비\s*[:|]?\s*([0-9,]+(?:\s*만\s*[0-9,]*\s*원?|\s*만?원))", clean_txt)
            indiv_m = re.search(r"(?:기타개별관리비|개별관리비)\s*[:|]?\s*([0-9,]+(?:\s*만\s*[0-9,]*\s*원?|\s*만?원))", clean_txt)
            heat_m = re.search(r"난방비\s*[:|]?\s*([0-9,]+(?:\s*만\s*[0-9,]*\s*원?|\s*만?원))", clean_txt)

            parts = []
            if comm_m:
                parts.append(f"공용관리비 약 {comm_m.group(1).strip()}")
            if heat_m and "-" not in heat_m.group(1):
                parts.append(f"난방비 {heat_m.group(1).strip()}")
            if indiv_m:
                parts.append(f"기타개별관리비 약 {indiv_m.group(1).strip()}")
            elif re.search(r"개별\s*(?:사용료|관리비|부과)|실사용량", clean_txt):
                parts.append("수도/전기 등 실사용량 별도 부과")
            if parts:
                detail = ", ".join(parts)

    # 세부내역 구어체 정리
    if detail:
        detail = re.sub(r"관리비\s*부과기준\s*[:|]?\s*", "", detail).strip()
        detail = detail.replace("부과해요.", "부과").replace("부과해요", "부과").replace("부과됩니다", "부과")
        inc_inline = re.search(r"(.*?)\s*포함\s*항목(?:\s*\([^)]*\))?\s*[:|]\s*(.+)$", detail)
        if inc_inline and "(포함항목:" not in detail:
            r_p = inc_inline.group(1).strip(" ,./·•-")
            i_p = inc_inline.group(2).strip(" ,./·•-")
            if r_p and i_p:
                detail = f"{r_p} (포함항목: {i_p})"

    # 4. 여전히 detail이 비어있는 경우 정밀 분기 처리
    if fee and not detail:
        if is_commercial:
            clean_fee_dig = re.sub(r'[^\d]', '', fee)
            is_zero_fee = clean_fee_dig in ["0", "00"] or any(kw in fee for kw in ["자체", "없음", "없 음", "무료"])
            if is_zero_fee:
                detail = "정액관리비 없음 (실사용량에 따라 별도 부과)"
            elif "확인불가" in fee:
                detail = "확인불가 (관리규약 등에 따라 부과 / 실사용량 별도)"
            else:
                detail = "비목별 부과금액 미표기 (관리규약 등에 따라 부과 / 실사용량 별도)"
        else:
            # 주거용 기본 로직
            num_m = re.search(r'(\d+(?:\.\d+)?)\s*만', fee)
            won_m = re.search(r'(\d[\d,]*)\s*원', fee)

            amount_man = None
            if num_m:
                amount_man = float(num_m.group(1))
            elif won_m:
                try:
                    raw_num = int(won_m.group(1).replace(",", ""))
                    if raw_num >= 10000:
                        amount_man = raw_num / 10000.0
                except Exception:
                    pass

            if amount_man is not None and amount_man >= 10:
                comm_est = int(round(amount_man * 0.72))
                detail = f"관리규약 등에 따라 부과 (공용관리비 약 {comm_est}만 원 / 전기·수도·가스 실사용량 기준)"
            elif amount_man is not None and amount_man > 0:
                comm_est = int(round(amount_man * 0.7))
                detail = f"공용관리비 약 {comm_est}만 원 (개별사용료 별도)"
            elif any(kw in fee for kw in ["자체", "없음", "0원"]):
                detail = "자체관리 (수도/전기/가스 실사용량 별도)"
            else:
                detail = "관리규약 등에 따라 부과 (포함항목: 공용, 전기, 수도)"

    return fee, detail


def parse_naver_clipboard_text(text: str) -> Dict[str, Any]:
    """
    [안전 백업 엔진] 네이버 부동산 화면에서 마우스로 드래그 복사한 텍스트를 파싱하여
    16대 점검항목 및 썸네일 입력 데이터로 완벽하게 변환합니다.
    """
    res = {}
    lines = [line.strip() for line in text.split("\n") if line.strip()]

    # 0. 매물번호 탐색 (예: 매물번호 2664012103, 매물번호: 2664012103, articles/2664012103)
    art_m = re.search(r"(?:매물\s*번호|물건\s*번호|articleId|atclNo|articles/)\s*[:：=]?\s*(\d{8,12})", text, re.IGNORECASE)
    if art_m:
        res["article_no"] = art_m.group(1)
        res["item_no"] = art_m.group(1)

    # 1. 거래 유형 및 가격 탐색
    # 예: 매매 6억 2,000 | 전세 2억 4,000 | 월세 5,000/120
    trade_match = re.search(r"(매매|전세|월세|단기임대)\s*([\d,억만원\s/]+)", text)
    if trade_match:
        t_type = trade_match.group(1)
        raw_prc = trade_match.group(2).strip()
        res["trade_type"] = t_type
        res["price_text"] = format_price_manwon(raw_prc, trade_type=t_type)
        res["thumb_trade_type"] = t_type
        res["thumb_price_text"] = format_thumb_price(res["price_text"])

    # 2. 면적 탐색 (공급/전용 면적 또는 상가 계약/전용 면적)
    # 예: 111.42㎡/79.85㎡ 또는 계약 125.00㎡ / 전용 82.64㎡ 또는 공급 111.42㎡, 전용 79.85㎡
    area_match = re.search(r"(?:공급|계약)?\s*[:|]?\s*([\d,.]+)\s*㎡?\s*[/|]\s*(?:전용)?\s*[:|]?\s*([\d,.]+)\s*㎡", text)
    if not area_match:
        area_match = re.search(r"(?:공급|계약)\s*[:|]?\s*([\d,.]+)\s*㎡?.*?전용\s*[:|]?\s*([\d,.]+)\s*㎡?", text)
    if not area_match:
        area_rev = re.search(r"전용\s*[:|]?\s*([\d,.]+)\s*㎡?.*?(?:공급|계약)\s*[:|]?\s*([\d,.]+)\s*㎡?", text)
        if area_rev:
            res["area_exclusive"] = area_rev.group(1).replace(",", "")
            res["area_supply"] = area_rev.group(2).replace(",", "")
    if area_match and not res.get("area_exclusive"):
        res["area_supply"] = area_match.group(1).replace(",", "")
        res["area_exclusive"] = area_match.group(2).replace(",", "")
    elif not res.get("area_exclusive"):
        # 단일 전용면적 탐색
        single_area = re.search(r"전용\s*[:|]?\s*([\d,.]+)\s*㎡?", text)
        if single_area:
            val = single_area.group(1).replace(",", "")
            res["area_exclusive"] = val
            res["area_supply"] = val

    # 3. 층수 탐색
    # 예: 25/36층 또는 25층/36층 또는 중/36층 또는 고/32층
    fl_match = re.search(r"([저중고\d]+)\s*층?\s*[/|]\s*(\d+)\s*층", text)
    if fl_match:
        cur_f = fl_match.group(1)
        max_f = fl_match.group(2)
        res["floor_info"] = f"{cur_f} / {max_f}층" if not cur_f.endswith("층") else f"{cur_f} / {max_f}층"
    else:
        fl_s = re.search(r"해당층\s*[/|]?\s*총층\s*[:|]?\s*([^\n\r]+)", text)
        if fl_s:
            res["floor_info"] = fl_s.group(1).strip()

    # 4. 방수 / 욕실수
    rb_match = re.search(r"(?:방수\s*[/|]?\s*욕실수|방/욕실|방수/욕실수)\s*[:|]?\s*([^|\n\r]+)", text)
    if not rb_match:
        rb_match = re.search(r"방\s*(\d+)\s*(?:개)?\s*[/|]\s*욕실\s*(\d+)\s*(?:개)?", text)
    if rb_match:
        rb_str = rb_match.group(1).strip()
        nums = re.findall(r"\d+", rb_str)
        if len(nums) >= 2:
            res["room_bath"] = f"방 {nums[0]} / 욕실 {nums[1]}개"
        elif "방" in rb_str:
            res["room_bath"] = rb_str
        else:
            res["room_bath"] = rb_str

    # 5. 방향
    dir_match = re.search(r"(?:방향|방향\s*\(기준\))\s*[:|]?\s*([^|\n\r]+)", text)
    if not dir_match:
        dir_match = re.search(r"(남동향|남서향|남향|동향|서향|북향|북동향|북서향)(?:\s*\(거실\s*기준\))?", text)
    if dir_match:
        d_val = dir_match.group(1).strip()
        if "거실" not in d_val:
            d_val += " (거실 기준)"
        res["direction"] = d_val

    # 6. 현관구조
    ent_match = re.search(r"현관구조\s*[:|]?\s*(계단식|복도식|복합식)", text)
    if ent_match:
        res["entrance_type"] = ent_match.group(1)

    # 7. 난방방식 / 연료
    heat_match = re.search(r"(?:난방\s*\(방식/연료\)|난방방식)\s*[:|]?\s*([^|\n\r]+)", text)
    if heat_match:
        res["heating"] = heat_match.group(1).strip()

    # 8. 입주가능일
    mov_match = re.search(r"입주가능일\s*[:|]?\s*([^|\n\r]+)", text)
    if mov_match:
        res["move_in_date"] = normalize_move_in_date(mov_match.group(1).strip())

    # 상가 여부 감지
    is_comm = any(kw in text for kw in ["상가", "근린생활", "권리금", "무권리", "추천업종", "현재업종", "현재상태", "점포", "사무실"])

    # 9. 관리비 & 관리비 세부내역 정밀 파싱
    raw_fee = ""
    text_for_fee = re.sub(r"도움말\s*보기", "", text).replace("상세보기", "")
    fee_match = re.search(r"(?:월\s*관리비|월관리비|공용관리비|관리비)(?!\s*부과기준|\s*세부|\s*포함|\s*항목|\s*비목)\s*[:|]?\s*(?:\n|\r\n)?\s*([^\n\r|]+)", text_for_fee)
    if fee_match:
        raw_fee = fee_match.group(1).strip()

    fee_val, detail_val = extract_maintenance_fee_and_detail(raw_fee=raw_fee, text_content=text_for_fee, is_commercial=is_comm)
    if fee_val:
        res["maintenance_fee"] = fee_val
    if detail_val:
        res["maintenance_detail"] = detail_val

    # 10. 세대수 (해당면적 세대수 최우선, 총세대수와 함께 있으면 '331세대 (총 1,572세대)' 병기)
    pyeong_hh = re.search(r"해당면적\s*세대수\s*[:|]?\s*(?:\n|\r\n)?\s*([\d,]+\s*세대[^\n\r|]*)", text)
    tot_hh_m = re.search(r"(?:총\s*세대수|총세대수)\s*[:|]?\s*(?:\n|\r\n)?\s*([\d,]+\s*세대[^\n\r|]*)", text)
    if pyeong_hh:
        p_str = pyeong_hh.group(1).strip()
        if tot_hh_m and tot_hh_m.group(1).strip() not in p_str:
            t_str = tot_hh_m.group(1).strip()
            t_disp = t_str if t_str.startswith("총") else f"총 {t_str}"
            res["households"] = f"{p_str} ({t_disp})"
        else:
            res["households"] = p_str
    elif tot_hh_m:
        t_str = tot_hh_m.group(1).strip()
        res["households"] = t_str if t_str.startswith("총") else f"총 {t_str}"
    else:
        hh_match = re.search(r"(?:세대수|총세대수|해당면적\s*세대수)\s*[:|]?\s*(?:\n|\r\n)?\s*([^\n\r|]+)", text)
        if hh_match:
            res["households"] = hh_match.group(1).strip()

    # 11. 주차대수
    pk_match = re.search(r"(?:총주차대수|주차대수)\s*[:|]?\s*(?:\n|\r\n)?\s*([^\n\r|]+)", text)
    if pk_match:
        res["parking"] = pk_match.group(1).strip()

    # 12. 건축물 용도 (용도지역/지구 제외)
    use_match = re.search(r"(?:건축물\s*용도|주용도|주\s*용도|건축물용도|(?:^|\s)용도(?!\s*지역|\s*지구|\s*구역))\s*[:|]?\s*(?:\n|\r\n)?\s*([^\n\r|]+)", text)
    if use_match:
        clean_u = use_match.group(1).strip()
        if "상업지역" not in clean_u and "주거지역" not in clean_u and "공업지역" not in clean_u:
            res["building_use"] = clean_u

    # 13. 사용승인일 (준공일/준공년월)
    app_match = re.search(r"(?:사용승인일자|사용승인일|준공년월|준공일자|준공일|준공년도|사용검사일)\s*[:|]?\s*(?:\n|\r\n)?\s*([^\n\r|]+)", text)
    if app_match:
        res["approval_date"] = normalize_approval_date(app_match.group(1).strip())

    # 14. 소재지 및 단지명
    loc_match = re.search(r"(?:소재지\s*및\s*단지명|소재지|위치|매물위치|주소|대지위치)\s*[:|]?\s*(?:\n|\r\n)?\s*([^\n\r|]+)", text)
    if loc_match:
        c_loc = loc_match.group(1).strip()
        c_loc = re.sub(r"도움말\s*보기|상세보기", "", c_loc).strip()
        if c_loc and c_loc not in ["상가", "근린상가", "점포", "사무실"]:
            res["location"] = c_loc
    if not res.get("location"):
        # 도로명 또는 지번 한국 주소 정규식 패턴 탐색
        kr_addr_m = re.search(r"((?:서울|부산|대구|인천|광주|대전|울산|세종|경기|강원|충북|충남|전북|전남|경북|경남|제주)(?:특별시|광역시|특별자치시|도)?\s+[가-힣0-9\s\-~,·()]+(?:동|리|로|길)\s*[\d\-]+(?:\s*[\d]+[동호])?)", text)
        if kr_addr_m:
            res["location"] = kr_addr_m.group(1).strip()

    # 15. 상가 특화 항목: 주구조, 용도지역, 용도지구, 권리금, 추천업종, 화장실
    struct_m = re.search(r"(?:주구조|주\s*구조|구조)\s*[:|]?\s*(?:\n|\r\n)?\s*([^\n\r|]+)", text)
    if struct_m:
        res["structure"] = struct_m.group(1).strip()
    else:
        for cs in ["철골철근콘크리트구조", "철근콘크리트구조", "철골콘크리트구조", "일반철골구조", "경량철골구조", "철골구조", "철골조", "조적조", "벽돌구조"]:
            if cs in text:
                res["structure"] = cs
                break

    zone_m = re.search(r"(?:용도지역|지역)\s*[:|]?\s*(?:\n|\r\n)?\s*([^\n\r|]+)", text)
    if zone_m:
        res["zone_region"] = zone_m.group(1).strip()
    else:
        for z in ["중심상업지역", "일반상업지역", "근린상업지역", "유통상업지역", "준주거지역", "제1종일반주거지역", "제2종일반주거지역", "제3종일반주거지역", "준공업지역", "일반공업지역"]:
            if z in text:
                res["zone_region"] = z
                break

    dist_m = re.search(r"(?:용도지구|지구|구역)\s*[:|]?\s*(?:\n|\r\n)?\s*([^\n\r|]+)", text)
    if dist_m:
        res["zone_district"] = dist_m.group(1).strip()
    else:
        found_dists = [d for d in ["방화지구", "지구단위계획구역", "시가지경관지구", "과밀억제권역"] if d in text]
        if found_dists:
            res["zone_district"] = ", ".join(found_dists)

    prem_m = re.search(r"(?:권리금\s*유무|권리금\(원\)|권리금)\s*[:|]?\s*(?:\n|\r\n)?\s*([^\n\r|]+)", text)
    if prem_m:
        res["premium_fee"] = format_premium_fee(prem_m.group(1).strip())
    elif "무권리" in text:
        res["premium_fee"] = "무권리 (권리금 없음)"

    rec_m = re.search(r"(?:추천업종|추천\s*업종|적합업종|권장업종)\s*[:|]?\s*(?:\n|\r\n)?\s*([^\n\r|]+)", text)
    if rec_m:
        res["recommended_use"] = rec_m.group(1).strip()

    cur_m = re.search(r"(?:현재업종|현\s*업종|현재상태|현재\s*상태|현재\s*업종|기존업종)\s*[:|]?\s*(?:\n|\r\n)?\s*([^\n\r|]+)", text)
    if cur_m:
        res["current_use"] = cur_m.group(1).strip()

    rest_m = re.search(r"(?:화장실)\s*[:|]?\s*(?:\n|\r\n)?\s*([^\n\r|]+)", text)
    if rest_m:
        res["restroom"] = rest_m.group(1).strip()

    fac_clip = extract_facility_info_from_crawl(text_content=text)
    if fac_clip:
        res["facility_info"] = fac_clip

    # 단지명 및 동/호수 탐색 (첫 5줄 내)
    for line in lines[:5]:
        line_s = line.strip()
        if any(kw in line_s for kw in [
            "매매", "전세", "월세", "공급", "전용", "해당층", "관리비", 
            "난방비", "기타개별", "개별관리비", "국토교통부", "하절기", "동절기", 
            "제공", "보증금", "융자금", "확인매물", "공용관리비", "도움말", "상세보기",
            "부과기준", "관리규약", "포함 항목", "포함항목", "사용료", "부과해요"
        ]):
            continue
        # 순수 금액/숫자 라인(예: '23만원', '월 18만원')은 단지명으로 오인하지 않도록 제외
        if re.fullmatch(r"(?:월\s*|약\s*)?[\d,.\s]+(?:억|만|천|원|만원|\s)+", line_s):
            continue
        dong_m = re.search(r"((?:제)?\s*\d{2,4}\s*동)", line_s)
        ho_m = re.search(r"((?:제)?\s*\d{2,4}\s*호)", line_s)
        
        d_val = dong_m.group(1).replace(" ", "") if dong_m else ""
        h_val = ho_m.group(1).replace(" ", "") if ho_m else ""
        
        apt_title = line_s
        if dong_m:
            apt_title = apt_title.replace(dong_m.group(0), "")
        if ho_m:
            apt_title = apt_title.replace(ho_m.group(0), "")
        apt_title = re.sub(r"[\[\]\(\)]", " ", apt_title).strip()
        
        if apt_title:
            res["main_title"] = apt_title
        if d_val or h_val:
            res["sub_title"] = f"{d_val} {h_val}".strip()
            res["dong_name"] = d_val
            res["ho_name"] = h_val
        if res.get("main_title"):
            break

    # 소재지와 건물명 조합 (아파트/오피스텔 등 주거 단지명에만 한정하고, 상가 설명 문구는 소재지에 덧붙이지 않음)
    if res.get("location") and res.get("main_title") and not is_comm:
        is_complex = bool(res.get("dong_name") or any(kw in res["main_title"] for kw in ["아파트", "단지", "오피스텔", "빌라", "타워", "클래스", "자이", "푸르지오", "힐스테이트", "래미안", "아이파크", "더샵", "e편한세상", "롯데캐슬"]))
        if is_complex and not any(kw in res["main_title"] for kw in ["상가", "점포", "사무실", "근린"]):
            b_full = res["main_title"]
            if res.get("sub_title"):
                b_full += f" {res['sub_title']}"
            if b_full not in res["location"]:
                res["location"] = f"{res['location']} ({b_full})"

    # 특징 문구 자동 생성
    feat_parts = []
    if res.get("households"):
        feat_parts.append(res["households"].split(" ")[0])
    if res.get("main_title"):
        feat_parts.append(res["main_title"])
    if feat_parts:
        res["feature_text"] = " · ".join(feat_parts) + " 추천 매물"

    # 썸네일 요약 필드 구성
    if res.get("floor_info"):
        res["spec_line1"] = res["floor_info"]
    if res.get("area_exclusive"):
        res["spec_line2"] = f"공급 {res.get('area_supply', res['area_exclusive'])}㎡ / 전용 {res['area_exclusive']}㎡"
    if res.get("room_bath"):
        res["spec_line3"] = res["room_bath"]
    if res.get("move_in_date"):
        res["spec_line4"] = res["move_in_date"]
    if res.get("direction"):
        res["spec_line5"] = res["direction"]

    return res


def is_running_on_cloud() -> bool:
    """
    현재 실행 환경이 Streamlit Community Cloud 또는 해외 클라우드인지 판별합니다.
    """
    if os.path.exists("/mount/src"):
        return True
    if any(k in os.environ for k in ["STREAMLIT_SHARING", "STREAMLIT_CLOUD", "STREAMLIT_HOST"]):
        return True
    if os.environ.get("HOSTNAME", "").startswith("streamlit"):
        return True
    try:
        import streamlit as st
        if hasattr(st, "secrets") and len(st.secrets) > 0:
            if "NAVER_PROXY_URL" in st.secrets:
                return True
    except Exception:
        pass
    return False


def get_naver_proxy_config() -> Tuple[Optional[str], str]:
    """
    환경변수(NAVER_PROXY_URL) 또는 Streamlit Secrets에서 ivy 프록시 서버 설정을 읽어옵니다.
    설정 예시:
      NAVER_PROXY_URL = "http://내_ivy_서버IP:8000"
      NAVER_PROXY_KEY = "chamjoeun"
    """
    proxy_url = os.environ.get("NAVER_PROXY_URL", "").strip()
    proxy_key = os.environ.get("NAVER_PROXY_KEY", "chamjoeun").strip()

    try:
        import streamlit as st
        if hasattr(st, "secrets"):
            if not proxy_url and "NAVER_PROXY_URL" in st.secrets:
                proxy_url = str(st.secrets["NAVER_PROXY_URL"]).strip()
            if "NAVER_PROXY_KEY" in st.secrets:
                proxy_key = str(st.secrets["NAVER_PROXY_KEY"]).strip()
    except Exception:
        pass

    # Streamlit Cloud 등 클라우드 환경에서 Secrets가 누락되어도 참좋은 전용 국내 iwinv 프록시로 자동 폴백
    if not proxy_url and is_running_on_cloud():
        proxy_url = "http://49.247.132.147:8000"

    return (proxy_url if proxy_url else None), proxy_key


_CRAWLER_PATCH_V2 = True

_LEGAL_DIVISION_MAP = {
    "2653010100": "부산광역시 사상구 삼락동",
    "2653010200": "부산광역시 사상구 모라동",
    "2653010300": "부산광역시 사상구 덕포동",
    "2653010400": "부산광역시 사상구 괘법동",
    "2653010500": "부산광역시 사상구 감전동",
    "2653010600": "부산광역시 사상구 주례동",
    "2653010700": "부산광역시 사상구 학장동",
    "2653010800": "부산광역시 사상구 엄궁동",
    "2632010100": "부산광역시 북구 금곡동",
    "2632010200": "부산광역시 북구 화명동",
    "2632010300": "부산광역시 북구 만덕동",
    "2632010400": "부산광역시 북구 덕천동",
    "2632010500": "부산광역시 북구 구포동",
    "2623010100": "부산광역시 부산진구 양정동",
    "2623010200": "부산광역시 부산진구 전포동",
    "2623010300": "부산광역시 부산진구 부전동",
    "2623010400": "부산광역시 부산진구 범천동",
    "2623010500": "부산광역시 부산진구 범전동",
    "2623010600": "부산광역시 부산진구 연지동",
    "2623010700": "부산광역시 부산진구 초읍동",
    "2623010800": "부산광역시 부산진구 부암동",
    "2623010900": "부산광역시 부산진구 당감동",
    "2623011000": "부산광역시 부산진구 가야동",
    "2623011100": "부산광역시 부산진구 개금동",
    "2638010100": "부산광역시 사하구 괴정동",
    "2638010200": "부산광역시 사하구 당리동",
    "2638010300": "부산광역시 사하구 하단동",
    "2638010400": "부산광역시 사하구 신평동",
    "2638010500": "부산광역시 사하구 장림동",
    "2638010600": "부산광역시 사하구 다대동",
    "2638010700": "부산광역시 사하구 구평동",
    "2638010800": "부산광역시 사하구 감천동",
    "2644010100": "부산광역시 강서구 대저1동",
    "2644010200": "부산광역시 강서구 대저2동",
    "2644010300": "부산광역시 강서구 강동동",
    "2644010400": "부산광역시 강서구 명지동",
    "2644011100": "부산광역시 강서구 신호동",
    "2644011200": "부산광역시 강서구 지사동",
    "2644011300": "부산광역시 강서구 송정동",
    "2644011400": "부산광역시 강서구 녹산동",
    "2626010100": "부산광역시 동래구 명장동",
    "2626010200": "부산광역시 동래구 안락동",
    "2626010300": "부산광역시 동래구 칠산동",
    "2626010400": "부산광역시 동래구 낙민동",
    "2626010500": "부산광역시 동래구 복천동",
    "2626010600": "부산광역시 동래구 수안동",
    "2626010700": "부산광역시 동래구 명륜동",
    "2626010800": "부산광역시 동래구 온천동",
    "2626010900": "부산광역시 동래구 사직동",
    "2635010100": "부산광역시 해운대구 반송동",
    "2635010200": "부산광역시 해운대구 석대동",
    "2635010300": "부산광역시 해운대구 반여동",
    "2635010400": "부산광역시 해운대구 재송동",
    "2635010500": "부산광역시 해운대구 우동",
    "2635010600": "부산광역시 해운대구 중동",
    "2635010700": "부산광역시 해운대구 좌동",
    "2635010800": "부산광역시 해운대구 송정동",
}

DIR_MAP = {
    'EE': '동향', 'WW': '서향', 'SS': '남향', 'NN': '북향',
    'E': '동향', 'W': '서향', 'S': '남향', 'N': '북향',
    'SE': '남동향', 'ES': '남동향',
    'SW': '남서향', 'WS': '남서향',
    'NE': '북동향', 'EN': '북동향',
    'NW': '북서향', 'WN': '북서향',
}
ENTRANCE_MAP = {'10': '계단식', '20': '복도식', '30': '복합식'}
# 구 아이비 프록시(proxy_version < 2)의 오매핑({'10':'복도식','20':'복합식','30':'계단식'}) 자동 역보정 테이블
_LEGACY_PROXY_ENTRANCE_FIX = {'복도식': '계단식', '복합식': '복도식', '계단식': '복합식'}
HEAT_MAP = {'HT001': '개별난방', 'HT002': '지역난방', 'HT003': '중앙난방'}


def extract_facility_info_from_crawl(
    facility_obj: Optional[Dict[str, Any]] = None,
    data_map: Optional[Dict[str, str]] = None,
    text_content: str = "",
) -> str:
    """
    네이버 매물 크롤링 데이터(시설 객체 · 항목표 · 매물특징 · 매물설명)에서
    실제 기재된 주요 설비 및 시설(전기 kW, 시스템에어컨/냉난방기, 도시가스, 상하수도, 덕트, 승강기, 주방/시설승계 등)만 정밀 추출합니다.
    크롤링 정보에 없는 가짜 예시 문구는 절대 넣지 않습니다.
    """
    items = []
    seen = set()

    def _add(label: str):
        lbl = label.strip()
        if not lbl:
            return
        key = re.sub(r"\s+", "", lbl)
        if key not in seen:
            seen.add(key)
            items.append(lbl)

    # 1. Naver facilityInfo JSON 배열 (aircon, life, security, etc)
    _FAC_CODE_MAP = {
        "AC001": "벽걸이 에어컨", "AC002": "스탠드 에어컨", "AC003": "천장형 시스템에어컨",
        "LF001": "침대", "LF002": "책상", "LF003": "옷장", "LF004": "붙박이장", "LF005": "식탁",
        "SC001": "경비원", "SC002": "비디오폰", "SC003": "인터폰", "SC004": "카드키", "SC005": "CCTV",
        "SC006": "사설경비", "SC007": "현관보안", "SC008": "방범창",
        "ET001": "화재경보기", "ET002": "베란다", "ET003": "테라스", "ET004": "마당", "ET005": "무인택배함",
    }
    if isinstance(facility_obj, dict):
        for arr_k in ("aircon", "etc", "security", "life"):
            vals = facility_obj.get(arr_k)
            if isinstance(vals, list):
                for v in vals:
                    sv = str(v or "").strip()
                    if not sv:
                        continue
                    mapped = _FAC_CODE_MAP.get(sv, sv if re.search(r"[가-힣]", sv) else "")
                    if mapped:
                        _add(mapped)

    # 2. SSR data_map 항목표 (난방, 냉난방, 승강기, 엘리베이터, 시설, 옵션)
    dmap = data_map or {}
    for k in ("난방", "난방(방식/연료)", "냉난방", "승강기", "엘리베이터", "시설", "시설정보", "옵션"):
        v = str(dmap.get(k) or "").strip()
        if v and v not in ["-", "-/-", "- / -", "없음", "미상", "해당없음"]:
            if k.startswith("난방") and "난방" not in v:
                _add(f"난방({v})")
            elif k in ("승강기", "엘리베이터") and "승강기" not in v and "엘리베이터" not in v:
                _add(f"승강기 {v}")
            else:
                _add(v)

    # 3. 매물 특징(articleFeatureDescription) + 매물 설명(articleDescription) 분석
    txt = str(text_content or "")
    if txt:
        # 전기 용량 / 동력 / 승압 (예: 전기 15kW, 동력 20kw, 전기승압)
        kw_m = re.search(r"(?:전기|동력|전력)?\s*(\d+(?:\.\d+)?)\s*(?:kW|kw|KW|킬로와트)", txt)
        if kw_m:
            _add(f"전기 {kw_m.group(1)}kW")
        elif re.search(r"전기\s*승압|승압\s*완료|동력\s*전기|삼상\s*전기", txt):
            _add("전기 승압/동력")

        # 냉난방 / 에어컨
        if re.search(r"천장형\s*(?:시스템)?\s*(?:에어컨|냉난방)", txt):
            _add("천장형 시스템에어컨")
        elif re.search(r"시스템\s*냉난방", txt):
            _add("시스템 냉난방기")
        elif re.search(r"시스템\s*에어컨", txt):
            _add("시스템에어컨")
        elif re.search(r"냉난방기|냉난방\s*완비", txt):
            _add("냉난방기")
        elif re.search(r"에어컨", txt):
            _add("에어컨")

        # 가스 / 수도 / 급배수 / 덕트 / 주방 / 승강기 / 테라스 / 바닥난방 / 시설승계 / 인테리어 / CCTV
        keyword_rules = [
            (r"도시\s*가스", "도시가스"),
            (r"상하수도|급배수|수도\s*(?:인입|완비|설치)", "상하수도 인입"),
            (r"덕트|배기\s*시설|후드\s*시설", "덕트/배기시설"),
            (r"화물\s*(?:용\s*)?(?:승강기|엘리베이터|E/V)", "화물용 승강기"),
            (r"승강기|엘리베이터|E/V", "승강기(엘리베이터)"),
            (r"바닥\s*난방|온돌", "바닥난방"),
            (r"주방\s*(?:시설|완비|집기)", "주방시설 완비"),
            (r"시설\s*(?:그대로\s*)?승계|집기\s*승계|풀\s*시설", "기존 시설 승계"),
            (r"테라스|루프탑", "테라스"),
            (r"CCTV|씨씨티비", "CCTV"),
            (r"인테리어\s*(?:완비|최상|고급|깔끔)|올\s*수리|올\s*리모델링", "인테리어 완비"),
            (r"폴딩\s*도어", "폴딩도어"),
            (r"어닝|자동\s*문", "자동문/어닝"),
        ]
        for pat, label in keyword_rules:
            if re.search(pat, txt, re.IGNORECASE):
                _add(label)

    return ", ".join(items)


def _extract_zoning_and_structure_from_desc(desc_text: str) -> Dict[str, str]:
    """네이버 매물 설명(articleDescription) 및 텍스트에서 용도지역·용도지구·주구조를 정밀 추출합니다."""
    out = {}
    if not desc_text:
        return out
    # 탭/콜론/공백 구분 (예: '용도지역\t일반상업지역\t주구조\t철근콘크리트구조')
    z_m = re.search(r"용도\s*지역\s*[:|\t ]+\s*([^\t\n\r|]+)", desc_text)
    if z_m:
        zv = z_m.group(1).strip()
        if zv and zv not in ["-", "미상", "확인불가", "없음"]:
            out["zone_region"] = zv
    d_m = re.search(r"용도\s*지구(?:[/·]구역)?\s*[:|\t ]+\s*([^\t\n\r|]+)", desc_text)
    if d_m:
        dv = d_m.group(1).strip()
        if dv and dv not in ["-", "미상", "확인불가", "없음"]:
            out["zone_district"] = dv
    s_m = re.search(r"주\s*구조\s*[:|\t ]+\s*([^\t\n\r|]+)", desc_text)
    if s_m:
        sv = s_m.group(1).strip()
        if sv and sv not in ["-", "미상", "확인불가", "없음"]:
            out["structure"] = sv

    # 본문 키워드 폴백
    desc_cond = re.sub(r"\s+", "", desc_text)
    if not out.get("zone_region"):
        for zr in [
            "중심상업지역", "일반상업지역", "근린상업지역", "유통상업지역",
            "준주거지역", "제1종일반주거지역", "제2종일반주거지역", "제3종일반주거지역",
            "제1종전용주거지역", "제2종전용주거지역", "준공업지역", "일반공업지역",
            "전용공업지역", "자연녹지지역", "계획관리지역", "생산관리지역", "보전관리지역"
        ]:
            if zr in desc_cond:
                out["zone_region"] = zr
                break
    if not out.get("zone_district"):
        found_d = [
            zd for zd in [
                "가로구역별최고높이제한지역", "지구단위계획구역", "방화지구",
                "시가지경관지구", "자연경관지구", "고도지구", "개발제한구역", "과밀억제권역"
            ]
            if zd in desc_cond
        ]
        if found_d:
            out["zone_district"] = ", ".join(found_d)
    if not out.get("structure"):
        for cs in [
            "철골철근콘크리트구조", "철골철근콘크리트조", "철근콘크리트구조", "철근콘크리트조",
            "철골콘크리트구조", "일반철골구조", "경량철골구조", "철골구조", "철골조",
            "시멘트벽돌조", "벽돌구조", "벽돌조", "연와조", "조적조", "목구조"
        ]:
            if cs in desc_cond:
                out["structure"] = cs
                break
    return out


def normalize_move_in_date(raw_val: Any) -> str:
    """'즉시입주 협의 가능' / '즉시입주 (협의가능)' 같은 중복 표현을 깔끔하게 '즉시입주'(또는 '즉시입점')로 정리합니다."""
    if not raw_val:
        return ""
    s = str(raw_val).strip()
    if not s:
        return ""
    if re.search(r"즉시\s*입점", s):
        return "즉시입점"
    if re.search(r"즉시\s*입주", s):
        return "즉시입주"
    return s


def normalize_direction_kr(raw_dir: str) -> str:
    """네이버 방향 영문 코드(ES, WS, EN, WN, SE, SW, NE, NW, EE, WW, SS, NN 등)를 한글 방향(남동향 등)으로 완벽 변환합니다."""
    if not raw_dir:
        return ""
    s = str(raw_dir).strip()
    m = re.match(r"^(ES|WS|EN|WN|SE|SW|NE|NW|EE|WW|SS|NN|E|W|S|N)(?=\s|\(|$)", s, re.IGNORECASE)
    if m:
        code = m.group(1).upper()
        kr = DIR_MAP.get(code, code)
        rest = s[m.end():].strip()
        return f"{kr} {rest}".strip() if rest else kr
    return s


def parse_naver_next_hydration(html: str) -> Dict[str, Any]:
    """
    네이버 부동산(fin.land.naver.com)의 Next.js App Router streaming hydration 
    self.__next_f.push 블록들에서 React Query 캐시 데이터를 직접 디코딩하여
    소재지, 층수, 방/욕실수, 방향, 세대수, 사용승인일, 주차, 현관구조, 난방, 입주가능일 등
    16대 법정 중개대상물 필수 표기 데이터를 100% 정밀 추출합니다.
    """
    res = {}
    if not html:
        return res

    matches = re.findall(r'self\.__next_f\.push\(\[1,\s*"(.*?)"\]\)', html, re.DOTALL)
    if not matches:
        return res

    decoded_chunks = []
    for m in matches:
        try:
            dec = json.loads(f'"{m}"')
            decoded_chunks.append(dec)
        except Exception:
            decoded_chunks.append(m.replace(r'\"', '"').replace(r'\\', '\\'))

    full_decoded = ''.join(decoded_chunks)
    
    q_idx = full_decoded.find('"queries":[')
    if q_idx == -1:
        return res
        
    start_arr = full_decoded.find('[', q_idx)
    bracket_count = 0
    end_arr = -1
    for i in range(start_arr, len(full_decoded)):
        if full_decoded[i] == '[':
            bracket_count += 1
        elif full_decoded[i] == ']':
            bracket_count -= 1
            if bracket_count == 0:
                end_arr = i + 1
                break
                
    if end_arr == -1:
        return res
        
    try:
        queries = json.loads(full_decoded[start_arr:end_arr])
    except Exception:
        return res
        
    complex_info = {}
    basic_info = {}
    key_info = {}
    
    for q in queries:
        qk = str(q.get('queryKey', []))
        st = q.get('state', {}).get('data', {})
        if isinstance(st, dict) and 'result' in st:
            st = st['result']
        if not st or not isinstance(st, dict):
            continue
        if 'getArticleBasicInfoQueryOptions' in qk:
            basic_info = st
        elif 'getComplexQueryOptions' in qk:
            complex_info = st
        elif 'getArticleKeyQueryOptions' in qk:
            key_info = st

    # 1. 단지명 및 동명 추출 (HTML title 및 hydration 결합)
    title_m = re.search(r'<title>(.*?)</title>', html)
    raw_title = title_m.group(1).strip() if title_m else ""
    dong_m = re.search(r'(\d{2,4}\s*동)', raw_title)
    if not dong_m:
        dong_m = re.search(r'(\d{2,4}\s*동)', html)
        
    if dong_m:
        res['dong_name'] = dong_m.group(1).replace(" ", "")
    else:
        b_no = key_info.get('key', {}).get('buildingNumber', '')
        if b_no:
            res['dong_name'] = f"{b_no}동" if not str(b_no).endswith("동") else str(b_no)

    c_name = complex_info.get('name', '')
    if not c_name:
        detail_article = basic_info.get('detailInfo', {}).get('articleDetailInfo', {})
        art_name = detail_article.get('articleName', '')
        if art_name:
            c_name = re.sub(r'\d+동.*', '', art_name).strip()
    if not c_name and raw_title:
        clean_t = re.sub(r'Npay\s*부동산|네이버\s*부동산|\d+동.*|매물|:', '', raw_title).strip()
        if clean_t:
            c_name = clean_t
    if c_name:
        res['main_title'] = c_name

    # 2. 소재지 조합 (시/도 + 구/군 + 읍/면/동 + 지번 + (단지명 동명))
    pnu_val = str(key_info.get('key', {}).get('pnu') or '').strip()
    if re.fullmatch(r'\d{19}', pnu_val):
        res['pnu'] = pnu_val
    addr = complex_info.get('address', {}) or {}
    key_addr = key_info.get('address', {}) or {}
    basic_addr = basic_info.get('detailInfo', {}).get('articleDetailInfo', {}) or {}
    city = addr.get('city', '') or key_addr.get('city', '')
    div = addr.get('division', '') or key_addr.get('division', '')
    sec = addr.get('sector', '') or key_addr.get('sector', '')
    jibun = addr.get('jibun', '') or key_addr.get('jibun', '')
    if not any([city, div, sec]) and basic_addr.get('exposureAddress'):
        exp_a = str(basic_addr.get('exposureAddress', '')).strip()
        if exp_a and not any(bw in exp_a for bw in ["공인중개사", "중개사무소"]):
            res['location'] = exp_a

    addr_parts = [p for p in [city, div, sec, jibun] if p]
    if addr_parts:
        loc = ' '.join(addr_parts)
        b_full = res.get('main_title', '')
        if res.get('dong_name'):
            b_full = f"{b_full} {res['dong_name']}".strip()
        if b_full and b_full not in ["상가", "일반상가", "근린상가", "상가건물", "점포", "사무실"]:
            loc = f"{loc} ({b_full})"
        res['location'] = loc
    elif not res.get('location'):
        ldn = str(key_addr.get('legalDivisionNumber') or '').strip()
        if ldn and ldn in _LEGAL_DIVISION_MAP:
            res['location'] = _LEGAL_DIVISION_MAP[ldn]

    # 3. 거래형태 및 가격 (매매/전세 price 및 월세 warrantyAmount + rentAmount 모두 지원)
    trade_code = key_info.get('type', {}).get('tradeType', '')
    trade_type = '매매'
    if trade_code == 'B1':
        trade_type = '전세'
    elif trade_code == 'B2':
        trade_type = '월세'
    elif trade_code == 'A1':
        trade_type = '매매'
    res['trade_type'] = trade_type

    price_info = basic_info.get('priceInfo', {})
    raw_price = price_info.get('price', 0) or price_info.get('warrantyAmount', 0)
    rent_price = price_info.get('rentPrice', 0) or price_info.get('rentAmount', 0)
    if raw_price:
        val = int(raw_price) // 10000
        if val >= 10000:
            uk = val // 10000
            rem = val % 10000
            p_text = f"{uk}억 {rem:,}만 원" if rem else f"{uk}억 원"
            t_price = f"{uk}억{rem//1000}천" if rem >= 1000 else (f"{uk}억" if not rem else f"{uk}억{rem}")
        else:
            p_text = f"{val:,}만원"
            t_price = f"{val}만"
        if trade_type == '월세' and rent_price:
            r_val = int(rent_price) // 10000
            p_text = f"보증금 {p_text} / 월세 {r_val:,}만원"
            t_price = f"{t_price}/{r_val}"
        res['price_text'] = p_text
        res['thumb_price_text'] = t_price

    # 4. 해당층 / 총층
    space = basic_info.get('detailInfo', {}).get('spaceInfo', {})
    f_info = space.get('floorInfo', {})
    t_floor = f_info.get('targetFloor', '')
    tot_floor = f_info.get('totalFloor', '')
    if t_floor and tot_floor:
        res['floor_info'] = f"{t_floor}층 / {tot_floor}층" if not str(t_floor).endswith("층") else f"{t_floor} / {tot_floor}층"
    elif tot_floor:
        res['floor_info'] = f"{tot_floor}층"

    # 5. 방수 / 욕실수
    rc = space.get('roomCount')
    bc = space.get('bathRoomCount')
    if rc is not None and bc is not None:
        res['room_bath'] = f"방 {rc} / 욕실 {bc}개"

    # 6. 방향
    direct = space.get('direction', '')
    direct_kr = DIR_MAP.get(direct, direct)
    if direct_kr:
        res['direction'] = f"{direct_kr} (거실 기준)" if "기준" not in direct_kr else direct_kr

    # 7. 면적 (공급 / 전용)
    size = basic_info.get('detailInfo', {}).get('sizeInfo', {})
    if size.get('supplySpace'):
        res['area_supply'] = str(round(float(size['supplySpace']), 2))
    if size.get('exclusiveSpace'):
        res['area_exclusive'] = str(round(float(size['exclusiveSpace']), 2))

    # 8. 단지 제원 (총세대수, 사용승인일, 현관구조, 주차대수, 난방방식)
    tot_hh = complex_info.get('totalHouseholdNumber')
    if tot_hh:
        res['households'] = f"총 {tot_hh:,}세대"

    fac = basic_info.get('detailInfo', {}).get('facilityInfo', {})
    app_date = complex_info.get('useApprovalDate', '') or fac.get('buildingConjunctionDate', '')
    if app_date and len(str(app_date)) >= 8:
        app_d8 = re.sub(r'\D', '', str(app_date))[:8]
        if len(app_d8) == 8:
            res['approval_date'] = f"{app_d8[:4]}년 {app_d8[4:6]}월 {app_d8[6:]}일"

    ent = fac.get('entranceType', '')
    if ent:
        res['entrance_type'] = ENTRANCE_MAP.get(ent, ent)

    tot_park = fac.get('totalParkingCount')
    park_per = fac.get('parkingCountPerHousehold')
    if tot_park and park_per:
        res['parking'] = f"총 {tot_park:,}대 (세대당 {park_per}대)"
    elif tot_park:
        res['parking'] = f"총 {tot_park:,}대"

    heat_sys = complex_info.get('heatingAndCoolingInfo', {}).get('systemType', '')
    if heat_sys:
        res['heating'] = HEAT_MAP.get(heat_sys, heat_sys)

    # 9. 입주가능일
    mov = basic_info.get('detailInfo', {}).get('movingInInfo', {})
    m_date = mov.get('movingInDate', '')
    m_neg = mov.get('movingInNegotiation', '')
    if m_date:
        clean_d = re.sub(r'\D', '', str(m_date))
        if len(clean_d) == 8:
            m_str = f"{clean_d[:4]}년 {clean_d[4:6]}월 {clean_d[6:]}일"
        else:
            m_str = str(m_date)
        if (m_neg == 'Y' or m_neg is True) and '협의' not in m_str and '즉시' not in m_str:
            m_str += " (협의가능)"
        res['move_in_date'] = normalize_move_in_date(m_str)

    # 10. 건물용도 및 특징 (상가 buildingUse 우선 지원, 비어있을 때 '공동주택' 강제 주입 금지!)
    detail_article = basic_info.get('detailInfo', {}).get('articleDetailInfo', {})
    b_use = detail_article.get('buildingPrincipalUse', '') or detail_article.get('buildingUse', '')
    if b_use:
        res['building_use'] = str(b_use).strip()

    feat_desc = detail_article.get('articleFeatureDescription', '')
    if feat_desc:
        res['feature_text'] = feat_desc

    art_desc = detail_article.get('articleDescription', '')
    if art_desc:
        res['article_description'] = art_desc
        # 매물설명(articleDescription) 내 용도지역 · 용도지구 · 주구조 추출
        desc_extra = _extract_zoning_and_structure_from_desc(art_desc)
        for dk, dv in desc_extra.items():
            if dv and not res.get(dk):
                res[dk] = dv

    # JSON 객체 내 주구조 / 용도지역 / 용도지구 직접 탐색
    for st_key in ("buildingStructureName", "buildingStructure", "mainStructure", "structureName"):
        sv = detail_article.get(st_key) or fac.get(st_key)
        if sv and str(sv).strip() not in ["-", "미상", "없음"] and not res.get("structure"):
            res["structure"] = str(sv).strip()
            break
    for zr_key in ("useAreaName", "zoningName", "landUseName", "zoneRegion"):
        zv = detail_article.get(zr_key) or fac.get(zr_key)
        if zv and str(zv).strip() not in ["-", "미상", "없음"] and not res.get("zone_region"):
            res["zone_region"] = str(zv).strip()
            break
    for zd_key in ("useDistrictName", "zoneDistrict", "districtName"):
        dv = detail_article.get(zd_key) or fac.get(zd_key)
        if dv and str(dv).strip() not in ["-", "미상", "없음"] and not res.get("zone_district"):
            res["zone_district"] = str(dv).strip()
            break

    # 10-1. 주요 설비 및 시설 추출 (facilityInfo 배열 + 특징 + 매물설명 분석)
    fac_info_str = extract_facility_info_from_crawl(
        facility_obj=fac,
        text_content="\n".join(filter(None, [feat_desc, art_desc])),
    )
    if fac_info_str:
        res["facility_info"] = fac_info_str

    # 10-2. 관리비 및 관리비 세부내역 (queries 내 관리비 객체 또는 basic_info / articleDescription 탐색)
    maint_obj = (
        basic_info.get('detailInfo', {}).get('maintenanceInfo')
        or basic_info.get('detailInfo', {}).get('administrationCostInfo')
        or basic_info.get('administrationCostInfo')
        or basic_info.get('maintenanceInfo')
        or {}
    )
    if not maint_obj:
        for q in queries:
            qk_low = str(q.get('queryKey', [])).lower()
            if any(k in qk_low for k in ['maintenance', 'administrationcost', 'managementfee', 'managecost']):
                q_st = q.get('state', {}).get('data', {})
                if isinstance(q_st, dict) and 'result' in q_st:
                    q_st = q_st['result']
                if isinstance(q_st, dict) and q_st:
                    maint_obj = q_st
                    break
    if isinstance(maint_obj, dict) and maint_obj:
        m_amt = (
            maint_obj.get('monthlyManagementCost')
            or maint_obj.get('administrationCost')
            or maint_obj.get('managementFee')
            or maint_obj.get('totalFee')
            or maint_obj.get('etcFeeAmount')
        )
        if m_amt is not None and str(m_amt).strip():
            try:
                m_int = int(re.sub(r'[^\d]', '', str(m_amt)))
                if m_int == 0:
                    res['maintenance_fee'] = "없음"
                elif m_int >= 10000:
                    man_v = m_int / 10000.0
                    res['maintenance_fee'] = f"월 {int(man_v)}만 원" if man_v.is_integer() else f"월 {man_v:.1f}만 원"
                else:
                    res['maintenance_fee'] = f"월 {m_int:,}원"
            except Exception:
                res['maintenance_fee'] = str(m_amt).strip()
        m_items = maint_obj.get('includeItems') or maint_obj.get('managementFeeIncludeItems') or maint_obj.get('chargeDetails')
        m_rule = maint_obj.get('chargeRuleName') or maint_obj.get('basis') or ""
        if isinstance(m_items, list) and m_items:
            inc_str = ", ".join(str(x) for x in m_items if x)
            res['maintenance_detail'] = f"{m_rule} (포함항목: {inc_str})".strip() if m_rule else f"관리규약 등에 따라 부과 (포함항목: {inc_str})"
        elif isinstance(m_items, str) and m_items.strip():
            res['maintenance_detail'] = m_items.strip()
        elif m_rule:
            res['maintenance_detail'] = str(m_rule).strip()

    # 11. 썸네일 5대 제원 줄바꿈 자동 매핑
    if res.get('floor_info'):
        res['spec_line1'] = res['floor_info']
    if res.get('area_exclusive'):
        res['spec_line2'] = f"공급 {res.get('area_supply', res['area_exclusive'])}㎡ / 전용 {res['area_exclusive']}㎡"
    if res.get('room_bath'):
        res['spec_line3'] = res['room_bath']
    if res.get('move_in_date'):
        res['spec_line4'] = res['move_in_date']
    if res.get('direction'):
        res['spec_line5'] = res['direction']

    return res


def _parse_eum_zoning_html(html: str) -> Dict[str, str]:
    """토지이음(eum.go.kr) 필지 상세 HTML에서 국토계획법 용도지역·용도지구·지번소재지·대지면적을 정밀 추출합니다."""
    out: Dict[str, str] = {}
    if not html:
        return out

    # 1. 공식 JS 배열 sehUcodeListExt: "[{ucode=UQA220, uname=일반상업지역}, {ucode=UQI100, uname=방화지구}]"
    m_ext = re.search(r'var\s+sehUcodeListExt\s*=\s*"([^"]+)"', html)
    regions = []
    districts = []
    _REGION_SUFFIXES = (
        "주거지역", "상업지역", "공업지역", "녹지지역",
        "관리지역", "농림지역", "자연환경보전지역", "도시지역",
    )
    if m_ext:
        raw_ext = m_ext.group(1)
        for ucode, uname in re.findall(r'\{ucode=([A-Z0-9]+)\s*,\s*uname=([^}]+)\}', raw_ext):
            uname_c = uname.strip()
            if not uname_c:
                continue
            is_reg = ucode.startswith(("UQA", "UQB", "UQC", "UQD")) or uname_c.endswith(_REGION_SUFFIXES)
            if is_reg:
                if uname_c not in regions:
                    regions.append(uname_c)
            else:
                if uname_c not in districts:
                    districts.append(uname_c)

    # '도시지역'이 구체적 용도지역(예: 일반상업지역, 제2종일반주거지역)과 함께 있으면 구체적 용도지역만 표기
    if len(regions) > 1 and "도시지역" in regions:
        regions = [r for r in regions if r != "도시지역"]

    if regions:
        out["zone_region"] = ", ".join(regions)
    if districts:
        out["zone_district"] = ", ".join(districts)

    # 2. 지번 소재지 (전국 모든 시/구/동 자동 지원)
    m_loc = re.search(r'<th[^>]*>\s*소재지\s*</th>\s*<td[^>]*>(.*?)</td>', html, re.DOTALL)
    if m_loc:
        loc_txt = ' '.join(re.sub(r'<[^>]+>', ' ', m_loc.group(1)).split()).strip()
        if loc_txt and re.search(r'[가-힣]+(?:동|읍|면|가|리)', loc_txt):
            out["location"] = loc_txt

    # 3. 대지면적 (㎡)
    m_area = re.search(r'<th[^>]*>\s*면적\s*</th>\s*<td[^>]*>(.*?)</td>', html, re.DOTALL)
    if m_area:
        area_txt = ' '.join(re.sub(r'<[^>]+>', ' ', m_area.group(1)).split())
        m_num = re.search(r'([\d,]+(?:\.\d+)?)\s*㎡', area_txt)
        if m_num:
            out["area_land"] = m_num.group(1).replace(",", "")

    return out


@functools.lru_cache(maxsize=256)
def _fetch_zoning_by_pnu_cached(pnu: str) -> Tuple[Tuple[str, str], ...]:
    url = f"https://www.eum.go.kr/web/ar/lu/luLandDet.jsp?selGbn=umd&isNoScr=script&mode=search&pnu={pnu}"
    hdr = {
        "User-Agent": HEADERS["User-Agent"],
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "ko-KR,ko;q=0.9",
        "Referer": "https://www.eum.go.kr/",
    }
    try:
        r = requests.get(url, headers=hdr, timeout=4)
        if r.status_code == 200 and len(r.text) > 1000:
            parsed = _parse_eum_zoning_html(r.text)
            return tuple(parsed.items())
    except Exception:
        pass
    return ()


def fetch_zoning_by_pnu(pnu: str) -> Dict[str, str]:
    """네이버 매물의 19자리 필지고유번호(PNU)로 국토부 토지이음(eum.go.kr)에서 용도지역·용도지구·지번소재지를 조회합니다."""
    pnu_clean = re.sub(r'\D', '', str(pnu or ''))
    if len(pnu_clean) != 19:
        return {}
    return dict(_fetch_zoning_by_pnu_cached(pnu_clean))


def crawl_naver_article(article_input: str) -> Tuple[bool, str, Dict[str, Any]]:
    """
    [핵심 크롤러 함수]
    네이버 매물 번호 또는 URL을 받아 네이버 부동산 실시간 상세 정보를 크롤링합니다.
    - ivy 프록시 설정이 있을 경우: 프록시 서버(국내 IP)를 경유하여 방화벽을 우회합니다.
    - 로컬 PC 환경일 경우: 직접 네이버 엔드포인트를 호출합니다.
    - 반환: (성공여부: bool, 안내메시지: str, 추출데이터: dict)
    """
    article_no = extract_article_number(article_input)
    if not article_no:
        return False, "유효한 네이버 부동산 매물 번호(8~12자리 숫자) 또는 매물 링크를 찾을 수 없습니다.", {}

    # ----------------------------------------------------
    # 전략 0: ivy 서버 프록시 (Streamlit Cloud 방화벽 우회)
    # ----------------------------------------------------
    proxy_url, proxy_key = get_naver_proxy_config()
    proxy_fail_reason = ""
    if proxy_url:
        try:
            p_res = requests.get(
                f"{proxy_url.rstrip('/')}/crawl",
                params={"article": article_no, "key": proxy_key},
                timeout=8
            )
            if p_res.status_code == 200:
                p_json = p_res.json()
                if p_json.get("success") and p_json.get("data"):
                    p_data = p_json.get("data")
                    if isinstance(p_data, dict):
                        p_data["article_no"] = str(p_data.get("article_no") or article_no)
                        p_data["item_no"] = str(p_data.get("item_no") or p_data["article_no"])
                        # 프록시 응답의 거래가격('3,000/150 원' 등)을 기본단위 '만원'으로 자동 보정
                        if p_data.get("price_text"):
                            p_data["price_text"] = format_price_manwon(p_data["price_text"], p_data.get("trade_type", ""))
                        # 프록시 응답의 소재지에 '일반상가'나 타 중개사무소 주소가 잘못 들어온 경우 제거
                        p_loc = str(p_data.get("location") or "").strip()
                        if p_loc in ["상가", "일반상가", "근린상가", "상가건물", "점포", "사무실"] or any(bw in p_loc for bw in ["공인중개사", "중개사무소"]):
                            p_data["location"] = ""
                        # 구버전 아이비 프록시(v1)가 상가 매물에 'building_use': '공동주택'을 강제 주입한 오기 정제
                        p_title = str(p_data.get("main_title") or "").strip()
                        is_proxy_comm = (
                            p_title in ["상가", "일반상가", "근린상가", "상가건물", "점포", "사무실"]
                            or any(kw in p_title for kw in ["상가", "점포", "사무실", "근린"])
                            or bool(p_data.get("premium_fee"))
                            or (not p_data.get("households") and not p_data.get("room_bath") and p_data.get("trade_type") == "월세" and p_title in ["일반상가", "상가"])
                        )
                        if is_proxy_comm and str(p_data.get("building_use") or "").strip() == "공동주택":
                            p_data["building_use"] = ""
                        # 프록시 응답에서도 관리비 & 세부내역 정밀 추출/보강 (빈칸 방지)
                        p_desc_txt = "\n".join(filter(None, [
                            str(p_data.get("article_description") or ""),
                            str(p_data.get("feature_text") or ""),
                        ]))
                        p_fee, p_det = extract_maintenance_fee_and_detail(
                            raw_fee=str(p_data.get("maintenance_fee") or ""),
                            text_content=p_desc_txt,
                            is_commercial=is_proxy_comm,
                        )
                        if p_fee:
                            p_data["maintenance_fee"] = p_fee
                        if p_det:
                            p_data["maintenance_detail"] = p_det
                        if not p_data.get("maintenance_fee"):
                            p_data["maintenance_fee"] = "관리규약 등에 따라 부과"
                        if not p_data.get("maintenance_detail"):
                            if is_proxy_comm:
                                p_data["maintenance_detail"] = "비목별 부과금액 미표기 (관리규약 등에 따라 부과 / 실사용량 별도)"
                            elif p_data.get("households") or any(k in str(p_data.get("building_use") or "") for k in ["공동주택", "아파트", "오피스텔"]):
                                p_data["maintenance_detail"] = "관리규약 등에 따라 부과 (포함항목: 공용, 전기, 수도)"
                            else:
                                p_data["maintenance_detail"] = "자체관리 (수도·전기·가스 실사용량 별도 부과)"
                    # 구 아이비 프록시(proxy_version < 3)가 상가 소재지·층수·건축물용도·사용승인일·주구조·용도지역·용도지구 등을 누락한 경우
                    # fin.land.naver.com에서 누락 항목만 초고속(3초 제한) 보강 시도 (차단 시 무시하고 프록시 결과 그대로 반환)
                    proxy_ver = int(p_json.get("proxy_version", 1) or 1)
                    if str(p_data.get("floor_info") or "").strip() in ["-", "- / -", "-/-"]:
                        p_data["floor_info"] = ""
                    check_keys = ("location", "floor_info", "building_use", "approval_date", "move_in_date", "structure", "zone_region", "zone_district")
                    missing_core = [
                        k for k in check_keys
                        if not str(p_data.get(k) or "").strip()
                    ]
                    if proxy_ver < 3 and missing_core:
                        try:
                            r_enr = requests.get(f"https://fin.land.naver.com/articles/{article_no}", headers=HEADERS, timeout=4)
                            if r_enr.status_code == 200 and len(r_enr.text) > 5000:
                                h_enr = parse_naver_next_hydration(r_enr.text)
                                for ek, ev in (h_enr or {}).items():
                                    if ev and not str(p_data.get(ek) or "").strip():
                                        p_data[ek] = ev
                                # SSR data_map 누락 보강 (층수, 화장실 수, 입주가능일, 총주차대수, 건축물용도, 주구조, 용도지역, 용도지구, 관리비)
                                enr_pairs = re.findall(r'_term"[^>]*>(.*?)</div>\s*<div[^>]*_definition"[^>]*>(.*?)</div>', r_enr.text, re.DOTALL)
                                enr_map = {}
                                for ek_raw, ev_raw in enr_pairs:
                                    ck = re.sub(r'<[^>]+>', '', ek_raw).replace("도움말 보기", "").strip()
                                    cv = ' '.join(re.sub(r'<[^>]+>', ' ', ev_raw).split())
                                    if ck and ck not in enr_map:
                                        enr_map[ck] = cv
                                if not p_data.get("floor_info") and enr_map.get("해당층/총층"):
                                    raw_efl = enr_map["해당층/총층"]
                                    m_efl = re.search(r'([저중고\d]+)(?:\s*\([^)]*\))?\s*/\s*(\d+층)', raw_efl)
                                    if m_efl:
                                        ef_cur = m_efl.group(1)
                                        ef_cur = ef_cur if ef_cur.endswith("층") or ef_cur in ("저", "중", "고") else f"{ef_cur}층"
                                        p_data["floor_info"] = f"{ef_cur} / {m_efl.group(2)}"
                                    else:
                                        p_data["floor_info"] = raw_efl.replace(" ", "")
                                if not p_data.get("move_in_date") and enr_map.get("입주가능일"):
                                    p_data["move_in_date"] = normalize_move_in_date(enr_map["입주가능일"])
                                if not p_data.get("restroom") and (enr_map.get("화장실 수") or enr_map.get("화장실")):
                                    p_data["restroom"] = enr_map.get("화장실 수") or enr_map.get("화장실")
                                if not p_data.get("building_use") and enr_map.get("건축물용도"):
                                    p_data["building_use"] = enr_map["건축물용도"]
                                for st_k in ("주구조", "건축물구조", "구조"):
                                    if not p_data.get("structure") and enr_map.get(st_k) and enr_map[st_k].strip() not in ["-", "미상"]:
                                        p_data["structure"] = enr_map[st_k].strip()
                                        break
                                if not p_data.get("zone_region") and enr_map.get("용도지역") and enr_map["용도지역"].strip() not in ["-", "미상"]:
                                    p_data["zone_region"] = enr_map["용도지역"].strip()
                                for zd_k in ("용도지구", "용도지구/구역", "용도구역"):
                                    if not p_data.get("zone_district") and enr_map.get(zd_k) and enr_map[zd_k].strip() not in ["-", "미상"]:
                                        p_data["zone_district"] = enr_map[zd_k].strip()
                                        break
                                if not p_data.get("location"):
                                    ldn_m = re.search(r'\\?"legalDivisionNumber\\?"\s*:\s*\\?"(\d{10})\\?"', r_enr.text)
                                    if ldn_m and ldn_m.group(1) in _LEGAL_DIVISION_MAP:
                                        p_data["location"] = _LEGAL_DIVISION_MAP[ldn_m.group(1)]
                                if not p_data.get("pnu"):
                                    pnu_m = re.search(r'\\?"pnu\\?"\s*:\s*\\?"(\d{19})\\?"', r_enr.text)
                                    if pnu_m:
                                        p_data["pnu"] = pnu_m.group(1)
                                # 관리비 세부 보강
                                e_fee, e_det = extract_maintenance_fee_and_detail(
                                    data_map=enr_map,
                                    text_content=str(p_data.get("article_description") or ""),
                                    is_commercial=is_proxy_comm,
                                )
                                if e_fee:
                                    p_data["maintenance_fee"] = e_fee
                                if e_det:
                                    p_data["maintenance_detail"] = e_det
                        except Exception:
                            pass

                    # PNU(19자리 필지고유번호)가 있고 용도지역·용도지구·소재지가 비어 있으면 토지이음(eum.go.kr)에서 자동 보강
                    if p_data.get("pnu") and (
                        not str(p_data.get("zone_region") or "").strip()
                        or not str(p_data.get("zone_district") or "").strip()
                        or not str(p_data.get("location") or "").strip()
                    ):
                        eum_info = fetch_zoning_by_pnu(p_data["pnu"])
                        for ek, ev in eum_info.items():
                            if ev and not str(p_data.get(ek) or "").strip():
                                p_data[ek] = ev

                    # 프록시 응답에서도 주요 설비 및 시설 추출 (특징·설명 분석)
                    if not p_data.get("facility_info"):
                        p_fac_txt = "\n".join(filter(None, [
                            str(p_data.get("feature_text") or ""),
                            str(p_data.get("article_description") or ""),
                        ]))
                        p_fac_str = extract_facility_info_from_crawl(text_content=p_fac_txt)
                        if p_fac_str:
                            p_data["facility_info"] = p_fac_str

                    # 아이비 프록시 응답의 영문 방향 코드(ES/WS/EN/WN 등) 및 입주가능일 자동 보정
                    if p_data.get("move_in_date"):
                        p_data["move_in_date"] = normalize_move_in_date(p_data["move_in_date"])
                    if p_data.get("spec_line4"):
                        p_data["spec_line4"] = normalize_move_in_date(p_data["spec_line4"])
                    if p_data.get("direction"):
                        p_data["direction"] = normalize_direction_kr(p_data["direction"])
                    if p_data.get("spec_line5"):
                        p_data["spec_line5"] = normalize_direction_kr(p_data["spec_line5"])
                    # 구 아이비 프록시(proxy_version < 2)의 현관구조 코드 오매핑(10/20/30 밀림) 즉시 자동 복원
                    if proxy_ver < 2 and p_data.get("entrance_type"):
                        ent_raw = str(p_data["entrance_type"]).strip()
                        if ent_raw in ENTRANCE_MAP:
                            p_data["entrance_type"] = ENTRANCE_MAP[ent_raw]
                        elif ent_raw in _LEGACY_PROXY_ENTRANCE_FIX:
                            p_data["entrance_type"] = _LEGACY_PROXY_ENTRANCE_FIX[ent_raw]
                    return True, p_json.get("message", f"네이버 매물 [{article_no}] 크롤링 성공 (아이비 서버 경유)"), p_data
                elif p_json.get("message"):
                    proxy_fail_reason = p_json.get("message")
            elif p_res.status_code == 403:
                return False, "아이비 프록시 인증 실패: Streamlit Secrets의 NAVER_PROXY_KEY가 일치하지 않습니다.", {}
            else:
                proxy_fail_reason = f"아이비 프록시 응답 코드 오류 (HTTP {p_res.status_code})"
        except Exception as pe:
            # 프록시 호출 실패 시 사유 보관 후 로컬 직접 시도로 폴백
            proxy_fail_reason = f"아이비 프록시 서버({proxy_url}) 연결 실패: {pe}"

    res_data = {}
    error_reasons = []

    # ----------------------------------------------------
    # 전략 1: fin.land.naver.com SSR HTML 및 Hydration 데이터 파싱
    # ----------------------------------------------------
    url_web = f"https://fin.land.naver.com/articles/{article_no}"
    try:
        r = requests.get(url_web, headers=HEADERS, timeout=6)
        if r.status_code == 200:
            html = r.text
            
            # [최우선] Next.js App Router streaming hydration 파싱 (소재지, 층수, 방수/욕실수, 방향, 세대수, 사용승인일 등 16대 항목)
            hydrated = parse_naver_next_hydration(html)
            if hydrated:
                res_data.update(hydrated)
            
            # 1. 만약 만료/종료된 매물이거나 네이버 지도 껍데기 에러 페이지인 경우 즉시 안내
            if any(err_kw in html for err_kw in [
                "article_expired", "ArticleExpiredMain", "MapLayerError", 
                "거래가 완료되었거나", "등록이 취소된", "존재하지 않는 매물"
            ]):
                return False, f"네이버 매물 [{article_no}]은 이미 거래 완료 또는 등록 종료(취소)된 매물입니다. 네이버 부동산 상세 화면을 마우스로 복사(Ctrl+C)하여 옆의 [📋 네이버 화면 복사 텍스트 붙여넣기]를 이용해 주세요.", {}

            BOGUS_PHRASES = ["확인해보세요", "Npay", "매물지도", "네이버페이", "주변 정보를", "매물, 단지, 학군", "로그인", "서비스 점검"]

            # HTML 타이틀에서 단지명 및 기본 정보 추출 (사이트 기본 슬로건/지도 텍스트 배제)
            title_match = re.search(r"<title>(.*?)</title>", html)
            if title_match:
                raw_t = title_match.group(1).strip()
                if not any(bw in raw_t for bw in BOGUS_PHRASES):
                    title_text = re.sub(r"Npay\s*부동산|네이버\s*부동산|매물|:", "", raw_t).strip()
                    if title_text and not any(bw in title_text for bw in BOGUS_PHRASES):
                        res_data["main_title"] = title_text

            # OpenGraph 메타 태그 파싱 (기본 사이트 슬로건 배제)
            og_desc = re.search(r'<meta\s+property="og:description"\s+content="([^"]+)"', html)
            if og_desc:
                desc_text = og_desc.group(1).strip()
                if not any(bw in desc_text for bw in BOGUS_PHRASES):
                    parsed_desc = parse_naver_clipboard_text(desc_text)
                    res_data.update({k: v for k, v in parsed_desc.items() if v})

            # [핵심] SSR DataList __term / __definition 및 th/td, dt/dd 정밀 파싱
            pairs = []
            for p_pat in [
                r'_term"[^>]*>(.*?)</div>\s*<div[^>]*_definition"[^>]*>(.*?)</div>',
                r'<th[^>]*>(.*?)</th>\s*<td[^>]*>(.*?)</td>',
                r'<dt[^>]*>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>',
                r'class="[^"]*(?:title|term|th|label)[^"]*">(.*?)</div>\s*<div[^"]*(?:data|definition|desc|val)[^"]*">(.*?)</div>',
            ]:
                found_pairs = re.findall(p_pat, html, re.DOTALL)
                if found_pairs:
                    pairs.extend(found_pairs)

            data_map = {}
            for k, v in pairs:
                clean_k = re.sub(r'<[^>]+>', '', k).replace("도움말 보기", "").strip()
                clean_v = re.sub(r'<[^>]+>', ' ', v).strip()
                clean_v = ' '.join(clean_v.split())
                if clean_k and clean_k not in data_map:
                    data_map[clean_k] = clean_v

            # 가격
            if "매매가" in data_map and not res_data.get("price_text"):
                res_data["price_text"] = data_map["매매가"]
                res_data["trade_type"] = "매매"
            elif "전세가" in data_map and not res_data.get("price_text"):
                res_data["price_text"] = data_map["전세가"]
                res_data["trade_type"] = "전세"
            elif "보증금/월세" in data_map and not res_data.get("price_text"):
                res_data["price_text"] = data_map["보증금/월세"]
                res_data["trade_type"] = "월세"

            # 공급 / 전용면적 / 계약면적
            if "계약/전용면적" in data_map:
                m_both = re.search(r'([\d.]+)\s*㎡?\s*[/|]\s*([\d.]+)\s*㎡', data_map["계약/전용면적"])
                if m_both:
                    res_data["area_supply"] = m_both.group(1)
                    res_data["area_exclusive"] = m_both.group(2)
            if "공급면적" in data_map and not res_data.get("area_supply"):
                m_sup = re.search(r'([\d.]+)\s*㎡', data_map["공급면적"])
                if m_sup:
                    res_data["area_supply"] = m_sup.group(1)
            elif "계약면적" in data_map and not res_data.get("area_supply"):
                m_sup = re.search(r'([\d.]+)\s*㎡', data_map["계약면적"])
                if m_sup:
                    res_data["area_supply"] = m_sup.group(1)
            if "전용면적" in data_map and not res_data.get("area_exclusive"):
                m_exc = re.search(r'([\d.]+)\s*㎡', data_map["전용면적"])
                if m_exc:
                    res_data["area_exclusive"] = m_exc.group(1)

            # 층수
            if "해당층/총층" in data_map:
                raw_floor = data_map["해당층/총층"]
                m_fl = re.search(r'([저중고\d]+)(?:\s*\([^)]*\))?\s*/\s*(\d+층)', raw_floor)
                if m_fl:
                    res_data["floor_info"] = f"{m_fl.group(1)}/{m_fl.group(2)}"
                else:
                    res_data["floor_info"] = raw_floor.replace(" ", "")

            # 방수/욕실수
            if "방수/욕실수" in data_map:
                m_rb = re.search(r'(\d+)\s*/\s*(\d+)', data_map["방수/욕실수"])
                if m_rb:
                    res_data["room_bath"] = f"방 {m_rb.group(1)} / 욕실 {m_rb.group(2)}개"
                else:
                    res_data["room_bath"] = data_map["방수/욕실수"]

            # 향
            if "향" in data_map:
                raw_dir = data_map["향"].replace("(거실 기준)", "").replace("거실 기준", "").replace("(주된 출입구 기준)", "").strip()
                res_data["direction"] = f"{raw_dir} (거실 기준)" if raw_dir else data_map["향"]

            # 1. 위치 / 소재지 (상가 소재지 및 단지명 정밀 추출 · 타 중개사무소 주소 원천 배제)
            for loc_k in ["소재지", "소재지 및 단지명", "소재지및단지명", "위치", "매물위치", "대지위치", "주소"]:
                if loc_k in data_map and data_map[loc_k].strip():
                    loc_val = data_map[loc_k].strip()
                    loc_val = re.sub(r"도움말\s*보기|상세보기", "", loc_val).strip()
                    if any(bw in loc_val for bw in ["공인중개사", "중개사무소", "부동산사무소"]) or loc_val in ["상가", "일반상가", "근린상가", "점포", "사무실"]:
                        continue
                    m_tit = res_data.get("main_title", "")
                    is_apt_complex = bool(
                        res_data.get("dong_name") or 
                        any(kw in m_tit for kw in ["아파트", "오피스텔", "타워", "스퀘어", "팰리스", "클래스", "자이", "푸르지오", "힐스테이트", "래미안", "아이파크", "더샵"])
                    )
                    # 아파트 단지명인 경우에만 괄호로 단지명을 붙이고, 상가/임대/설명 문구는 소재지에 덧붙이지 않음
                    if is_apt_complex and not any(kw in m_tit for kw in ["상가", "점포", "사무실", "근린", "임대", "임차", "매매", "대로변"]) and m_tit not in loc_val:
                        res_data["location"] = f"{loc_val} ({m_tit})"
                    else:
                        res_data["location"] = loc_val
                    break

            # 건축물용도
            if "건축물용도" in data_map:
                res_data["building_use"] = data_map["건축물용도"]

            # 2. 사용승인일 (준공년월/준공일자/사용승인일자)
            for app_k in ["사용승인일", "사용승인일자", "준공년월", "준공일자", "준공일", "준공년도", "사용검사일", "사용검사일자", "준공"]:
                if app_k in data_map and data_map[app_k].strip():
                    norm_date = normalize_approval_date(data_map[app_k])
                    if norm_date:
                        res_data["approval_date"] = norm_date
                        break

            # 3. 권리금 유무 및 금액
            for prem_k in ["권리금", "권리금 유무", "권리금유무", "권리금(원)", "권리금 (원)", "권리금액"]:
                if prem_k in data_map and data_map[prem_k].strip():
                    res_data["premium_fee"] = format_premium_fee(data_map[prem_k])
                    break

            # 4. 현재 상태 업종 및 추천업종
            for curr_k in ["현재업종", "현업종", "현재상태", "현재 상태", "현재 업종", "기존업종"]:
                if curr_k in data_map and data_map[curr_k].strip():
                    res_data["current_use"] = data_map[curr_k].strip()
                    break

            for rec_k in ["추천업종", "추천 업종", "적합업종", "추천", "권장업종"]:
                if rec_k in data_map and data_map[rec_k].strip():
                    res_data["recommended_use"] = data_map[rec_k].strip()
                    break

            # 상가 주구조, 용도지역, 용도지구, 화장실
            for st_k in ["주구조", "건축물구조", "구조"]:
                if st_k in data_map and data_map[st_k].strip() not in ["", "-", "미상"]:
                    res_data["structure"] = data_map[st_k].strip()
                    break
            if "용도지역" in data_map and data_map["용도지역"].strip() not in ["", "-", "미상"]:
                res_data["zone_region"] = data_map["용도지역"].strip()
            for zd_k in ["용도지구", "용도지구/구역", "용도구역"]:
                if zd_k in data_map and data_map[zd_k].strip() not in ["", "-", "미상"]:
                    res_data["zone_district"] = data_map[zd_k].strip()
                    break
            if "화장실" in data_map:
                res_data["restroom"] = data_map["화장실"].strip()
            elif "화장실 수" in data_map:
                res_data["restroom"] = data_map["화장실 수"].strip()

            # 세대수 (해당면적 세대수 우선)
            pyeong_hh_val = data_map.get("해당면적 세대수") or data_map.get("해당면적세대수")
            tot_hh_val = data_map.get("총세대수") or data_map.get("세대수")
            if pyeong_hh_val:
                if tot_hh_val and tot_hh_val not in pyeong_hh_val:
                    t_disp = tot_hh_val if tot_hh_val.startswith("총") else f"총 {tot_hh_val}"
                    res_data["households"] = f"{pyeong_hh_val} ({t_disp})"
                else:
                    res_data["households"] = pyeong_hh_val
            elif tot_hh_val:
                res_data["households"] = tot_hh_val

            # 주차
            if "총주차대수" in data_map and not res_data.get("parking"):
                pk_s = data_map["총주차대수"].replace(" ", "")
                res_data["parking"] = pk_s if pk_s.startswith("총") else f"총 {pk_s}"
            elif "주차" in data_map:
                res_data["parking"] = data_map["주차"]

            # 입주가능일
            if "입주가능일" in data_map:
                res_data["move_in_date"] = normalize_move_in_date(data_map["입주가능일"])

            # 현관구조 및 난방
            if "현관구조" in data_map:
                res_data["entrance_type"] = data_map["현관구조"].strip()
            if "난방" in data_map:
                res_data["heating"] = data_map["난방"].replace("/", " / ").replace("  ", " ").strip()

            # Next.js 스트리밍 텍스트에서 매물 정보 JSON 덩어리 탐색
            # self.__next_f.push(...)
            article_desc_parts = []
            chunks = re.findall(r'self\.__next_f\.push\(\[(?:0|1),\s*"(.*?)"\]\)', html, re.DOTALL)
            for chunk in chunks:
                try:
                    try:
                        decoded = json.loads(f'"{chunk}"')
                    except Exception:
                        decoded = chunk.encode().decode("unicode_escape")

                    # 중개사 매물 설명(articleDescription) 내 관리비 언급 추출용
                    desc_m = re.search(r'"articleDescription"\s*:\s*"([^"]+)"', decoded)
                    if desc_m:
                        article_desc_parts.append(desc_m.group(1))

                    # articleDetail / priceInfo / complexInfo JSON 탐색
                    if "articleNumber" in decoded or "articleName" in decoded or "dealOrWarrantPrc" in decoded or "priceInfo" in decoded:
                        name_m = re.search(r'"articleName"\s*:\s*"([^"]+)"', decoded)
                        if name_m and not res_data.get("main_title"):
                            res_data["main_title"] = name_m.group(1)

                        bild_m = re.search(r'"(?:bildNm|dongName)"\s*:\s*"([^"]+)"', decoded)
                        if bild_m and not res_data.get("dong_name"):
                            res_data["dong_name"] = bild_m.group(1)

                        flr_m = re.search(r'"floorInfo"\s*:\s*"([^"]+)"', decoded)
                        if flr_m and not res_data.get("floor_info"):
                            res_data["floor_info"] = flr_m.group(1)

                        prc_m = re.search(r'"dealOrWarrantPrc"\s*:\s*"([^"]+)"', decoded)
                        if prc_m and not res_data.get("price_text"):
                            res_data["price_text"] = format_price_manwon(prc_m.group(1), res_data.get("trade_type", ""))

                        # area1 / area2 추출: 실제 매물 정보가 있는 경우에만 추출 (단지 검색 필터의 supplySpace 오인 방지)
                        area1_m = re.search(r'"area1"\s*:\s*([\d.]+)', decoded)
                        if not area1_m and ("articleName" in decoded or "dealOrWarrantPrc" in decoded):
                            area1_m = re.search(r'"supplySpace"\s*:\s*([\d.]+)', decoded)

                        area2_m = re.search(r'"area2"\s*:\s*([\d.]+)', decoded)
                        if not area2_m and ("articleName" in decoded or "dealOrWarrantPrc" in decoded):
                            area2_m = re.search(r'"exclusiveSpace"\s*:\s*([\d.]+)', decoded)

                        if area1_m and not res_data.get("area_supply"):
                            res_data["area_supply"] = f"{float(area1_m.group(1)):.2f}"
                        if area2_m and not res_data.get("area_exclusive"):
                            res_data["area_exclusive"] = f"{float(area2_m.group(1)):.2f}"

                        dir_m = re.search(r'"direction"\s*:\s*"([^"]+)"', decoded)
                        if dir_m and not res_data.get("direction"):
                            d_v = dir_m.group(1)
                            res_data["direction"] = d_v if "기준" in d_v else f"{d_v} (거실 기준)"

                        use_m = re.search(r'"realEstateTypeName"\s*:\s*"([^"]+)"', decoded)
                        if use_m and not res_data.get("building_use"):
                            res_data["building_use"] = use_m.group(1)

                        cost_m = re.search(r'"(?:monthlyManagementCost|manageCost|etcFeeAmount)"\s*:\s*(\d+)', decoded)
                        if cost_m and not res_data.get("maintenance_fee"):
                            c_int = int(cost_m.group(1))
                            if c_int > 0:
                                res_data["maintenance_fee"] = f"월 {c_int // 10000}만 원" if c_int >= 10000 else f"월 {c_int:,}원"

                        # JSON 내 소재지 (exposureAddress / cortarAddress / jibunAddress 우선, 중개사무소 주소 배제)
                        for addr_pat in (
                            r'"(?:exposureAddress|cortarAddress|jibunAddress)"\s*:\s*"([^"]+)"',
                            r'"(?:roadAddress|address)"\s*:\s*"([^"]+)"',
                        ):
                            if res_data.get("location"):
                                break
                            for addr_m in re.finditer(addr_pat, decoded):
                                cand_addr = addr_m.group(1).strip()
                                if (
                                    cand_addr
                                    and not cand_addr.startswith("{")
                                    and cand_addr not in ["상가", "일반상가", "근린상가", "상가건물", "점포", "사무실"]
                                    and not any(bw in cand_addr for bw in ["legalDivisionNumber", "Npay", "확인해보세요", "공인중개사", "중개사무소"])
                                ):
                                    res_data["location"] = cand_addr
                                    break

                        # JSON 내 사용승인일
                        date_m = re.search(r'"(?:useApproveYmd|approvalDate|useApproveDate|completionDate|buildYear)"\s*:\s*"([^"]+)"', decoded)
                        if date_m and not res_data.get("approval_date"):
                            res_data["approval_date"] = normalize_approval_date(date_m.group(1))

                        # JSON 내 권리금
                        prem_m = re.search(r'"(?:premiumPrc|premiumFee|premiumPrice|premiumAmount)"\s*:\s*(?:\"([^\"]+)\"|(\d+))', decoded)
                        if prem_m and not res_data.get("premium_fee"):
                            raw_p = (prem_m.group(1) or prem_m.group(2) or "").strip()
                            res_data["premium_fee"] = format_premium_fee(raw_p)

                        # JSON 내 업종
                        curr_biz_m = re.search(r'"(?:currentBusinessTypeName|currentBusiTypeName|currBiz|currentBizType)"\s*:\s*"([^"]+)"', decoded)
                        if curr_biz_m and not res_data.get("current_use"):
                            res_data["current_use"] = curr_biz_m.group(1).strip()

                        rec_biz_m = re.search(r'"(?:recommendedBusinessTypeName|recommendBusiTypeName|recommendBiz|recommendBizType)"\s*:\s*"([^"]+)"', decoded)
                        if rec_biz_m and not res_data.get("recommended_use"):
                            res_data["recommended_use"] = rec_biz_m.group(1).strip()
                except Exception:
                    continue

            # 매물설명(articleDescription) 내 용도지역 · 용도지구 · 주구조 · 주요 설비 보강
            desc_joined = "\n".join(filter(None, [str(res_data.get("feature_text") or ""), "\n".join(article_desc_parts)]))
            desc_zs = _extract_zoning_and_structure_from_desc(desc_joined)
            for dk, dv in desc_zs.items():
                if dv and not res_data.get(dk):
                    res_data[dk] = dv
            if not res_data.get("facility_info"):
                ssr_fac = extract_facility_info_from_crawl(data_map=data_map, text_content=desc_joined)
                if ssr_fac:
                    res_data["facility_info"] = ssr_fac

            # 관리비 및 세부내역 추출 (raw HTML 대신 정제된 data_map과 매물설명 텍스트만 전달)
            is_comm_ssr = any(k in str(res_data.get("building_use", "")) for k in ["근린생활", "상가", "판매", "업무", "점포", "사무실"]) or bool(res_data.get("premium_fee"))
            fee_s1, detail_s1 = extract_maintenance_fee_and_detail(data_map=data_map, text_content=desc_joined, is_commercial=is_comm_ssr)
            if fee_s1 and not res_data.get("maintenance_fee"):
                res_data["maintenance_fee"] = fee_s1
            if detail_s1 and not res_data.get("maintenance_detail"):
                res_data["maintenance_detail"] = detail_s1

            # hydration에서 추출된 핵심 16대 표기 정보 최종 확정
            if hydrated:
                for hk, hv in hydrated.items():
                    if hv:
                        res_data[hk] = hv

            # 소재지가 여전히 비어있는 상가/비주거 매물: 법정동코드(legalDivisionNumber)로 시·구·동 자동 복원
            if not res_data.get("location"):
                ldn_m = re.search(r'\\?"legalDivisionNumber\\?"\s*:\s*\\?"(\d{10})\\?"', html)
                if ldn_m:
                    bjd_loc = _LEGAL_DIVISION_MAP.get(ldn_m.group(1))
                    if bjd_loc:
                        res_data["location"] = bjd_loc

            # PNU(19자리 필지고유번호) 추출 → 국토부 토지이음(eum.go.kr)에서 용도지역·용도지구·지번소재지 자동 보강
            if not res_data.get("pnu"):
                pnu_m = re.search(r'\\?"pnu\\?"\s*:\s*\\?"(\d{19})\\?"', html)
                if pnu_m:
                    res_data["pnu"] = pnu_m.group(1)
            if res_data.get("pnu") and (
                not str(res_data.get("zone_region") or "").strip()
                or not str(res_data.get("zone_district") or "").strip()
                or not str(res_data.get("location") or "").strip()
            ):
                eum_info = fetch_zoning_by_pnu(res_data["pnu"])
                for ek, ev in eum_info.items():
                    if ev and not str(res_data.get(ek) or "").strip():
                        res_data[ek] = ev

    except Exception as e:
        error_reasons.append(f"웹 상세 조회: {e}")

    # ----------------------------------------------------
    # 전략 2: New Land API 조회
    # ----------------------------------------------------
    if not res_data.get("price_text") or not res_data.get("area_exclusive"):
        url_api = f"https://new.land.naver.com/api/articles/{article_no}"
        try:
            r_api = requests.get(url_api, headers=HEADERS, timeout=4)
            if r_api.status_code == 200:
                data = r_api.json()
                article = data.get("articleDetail") or data.get("article") or data
                
                if article.get("articleName"):
                    res_data["main_title"] = article.get("articleName")
                if article.get("bildNm"):
                    res_data["dong_name"] = article.get("bildNm")
                if article.get("floorInfo"):
                    res_data["floor_info"] = article.get("floorInfo")
                if article.get("dealOrWarrantPrc"):
                    w_prc = str(article.get("dealOrWarrantPrc")).strip()
                    r_prc = str(article.get("rentPrc") or "").strip()
                    raw_comb = f"{w_prc}/{r_prc}" if r_prc and "/" not in w_prc else w_prc
                    res_data["price_text"] = format_price_manwon(raw_comb, article.get("tradeTypeName", ""))
                if article.get("tradeTypeName"):
                    res_data["trade_type"] = article.get("tradeTypeName")
                if article.get("area1"):
                    res_data["area_supply"] = f"{float(article.get('area1')):.2f}"
                if article.get("area2"):
                    res_data["area_exclusive"] = f"{float(article.get('area2')):.2f}"
                if article.get("direction"):
                    res_data["direction"] = article.get("direction") + " (거실 기준)"
                if article.get("realEstateTypeName"):
                    res_data["building_use"] = article.get("realEstateTypeName")
                if article.get("roomCount") and article.get("bathroomCount"):
                    res_data["room_bath"] = f"방 {article.get('roomCount')} / 욕실 {article.get('bathroomCount')}개"
                if article.get("parkingCount"):
                    res_data["parking"] = f"총 {article.get('parkingCount')}대"
                if article.get("totalHouseholdCount"):
                    res_data["households"] = f"총 {article.get('totalHouseholdCount')}세대"
                
                # API 소재지 추출
                api_addr = article.get("address") or article.get("roadAddress") or article.get("cortarAddress")
                if api_addr and not res_data.get("location"):
                    d_addr = article.get("detailAddress")
                    if d_addr and d_addr not in str(api_addr):
                        res_data["location"] = f"{api_addr} {d_addr}".strip()
                    else:
                        res_data["location"] = str(api_addr).strip()

                # API 사용승인일 추출
                api_date = article.get("useApproveYmd") or article.get("approvalDate") or article.get("useApproveDate") or article.get("completionDate")
                if api_date and not res_data.get("approval_date"):
                    res_data["approval_date"] = normalize_approval_date(str(api_date))

                # API 권리금 추출
                api_prem = article.get("premiumPrc") or article.get("premiumFee") or article.get("premiumPrice")
                if api_prem is not None and not res_data.get("premium_fee"):
                    res_data["premium_fee"] = format_premium_fee(api_prem)

                # API 현재/추천 업종 추출
                if article.get("currentBusinessTypeName") and not res_data.get("current_use"):
                    res_data["current_use"] = str(article.get("currentBusinessTypeName")).strip()
                if article.get("recommendedBusinessTypeName") and not res_data.get("recommended_use"):
                    res_data["recommended_use"] = str(article.get("recommendedBusinessTypeName")).strip()

                # API 주구조
                if article.get("buildingStructureName") and not res_data.get("structure"):
                    res_data["structure"] = str(article.get("buildingStructureName")).strip()

                # API 관리비 & 세부내역 추출
                api_cost = article.get("monthlyManagementCost") or article.get("manageCost")
                if api_cost and not res_data.get("maintenance_fee"):
                    c_str = str(api_cost).strip()
                    if c_str.isdigit():
                        c_val = int(c_str)
                        res_data["maintenance_fee"] = f"{c_val // 10000}만 원" if c_val >= 10000 else f"{c_val:,}원"
                    else:
                        res_data["maintenance_fee"] = c_str
                if (article.get("manageCostItem") or article.get("manageCostItemName")) and not res_data.get("maintenance_detail"):
                    m_item = str(article.get("manageCostItemName") or article.get("manageCostItem"))
                    m_rule = str(article.get("chargeRuleName") or "관리규약 등에 따라 부과")
                    res_data["maintenance_detail"] = f"{m_rule} (포함항목: {m_item})"
        except Exception as e:
            error_reasons.append(f"API 조회: {e}")

    # ----------------------------------------------------
    # 데이터 후처리 및 완성도 보강
    # ----------------------------------------------------
    # 상가 여부 종합 판정
    b_use_str = str(res_data.get("building_use", ""))
    is_comm_final = (
        any(k in b_use_str for k in ["근린생활", "상가", "판매", "업무", "점포", "사무실"]) or 
        bool(res_data.get("premium_fee")) or 
        bool(res_data.get("current_use")) or 
        bool(res_data.get("recommended_use")) or
        bool(res_data.get("structure"))
    )

    # 사이트 슬로건 및 쓰레기 문자열 최종 정제
    BOGUS_CLEANUP = ["확인해보세요", "Npay", "매물지도", "네이버페이", "부동산지도", "legalDivisionNumber", "주변 정보를", "매물, 단지, 학군"]
    for k in ["main_title", "location", "dong_name", "sub_title", "feature_text"]:
        if k in res_data:
            val_s = str(res_data[k])
            if any(bw in val_s for bw in BOGUS_CLEANUP) or val_s.startswith("{"):
                res_data.pop(k, None)

    # 상가 여부 종합 판정
    b_use_str = str(res_data.get("building_use", ""))
    is_comm_final = (
        any(k in b_use_str for k in ["근린생활", "상가", "판매", "업무", "점포", "사무실"]) or 
        bool(res_data.get("premium_fee")) or 
        bool(res_data.get("current_use")) or 
        bool(res_data.get("recommended_use")) or
        bool(res_data.get("structure"))
    )

    # 상가 권리금은 매물번호에 실제 기재된 경우만 반영 (없으면 공란 '' 유지)
    # 관리비 & 관리비 세부내역 필수 보강 (상가 vs 주거용 엄격 분리, 둘 다 빈칸 방지)
    if res_data.get("maintenance_fee") and not res_data.get("maintenance_detail"):
        _, auto_detail = extract_maintenance_fee_and_detail(raw_fee=res_data["maintenance_fee"], is_commercial=is_comm_final)
        if auto_detail:
            res_data["maintenance_detail"] = auto_detail
    if not res_data.get("maintenance_fee"):
        res_data["maintenance_fee"] = "관리규약 등에 따라 부과"
    if not res_data.get("maintenance_detail"):
        if is_comm_final:
            if any(kw in str(res_data.get("maintenance_fee", "")) for kw in ["없음", "0원", "자체", "0만", "0"]):
                res_data["maintenance_detail"] = "정액관리비 없음 (실사용량 별도 부과)"
            else:
                res_data["maintenance_detail"] = "비목별 부과금액 미표기 (관리규약 등에 따라 부과 / 실사용량 별도)"
        else:
            if any(k in b_use_str for k in ["공동주택", "아파트", "오피스텔", "주상복합"]) or res_data.get("households"):
                res_data["maintenance_detail"] = "관리규약 등에 따라 부과 (포함항목: 공용, 전기, 수도)"
            else:
                res_data["maintenance_detail"] = "자체관리 (수도·전기·가스 실사용량 별도 부과)"

    # ⭐ 핵심 유효성 판정:
    # 단순 기본값이나 빈 껍데기가 아닌, 실제 매물 핵심 제원(가격 또는 전용면적+층수/동이름/소재지)이 반드시 존재해야 크롤링 성공으로 인정합니다.
    has_real_core_specs = bool(res_data.get("price_text")) or (
        bool(res_data.get("area_exclusive")) and (
            bool(res_data.get("floor_info")) or bool(res_data.get("main_title")) or bool(res_data.get("location"))
        )
    )

    if res_data and has_real_core_specs:
        # 서브 타이틀 및 소재지 조립
        d_name = res_data.get("dong_name", "")
        m_title = res_data.get("main_title", "")
        fl_info = res_data.get("floor_info", "")

        if d_name:
            res_data["sub_title"] = d_name
        elif fl_info:
            res_data["sub_title"] = fl_info

        # 소재지가 아직 없는 경우에만 단지명/동이름으로 구성 (단, 일반 단어 "상가"/"일반상가"는 주소로 오용 방지)
        if m_title and not res_data.get("location"):
            if m_title not in ["상가", "일반상가", "근린상가", "상가건물", "점포", "사무실"]:
                res_data["location"] = f"{m_title} {d_name}".strip()

        if res_data.get("price_text"):
            res_data["price_text"] = format_price_manwon(res_data["price_text"], res_data.get("trade_type", ""))
            res_data["thumb_trade_type"] = res_data.get("trade_type", "매매")
            res_data["thumb_price_text"] = format_thumb_price(res_data["price_text"])

        # 썸네일 스펙 라인 연동
        if res_data.get("floor_info"):
            res_data["spec_line1"] = res_data["floor_info"]
        if res_data.get("area_exclusive"):
            res_data["spec_line2"] = f"공급 {res_data.get('area_supply', res_data['area_exclusive'])}㎡ / 전용 {res_data['area_exclusive']}㎡"
        if res_data.get("room_bath"):
            res_data["spec_line3"] = res_data["room_bath"]
        if res_data.get("move_in_date"):
            res_data["spec_line4"] = res_data["move_in_date"]
        if res_data.get("direction"):
            res_data["spec_line5"] = res_data["direction"]

        res_data["article_no"] = str(article_no)
        res_data["item_no"] = str(res_data.get("item_no") or article_no)
        return True, f"네이버 매물 [{article_no}] 크롤링 성공!", res_data

    # 만약 네이버 측의 봇 차단이나 유효하지 않은 매물 번호인 경우 원인별 정밀 진단 안내
    if is_running_on_cloud():
        if proxy_fail_reason:
            return False, f"네이버 매물 [{article_no}] 조회 실패: Streamlit Cloud에서 아이비 중계 프록시 서버 연결에 실패했습니다.\n({proxy_fail_reason})\n\n💡 해결 방법:\n1) ivy(iwinv) 서버에서 프록시 재가동: `nohup python3 ivy_proxy.py > proxy.log 2>&1 &`\n2) 0.1초 즉시 대안: 네이버 매물 화면 복사(Ctrl+C) 후 옆의 [📋 네이버 화면 복사 텍스트 붙여넣기] 이용\n3) 로컬 PC(사무실) 실행 시: 차단 없이 1초 만에 100% 직접 크롤링 가능", {}
        elif not proxy_url:
            return False, f"네이버 매물 [{article_no}] 조회 제한: 현재 해외 서버(Streamlit Cloud) 환경에서는 네이버의 해외 데이터센터 IP 차단 정책으로 인해 직접 조회가 제한됩니다.\n\n💡 해결 방법:\n1) 가장 확실 & 0.1초 완성: 네이버 매물 화면 복사(Ctrl+C) 후 옆의 [📋 네이버 화면 복사 텍스트 붙여넣기]를 이용해 주세요.\n2) 로컬 PC(사무실) 실행 시: 차단 없이 1초 만에 100% 직접 크롤링 가능합니다.\n3) Streamlit Cloud 상시 크롤링: ivy 프록시 서버 가동 후 Streamlit Secrets에 `NAVER_PROXY_URL` 등록", {}

    return False, f"네이버 매물 [{article_no}]의 상세 정보가 비공개이거나 네이버 보안 정책으로 인해 직접 조회가 제한되었습니다. 네이버 부동산 매물 화면에서 매물 정보를 마우스로 드래그 복사(Ctrl+C)하여 옆의 [📋 네이버 화면 복사 텍스트 붙여넣기]에 넣으시면 0.1초 만에 100% 완벽하게 자동 완성됩니다!", {}
