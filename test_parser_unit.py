import unittest
from document_parser import (
    parse_building_register_title,
    parse_building_register_exclusive,
    merge_building_registers,
    merge_building_and_land_documents,
    parse_land_use_plan,
    parse_raw_script_document,
    identify_document_type
)

# 정부24 / 세움터 표제부 모의 텍스트
SAMPLE_TITLE_TEXT = """
[총괄표제부] (집합건축물대장)
대지위치: 부산광역시 사상구 덕포동 795
지번: 795
도로명주소: 부산광역시 사상구 사상로 300
건축물명칭: 사상 중흥S-클래스 그랜드센트럴
동명칭: 제105동
주용도: 공동주택
구조: 철근콘크리트구조
층수: 지상 36층 / 지하 3층
세대수: 1,572세대
주차장: 옥내자주식 1,685대 총 1,685대
허가일: 2020-03-10
착공일: 2020-04-15
사용승인일: 2023-07-28
"""

# 정부24 / 세움터 전유부 모의 텍스트
SAMPLE_EXCLUSIVE_TEXT = """
[전유부] (집합건축물대장)
대지위치: 부산광역시 사상구 덕포동 795
건축물명칭: 사상 중흥S-클래스 그랜드센트럴 제105동
호명칭: 제2501호
층별: 제25층
주용도: 아파트 (공동주택)

[전유부분]
층별: 25층 | 구조: 철근콘크리트 | 용도: 아파트 | 면적(㎡): 79.8500

[공용부분]
층별: 지하1층 | 구조: 철근콘크리트 | 용도: 계단실, 복도, 승강기실 | 면적(㎡): 31.5700
층별: 지하2층 | 구조: 철근콘크리트 | 용도: 지하주차장, 전기실 | 면적(㎡): 15.2000
"""

