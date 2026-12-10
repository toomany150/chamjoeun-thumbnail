#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
====================================================================
참좋은부동산 - ivy(iwinv) 서버용 네이버 부동산 중계 프록시 (ivy_proxy.py)
====================================================================
기능:
  - 네이버 부동산 방화벽(WAF/Rate limit)을 우회하기 위해, 국내 고정 IP를 가진
    ivy 서버에서 네이버 데이터를 대신 수집하여 Streamlit Cloud로 전달하는 초경량 API 서버입니다.
  - 외부 프레임워크(FastAPI/Flask) 설치 없이 Python 내장 `http.server`와 `requests`만으로 작동합니다.

실행 방법:
  1. 의존성 설치:
     pip3 install requests
  2. 실행 (기본 포트 8000, 기본 키 chamjoeun):
     python3 ivy_proxy.py
  3. 백그라운드 상시 실행 (터미널 종료 후에도 유지):
     nohup python3 ivy_proxy.py > proxy.log 2>&1 &
"""

import sys
import os
import re
import json
import argparse
from typing import Dict, Any, Tuple, Optional
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import requests

# Windows CP949 콘솔 인코딩 대응
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# 기본 설정값
DEFAULT_PORT = 8000
DEFAULT_KEY = "chamjoeun"

# 네이버 요청 헤더
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
    "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": "https://fin.land.naver.com/",
    "sec-ch-ua": '"Chromium";v="130", "Google Chrome";v="130", "Not?A_Brand";v="99"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"Windows"',
}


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


DIR_MAP = {
    'EE': '동향', 'WW': '서향', 'SS': '남향', 'NN': '북향',
    'E': '동향', 'W': '서향', 'S': '남향', 'N': '북향',
    'SE': '남동향', 'ES': '남동향',
    'SW': '남서향', 'WS': '남서향',
    'NE': '북동향', 'EN': '북동향',
    'NW': '북서향', 'WN': '북서향',
}
ENTRANCE_MAP = {'10': '계단식', '20': '복도식', '30': '복합식'}
HEAT_MAP = {'HT001': '개별난방', 'HT002': '지역난방', 'HT003': '중앙난방'}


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
    addr = complex_info.get('address', {})
    city = addr.get('city', '')
    div = addr.get('division', '')
    sec = addr.get('sector', '')
    jibun = addr.get('jibun', '') or key_info.get('address', {}).get('jibun', '')
    
    addr_parts = [p for p in [city, div, sec, jibun] if p]
    if addr_parts:
        loc = ' '.join(addr_parts)
        b_full = res.get('main_title', '')
        if res.get('dong_name'):
            b_full = f"{b_full} {res['dong_name']}".strip()
        if b_full:
            loc = f"{loc} ({b_full})"
        res['location'] = loc

    # 3. 거래형태 및 가격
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
        if m_neg == 'Y' and '협의' not in m_str:
            m_str += " (협의가능)"
        res['move_in_date'] = m_str

    # 10. 건물용도 및 특징 (buildingUse 포함, 미기재 시 '공동주택' 강제 주입 금지)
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


def crawl_naver_core(article_no: str) -> Tuple[bool, str, Dict[str, Any]]:
    """
    네이버 매물 번호를 받아 fin.land 및 new.land 엔드포인트에서 데이터를 정밀 추출합니다.
    """
    res_data = {}
    error_reasons = []

    # 1. fin.land.naver.com SSR HTML 파싱
    url_web = f"https://fin.land.naver.com/articles/{article_no}"
    try:
        r = requests.get(url_web, headers=HEADERS, timeout=6)
        if r.status_code == 200:
            html = r.text

            # [최우선] Next.js App Router streaming hydration 파싱 (16대 법정 제원 정밀 추출)
            hydrated = parse_naver_next_hydration(html)
            if hydrated:
                res_data.update(hydrated)

            # OpenGraph 메타 태그
            og_title = re.search(r'<meta\s+property="og:title"\s+content="([^"]+)"', html)
            og_desc = re.search(r'<meta\s+property="og:description"\s+content="([^"]+)"', html)

            if og_title:
                res_data["main_title"] = og_title.group(1).replace("Npay 부동산", "").strip()
            
            if og_desc:
                desc = og_desc.group(1).strip()
                m_trade = re.match(r"^(매매|전세|월세|단기임대)\s*(.*)$", desc)
                if m_trade:
                    res_data["trade_type"] = m_trade.group(1)
                    res_data["price_text"] = m_trade.group(2) + " 원"

            # 2. [가장 강력하고 정확한 파서] SSR DataList _term / _definition 추출
            pairs = re.findall(r'_term"[^>]*>(.*?)</div>\s*<div[^>]*_definition"[^>]*>(.*?)</div>', html, re.DOTALL)
            data_map = {}
            for k, v in pairs:
                clean_k = re.sub(r'<[^>]+>', '', k).replace("도움말 보기", "").strip()
                clean_v = re.sub(r'<[^>]+>', ' ', v).strip()
                clean_v = ' '.join(clean_v.split())
                if clean_k not in data_map:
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

            # 공급 / 전용면적
            if "공급면적" in data_map:
                m_sup = re.search(r'([\d.]+)\s*㎡', data_map["공급면적"])
                if m_sup:
                    res_data["area_supply"] = m_sup.group(1)
            if "전용면적" in data_map:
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
                raw_dir = data_map["향"].replace("(거실 기준)", "").replace("거실 기준", "").strip()
                res_data["direction"] = f"{raw_dir} (거실 기준)" if raw_dir else data_map["향"]

            # 위치 / 소재지
            if "위치" in data_map:
                loc = data_map["위치"]
                if res_data.get("main_title") and res_data["main_title"] not in loc:
                    res_data["location"] = f"{loc} ({res_data['main_title']})"
                else:
                    res_data["location"] = loc

            # 건축물용도
            if "건축물용도" in data_map:
                res_data["building_use"] = data_map["건축물용도"]

            # 사용승인일
            if "사용승인일" in data_map:
                m_date = re.search(r'(\d{4}[.-]\d{2}[.-]\d{2})', data_map["사용승인일"])
                if m_date:
                    res_data["approval_date"] = m_date.group(1).replace(".", "-")
                else:
                    res_data["approval_date"] = data_map["사용승인일"]

            # 세대수
            if "세대수" in data_map:
                res_data["households"] = data_map["세대수"]

            # 주차
            if "주차" in data_map:
                res_data["parking"] = data_map["주차"]

            # 입주가능일
            if "입주가능일" in data_map:
                res_data["move_in_date"] = data_map["입주가능일"]

            # 현관구조 및 난방
            if "현관구조" in data_map:
                res_data["entrance_type"] = data_map["현관구조"].strip()
            if "난방" in data_map:
                res_data["heating"] = data_map["난방"].replace("/", " / ").replace("  ", " ").strip()

            # 3. Next.js 스트리밍 내부 검색 (추가 보강)
            article_desc_parts = []
            chunks = re.findall(r'self\.__next_f\.push\(\[(?:0|1),\s*"(.*?)"\]\)', html, re.DOTALL)
            for chunk in chunks:
                try:
                    try:
                        decoded = json.loads(f'"{chunk}"')
                    except Exception:
                        decoded = chunk.encode().decode("unicode_escape")

                    desc_m = re.search(r'"articleDescription"\s*:\s*"([^"]+)"', decoded)
                    if desc_m:
                        article_desc_parts.append(desc_m.group(1))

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
                            res_data["price_text"] = prc_m.group(1) + " 원"

                        area1_m = re.search(r'"(?:area1|supplySpace)"\s*:\s*([\d.]+)', decoded)
                        area2_m = re.search(r'"(?:area2|exclusiveSpace)"\s*:\s*([\d.]+)', decoded)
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
                except Exception:
                    continue

            # 관리비 & 세부내역 추출
            try:
                from naver_crawler import extract_maintenance_fee_and_detail
                desc_joined = "\n".join(article_desc_parts)
                fee_p, detail_p = extract_maintenance_fee_and_detail(data_map=data_map, text_content=desc_joined)
                if fee_p and not res_data.get("maintenance_fee"):
                    res_data["maintenance_fee"] = fee_p
                if detail_p and not res_data.get("maintenance_detail"):
                    res_data["maintenance_detail"] = detail_p
            except Exception:
                if "관리비" in data_map:
                    res_data["maintenance_fee"] = data_map["관리비"]

            # hydration에서 추출된 핵심 16대 표기 정보 최종 확정
            if hydrated:
                for hk, hv in hydrated.items():
                    if hv:
                        res_data[hk] = hv
    except Exception as e:
        error_reasons.append(f"웹조회: {e}")

    # 2. new.land.naver.com API 보강 시도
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
                    res_data["price_text"] = article.get("dealOrWarrantPrc") + " 원"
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
        except Exception as e:
            error_reasons.append(f"API조회: {e}")

    # 3. 데이터 후처리
    has_valid_specs = any(res_data.get(k) for k in ["price_text", "area_exclusive", "area_supply", "floor_info", "room_bath", "main_title"])
    if res_data and has_valid_specs:
        d_name = res_data.get("dong_name", "")
        m_title = res_data.get("main_title", "")
        fl_info = res_data.get("floor_info", "")

        if d_name:
            res_data["sub_title"] = d_name
        elif fl_info:
            res_data["sub_title"] = fl_info

        if m_title and not res_data.get("location"):
            res_data["location"] = f"{m_title} {d_name}".strip()

        if res_data.get("price_text"):
            res_data["thumb_trade_type"] = res_data.get("trade_type", "매매")
            res_data["thumb_price_text"] = format_thumb_price(res_data["price_text"])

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

        return True, f"네이버 매물 [{article_no}] 크롤링 성공 (아이비 서버 경유)", res_data

    return False, f"네이버 매물 [{article_no}] 정보를 가져오지 못했습니다. (사유: {', '.join(error_reasons) or '응답 없음'})", {}


PROXY_STORAGE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "saved_records")
MAX_STORAGE_BODY_BYTES = 2 * 1024 * 1024  # 2MB (JSON 매물 1건은 약 2KB)


def _ensure_proxy_storage_dir():
    os.makedirs(PROXY_STORAGE_DIR, exist_ok=True)


def _safe_storage_filename(raw_name: str) -> str:
    """경로 이탈(../ 등)을 원천 차단하고 안전한 .json 파일명만 반환합니다."""
    if not raw_name:
        return ""
    base = os.path.basename(str(raw_name).strip())
    base = re.sub(r'[\\/:*?"<>|]+', '_', base).strip()
    if not base or base in [".", ".."] or len(base) > 120:
        return ""
    if not base.lower().endswith(".json"):
        base += ".json"
    return base


class ProxyRequestHandler(BaseHTTPRequestHandler):
    auth_key = DEFAULT_KEY

    def _send_json(self, status_code: int, data: Dict[str, Any]):
        response_bytes = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(response_bytes)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.end_headers()
        self.wfile.write(response_bytes)

    def _check_auth(self, query: Dict[str, Any]) -> bool:
        req_key = query.get("key", [""])[0] or self.headers.get("X-Auth-Key", "")
        if self.auth_key and req_key != self.auth_key:
            self._send_json(403, {
                "success": False,
                "message": "인증 실패: 잘못된 API 키(key)입니다."
            })
            return False
        return True

    def _read_json_body(self) -> Optional[Dict[str, Any]]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except Exception:
            length = 0
        if length <= 0 or length > MAX_STORAGE_BODY_BYTES:
            return None
        try:
            raw = self.rfile.read(length)
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return None

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        # 1. 헬스 체크
        if path in ["/", "/health", "/status"]:
            _ensure_proxy_storage_dir()
            try:
                saved_cnt = len([f for f in os.listdir(PROXY_STORAGE_DIR) if f.endswith(".json")])
            except Exception:
                saved_cnt = 0
            self._send_json(200, {
                "status": "ok",
                "service": "chamjoeun-ivy-naver-proxy",
                "proxy_version": 2,
                "storage_enabled": True,
                "saved_count": saved_cnt,
                "message": "아이비 네이버 부동산 중계 & 영구 매물보관함 서버가 정상 작동 중입니다."
            })
            return

        # 2. 크롤링 엔드포인트: /crawl?article=2656663434&key=chamjoeun
        if path == "/crawl":
            if not self._check_auth(query):
                return

            article_val = query.get("article", [""])[0]
            if not article_val:
                self._send_json(400, {
                    "success": False,
                    "message": "매물 번호(article) 파라미터가 누락되었습니다. 예: /crawl?article=2656663434&key=..."
                })
                return

            # 숫자만 추출
            article_match = re.search(r"\d{8,12}", article_val)
            if not article_match:
                self._send_json(400, {
                    "success": False,
                    "message": "유효한 매물 번호(8~12자리 숫자)가 아닙니다."
                })
                return

            article_no = article_match.group(0)
            print(f"[ivy-proxy] 크롤링 요청 접수: {article_no}")

            success, message, data = crawl_naver_core(article_no)
            self._send_json(200, {
                "success": success,
                "proxy_version": 2,
                "article_no": article_no,
                "message": message,
                "data": data
            })
            return

        # 3. [영구 매물보관함] 전체 목록 조회: GET /storage/list?key=...
        if path == "/storage/list":
            if not self._check_auth(query):
                return
            _ensure_proxy_storage_dir()
            records = []
            try:
                for fn in os.listdir(PROXY_STORAGE_DIR):
                    if not fn.endswith(".json"):
                        continue
                    fp = os.path.join(PROXY_STORAGE_DIR, fn)
                    try:
                        with open(fp, "r", encoding="utf-8") as f:
                            data = json.load(f)
                        summary = data.get("summary", {})
                        mtime = os.path.getmtime(fp)
                        records.append({
                            "filename": fn,
                            "file_id": fn.replace(".json", ""),
                            "item_no": data.get("item_no", ""),
                            "prop_type": data.get("prop_type", "apt"),
                            "prop_type_label": data.get("prop_type_label", "아파트"),
                            "status": data.get("status", "진행중"),
                            "memo": data.get("memo", ""),
                            "saved_at": data.get("saved_at", ""),
                            "mtime": mtime,
                            "main_title": summary.get("main_title", fn),
                            "price_text": summary.get("price_text", ""),
                            "location": summary.get("location", ""),
                            "trade_type": summary.get("trade_type", "매매")
                        })
                    except Exception:
                        continue
            except Exception as e:
                self._send_json(500, {"success": False, "message": f"목록 조회 실패: {e}"})
                return
            records.sort(key=lambda x: x.get("mtime", 0), reverse=True)
            self._send_json(200, {"success": True, "count": len(records), "records": records})
            return

        # 4. [영구 매물보관함] 단건 상세 조회: GET /storage/get?filename=...&key=...
        if path == "/storage/get":
            if not self._check_auth(query):
                return
            fn = _safe_storage_filename(query.get("filename", [""])[0])
            if not fn:
                self._send_json(400, {"success": False, "message": "유효하지 않은 파일명입니다."})
                return
            _ensure_proxy_storage_dir()
            fp = os.path.join(PROXY_STORAGE_DIR, fn)
            if not os.path.exists(fp):
                self._send_json(404, {"success": False, "message": "매물 파일이 존재하지 않습니다."})
                return
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    record = json.load(f)
                self._send_json(200, {"success": True, "filename": fn, "record": record})
            except Exception as e:
                self._send_json(500, {"success": False, "message": f"파일 읽기 실패: {e}"})
            return

        # 미등록 경로
        self._send_json(404, {"success": False, "message": "존재하지 않는 경로입니다. (/crawl, /storage/*, /health 사용)"})

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        if not self._check_auth(query):
            return

        body = self._read_json_body()
        if not isinstance(body, dict):
            self._send_json(400, {"success": False, "message": "올바른 JSON 요청 본문이 필요합니다."})
            return

        # 1. [영구 매물보관함] 저장: POST /storage/save
        if path == "/storage/save":
            fn = _safe_storage_filename(body.get("filename", ""))
            record = body.get("record")
            if not fn or not isinstance(record, dict):
                self._send_json(400, {"success": False, "message": "filename 및 record(JSON 객체)가 필요합니다."})
                return
            _ensure_proxy_storage_dir()
            fp = os.path.join(PROXY_STORAGE_DIR, fn)
            tmp_fp = fp + ".tmp"
            try:
                with open(tmp_fp, "w", encoding="utf-8") as f:
                    json.dump(record, f, ensure_ascii=False, indent=2)
                os.replace(tmp_fp, fp)
                print(f"[ivy-storage] 매물 저장 완료: {fn}")
                self._send_json(200, {"success": True, "filename": fn, "message": f"매물 [{fn}] 아이비 서버 영구 보관 완료!"})
            except Exception as e:
                self._send_json(500, {"success": False, "message": f"서버 저장 실패: {e}"})
            return

        # 2. [영구 매물보관함] 삭제: POST /storage/delete
        if path == "/storage/delete":
            fn = _safe_storage_filename(body.get("filename", ""))
            if not fn:
                self._send_json(400, {"success": False, "message": "유효하지 않은 파일명입니다."})
                return
            _ensure_proxy_storage_dir()
            fp = os.path.join(PROXY_STORAGE_DIR, fn)
            if not os.path.exists(fp):
                self._send_json(404, {"success": False, "message": "삭제할 파일이 존재하지 않습니다."})
                return
            try:
                os.remove(fp)
                print(f"[ivy-storage] 매물 삭제 완료: {fn}")
                self._send_json(200, {"success": True, "filename": fn, "message": f"매물 [{fn}] 삭제 완료!"})
            except Exception as e:
                self._send_json(500, {"success": False, "message": f"서버 삭제 실패: {e}"})
            return

        # 3. [영구 매물보관함] 상태 변경: POST /storage/status
        if path == "/storage/status":
            fn = _safe_storage_filename(body.get("filename", ""))
            new_status = str(body.get("status", "")).strip()
            if not fn or not new_status:
                self._send_json(400, {"success": False, "message": "filename 및 status가 필요합니다."})
                return
            _ensure_proxy_storage_dir()
            fp = os.path.join(PROXY_STORAGE_DIR, fn)
            if not os.path.exists(fp):
                self._send_json(404, {"success": False, "message": "매물 파일이 존재하지 않습니다."})
                return
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    data = json.load(f)
                data["status"] = new_status
                tmp_fp = fp + ".tmp"
                with open(tmp_fp, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                os.replace(tmp_fp, fp)
                self._send_json(200, {"success": True, "filename": fn, "status": new_status, "message": f"매물 상태 [{new_status}] 변경 완료!"})
            except Exception as e:
                self._send_json(500, {"success": False, "message": f"상태 변경 실패: {e}"})
            return

        self._send_json(404, {"success": False, "message": "지원하지 않는 POST 경로입니다."})

    def log_message(self, format, *args):
        # 콘솔에 깔끔하게 한 줄 로그 출력
        print(f"[{self.log_date_time_string()}] {self.address_string()} - {format % args}")


def run_server(port: int = DEFAULT_PORT, key: str = DEFAULT_KEY):
    ProxyRequestHandler.auth_key = key
    server_address = ("0.0.0.0", port)
    httpd = ThreadingHTTPServer(server_address, ProxyRequestHandler)
    print("=" * 65)
    print(" [START] Chamjoeun - ivy Naver Real Estate Proxy Server")
    print(f" * Port: {port}")
    print(f" * Auth Key: {key}")
    print(f" * Health Check: http://SERVER_IP:{port}/health")
    print(f" * Crawl URL: http://SERVER_IP:{port}/crawl?article=ARTICLE_NO&key={key}")
    print("=" * 65)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nProxy server stopping...")
        httpd.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ivy 네이버 부동산 프록시 서버")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", DEFAULT_PORT)), help="서버 포트 (기본: 8000)")
    parser.add_argument("--key", type=str, default=os.environ.get("PROXY_KEY", DEFAULT_KEY), help="보안 인증 키 (기본: chamjoeun)")
    args = parser.parse_args()

    run_server(port=args.port, key=args.key)