class TestDocumentParser(unittest.TestCase):
    def test_title_parser(self):
        res = parse_building_register_title(SAMPLE_TITLE_TEXT)
        self.assertEqual(res.get("building_name"), "사상 중흥S-클래스 그랜드센트럴")
        self.assertEqual(res.get("max_floor"), "36층")
        self.assertIn("1,685대", res.get("parking", ""))
        self.assertEqual(res.get("households"), "총 1,572세대")
        self.assertEqual(res.get("approval_date"), "2023년 07월 28일")
        self.assertEqual(res.get("structure"), "철근콘크리트구조")

    def test_exclusive_parser(self):
        res = parse_building_register_exclusive(SAMPLE_EXCLUSIVE_TEXT)
        self.assertEqual(res.get("area_exclusive"), "79.85")
        # 79.85 + 31.57 = 111.42
        self.assertEqual(res.get("area_supply"), "111.42")
        self.assertEqual(res.get("current_floor"), "25층")
        self.assertEqual(res.get("room_bath"), "방 3 / 욕실 1개")

    def test_merge_building_registers(self):
        t_res = parse_building_register_title(SAMPLE_TITLE_TEXT)
        e_res = parse_building_register_exclusive(SAMPLE_EXCLUSIVE_TEXT)
        merged = merge_building_registers(t_res, e_res)
        
        print("\n=== MERGED RESULT ===")
        for k, v in merged.items():
            print(f"{k}: {v}")
            
        self.assertEqual(merged.get("area_exclusive"), "79.85")
        self.assertEqual(merged.get("area_supply"), "111.42")
        self.assertEqual(merged.get("floor_info"), "25층 / 36층")
        self.assertEqual(merged.get("approval_date"), "2023년 07월 28일")
        self.assertEqual(merged.get("households"), "총 1,572세대")
        self.assertIn("1,685대", merged.get("parking", ""))
        self.assertIn("덕포동 795", merged.get("location", ""))
        self.assertIn("2501호", merged.get("location", ""))

    def test_land_use_plan_region_and_district_separation(self):
        sample_land_plan = """
        [토지이용계획확인서]
        신청지: 부산광역시 사상구 괘법동 560-1
        지목: 대 | 면적: 452.3㎡
        [지역·지구 등 지정여부]
        1. 「국토의 계획 및 이용에 관한 법률」에 따른 지역·지구 등 :
        일반상업지역, 방화지구, 시가지경관지구(중심), 지구단위계획구역, 가로구역별 최고높이 제한지역(2018-05-02)
        2. 다른 법령 등에 따른 지역·지구 등 :
        상대보호구역(교육환경 보호에 관한 법률), 역사문화환경보존지역, 과밀억제권역(수도권정비계획법)
        """
        res = parse_land_use_plan(sample_land_plan)

        # 14번 용도지역: 순수하게 용도지역만 추출되어야 함 (방화지구 등 지구 침범 금지)
        self.assertEqual(res.get("zone_region"), "일반상업지역")
        self.assertNotIn("방화지구", res.get("zone_region", ""))
        self.assertNotIn("지구단위계획구역", res.get("zone_region", ""))

        # 14번 용도지구: 국토계획법 용도지구·용도구역만 정확 추출 (타법령 가로구역/상대보호/과밀억제 등 배제)
        dist = res.get("zone_district", "")
        self.assertIn("방화지구", dist)
        self.assertIn("지구단위계획구역", dist)
        self.assertNotIn("가로구역별 최고높이 제한지역", dist)
        self.assertNotIn("상대보호구역", dist)
        self.assertNotIn("과밀억제권역", dist)

        # 16번 사용승인일: 토지이용계획에는 존재하지 않으므로 설정되지 않아야 함
        self.assertIsNone(res.get("approval_date"))

    def test_building_register_approval_dates(self):
        t1 = "사용승인일자: 2018. 06. 15."
        t2 = "준공일자 20190520"
        t3 = "(2021-03-05) 준공인가"

        res1 = parse_building_register_title(t1)
        res2 = parse_building_register_title(t2)
        res3 = parse_building_register_exclusive(t3)

        self.assertEqual(res1.get("approval_date"), "2018년 06월 15일")
        self.assertEqual(res2.get("approval_date"), "2019년 05월 20일")
        self.assertEqual(res3.get("approval_date"), "2021년 03월 05일")

    def test_merge_building_and_land_documents(self):
        sample_building = """
        [일반건축물대장]
        대지위치: 부산광역시 사상구 괘법동 560-1
        주구조: 철근콘크리트구조
        주용도: 제1종근린생활시설
        사용승인일: 2018-06-15
        지역: 일반상업지역
        """
        sample_land_plan = """
        [토지이용계획확인서]
        신청지: 부산광역시 사상구 괘법동 560-1
        국토의 계획 및 이용에 관한 법률:
        일반상업지역, 방화지구, 지구단위계획구역, 가로구역별 최고높이 제한지역
        다른 법령 등에 따른 지역:
        상대보호구역
        """
        b_data = parse_building_register_title(sample_building)
        l_data = parse_land_use_plan(sample_land_plan)

        merged = merge_building_and_land_documents(b_data, land_use_data=l_data)

        # 16번 사용승인일: 건축물대장의 2018년 06월 15일이 100% 보존되어야 함
        self.assertEqual(merged.get("approval_date"), "2018년 06월 15일")

        # 14번 용도지역: 토지이용계획상의 용도지역
        self.assertEqual(merged.get("zone_region"), "일반상업지역")

        # 14번 용도지구: 국토계획법 용도지구·용도구역만 추출 (타법령 규제 제외)
        dist = merged.get("zone_district", "")
        self.assertIn("방화지구", dist)
        self.assertIn("지구단위계획구역", dist)
        self.assertNotIn("가로구역별 최고높이 제한지역", dist)
        self.assertNotIn("상대보호구역", dist)

    def test_script_document_fusion(self):
        combined_script = """
        [일반건축물대장]
        대지위치: 부산광역시 사상구 괘법동 560-1
        주구조: 철근콘크리트구조
        주용도: 제2종근린생활시설
        사용승인일: 2017-11-20

        [토지이용계획]
        신청지: 부산광역시 사상구 괘법동 560-1
        국토의 계획 및 이용에 관한 법률:
        준주거지역, 방화지구, 지구단위계획구역
        다른 법령 등에 따른 지역:
        상대보호구역
        """
        doc_type, parsed = parse_raw_script_document(combined_script)
        self.assertIn("융합 분석", doc_type)
        self.assertEqual(parsed.get("approval_date"), "2017년 11월 20일")
        self.assertEqual(parsed.get("zone_region"), "준주거지역")
        self.assertIn("방화지구", parsed.get("zone_district", ""))
        self.assertNotIn("상대보호구역", parsed.get("zone_district", ""))

    def test_commercial_window_poster_custom_cards(self):
        from thumbnail_generator import render_a4_window_poster

        custom_cards = [
            ("해당층 / 총층", "2층 / 총 5층"),
            ("공급 및 전용면적", "전용 188.4㎡ / 계약 218.2㎡"),
            ("추천업종", "대형카페 · 음식점 · 베이커리"),
            ("방향 (출입구 기준)", "남향 (주된 출입구 기준)")
        ]

        img = render_a4_window_poster(
            is_commercial=True,
            main_title="괘법동 메인상권 최고의 자리!",
            price_text="임대 1억/990만",
            custom_cards=custom_cards
        )
        self.assertEqual(img.size, (1240, 1754))

    def test_document_type_identification_accuracy(self):
        # 1. 토지이용계획확인서 (대지위치, 도로명주소가 있어도 일반건축물대장으로 오인식되지 않아야 함)
        t_land_use = "토지이용계획확인서\n대지위치: 부산광역시 사상구 괘법동 560-1\n지역: 일반상업지역\n지구: 방화지구"
        self.assertEqual(identify_document_type(t_land_use), "토지이용계획확인원")

        # 2. 토지대장 (대지위치가 있어도 건축물대장으로 오인식되지 않아야 함)
        t_land_reg = "토지대장\n대지위치: 부산광역시 사상구 괘법동 560-1\n지목: 대\n면적: 330.5"
        self.assertEqual(identify_document_type(t_land_reg), "토지대장")

        # 3. 일반건축물대장
        t_bldg = "일반건축물대장\n대지위치: 부산광역시 사상구 괘법동 560-1\n주구조: 철근콘크리트구조\n사용승인일: 2018-06-15"
        self.assertEqual(identify_document_type(t_bldg), "일반건축물대장")

        # 4. 집합건축물대장 전유부
        t_jeon = "집합건축물대장 (전유부분)\n대지위치: 부산시 사상구 덕포동 795\n호명칭: 제2501호\n전유면적: 79.85"
        self.assertEqual(identify_document_type(t_jeon), "집합건축물대장 (전유부)")

    def test_separate_region_and_district_with_spaces(self):
        from document_parser import separate_region_and_district
        reg, dist = separate_region_and_district("일반 상업지역, 방화 지구, 지구단위 계획구역")
        self.assertEqual(reg, "일반상업지역")
        self.assertIn("방화지구", dist)
        self.assertIn("지구단위계획구역", dist)

    def test_approval_date_table_format_not_confused_with_permission_date(self):
        from document_parser import extract_approval_date
        # 표 형태에서 첫 번째 행에 허가일, 착공일, 사용승인일 헤더가 있고 다음 행에 날짜들이 있는 경우
        table_text = """
        [건축물대장 기본정보]
        | 허가일자 | 착공일자 | 사용승인일자 |
        | 2016-03-10 | 2016-04-20 | 2018-06-15 |
        """
        app_date = extract_approval_date(table_text)
        # 반드시 허가일(2016-03-10)이 아닌 사용승인일(2018-06-15)을 추출해야 함
        self.assertEqual(app_date, "2018년 06월 15일")

    def test_standalone_land_use_script_parsing(self):
        sample_txt = """
        [토지이용계획확인원]
        대지위치: 부산광역시 사상구 괘법동 560-1
        면적: 450.5㎡
        국토의 계획 및 이용에 관한 법률:
        준주거지역, 방화지구, 지구단위계획구역
        다른 법령 등에 따른 지역:
        상대보호구역
        """
        doc_type, parsed = parse_raw_script_document(sample_txt)
        self.assertEqual(doc_type, "토지이용계획확인원 스크립트")
        self.assertEqual(parsed.get("zone_region"), "준주거지역")
        self.assertIn("방화지구", parsed.get("zone_district", ""))
        self.assertIsNone(parsed.get("approval_date"))

    def test_parking_breakdown_and_reverse_floor(self):
        sample_bldg = """
        [일반건축물대장]
        대지위치: 부산광역시 사상구 괘법동 560-1
        주구조: 철근콘크리트구조
        주용도: 제1종근린생활시설
        층수: 지하 1층 / 지상 5층
        총주차대수: 12대 (옥내자주식 8대, 옥외 4대)
        승강기: 승용 1대
        사용승인일: 2018-06-15
        """
        res = parse_building_register_title(sample_bldg)
        # 주차대수: 세부내역 중 작은 수가 아닌 총 12대 추출
        self.assertEqual(res.get("parking"), "총 12대 (자주식)")
        # 층수: 지하 1층 / 지상 5층 역순 표기도 총 5층 (지하 1층)으로 정상 추출
        self.assertEqual(res.get("floor_info"), "총 5층 (지하 1층)")
        self.assertEqual(res.get("max_floor"), "5층")
        self.assertEqual(res.get("approval_date"), "2018년 06월 15일")

    def test_commercial_full_flow_fusion(self):
        sample_title = """
        [표제부] (집합건축물대장)
        대지위치: 부산광역시 사상구 괘법동 123-4
        건축물명칭: 사상센트럴타워
        주구조: 철근콘크리트구조
        주용도: 근린생활시설
        층수: 지상 10층 / 지하 2층
        주차장: 총 35대 (자주식 20대, 기계식 15대)
        승강기: 승용 2대
        사용승인일: 2020-10-15
        """
        sample_excl = """
        [전유부] (집합건축물대장)
        대지위치: 부산광역시 사상구 괘법동 123-4
        호명칭: 201호
        층별: 2층
        주용도: 제2종근린생활시설(일반음식점)
        [전유부분]
        층별: 2층 | 면적: 188.4200
        [공용부분]
        층별: 2층 | 용도: 복도, 화장실, 엘리베이터홀 | 면적: 30.1500
        """
        sample_land = """
        [토지이용계획]
        신청지: 부산광역시 사상구 괘법동 123-4
        국토의 계획 및 이용에 관한 법률:
        일반상업지역, 방화지구, 시가지경관지구
        """
        t_data = parse_building_register_title(sample_title)
        e_data = parse_building_register_exclusive(sample_excl)
        l_data = parse_land_use_plan(sample_land)

        b_merged = merge_building_registers(t_data, e_data)
        final_merged = merge_building_and_land_documents(b_merged, land_use_data=l_data)

        self.assertEqual(final_merged.get("floor_info"), "2층 / 10층")
        self.assertEqual(t_data.get("floor_info"), "총 10층 (지하 2층)")
        self.assertEqual(final_merged.get("area_exclusive"), "188.42")
        self.assertEqual(final_merged.get("area_supply"), "218.57")
        self.assertEqual(final_merged.get("approval_date"), "2020년 10월 15일")
        self.assertEqual(final_merged.get("zone_region"), "일반상업지역")
        self.assertIn("방화지구", final_merged.get("zone_district", ""))
        self.assertIn("총 35대", final_merged.get("parking", ""))

    def test_poster_custom_contact_text_rendering(self):
        from thumbnail_generator import render_a4_window_poster

        # 1. 사용자가 직접 소속공인중개사 문구를 넣은 경우
        img_custom = render_a4_window_poster(
            is_commercial=False,
            main_title="사상 중흥S-클래스",
            office_tel="010-9667-4201",
            assistant_phone="담당자 하승원팀장 010-9605-1030"
        )
        self.assertEqual(img_custom.size, (1240, 1754))

        # 2. 미입력 시 기본 문구 '기타 상담문의'로 렌더링
        img_default = render_a4_window_poster(
            is_commercial=True,
            main_title="괘법동 코너 상가",
            office_tel="010-9667-4201",
            assistant_phone=""
        )
        self.assertEqual(img_default.size, (1240, 1754))

    def test_three_way_official_documents_fusion(self):
        """건축물대장 + 토지대장 + 토지이용계획원 3종 공적장부 융합 정밀 검증"""
        from document_parser import parse_land_register

        bldg_text = """
        [집합건축물대장 (전유부분)]
        대지위치: 부산광역시 사상구 괘법동 560-1
        건축물명칭: 사상빌딩
        동명칭및호명칭: 제101호
        주용도: 제1종근린생활시설(소매점)
        전유부분: 제1층 제101호 82.64㎡
        공용부분: 계단실 및 복도 42.36㎡
        사용승인일: 2018-06-15
        """
        land_reg_text = """
        [토지대장]
        소재지: 부산광역시 사상구 괘법동 560-1
        지목: 대
        면적: 500.0㎡
        개별공시지가: 3,500,000원
        """
        land_use_text = """
        [토지이용계획확인서]
        소재지: 부산광역시 사상구 괘법동 560-1
        지목: 대
        면적: 500.0㎡
        지역·지구 등 지정여부: [국토의 계획 및 이용에 관한 법률] 일반상업지역, 방화지구, 지구단위계획구역
        """
        # 1. 개별 파싱 및 융합 테스트
        b_data = parse_building_register_exclusive(bldg_text)
        lr_data = parse_land_register(land_reg_text)
        lu_data = parse_land_use_plan(land_use_text)

        merged = merge_building_and_land_documents(b_data, land_use_data=lu_data, land_reg_data=lr_data)

        # 검증 1: 건축물대장 전용면적(82.64)이 토지면적(500.0)으로 덮어써지지 않고 100% 보존
        self.assertEqual(merged.get("area_exclusive"), "82.64")
        self.assertEqual(merged.get("area_supply"), "125.00")
        self.assertEqual(merged.get("land_area"), "500.0")

        # 검증 2: 건축물 주용도가 '토지 (지목: 대)'로 바뀌지 않고 '제1종근린생활시설'로 100% 보존
        self.assertIn("근린생활시설", merged.get("building_use", ""))
        self.assertNotIn("토지", merged.get("building_use", ""))

        # 검증 3: 사용승인일(16번)이 건축물대장의 2018년 06월 15일로 100% 보존
        self.assertEqual(merged.get("approval_date"), "2018년 06월 15일")

        # 검증 4: 14번 용도지역 및 용도지구가 토지이용계획원에서 정확히 분리 추출 반영
        self.assertEqual(merged.get("zone_region"), "일반상업지역")
        self.assertIn("방화지구", merged.get("zone_district", ""))
        self.assertIn("지구단위계획구역", merged.get("zone_district", ""))

        # 검증 5: 공시지가가 토지대장에서 반영
        self.assertEqual(merged.get("official_price"), "3,500,000원/㎡")

        # 검증 6: 상가 비주거용이므로 방수가 아닌 화장실로 정제
        self.assertEqual(merged.get("room_bath"), "해당사항 없음 (상가)")
        self.assertIn("화장실", merged.get("restroom", ""))

        # 2. 통합 복사 붙여넣기(스크립트) 융합 테스트
        combined_all = bldg_text + "\n" + land_reg_text + "\n" + land_use_text
        doc_type, parsed_all = parse_raw_script_document(combined_all)

        self.assertIn("융합 분석", doc_type)
        self.assertEqual(parsed_all.get("area_exclusive"), "82.64")
        self.assertIn("근린생활시설", parsed_all.get("building_use", ""))
        self.assertEqual(parsed_all.get("approval_date"), "2018년 06월 15일")
        self.assertEqual(parsed_all.get("zone_region"), "일반상업지역")
        self.assertEqual(parsed_all.get("official_price"), "3,500,000원/㎡")

    def test_ocr_noisy_location_and_crawl_fusion(self):
        from document_parser import merge_crawled_and_document_data, extract_approval_date

        # 실제 OCR에서 발생한 가로 표 열 넘침 재현 테스트
        noisy_ocr_text = """
        집합건축물대장(표제부)
        발급일: 2026-12-02
        대지위치  부산광역시 사상구 덕포동        BE 사상중흥에스-클래     5        * 08/0가구/192세대
        층수: 지상 36층 / 지하 3층
        변동일: 2023-07-28
        허가일 | 착공일 | 사용승인일
        2020-03-10 | 2020-04-15 | 2023-07-19
        """
        doc_res = parse_building_register_title(noisy_ocr_text)
        # 1) 주소에 OCR 노이즈(BE, *, 08/0가구/192세대)가 절대 포함되지 않아야 함
        self.assertNotIn("BE", doc_res.get("location", ""))
        self.assertNotIn("가구", doc_res.get("location", ""))
        self.assertNotIn("192세대", doc_res.get("location", ""))
        self.assertIn("부산광역시 사상구 덕포동", doc_res.get("location", ""))

        # 2) 사용승인일: 발급일(2026-12-02)이나 변동일(2023-07-28)이 아닌 실제 사용승인일(2023-07-19) 추출
        self.assertEqual(extract_approval_date(noisy_ocr_text), "2023년 07월 19일")
        self.assertEqual(doc_res.get("approval_date"), "2023년 07월 19일")

        # 3) 네이버 크롤링 데이터와 병합 시:
        #    - 가격(5억 8,000만 원)은 네이버 원본 100% 보존
        #    - 대장 OCR 주소에 지번 숫자가 빠졌으므로 네이버 완전 주소(덕포동 795) 유지
        #    - 층수는 '총 36층 / 36층'으로 망가지지 않고 '25층 / 36층' 유지
        #    - 사용승인일은 대장에서 실제 추출된 2023년 07월 19일 최우선 반영
        crawled = {
            "location": "부산시 사상구 덕포동 795 (사상중흥S-클래스 105동)",
            "price_text": "5억 8,000만 원",
            "trade_type": "매매",
            "floor_info": "25층 / 36층",
            "approval_date": "2023년 07월 28일",
            "parking": "총 1,685대 (세대당 1.07대)",
            "households": "총 1,572세대",
            "building_use": "공동주택",
        }
        merged = merge_crawled_and_document_data(crawled, doc_res)
        self.assertEqual(merged["price_text"], "5억 8,000만 원")
        self.assertIn("덕포동 795", merged["location"])
        self.assertNotIn("BE", merged["location"])
        self.assertEqual(merged["floor_info"], "25층 / 36층")
        self.assertEqual(merged["approval_date"], "2023년 07월 19일")
        # 4) 12. 총주차대수, 13. 해당면적 세대수, 14. 건축물 용도는 매물번호(네이버) 값 최우선 유지
        self.assertEqual(merged["parking"], "총 1,685대 (세대당 1.07대)")
        self.assertEqual(merged["households"], "총 1,572세대")
        self.assertEqual(merged["building_use"], "공동주택")

    def test_ocr_building_use_header_noise_blocked(self):
        from document_parser import merge_crawled_and_document_data
        noisy_excl = """
        집합건축물대장(전유부)
        대지위치: 부산광역시 사상구 덕포동 795
        구분  층별  구조  용도  면적(079
        전유  25층  철근콘크리트구조  공동주택(아파트)  79.85
        지하주차장  46.8719
        """
        e_res = parse_building_register_exclusive(noisy_excl)
        t_res = parse_building_register_title(noisy_excl)
        # '면적(079' 같은 표 헤더 노이즈가 건축물 용도에 절대 들어가면 안 됨
        self.assertNotIn("면적", e_res.get("building_use", ""))
        self.assertNotIn("079", e_res.get("building_use", ""))
        self.assertIn("공동주택", e_res.get("building_use", ""))
        # '지하주차장 46.8719' 면적 소수점이 주차대수로 오인식되면 안 됨
        self.assertNotEqual(t_res.get("parking"), "46.8719")

        crawled = {
            "parking": "총 1,685대 (세대당 1.07대)",
            "households": "331세대 (총 1,572세대)",
            "building_use": "공동주택",
        }
        merged = merge_crawled_and_document_data(crawled, {"parking": "46.8719", "households": "총 361세대", "building_use": "면적(079"})
        self.assertEqual(merged["parking"], "총 1,685대 (세대당 1.07대)")
        self.assertEqual(merged["households"], "331세대 (총 1,572세대)")
        self.assertEqual(merged["building_use"], "공동주택")

    def test_commercial_fusion_priority_matrix_and_formatting(self):
        from document_parser import merge_crawled_and_document_data, format_commercial_location_dong_only
        from naver_crawler import format_price_manwon
        from commercial_ad_spec import DEFAULT_COMMERCIAL_SPEC_LEASE, get_commercial_spec_table_data

        # 1. 상가 소재지: '동'까지만 정제 및 '일반상가'/중개사무소 오추출 차단
        self.assertEqual(format_commercial_location_dong_only("부산광역시 사상구 괘법동 560-1, 1층"), "부산광역시 사상구 괘법동")
        self.assertEqual(format_commercial_location_dong_only("부산시 사상구 덕포동 795 (사상중흥S-클래스)"), "부산시 사상구 덕포동")
        self.assertEqual(format_commercial_location_dong_only("부산광역시 중구 중앙동4가 15-2"), "부산광역시 중구 중앙동4가")
        self.assertEqual(format_commercial_location_dong_only("일반상가"), "")
        self.assertEqual(format_commercial_location_dong_only("부산 사상구 사상로 212,보배공인중개사사무소"), "")

        # 2. 거래가격 기본단위 '만원' 정규화
        self.assertEqual(format_price_manwon("3,000/150 원"), "보증금 3,000만원 / 월세 150만원")
        self.assertEqual(format_price_manwon("3000/150"), "보증금 3,000만원 / 월세 150만원")
        self.assertEqual(format_price_manwon("5000"), "5,000만원")
        self.assertEqual(format_price_manwon("3억 5,000 원"), "3억 5,000만원")

        # 3. 동시 입력 우선순위 매트릭스 검증
        crawled = {
            "location": "부산광역시 사상구 감전동 100",
            "area_exclusive": "57.0",
            "area_supply": "68.5",
            "parking": "총 2대",
            "building_use": "제2종 근린생활시설",
            "zone_region": "준공업지역",
            "zone_district": "일반미관지구",
            "structure": "조적조",
            "approval_date": "1995년 01월 01일",
            "price_text": "보증금 3,000만원 / 월세 150만원",
            "trade_type": "월세",
        }
        doc = {
            "location": "부산광역시 사상구 괘법동 560-1",
            "area_exclusive": "320.0",
            "area_supply": "410.0",
            "parking": "총 12대",
            "building_use": "제1종 근린생활시설",
            "zone_region": "일반상업지역",
            "zone_district": "방화지구, 지구단위계획구역",
            "structure": "철근콘크리트구조",
            "approval_date": "2018년 06월 15일",
        }
        fused = merge_crawled_and_document_data(crawled, doc)
        # 면적 -> 매물번호 최우선
        self.assertEqual(fused["area_exclusive"], "57.0")
        self.assertEqual(fused["area_supply"], "68.5")
        # 총주차대수 -> 건축물대장 최우선
        self.assertEqual(fused["parking"], "총 12대")
        # 건축물용도 -> 매물번호 최우선
        self.assertEqual(fused["building_use"], "제2종 근린생활시설")
        # 용도지구/용도지역 -> 토지이용계획원 최우선
        self.assertEqual(fused["zone_region"], "일반상업지역")
        self.assertEqual(fused["zone_district"], "방화지구, 지구단위계획구역")
        # 주구조 -> 건축물대장 최우선
        self.assertEqual(fused["structure"], "철근콘크리트구조")
        # 사용승인일 -> 건축물대장 최우선
        self.assertEqual(fused["approval_date"], "2018년 06월 15일")
        # 권리금 -> 매물번호에 없으면 공란('')
        self.assertEqual(fused["premium_fee"], "")

        # 4. 건축물대장 미첨부 시 -> 매물번호 기준 그대로 유지
        only_crawl = merge_crawled_and_document_data(crawled, {})
        self.assertEqual(only_crawl["parking"], "총 2대")
        self.assertEqual(only_crawl["structure"], "조적조")
        self.assertEqual(only_crawl["zone_district"], "일반미관지구")
        self.assertEqual(only_crawl["premium_fee"], "")

        # 5. 건축물용도가 매물번호에 없으면 건축물대장으로 보완
        fused_fallback = merge_crawled_and_document_data({"area_exclusive": "57.0", "building_use": ""}, doc)
        self.assertEqual(fused_fallback["building_use"], "제1종 근린생활시설")

        # 5-1. 토지대장의 floor_info('- / -')가 크롤링 층수('1층 / 4층')를 덮어쓰지 않아야 함
        fused_land = merge_crawled_and_document_data(
            {"floor_info": "1층 / 4층", "area_exclusive": "57.0"},
            {"floor_info": "- / -", "zone_region": "일반상업지역"},
        )
        self.assertEqual(fused_land["floor_info"], "1층 / 4층")

        # 6. 상가 기본값: 현재/추천업종 & 권리금 공란
        self.assertEqual(DEFAULT_COMMERCIAL_SPEC_LEASE["current_use"], "")
        self.assertEqual(DEFAULT_COMMERCIAL_SPEC_LEASE["recommended_use"], "")
        self.assertEqual(DEFAULT_COMMERCIAL_SPEC_LEASE["premium_fee"], "")
        items = get_commercial_spec_table_data(DEFAULT_COMMERCIAL_SPEC_LEASE)
        biz_item = [it for it in items if it["num"] == 12][0]
        prem_item = [it for it in items if it["num"] == 8][0]
        self.assertEqual(biz_item["val"], "")
        self.assertEqual(prem_item["val"], "")

    def test_land_use_legend_isolation_and_ocr_register_fixes(self):
        """토지이용계획원 범례 오염 원천 차단 + 도로명주소/OCR잡음 배제 + 주구조/사용승인일/관리비 정밀 검증"""
        from document_parser import (
            format_location_dong_only,
            merge_crawled_and_document_data,
            extract_approval_date,
        )
        from naver_crawler import parse_naver_next_hydration

        # 1. 토지이용계획확인원에 확인도면 범례·2페이지 행위제한 안내(모든 용도지역/지구 나열)가 붙어도 실제 필지 지정사항만 추출
        land_use_with_legend = """
        토지이용계획확인원
        소재지: 부산광역시 사상구 괘법동 271-21
        지목: 대 | 면적: 215.4㎡
        지역·지구 등 지정여부
        「국토의 계획 및 이용에 관한 법률」에 따른 지역·지구 등
        도시지역, 일반상업지역, 방화지구
        다른 법령 등에 따른 지역·지구 등
        가로구역별 최고높이 제한지역, 상대보호구역, 비행안전제6구역, 가축사육제한구역<가축분뇨의 관리 및 이용에 관한 법률>

        확인도면 (축척 1/1,200)
        범례: 제1종전용주거지역, 제2종전용주거지역, 제1종일반주거지역, 제2종일반주거지역, 제3종일반주거지역,
        준주거지역, 중심상업지역, 근린상업지역, 고도지구, 지구단위계획구역, 개발제한구역
        --- PAGE BREAK ---
        지역·지구별 행위제한 내용
        제1종전용주거지역, 제2종전용주거지역, 경관지구 ...
        """
        lu_res = parse_land_use_plan(land_use_with_legend)
        self.assertEqual(lu_res.get("zone_region"), "일반상업지역")
        self.assertEqual(lu_res.get("zone_district"), "방화지구")
        self.assertNotIn("도시지역", lu_res.get("zone_region", ""))
        self.assertNotIn("제1종전용주거지역", lu_res.get("zone_region", ""))
        self.assertNotIn("가로구역별 최고높이 제한지역", lu_res.get("zone_district", ""))
        self.assertNotIn("상대보호구역", lu_res.get("zone_district", ""))
        self.assertNotIn("비행안전제6구역", lu_res.get("zone_district", ""))
        self.assertNotIn("가축사육제한구역", lu_res.get("zone_district", ""))
        self.assertNotIn("고도지구", lu_res.get("zone_district", ""))

        # 2. 도로명주소 + OCR 영문 깨짐 차단 및 지번주소 동까지만 추출
        self.assertEqual(format_location_dong_only("부산광역시 사상구 사상로224번길 13 (Sartre ane oxice)"), "")
        self.assertEqual(format_location_dong_only("부산광역시 사상구 사상로224번길 13 (괘법동)"), "부산광역시 사상구 괘법동")
        self.assertEqual(format_location_dong_only("부산광역시 사상구 덕포동 795 (사상중흥S-클래스 105동)"), "부산광역시 사상구 덕포동")

        # 3. 일반건축물대장 OCR 표 (1980년대 철근콘크리트조, 띄어쓰기 날짜, 도로명+지번 혼재)
        ocr_bldg = """
        일반건축물대장(갑)
        대지위치 | 지번 | 도로명주소
        부산광역시 사상구 괘법동 | 271-21 | 부산광역시 사상구 사상로224번길 13 (Sartre ane oxice)
        주구조 | 지붕 | 주용도
        철근 콘크리트 조 | 슬래브 | 제2종근린생활시설
        허가일 | 착공일 | 사용승인
        1988 01 15 | 1988 02 10 | 1988 09 30
        총주차대수: 2대
        """
        b_res = parse_building_register_title(ocr_bldg)
        self.assertEqual(b_res.get("structure"), "철근콘크리트조")
        self.assertEqual(b_res.get("approval_date"), "1988년 09월 30일")
        self.assertIn("근린생활시설", b_res.get("building_use", ""))
        self.assertEqual(format_location_dong_only(b_res.get("location", "")), "부산광역시 사상구 괘법동")
        self.assertNotIn("Sartre", b_res.get("location", ""))

        # 4. 크롤링 관리비/세부내역 및 지번주소 보존 (OCR이 도로명주소만 잡았어도 네이버 지번주소 보호)
        crawled_comm = {
            "location": "부산광역시 사상구 괘법동",
            "maintenance_fee": "월 15만 원",
            "maintenance_detail": "관리규약 등에 따라 부과 (포함항목: 공용, 수도)",
            "area_exclusive": "57.0",
        }
        doc_only_road = {"location": "부산광역시 사상구 사상로224번길 13 (Sartre ane oxice)"}
        fused_keep = merge_crawled_and_document_data(crawled_comm, doc_only_road)
        self.assertEqual(fused_keep["location"], "부산광역시 사상구 괘법동")
        self.assertEqual(fused_keep["maintenance_fee"], "월 15만 원")
        self.assertEqual(fused_keep["maintenance_detail"], "관리규약 등에 따라 부과 (포함항목: 공용, 수도)")

        # 5. 네이버 hydration 상가 파싱: buildingUse / buildingConjunctionDate / warrantyAmount / legalDivisionNumber
        import json
        payload = {
            "queries": [
                {
                    "queryKey": ["getArticleKeyQueryOptions", {"articleNumber": "2663594696"}],
                    "state": {"data": {"result": {"type": {"tradeType": "B2"}, "address": {"legalDivisionNumber": "2653010400"}}}}
                },
                {
                    "queryKey": ["getArticleBasicInfoQueryOptions", {"articleNumber": "2663594696"}],
                    "state": {"data": {"result": {
                        "priceInfo": {"tradeType": "B2", "warrantyAmount": 30000000, "rentAmount": 1500000},
                        "detailInfo": {
                            "facilityInfo": {"buildingConjunctionDate": "19880930", "totalParkingCount": 2},
                            "articleDetailInfo": {"articleName": "일반상가", "buildingUse": "제2종 근린생활시설"},
                            "spaceInfo": {"floorInfo": {"targetFloor": "1", "totalFloor": "4"}, "direction": "EE"},
                            "sizeInfo": {"supplySpace": 57.0, "exclusiveSpace": 57.0},
                        }
                    }}}
                }
            ]
        }
        escaped = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("\\", "\\\\").replace('"', '\\"')
        fake_html = f'<script>self.__next_f.push([1,"{escaped}"])</script>'
        hyd = parse_naver_next_hydration(fake_html)
        self.assertEqual(hyd.get("building_use"), "제2종 근린생활시설")
        self.assertEqual(hyd.get("approval_date"), "1988년 09월 30일")
        self.assertEqual(hyd.get("location"), "부산광역시 사상구 괘법동")
        self.assertEqual(hyd.get("price_text"), "보증금 3,000만원 / 월세 150만원")

    def test_parse_commercial_proposal_text(self):
        from document_parser import parse_commercial_proposal_text

        sample_proposal = """
        상가 입지·상권 통합 브리핑
        부산광역시 사상구 괘법동 271-21
        임대 조건 (보증금 / 월세)
        3,000만원 / 150만원
        전용면적 / 층수 57.00㎡ 1층 / 4층 · 계약 57.00㎡
        관리비 / 권리금 권리금: 시설권리금 협의
        반경 500m 배후 주거 2,518세대·호 500m 내 42개 단지 확인
        행정동 인구 / 교통 24,260명 괘법동 15,072세대 · 버스 10개
        물건 기본 개요
        도로명 주소 부산광역시 사상구 사상로238번길 14
        실제 건축물 용도 1층 일반음식점
        용도지역 / 지구단위 일반상업지역 / 지구단위계획구역
        전용 / 계약면적 전용 57.00㎡ / 계약 57.00㎡
        해당층 / 주차대수 1층 / 4층 / 주차 총 2대
        사용승인일 / 주구조 1988-09-30 / 철근콘크리트구조
        데이터 기반 추천 업종 TOP 3
        TOP 1 일식 참치·사시미 전문점 또는 프리미엄 오뎅바  참치·사시미·오뎅바 (영업승계 가능)
        TOP 2 퓨전 요리주점 / 수제맥주 전문점  퓨전 요리주점 (오피스텔 배후 2차 수요)
        TOP 3 캐주얼 덮밥 및 캐주얼 일식당 (1인 셰프 레스토랑)  캐주얼 덮밥·일식
        핵심 입지 및 상권 분석 요약
        교통·입지 서부터미널(230m)·사상역(368m)·버스 10개소 인접 초역세권
        배후·수요 1~2인 가구(세대당 1.61명)·500m 오피스텔 1,139호 밀집
        동선 시너지 주간(병원 21·학원 10) + 야간(환승·배후) 1·2차 연계 수요
        추천 전략 전용 57.00㎡ 무권리 점포 — 참치·요리주점·일식 적합
        """
        res = parse_commercial_proposal_text(sample_proposal)
        self.assertEqual(res.get("location"), "부산광역시 사상구 괘법동")
        self.assertFalse(res.get("is_sale"))
        self.assertEqual(res.get("floor_info"), "1층 / 4층")
        self.assertEqual(res.get("parking"), "총 2대")
        self.assertEqual(res.get("structure"), "철근콘크리트구조")
        self.assertEqual(res.get("approval_date"), "1988년 09월 30일")
        self.assertIn("2,518세대", res.get("comm_lease_top_badge", ""))
        self.assertIn("일반음식점", res.get("comm_lease_cp_top", ""))
        self.assertIn("괘법동 1층", res.get("comm_lease_main_title", ""))
        self.assertIn("전용 57㎡", res.get("comm_lease_spec1", ""))
        self.assertNotIn("평", res.get("comm_lease_spec1", ""))
        self.assertIn("3,000만 / 월세 150만", res.get("comm_lease_spec1", ""))
        self.assertIn("추천 :", res.get("comm_lease_spec2", ""))
        self.assertIn("일식", res.get("comm_lease_spec2", ""))
        self.assertEqual(res.get("comm_lease_pin_bubble"), "배후 2,518세대!")

    def test_sanitize_area_to_m2(self):
        from thumbnail_generator import sanitize_area_to_m2

        self.assertEqual(sanitize_area_to_m2("전용 25평 | 보증금 3,000만 / 월 180만"), "전용 82.64㎡ | 보증금 3,000만 / 월 180만")
        self.assertEqual(sanitize_area_to_m2("전용 17.2평(57㎡) | 보증금 3,000만"), "전용 57㎡ | 보증금 3,000만")
        self.assertEqual(sanitize_area_to_m2("대지 660㎡ / 연면적 396㎡ (120평)"), "대지 660㎡ / 연면적 396㎡")
        self.assertEqual(sanitize_area_to_m2("토지 면적 238.8㎡ (약 72.2평)"), "토지 면적 238.8㎡")
        # 지명·일반명사('신평동', '구평동', '평면도')는 절대 변형되지 않아야 함
        self.assertEqual(sanitize_area_to_m2("사하구 신평동 · 구평동 1층 평면도"), "사하구 신평동 · 구평동 1층 평면도")

    def test_building_register_priority_multiline_parking_approval_structure(self):
        """정부24 다중행 주차장 합산(승강기 열 격리·0대 포함), 띄어쓰기 헤더 사용승인일, 주구조 최우선 반영 검증"""
        from document_parser import (
            parse_general_building_register,
            merge_crawled_and_document_data,
        )

        # 1) 다중 행 주차장(옥내 2대 + 다음 줄 옥외 1대 = 총 3대, 우측 승강기 승용 1대 불포함) + 띄어쓰기 헤더 2개 날짜 + 주구조
        gov24_bldg_text = """
        일 반 건 축 물 대 장 (갑)
        대지위치 | 부산광역시 사상구 괘법동 271-21
        주 구 조 | 주 용 도 | 층 수
        철근콘크리트구조 | 제2종근린생활시설 | 지하1층/지상4층
        주차장 | 옥내기계식 | 0 대 | 0 ㎡ | 옥내자주식 | 2 대 | 23.0 ㎡ | 승강기 | 승용 1대
        옥외기계식 | 0 대 | 0 ㎡ | 옥외자주식 | 1 대 | 11.5 ㎡ | 비상용 0대
        허 가 일 | 착 공 일 | 사 용 승 인 일
        1988.03.12 |  | 1988.09.30
        건축물현황
        지상4층 | 경량철골구조 | 제2종근린생활시설 | 45.0
        """
        parsed = parse_general_building_register(gov24_bldg_text)
        self.assertEqual(parsed.get("approval_date"), "1988년 09월 30일")
        self.assertEqual(parsed.get("structure"), "철근콘크리트구조")
        self.assertEqual(parsed.get("parking"), "총 3대 (자주식)")
        self.assertTrue(parsed.get("parking_from_register"))

        crawled_comm = {
            "location": "부산광역시 사상구 괘법동 271-21",
            "area_exclusive": "57.0",
            "area_supply": "65.0",
            "building_use": "제2종 근린생활시설",
            "approval_date": "1990년 01월 01일",
            "structure": "벽돌조",
            "parking": "총 1대",
            "price_text": "보증금 3,000만원 / 월세 150만원",
            "premium_fee": "무권리",
        }
        fused = merge_crawled_and_document_data(crawled_comm, parsed)
        self.assertEqual(fused["approval_date"], "1988년 09월 30일")
        self.assertEqual(fused["structure"], "철근콘크리트구조")
        self.assertEqual(fused["parking"], "총 3대 (자주식)")
        self.assertEqual(fused["area_exclusive"], "57.0")
        self.assertEqual(fused["premium_fee"], "무권리")

        # 2) 건축물대장 공부상 주차장이 명시적으로 0대인 경우 네이버 추정 주차대수('총 2대')를 덮어써서 '총 0대' 반영
        gov24_zero_pk_text = """
        일 반 건 축 물 대 장 (갑)
        대지위치: 부산광역시 사상구 감전동 123-4
        주구조: 시멘트벽돌구조   주용도: 제1종근린생활시설
        주차장 옥내기계식 0대(0㎡) 옥내자주식 0대(0㎡)
        옥외기계식 0대(0㎡) 옥외자주식 0대(0㎡)
        사용승인일: 1982.05.20
        """
        parsed_zero = parse_general_building_register(gov24_zero_pk_text)
        self.assertEqual(parsed_zero.get("parking"), "총 0대")
        self.assertTrue(parsed_zero.get("parking_from_register"))
        self.assertEqual(parsed_zero.get("structure"), "시멘트벽돌구조")
        self.assertEqual(parsed_zero.get("approval_date"), "1982년 05월 20일")

        fused_zero = merge_crawled_and_document_data({"parking": "총 2대", "structure": "철근콘크리트", "approval_date": "1985년 01월 01일"}, parsed_zero)
        self.assertEqual(fused_zero["parking"], "총 0대")
        self.assertTrue(fused_zero.get("parking_from_register"))
        self.assertEqual(fused_zero["structure"], "시멘트벽돌구조")
        self.assertEqual(fused_zero["approval_date"], "1982년 05월 20일")

    def test_thumbnail_design_and_layout_modes_apply_distinct_pixels(self):
        """상가(임차·매매) 및 주거/공장 썸네일에서 디자인 모드와 레이아웃 모드 변경 시 실제 픽셀이 즉시 달라지는지 검증"""
        from thumbnail_generator import (
            render_thumbnail,
            render_commercial_lease_thumbnail,
            render_commercial_sale_thumbnail,
        )
        from design_manager import DEFAULT_DESIGNS

        by_id = {d["id"]: d for d in DEFAULT_DESIGNS}
        gold = by_id["gold_luxury"]
        emerald = by_id["emerald_nature"]
        red = by_id["red_impact"]
        orange = by_id["orange_signature"]

        # 1) 상가 임차: 디자인 모드(골드 vs 에메랄드 vs 레드) 및 레이아웃(top_panoramic vs side_wide)
        img_l_gold = render_commercial_lease_thumbnail(
            primary_color=gold["primary_color"], accent_color=gold["accent_color"],
            card_bg=gold["card_bg"], banner_bg=gold["banner_bg"], design_id="gold_luxury",
            layout_mode="top_panoramic",
        )
        img_l_emerald = render_commercial_lease_thumbnail(
            primary_color=emerald["primary_color"], accent_color=emerald["accent_color"],
            card_bg=emerald["card_bg"], banner_bg=emerald["banner_bg"], design_id="emerald_nature",
            layout_mode="top_panoramic",
        )
        img_l_side = render_commercial_lease_thumbnail(
            primary_color=emerald["primary_color"], accent_color=emerald["accent_color"],
            card_bg=emerald["card_bg"], banner_bg=emerald["banner_bg"], design_id="emerald_nature",
            layout_mode="side_wide", photo_width_ratio=0.68,
        )
        self.assertNotEqual(img_l_gold.tobytes(), img_l_emerald.tobytes())
        self.assertNotEqual(img_l_emerald.tobytes(), img_l_side.tobytes())

        # 2) 상가 매매: 디자인 모드(골드 vs 레드) 및 레이아웃(top_panoramic vs side_standard)
        img_s_gold = render_commercial_sale_thumbnail(
            primary_color=gold["primary_color"], accent_color=gold["accent_color"],
            card_bg=gold["card_bg"], banner_bg=gold["banner_bg"], design_id="gold_luxury",
            layout_mode="top_panoramic",
        )
        img_s_red = render_commercial_sale_thumbnail(
            primary_color=red["primary_color"], accent_color=red["accent_color"],
            card_bg=red["card_bg"], banner_bg=red["banner_bg"], design_id="red_impact",
            layout_mode="top_panoramic",
        )
        img_s_side = render_commercial_sale_thumbnail(
            primary_color=red["primary_color"], accent_color=red["accent_color"],
            card_bg=red["card_bg"], banner_bg=red["banner_bg"], design_id="red_impact",
            layout_mode="side_standard",
        )
        self.assertNotEqual(img_s_gold.tobytes(), img_s_red.tobytes())
        self.assertNotEqual(img_s_red.tobytes(), img_s_side.tobytes())

        # 3) 일반 썸네일(아파트/주택/공장): 오렌지 vs 에메랄드 vs 레드
        img_r_org = render_thumbnail(
            primary_color=orange["primary_color"], accent_color=orange["accent_color"],
            card_bg=orange["card_bg"], design_id="orange_signature", layout_mode="top_panoramic",
        )
        img_r_em = render_thumbnail(
            primary_color=emerald["primary_color"], accent_color=emerald["accent_color"],
            card_bg=emerald["card_bg"], design_id="emerald_nature", layout_mode="top_panoramic",
        )
        self.assertNotEqual(img_r_org.tobytes(), img_r_em.tobytes())


if __name__ == "__main__":
    unittest.main()
