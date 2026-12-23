"""
매물 보관함 관리 모듈 (storage_manager.py)
- 형식: 작성일자_매물번호_매물종류.json (예: 20261126_2664012103_아파트.json)
- 보관 대상:
  1) 썸네일 설정 및 제원 데이터 (Thumbnail)
  2) 창문부착용 A4 포스터 데이터 (Poster A4)
  3) 중개대상물 인터넷 표시·광고 16대/18대 필수 점검항목 데이터 (Property Ad Spec)
  4) 부가정보: 저장일시, 매물상태(진행중/거래완료/보류), 메모
- 기능:
  - 신규 매물 보관 / 업데이트
  - 보관 매물 목록 조회 및 검색
  - 매물 불러오기 (데이터 복원 딕셔너리 생성)
  - 매물 삭제
  - ZIP 백업 다운로드 및 복원 업로드 (Streamlit Cloud 환경 대응)
"""

import os
import io
import re
import time
import json
import base64
import zipfile
import datetime
from typing import Dict, Any, List, Tuple, Optional

_BUNDLE_SNAPSHOT_FIX_V2 = True

try:
    import requests
except ImportError:
    requests = None

try:
    import gsheet_storage
except ImportError:
    gsheet_storage = None

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STORAGE_DIR = os.path.join(BASE_DIR, "saved_records")


def _is_remote_storage_allowed() -> bool:
    """단위 테스트에서 STORAGE_DIR을 임시 디렉토리로 덮어쓴 경우 원격 저장소 호출을 차단하여 테스트를 격리합니다."""
    default_dir = os.path.join(BASE_DIR, "saved_records")
    return os.path.abspath(STORAGE_DIR) == os.path.abspath(default_dir)


def _use_gsheet() -> bool:
    return bool(_is_remote_storage_allowed() and gsheet_storage is not None and gsheet_storage.is_gsheet_configured())

# 매물 종류 영문 -> 한글 라벨 매핑
PROP_TYPE_LABELS = {
    "apt": "아파트",
    "house": "주택",
    "comm": "상가",
    "factory": "공장"
}

PROP_LABEL_TO_TYPE = {
    "아파트": "apt",
    "오피스텔": "apt",
    "주택": "house",
    "상가": "comm",
    "공장": "factory",
    "토지": "factory"
}


def _get_ivy_storage_config() -> Tuple[str, str]:
    """
    Streamlit Secrets 또는 환경변수에서 이미 설정된 아이비 서버 주소(NAVER_PROXY_URL)와 키(NAVER_PROXY_KEY)를 가져옵니다.
    단위 테스트에서 STORAGE_DIR을 임시 디렉토리로 덮어쓴 경우 원격 호출을 건너뛰어 로컬 테스트를 보호합니다.
    """
    default_dir = os.path.join(BASE_DIR, "saved_records")
    if os.path.abspath(STORAGE_DIR) != os.path.abspath(default_dir):
        return "", ""

    url = os.environ.get("NAVER_PROXY_URL", "").strip()
    key = os.environ.get("NAVER_PROXY_KEY", "").strip()
    if not url:
        try:
            import streamlit as st
            if hasattr(st, "secrets"):
                url = str(st.secrets.get("NAVER_PROXY_URL", "")).strip()
                key = str(st.secrets.get("NAVER_PROXY_KEY", key)).strip()
        except Exception:
            pass
    return url.rstrip("/"), key


def _ivy_storage_call(
    method: str,
    endpoint: str,
    params: Optional[Dict[str, Any]] = None,
    payload: Optional[Dict[str, Any]] = None,
    timeout: float = 5.0
) -> Tuple[bool, Dict[str, Any]]:
    """아이비 서버 영구 매물보관함 REST API(/storage/*) 호출 헬퍼"""
    if requests is None:
        return False, {"message": "requests 모듈 없음"}
    url, key = _get_ivy_storage_config()
    if not url:
        return False, {"message": "아이비 서버 미설정"}

    req_params = dict(params or {})
    if key:
        req_params["key"] = key
    headers = {"X-Auth-Key": key} if key else {}
    full_url = f"{url}{endpoint}"
    try:
        if method.upper() == "POST":
            r = requests.post(full_url, params=req_params, json=payload or {}, headers=headers, timeout=timeout)
        else:
            r = requests.get(full_url, params=req_params, headers=headers, timeout=timeout)
        if r.status_code == 200:
            j = r.json()
            if j.get("success", False) or j.get("status") == "ok":
                return True, j
            return False, j
        return False, {"status_code": r.status_code, "message": f"HTTP {r.status_code}"}
    except Exception as e:
        return False, {"message": str(e)}


def check_ivy_storage_status() -> Tuple[bool, str]:
    """아이비 서버의 영구 보관함(/storage/*) 활성 여부를 확인합니다."""
    url, _ = _get_ivy_storage_config()
    if not url:
        return False, "로컬 폴더 모드 (NAVER_PROXY_URL 미설정)"
    ok, data = _ivy_storage_call("GET", "/health", timeout=3.0)
    if ok and data.get("storage_enabled"):
        cnt = data.get("saved_count", 0)
        return True, f"아이비 서버 영구 보관함 연동됨 ({url} · 보관 {cnt}건)"
    if ok:
        return False, f"아이비 서버({url})가 구버전 실행 중 — 서버에 최신 ivy_proxy.py 반영 후 재실행하면 영구 연동됩니다."
    return False, f"아이비 서버({url}) 연결 대기 중 (로컬 임시 모드로 작동)"


def ensure_storage_dir():
    """보관함 폴더가 없으면 자동 생성합니다."""
    if not os.path.exists(STORAGE_DIR):
        os.makedirs(STORAGE_DIR, exist_ok=True)


def sanitize_filename_part(text: str) -> str:
    """윈도우 파일명에 사용 불가능한 특수문자를 안전하게 제거/치환합니다."""
    if not text:
        return "미지정"
    # / \ : * ? " < > | 제거
    cleaned = re.sub(r'[\/\\:\*\?"<>\|\s]+', '_', str(text).strip())
    cleaned = re.sub(r'_+', '_', cleaned).strip('_')
    return cleaned if cleaned else "미지정"


def generate_listing_filename(item_no: str, prop_type: str, date_str: str = None) -> str:
    """
    [매물종류_매물번호_저장날짜.json] 규칙에 따른 표준 파일명을 생성합니다.
    예: 아파트_2664012103_20261127.json
    """
    if not date_str:
        date_str = datetime.datetime.now().strftime("%Y%m%d")
    else:
        # YYYY-MM-DD 등을 YYYYMMDD로 정규화
        date_str = re.sub(r'\D', '', date_str)[:8]
        if len(date_str) < 8:
            date_str = datetime.datetime.now().strftime("%Y%m%d")

    clean_no = sanitize_filename_part(item_no if item_no else "001")
    type_label = PROP_TYPE_LABELS.get(prop_type, prop_type)
    clean_type = sanitize_filename_part(type_label)

    return f"{clean_type}_{clean_no}_{date_str}.json"


def save_listing_record(
    item_no: str,
    prop_type: str,
    thumbnail_data: Dict[str, Any],
    poster_data: Dict[str, Any],
    ad_spec_data: Dict[str, Any],
    status: str = "진행중",
    memo: str = "",
    custom_date_str: str = None,
    overwrite_filename: str = None
) -> Tuple[bool, str, str]:
    """
    매물 1건의 [썸네일, 창문부착용, 중개대상물 정보]를 JSON 파일로 보관합니다.
    - 반환: (성공여부: bool, 안내메시지: str, 파일명: str)
    """
    ensure_storage_dir()

    now_dt = datetime.datetime.now()
    now_str = now_dt.strftime("%Y-%m-%d %H:%M:%S")

    if overwrite_filename and overwrite_filename.endswith(".json"):
        filename = overwrite_filename
    else:
        filename = generate_listing_filename(item_no, prop_type, custom_date_str)

    filepath = os.path.join(STORAGE_DIR, filename)

    # 요약 정보 추출 (목록에서 빠르게 표시하기 위함)
    main_title = (
        thumbnail_data.get("main_title") or 
        poster_data.get("main_title") or 
        poster_data.get("poster_apt_main_title") or 
        poster_data.get("poster_comm_l_title") or 
        ad_spec_data.get("location") or 
        "매물"
    )
    price_text = (
        thumbnail_data.get("thumb_price_text") or 
        ad_spec_data.get("price_text") or 
        poster_data.get("price") or 
        poster_data.get("poster_apt_price") or 
        poster_data.get("poster_comm_l_price") or 
        ""
    )
    location = (
        ad_spec_data.get("location") or 
        ad_spec_data.get("ad_location") or 
        ad_spec_data.get("comm_ad_location") or 
        thumbnail_data.get("location") or 
        ""
    )

    type_label = PROP_TYPE_LABELS.get(prop_type, prop_type)

    record_payload = {
        "version": "1.0",
        "file_id": filename.replace(".json", ""),
        "filename": filename,
        "saved_at": now_str,
        "item_no": str(item_no or ""),
        "prop_type": prop_type,
        "prop_type_label": type_label,
        "status": status,
        "memo": memo,
        "summary": {
            "main_title": str(main_title),
            "price_text": str(price_text),
            "location": str(location),
            "trade_type": str(ad_spec_data.get("trade_type") or ad_spec_data.get("ad_trade_type") or thumbnail_data.get("thumb_trade_type") or "매매")
        },
        "thumbnail_data": thumbnail_data or {},
        "poster_data": poster_data or {},
        "ad_spec_data": ad_spec_data or {}
    }

    local_saved = False
    local_err = ""
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(record_payload, f, ensure_ascii=False, indent=2)
        local_saved = True
    except Exception as e:
        local_err = str(e)

    # 1순위: 구글 드라이브(구글 시트) 영구 보관함 저장
    if _use_gsheet():
        gs_ok, gs_msg = gsheet_storage.gsheet_save_record(filename, record_payload)
        if gs_ok:
            return True, gs_msg, filename

    # 2순위: 아이비 서버 영구 보관함 동시 저장
    ivy_ok, ivy_res = _ivy_storage_call(
        "POST",
        "/storage/save",
        payload={"filename": filename, "record": record_payload},
        timeout=6.0
    )
    if ivy_ok:
        return True, f"매물 [{filename}] 아이비 서버 영구 보관 완료!", filename

    if local_saved:
        return True, f"매물 [{filename}] 보관 완료!", filename
    return False, f"매물 저장 실패: {local_err or ivy_res.get('message', '알 수 없는 오류')}", ""


def list_saved_listings() -> List[Dict[str, Any]]:
    """
    보관된 매물 전체 목록을 최신 수정일순으로 정렬하여 반환합니다.
    (1순위: 구글 시트 영구 보관함 -> 2순위: 아이비 서버 -> 3순위: 로컬 폴더)
    """
    if _use_gsheet():
        gs_ok, gs_recs = gsheet_storage.gsheet_list_records()
        if gs_ok:
            return gs_recs

    ivy_ok, ivy_res = _ivy_storage_call("GET", "/storage/list", timeout=5.0)
    if ivy_ok and isinstance(ivy_res.get("records"), list):
        return ivy_res["records"]

    ensure_storage_dir()
    records = []

    try:
        filenames = [f for f in os.listdir(STORAGE_DIR) if f.endswith(".json")]
    except Exception:
        return []

    for fn in filenames:
        fp = os.path.join(STORAGE_DIR, fn)
        try:
            with open(fp, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            # 파일 기본 메타 보강
            summary = data.get("summary", {})
            mtime = os.path.getmtime(fp)
            mtime_str = datetime.datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M")

            records.append({
                "filename": fn,
                "file_id": fn.replace(".json", ""),
                "item_no": data.get("item_no", ""),
                "prop_type": data.get("prop_type", "apt"),
                "prop_type_label": data.get("prop_type_label", "아파트"),
                "status": data.get("status", "진행중"),
                "memo": data.get("memo", ""),
                "saved_at": data.get("saved_at", mtime_str),
                "mtime": mtime,
                "main_title": summary.get("main_title", fn),
                "price_text": summary.get("price_text", ""),
                "location": summary.get("location", ""),
                "trade_type": summary.get("trade_type", "매매")
            })
        except Exception:
            continue

    # 최신 저장순으로 정렬
    records.sort(key=lambda x: x["mtime"], reverse=True)
    return records


def load_listing_record(filename: str) -> Optional[Dict[str, Any]]:
    """
    지정된 파일명의 매물 전체 데이터를 읽어옵니다. (1순위: 구글 시트 -> 2순위: 아이비 서버 -> 3순위: 로컬)
    """
    if _use_gsheet():
        gs_ok, gs_rec = gsheet_storage.gsheet_load_record(filename)
        if gs_ok and isinstance(gs_rec, dict):
            return gs_rec

    ivy_ok, ivy_res = _ivy_storage_call("GET", "/storage/get", params={"filename": filename}, timeout=5.0)
    if ivy_ok and isinstance(ivy_res.get("record"), dict):
        return ivy_res["record"]

    ensure_storage_dir()
    fp = os.path.join(STORAGE_DIR, filename)
    if not os.path.exists(fp):
        return None

    try:
        with open(fp, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def delete_listing_record(filename: str) -> Tuple[bool, str]:
    """
    보관된 매물 파일을 안전하게 삭제합니다. (구글 시트 + 아이비 서버 + 로컬 동시 정리)
    """
    gs_ok = False
    if _use_gsheet():
        gs_ok, _ = gsheet_storage.gsheet_delete_record(filename)

    ivy_ok, _ = _ivy_storage_call("POST", "/storage/delete", payload={"filename": filename}, timeout=5.0)

    ensure_storage_dir()
    fp = os.path.join(STORAGE_DIR, filename)
    local_deleted = False
    if os.path.exists(fp):
        try:
            os.remove(fp)
            local_deleted = True
        except Exception as e:
            if not (gs_ok or ivy_ok):
                return False, f"삭제 실패: {e}"

    if gs_ok or ivy_ok or local_deleted:
        return True, f"매물 [{filename}] 삭제 완료!"
    return False, "삭제할 파일이 존재하지 않습니다."


def update_listing_status(filename: str, new_status: str) -> bool:
    """
    매물 상태(진행중 / 거래완료 / 보류)를 업데이트합니다. (구글 시트 + 아이비 서버 + 로컬 동시 반영)
    """
    gs_ok = False
    if _use_gsheet():
        gs_ok, _ = gsheet_storage.gsheet_update_status(filename, new_status)

    ivy_ok, _ = _ivy_storage_call(
        "POST",
        "/storage/status",
        payload={"filename": filename, "status": new_status},
        timeout=5.0
    )

    ensure_storage_dir()
    fp = os.path.join(STORAGE_DIR, filename)
    local_ok = False
    if os.path.exists(fp):
        try:
            with open(fp, "r", encoding="utf-8") as f:
                data = json.load(f)
            data["status"] = new_status
            with open(fp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            local_ok = True
        except Exception:
            pass
    return bool(gs_ok or ivy_ok or local_ok)


def create_backup_zip_bytes(preloaded_records: Optional[List[Dict[str, Any]]] = None) -> bytes:
    """
    보관함의 모든 JSON 파일을 하나의 ZIP 압축 바이너리로 내보냅니다. (구글 시트 + 아이비 서버 + 로컬 지원)
    """
    mem_zip = io.BytesIO()
    written = set()

    with zipfile.ZipFile(mem_zip, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        used_preloaded = False
        if preloaded_records:
            for item in preloaded_records:
                fn = item.get("filename", "")
                raw_rec = item.get("_raw_record")
                if fn and isinstance(raw_rec, dict) and fn not in written:
                    zf.writestr(fn, json.dumps(raw_rec, ensure_ascii=False, indent=2).encode("utf-8"))
                    written.add(fn)
                    used_preloaded = True

        if not used_preloaded and _use_gsheet():
            gs_ok, gs_all = gsheet_storage.gsheet_export_all_records()
            if gs_ok:
                for fn, rec_obj in gs_all:
                    if fn and fn not in written:
                        zf.writestr(fn, json.dumps(rec_obj, ensure_ascii=False, indent=2).encode("utf-8"))
                        written.add(fn)

        ivy_ok, ivy_res = _ivy_storage_call("GET", "/storage/list", timeout=5.0)
        if ivy_ok and isinstance(ivy_res.get("records"), list):
            for rec_meta in ivy_res["records"]:
                fn = rec_meta.get("filename", "")
                if not fn or fn in written:
                    continue
                full_rec = load_listing_record(fn)
                if full_rec:
                    zf.writestr(fn, json.dumps(full_rec, ensure_ascii=False, indent=2).encode("utf-8"))
                    written.add(fn)

        ensure_storage_dir()
        for fn in os.listdir(STORAGE_DIR):
            if fn.endswith(".json") and fn not in written:
                fp = os.path.join(STORAGE_DIR, fn)
                zf.write(fp, arcname=fn)
                written.add(fn)

    mem_zip.seek(0)
    return mem_zip.getvalue()


def restore_from_zip_or_json(file_bytes: bytes, filename: str) -> Tuple[int, str]:
    """
    업로드된 ZIP 또는 JSON 파일로부터 보관함을 복원합니다. (로컬 + 아이비 서버 동시 복원)
    - 반환: (복원된 매물 개수, 안내메시지)
    """
    ensure_storage_dir()
    restored_count = 0

    def _save_restored_item(target_name: str, parsed_obj: dict):
        target_path = os.path.join(STORAGE_DIR, target_name)
        with open(target_path, "w", encoding="utf-8") as f:
            json.dump(parsed_obj, f, ensure_ascii=False, indent=2)
        if _use_gsheet():
            gsheet_storage.gsheet_save_record(target_name, parsed_obj)
        _ivy_storage_call("POST", "/storage/save", payload={"filename": target_name, "record": parsed_obj}, timeout=5.0)

    if filename.endswith(".zip"):
        try:
            mem_zip = io.BytesIO(file_bytes)
            with zipfile.ZipFile(mem_zip, "r") as zf:
                for member in zf.namelist():
                    if member.endswith(".json") and not member.startswith("__MACOSX"):
                        extracted_bytes = zf.read(member)
                        try:
                            parsed = json.loads(extracted_bytes.decode("utf-8"))
                            target_name = os.path.basename(member)
                            _save_restored_item(target_name, parsed)
                            restored_count += 1
                        except Exception:
                            continue
            return restored_count, f"ZIP 백업 파일에서 {restored_count}개의 매물이 성공적으로 복원되었습니다."
        except Exception as e:
            return 0, f"ZIP 파일 해제 중 오류 발생: {e}"

    elif filename.endswith(".json"):
        try:
            parsed = json.loads(file_bytes.decode("utf-8"))
            target_name = os.path.basename(filename)
            _save_restored_item(target_name, parsed)
            return 1, f"매물 파일 [{target_name}] 1건이 성공적으로 복원되었습니다."
        except Exception as e:
            return 0, f"JSON 파일 복원 중 오류 발생: {e}"

    return 0, "지원하지 않는 파일 형식입니다. (.json 또는 .zip 파일만 지원)"


def collect_current_session_data(prop_type: str, session_state: Any) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], str]:
    """
    현재 Streamlit 세션에서 [썸네일, 창문부착용, 중개대상물 정보]를 일괄 수집합니다.
    - 반환: (thumbnail_data, poster_data, ad_spec_data, item_no)
    """
    thumb_data = {}
    poster_data = {}
    ad_data = {}
    item_no = ""

    def _val(k, default=""):
        v = session_state.get(k, default)
        return str(v) if v is not None else ""

    # 1. 아파트
    if prop_type == "apt":
        item_no = _val("item_no") or _val("poster_apt_item_no") or "001"
        for k in [
            "item_no", "main_title", "sub_title", "feature_text", "thumb_trade_type", 
            "thumb_price_text", "spec_line1", "spec_line2", "spec_line3", "spec_line4", "spec_line5",
            "apt_thumb_layout_selector", "apt_thumb_design_selector"
        ]:
            if k in session_state: thumb_data[k] = session_state[k]

        for k in [
            "poster_apt_item_no", "poster_apt_main_title", "poster_apt_sub_title", 
            "poster_apt_trade_type", "poster_apt_price", "poster_apt_feature", 
            "poster_apt_office_tel", "poster_apt_custom_contact"
        ]:
            if k in session_state: poster_data[k] = session_state[k]

        for k in [
            "ad_location", "ad_area_supply", "ad_area_exclusive", "ad_floor_info", 
            "ad_floor_type", "ad_room_bath", "ad_maintenance_fee", "ad_maintenance_detail", 
            "ad_trade_type", "ad_price_text", "ad_deposit_sub", "ad_direction", 
            "ad_entrance_type", "ad_heating", "ad_move_in_date", "ad_parking", 
            "ad_households", "ad_building_use", "ad_approval_date", "ad_assistant_name", "ad_assistant_phone"
        ]:
            if k in session_state: ad_data[k] = session_state[k]

    # 2. 상가
    elif prop_type == "comm":
        item_no = _val("comm_item_no") or _val("poster_comm_item_no") or _val("comm_ad_item_no") or "HD01"
        for k in [
            "comm_lease_main_title", "comm_lease_top_badge", "comm_lease_spec1", "comm_lease_spec2",
            "comm_sale_top_left", "comm_sale_main_sub", "comm_sale_price_spec"
        ]:
            if k in session_state: thumb_data[k] = session_state[k]

        for k in [
            "poster_comm_l_title", "poster_comm_l_sub", "poster_comm_l_price", "poster_comm_l_feat",
            "poster_comm_s_title", "poster_comm_s_sub", "poster_comm_s_price",
            "poster_comm_card_floor", "poster_comm_card_area", "poster_comm_card_recom", "poster_comm_card_dir",
            "poster_comm_office_tel", "poster_comm_custom_contact"
        ]:
            if k in session_state: poster_data[k] = session_state[k]

        for k in [
            "comm_ad_location", "comm_ad_area_contract", "comm_ad_area_exclusive", "comm_ad_floor_info",
            "comm_ad_building_use", "comm_ad_zone_region", "comm_ad_zone_district", "comm_ad_structure",
            "comm_ad_approval_date", "comm_ad_parking", "comm_ad_trade_type", "comm_ad_price_text",
            "comm_ad_premium_fee", "comm_ad_direction", "comm_ad_move_in_date", "comm_ad_maintenance_fee",
            "comm_ad_maintenance_detail", "comm_ad_restroom", "comm_ad_current_use", "comm_ad_recommended_use",
            "comm_ad_facility_info", "comm_ad_loan_amount", "comm_ad_actual_investment", "comm_ad_yield_rate",
            "comm_ad_deposit_rent_summary", "comm_ad_assistant_name", "comm_ad_assistant_phone"
        ]:
            if k in session_state: ad_data[k] = session_state[k]

    # 3. 주택
    elif prop_type == "house":
        item_no = _val("house_item_no") or _val("poster_house_item_no") or "H01"
        for k in [
            "house_item_no", "house_main_title", "house_sub_title", "house_trade_type",
            "house_price_text", "house_feature_text", "house_spec1", "house_spec2", "house_spec3",
            "house_spec4", "house_spec5", "house_thumb_design_selector", "house_deal_done", "house_deal_color"
        ]:
            if k in session_state: thumb_data[k] = session_state[k]

        for k in [
            "poster_house_item_no", "poster_house_main_title", "poster_house_sub_title",
            "poster_house_trade_type", "poster_house_price", "poster_house_feature",
            "poster_house_office_tel", "house_custom_contact_text"
        ]:
            if k in session_state: poster_data[k] = session_state[k]

        for k in [
            "house_ad_location", "house_ad_area_land", "house_ad_area_gross", "house_ad_floor_info",
            "house_ad_room_bath", "house_ad_direction", "house_ad_heating", "house_ad_parking",
            "house_ad_move_in_date", "house_ad_approval_date", "house_ad_building_use",
            "house_ad_maintenance_fee", "house_ad_price_text", "house_ad_trade_type"
        ]:
            if k in session_state: ad_data[k] = session_state[k]

    # 4. 공장
    elif prop_type == "factory":
        item_no = _val("factory_item_no") or _val("poster_factory_item_no") or "F01"
        for k in [
            "factory_item_no", "factory_main_title", "factory_sub_title", "factory_trade_type",
            "factory_price_text", "factory_feature_text", "factory_spec1", "factory_spec2", "factory_spec3",
            "factory_spec4", "factory_spec5", "factory_thumb_design_selector", "factory_deal_done", "factory_deal_color"
        ]:
            if k in session_state: thumb_data[k] = session_state[k]

        for k in [
            "poster_factory_item_no", "poster_factory_main_title", "poster_factory_sub_title",
            "poster_factory_trade_type", "poster_factory_price", "poster_factory_feature",
            "poster_factory_office_tel", "factory_custom_contact_text"
        ]:
            if k in session_state: poster_data[k] = session_state[k]

        for k in [
            "factory_ad_location", "factory_ad_area_land", "factory_ad_area_gross", "factory_ad_zoning",
            "factory_ad_building_use", "factory_ad_height", "factory_ad_hoist", "factory_ad_power",
            "factory_ad_direction", "factory_ad_parking", "factory_ad_move_in_date", "factory_ad_approval_date",
            "factory_ad_trade_type", "factory_ad_price_text"
        ]:
            if k in session_state: ad_data[k] = session_state[k]

    return thumb_data, poster_data, ad_data, item_no


def restore_listing_to_session(record_data: Dict[str, Any], safe_set_fn):
    """
    보관된 매물 레코드의 [썸네일, 창문부착용, 중개대상물 정보]를 세션에 완벽하게 복원합니다.
    """
    if not record_data:
        return

    prop_type = record_data.get("prop_type", "apt")
    thumb_data = record_data.get("thumbnail_data", {})
    poster_data = record_data.get("poster_data", {})
    ad_data = record_data.get("ad_spec_data", {})

    # 1. 썸네일 세션 복원
    for k, v in thumb_data.items():
        safe_set_fn(k, v)

    # 2. 포스터 세션 복원
    for k, v in poster_data.items():
        safe_set_fn(k, v)

    # 3. 중개대상물 정보 세션 복원
    for k, v in ad_data.items():
        safe_set_fn(k, v)

    # 기본 매물번호 세션 보강
    item_no = record_data.get("item_no")
    if item_no:
        if prop_type == "apt":
            safe_set_fn("item_no", str(item_no))
            safe_set_fn("poster_apt_item_no", str(item_no))
        elif prop_type == "comm":
            safe_set_fn("comm_item_no", str(item_no))
            safe_set_fn("poster_comm_item_no", str(item_no))
        elif prop_type == "house":
            safe_set_fn("house_item_no", str(item_no))
            safe_set_fn("poster_house_item_no", str(item_no))
        elif prop_type == "factory":
            safe_set_fn("factory_item_no", str(item_no))
            safe_set_fn("poster_factory_item_no", str(item_no))



def render_tab_storage(safe_set_fn, queue_update_fn):
    """
    [ 탭 4 ] 매물 보관함 UI 전용 렌더러
    - 썸네일, 창문부착용 포스터, 중개대상물 16대 점검표 일괄 보관/불러오기/삭제
    - 형식: 작성일자_매물번호_매물종류.json
    - 클라우드 ZIP 일괄 백업/복원
    """
    import streamlit as st

    # 영구 보관함 연결 상태 실시간 표시 (1순위: 구글 드라이브/구글 시트 -> 2순위: 아이비 서버 -> 3순위: 로컬)
    gs_connected = False
    gs_msg = ""
    gs_url = ""
    if gsheet_storage is not None:
        gs_connected, gs_msg, gs_url = gsheet_storage.check_gsheet_connection()

    if gs_connected:
        sheet_link = f" &nbsp;<a href='{gs_url}' target='_blank' style='color:#15803D; text-decoration:underline; font-weight:800;'>📊 구글 시트 바로 열기 ↗</a>" if gs_url else ""
        status_pill = f"<div style='margin-top:8px; display:inline-block; background:#DCFCE7; border:1px solid #86EFAC; color:#166534; font-size:12.5px; font-weight:700; padding:5px 12px; border-radius:14px;'>🟢 {gs_msg} — 앱 재시작·업데이트 후에도 100% 영구 보존됩니다{sheet_link}</div>"
    else:
        ivy_connected, ivy_status_msg = check_ivy_storage_status()
        if ivy_connected:
            status_pill = f"<div style='margin-top:8px; display:inline-block; background:#DCFCE7; border:1px solid #86EFAC; color:#166534; font-size:12.5px; font-weight:700; padding:5px 12px; border-radius:14px;'>🟢 {ivy_status_msg}</div>"
        else:
            status_pill = f"<div style='margin-top:8px; display:inline-block; background:#FEF9C3; border:1px solid #FDE047; color:#854D0E; font-size:12.5px; font-weight:700; padding:5px 12px; border-radius:14px;'>🟡 {gs_msg or ivy_status_msg}</div>"

    st.markdown(f"""
    <div style="background-color: #F8F9FB; border-left: 4px solid #3182CE; padding: 14px 18px; border-radius: 8px; margin-bottom: 16px;">
        <span style="font-size: 16px; font-weight: 800; color: #1A365D;">
            📁 참좋은 매물 보관함 (썸네일 · 창문부착용 · 중개대상물정보 일괄 보관)
        </span><br/>
        <span style="font-size: 13.5px; color: #4A5568; line-height: 1.6;">
            현재 작업 중인 <b>썸네일 설정, 창문부착용 A4 포스터, 중개대상물 16대 점검표</b> 데이터를 
            <code>매물종류_매물번호_작성일자.json</code> 형식으로 안전하게 영구 보관하고, 언제든 1초 만에 불러오거나 삭제·관리할 수 있습니다.
        </span><br/>
        {status_pill}
    </div>
    """, unsafe_allow_html=True)

    if gs_connected:
        if st.button("🔄 구글 시트 최신 목록 새로고침", key="btn_refresh_gsheet_cache"):
            if gsheet_storage is not None and hasattr(gsheet_storage, "invalidate_gsheet_cache"):
                gsheet_storage.invalidate_gsheet_cache()
            st.rerun()

    if not gs_connected:
        with st.expander("⚙️ 구글 드라이브(구글 시트) 영구 보관함 1분 연동 방법 보기", expanded=False):
            st.markdown("""
            **딱 3단계만 하시면 매물보관함이 대표님 구글 드라이브(구글 시트)에 영구 저장됩니다!**
            1. **구글 드라이브**에서 새 **Google 스프레드시트**를 1개 만들고(예: `참좋은부동산_매물보관함`), 우측 상단 **[공유]**를 눌러 대표님의 구글 서비스 계정 이메일(`property-bot@...iam.gserviceaccount.com`)을 **편집자**로 초대합니다.
            2. 그 구글 시트의 주소창 URL을 복사합니다.
            3. **Streamlit Cloud** → 앱 우측 하단 **`Manage app`** → 점 세 개(`⋮`) → **`Settings`** → **`Secrets`**에 아래 2가지를 추가하고 **Save**를 누릅니다:
            ```toml
            GOOGLE_SHEET_URL = "https://docs.google.com/spreadsheets/d/복사한시트주소/edit"

            GCP_SERVICE_ACCOUNT_JSON = '''
            여기에 다운받으신 구글 서비스 계정 JSON 파일 전체 내용을 그대로 붙여넣기
            '''
            ```
            """)

    # 저장/삭제/상태변경 직후에도 알림 메시지가 사라지지 않고 보관함 탭이 유지되도록 표시
    flash_msg = st.session_state.pop("_storage_flash_msg", None)
    if flash_msg:
        st.success(flash_msg)

    def _rerun_stay_in_storage(msg_text: str):
        st.session_state["_storage_flash_msg"] = msg_text
        st.session_state["_override_main_tab"] = "📁 매물보관함"
        st.session_state["_restore_tab_target"] = {"main": "매물보관함", "sub": ""}
        st.rerun()

    tab_save, tab_list, tab_backup = st.tabs([
        "💾 현재 매물 보관하기",
        "📋 보관된 매물 목록 (불러오기 / 삭제 / 관리)",
        "☁️ 전체 백업 및 복원 (클라우드 영구보관)"
    ])

    # ----------------------------------------------------
    # [1] 💾 현재 매물 보관하기
    # ----------------------------------------------------
    with tab_save:
        st.markdown("#### 💾 현재 작업 중인 매물 정보 보관")
        st.caption("현재 썸네일, 창문부착용 포스터, 중개대상물표시에 입력된 모든 내용이 함께 묶여서 안전하게 보관됩니다.")

        c_s1, c_s2, c_s3 = st.columns([1, 1.2, 1.2])
        with c_s1:
            prop_opts = ["아파트", "상가", "주택", "공장"]
            # 현재 활성 세션 감지
            detected_type = "아파트"
            if st.session_state.get("comm_ad_location") or st.session_state.get("comm_lease_main_title"):
                detected_type = "상가"
            elif st.session_state.get("house_main_title") or st.session_state.get("house_ad_location"):
                detected_type = "주택"
            elif st.session_state.get("factory_main_title") or st.session_state.get("factory_ad_location"):
                detected_type = "공장"

            sel_prop_label = st.selectbox(
                "매물 종류",
                prop_opts,
                index=prop_opts.index(detected_type),
                key="storage_input_prop_type"
            )
            cur_prop_type = PROP_LABEL_TO_TYPE.get(sel_prop_label, "apt")

        # 자동 매물번호 감지
        detected_item_no = ""
        if cur_prop_type == "apt":
            detected_item_no = str(st.session_state.get("item_no") or st.session_state.get("poster_apt_item_no") or "2664012103")
        elif cur_prop_type == "comm":
            detected_item_no = str(st.session_state.get("comm_item_no") or st.session_state.get("poster_comm_item_no") or "HD76")
        elif cur_prop_type == "house":
            detected_item_no = str(st.session_state.get("house_item_no") or st.session_state.get("poster_house_item_no") or "H01")
        elif cur_prop_type == "factory":
            detected_item_no = str(st.session_state.get("factory_item_no") or st.session_state.get("poster_factory_item_no") or "F01")

        with c_s2:
            st_sync_sig = (cur_prop_type, detected_item_no)
            if st.session_state.get("_last_storage_no_sig") != st_sync_sig:
                st.session_state["storage_input_item_no"] = detected_item_no
                st.session_state["_last_storage_no_sig"] = st_sync_sig
            input_item_no = st.text_input(
                "매물 번호 (네이버 번호 또는 관리번호)",
                value=detected_item_no,
                key="storage_input_item_no",
                placeholder="예: 2664012103 또는 부산임HD76"
            )

        with c_s3:
            today_str = datetime.datetime.now().strftime("%Y%m%d")
            input_date = st.text_input(
                "작성일자 (YYYYMMDD)",
                value=today_str,
                key="storage_input_date",
                help="기본값은 오늘 날짜입니다."
            )

        c_m1, c_m2 = st.columns([2, 1])
        with c_m1:
            input_memo = st.text_input(
                "간단 메모 (선택사항)",
                key="storage_input_memo",
                placeholder="예: 사상역 도보 3분 초역세권, 소유자 입주협의 가능"
            )
        with c_m2:
            input_status = st.selectbox(
                "매물 상태",
                ["진행중", "거래완료", "보류"],
                key="storage_input_status"
            )

        # 파일명 미리보기
        preview_filename = generate_listing_filename(input_item_no, cur_prop_type, input_date)
        st.markdown(f"""
        <div style="background:#EDF2F7; border:1px solid #CBD5E0; padding:10px 14px; border-radius:6px; margin: 10px 0 16px 0;">
            🏷️ <b>저장 파일명 규칙:</b> <code style="font-size:14px; color:#2B6CB0; font-weight:700;">{preview_filename}</code>
        </div>
        """, unsafe_allow_html=True)

        if st.button("💾 이 매물 지금 보관함에 저장하기", type="primary", use_container_width=True, key="btn_do_save_listing"):
            thumb_d, poster_d, ad_d, auto_no = collect_current_session_data(cur_prop_type, st.session_state)
            final_no = input_item_no.strip() if input_item_no.strip() else auto_no
            ok, msg, saved_fn = save_listing_record(
                item_no=final_no,
                prop_type=cur_prop_type,
                thumbnail_data=thumb_d,
                poster_data=poster_d,
                ad_spec_data=ad_d,
                status=input_status,
                memo=input_memo.strip(),
                custom_date_str=input_date.strip()
            )
            if ok:
                _rerun_stay_in_storage(f"🎉 {msg}")
            else:
                st.error(f"⚠️ {msg}")

    # ----------------------------------------------------
    # [2] 📋 보관된 매물 목록 (불러오기 / 삭제 / 관리)
    # ----------------------------------------------------
    with tab_list:
        listings = list_saved_listings()
        st.markdown(f"#### 📋 보관된 매물 목록 (총 {len(listings)}건)")

        if not listings:
            st.info("💡 아직 보관함에 저장된 매물이 없습니다. 위의 **[💾 현재 매물 보관하기]** 탭에서 첫 매물을 저장해보세요!")
        else:
            c_f1, c_f2, c_f3 = st.columns([1.5, 1, 1])
            with c_f1:
                search_kw = st.text_input("🔍 매물명 / 매물번호 / 소재지 검색", key="storage_search_kw", placeholder="검색어 입력...").strip()
            with c_f2:
                filter_prop = st.selectbox("매물종류 필터", ["전체", "아파트", "상가", "주택", "공장"], key="storage_filter_prop")
            with c_f3:
                filter_status = st.selectbox("상태 필터", ["전체", "진행중", "거래완료", "보류"], key="storage_filter_status")

            # 필터링 적용
            filtered = []
            for item in listings:
                if search_kw:
                    kw_lower = search_kw.lower()
                    target_txt = f"{item['filename']} {item['main_title']} {item['location']} {item['price_text']} {item['memo']}".lower()
                    if kw_lower not in target_txt:
                        continue
                if filter_prop != "전체" and item["prop_type_label"] != filter_prop:
                    continue
                if filter_status != "전체" and item["status"] != filter_status:
                    continue
                filtered.append(item)

            st.caption(f"검색 결과: {len(filtered)}건")

            for idx, item in enumerate(filtered):
                fn = item["filename"]
                status_color = "#38A169" if item["status"] == "진행중" else ("#E53E3E" if item["status"] == "거래완료" else "#D69E2E")
                status_badge = f"<span style='background:{status_color}; color:#fff; font-size:12px; font-weight:700; padding:2px 8px; border-radius:12px;'>{item['status']}</span>"
                type_badge = f"<span style='background:#ED8936; color:#fff; font-size:12px; font-weight:700; padding:2px 8px; border-radius:12px;'>{item['prop_type_label']}</span>"

                with st.container():
                    st.markdown(f"""
                    <div style="background:#FFFFFF; border:1.5px solid #E2E8F0; border-radius:8px; padding:12px 16px; margin-bottom:8px; box-shadow:0 1px 3px rgba(0,0,0,0.05);">
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
                            <div>
                                {type_badge} {status_badge} &nbsp;
                                <b style="font-size:15px; color:#1A202C;">{item['main_title']}</b>
                            </div>
                            <span style="font-size:12px; color:#718096;">저장일시: {item['saved_at']}</span>
                        </div>
                        <div style="font-size:13.5px; color:#2D3748; line-height:1.6;">
                            💰 <b>가격:</b> {item['price_text'] or '-'} &nbsp;|&nbsp; 
                            📍 <b>소재지:</b> {item['location'] or '-'} &nbsp;|&nbsp; 
                            📄 <b>파일명:</b> <code style="color:#2B6CB0;">{fn}</code>
                            {f"<br/>📝 <b>메모:</b> <span style='color:#4A5568;'>{item['memo']}</span>" if item.get('memo') else ""}
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

                    c_act1, c_act2, c_act3, c_act4 = st.columns([1.5, 1.2, 1, 1.2])
                    with c_act1:
                        if st.button(f"📂 이 매물 불러오기", key=f"btn_load_{idx}_{fn}", type="primary", use_container_width=True):
                            full_rec = item.get("_raw_record") or load_listing_record(fn)
                            if full_rec:
                                target_tab_name = f"🏢 {full_rec.get('prop_type_label', '아파트')}"
                                queue_update_fn(
                                    action_type="restore_listing",
                                    data=full_rec,
                                    target_tab=target_tab_name,
                                    success_msg=f"🎉 보관 매물 [{fn}]이 썸네일, 창문부착용, 중개대상물 정보에 완벽히 복원되었습니다!"
                                )
                            else:
                                st.error("매물 데이터를 읽어올 수 없습니다.")

                    with c_act2:
                        next_status = "거래완료" if item["status"] == "진행중" else "진행중"
                        btn_label = "🔴 거래완료 처리" if item["status"] == "진행중" else "🟢 진행중으로 변경"
                        if st.button(btn_label, key=f"btn_toggle_{idx}_{fn}", use_container_width=True):
                            update_listing_status(fn, next_status)
                            _rerun_stay_in_storage(f"✅ [{fn}] 상태가 '{next_status}'(으)로 변경되었습니다.")

                    with c_act3:
                        if st.button("🗑️ 삭제", key=f"btn_del_{idx}_{fn}", use_container_width=True):
                            d_ok, d_msg = delete_listing_record(fn)
                            if d_ok:
                                _rerun_stay_in_storage(f"🗑️ {d_msg}")
                            else:
                                st.error(d_msg)

                    with c_act4:
                        full_json_str = ""
                        rec_raw = item.get("_raw_record")
                        if rec_raw is None:
                            rec_raw = load_listing_record(fn)
                        if rec_raw:
                            full_json_str = json.dumps(rec_raw, ensure_ascii=False, indent=2)
                        st.download_button(
                            label="📥 JSON 다운로드",
                            data=full_json_str.encode("utf-8") if full_json_str else b"",
                            file_name=fn,
                            mime="application/json",
                            key=f"dl_single_{idx}_{fn}",
                            use_container_width=True
                        )

    # ----------------------------------------------------
    # [3] ☁️ 전체 백업 및 복원 (클라우드 영구보관)
    # ----------------------------------------------------
    with tab_backup:
        st.markdown("#### ☁️ 클라우드 일괄 백업 및 복원 도구")
        st.markdown("""
        <div style="font-size:13.5px; color:#2C5282; background:#EBF8FF; border:1px solid #BEE3F8; padding:12px 16px; border-radius:8px; line-height:1.6; margin-bottom:14px;">
            💡 <b>Streamlit Cloud 영구보관 팁:</b><br/>
            Streamlit Cloud(웹)는 새로운 코드가 배포되거나 재시작되면 서버 안의 임시 저장 파일이 초기화될 수 있습니다.<br/>
            아래 <b>[전체 매물 일괄 백업 (.zip 다운로드)]</b>를 이용해 소중한 매물 데이터를 내 PC에 한 번씩 저장해 두시면 언제든 업로드하여 100% 원상 복원할 수 있습니다!
        </div>
        """, unsafe_allow_html=True)

        c_bk1, c_bk2 = st.columns(2)
        with c_bk1:
            st.markdown("##### 📥 1. 내 PC로 전체 매물 백업받기")
            zip_bytes = create_backup_zip_bytes(preloaded_records=listings if gs_connected else None)
            today_zip_name = f"참좋은부동산_매물보관함_전체백업_{datetime.datetime.now().strftime('%Y%m%d_%H%M')}.zip"
            st.download_button(
                label=f"📦 전체 매물 일괄 백업 다운로드 (.zip)",
                data=zip_bytes,
                file_name=today_zip_name,
                mime="application/zip",
                use_container_width=True,
                type="primary",
                key="btn_dl_all_zip"
            )

        with c_bk2:
            st.markdown("##### 📤 2. 백업 파일로부터 복원하기")
            up_backup = st.file_uploader(
                "백업 ZIP 파일 또는 개별 .json 파일 선택",
                type=["zip", "json"],
                key="up_backup_restore_file"
            )
            if up_backup is not None:
                if st.button("⚡ 선택한 파일로 보관함 복원하기", use_container_width=True, key="btn_do_restore_backup"):
                    b_bytes = up_backup.read()
                    cnt, r_msg = restore_from_zip_or_json(b_bytes, up_backup.name)
                    if cnt > 0:
                        _rerun_stay_in_storage(f"🎉 {r_msg}")
                    else:
                        st.error(f"⚠️ {r_msg}")



def build_3in1_bundle_zip(prop_type: str, session_state: Any, item_no: str = None) -> Tuple[bytes, str, List[str]]:
    """
    1) 썸네일 PNG (1080x1080)
    2) 창문부착용 A4 포스터 PNG
    3) 완성된 표(.html) 통합 파일 (첫번째 첨부파일)
    3가지 완성 결과물 파일을 단일 ZIP 파일로 압축 생성합니다.
    - 반환: (zip_bytes, zip_filename, file_list)
    """
    type_label = PROP_TYPE_LABELS.get(prop_type, prop_type)
    today_str = datetime.datetime.now().strftime("%Y%m%d")

    # 매물 번호 결정
    clean_no = sanitize_filename_part(item_no or session_state.get(f"{prop_type}_item_no") or session_state.get("item_no") or "001")
    clean_type = sanitize_filename_part(type_label)

    # 1. 썸네일 바이트 수집 (캐시 우선, 부재 시 온더플라이 렌더링 · 고화질 JPG)
    def _pil_to_jpg_bytes(pil_img) -> bytes:
        from PIL import Image as _PILImage
        if pil_img.mode in ("RGBA", "LA") or (pil_img.mode == "P" and "transparency" in pil_img.info):
            rgba = pil_img.convert("RGBA")
            bg = _PILImage.new("RGB", rgba.size, (255, 255, 255))
            bg.paste(rgba, mask=rgba.split()[-1])
            rgb_img = bg
        elif pil_img.mode != "RGB":
            rgb_img = pil_img.convert("RGB")
        else:
            rgb_img = pil_img
        buf_j = io.BytesIO()
        rgb_img.save(buf_j, format="JPEG", quality=95, subsampling=0, optimize=True)
        return buf_j.getvalue()

    thumb_bytes = None
    if session_state.get(f"_bundle_thumb_bytes_{prop_type}"):
        raw_thumb = session_state[f"_bundle_thumb_bytes_{prop_type}"][0]
        # 캐시에 PNG 바이트가 남아있으면 자동으로 JPG로 변환
        if isinstance(raw_thumb, (bytes, bytearray)) and raw_thumb[:8] == b"\x89PNG\r\n\x1a\n":
            try:
                from PIL import Image as _PILImage
                thumb_bytes = _pil_to_jpg_bytes(_PILImage.open(io.BytesIO(raw_thumb)))
            except Exception:
                thumb_bytes = raw_thumb
        else:
            thumb_bytes = raw_thumb
    else:
        try:
            from thumbnail_generator import render_thumbnail, render_commercial_lease_thumbnail, render_commercial_sale_thumbnail
            from design_manager import get_design_by_name
            _layout_map = {
                "상하 파노라마형 (전경 극대화)": "top_panoramic",
                "와이드 사선형 (실내 추천)": "side_wide",
                "표준 사선형 (외관 5:5)": "side_standard",
            }
            if prop_type == "comm":
                _cd = get_design_by_name(session_state.get("comm_thumb_design_selector", "👑 럭셔리 다크 골드 (고급·수익형)"))
                _cl = _layout_map.get(session_state.get("comm_thumb_layout_selector", ""), "top_panoramic")
                _cr = float(session_state.get("comm_thumb_photo_width_slider", 68)) / 100.0
                _cbg = session_state.get("saved_comm_uploaded_bg_bytes") or session_state.get("saved_comm_uploaded_bg")
                _ckw = {
                    "bg_image": _cbg,
                    "primary_color": _cd["primary_color"],
                    "accent_color": _cd["accent_color"],
                    "card_bg": _cd.get("card_bg"),
                    "banner_bg": _cd.get("banner_bg"),
                    "overlay_image": _cd.get("overlay_image_path"),
                    "design_id": _cd.get("id", ""),
                    "layout_mode": _cl,
                    "photo_width_ratio": _cr,
                }
                is_sale = "매매" in str(session_state.get("comm_thumb_mode", ""))
                if is_sale:
                    img = render_commercial_sale_thumbnail(
                        top_badge_left=session_state.get("comm_sale_top_left", "추천 상가"),
                        top_badge_right=session_state.get("comm_sale_top_right", ""),
                        main_highlight_title=session_state.get("comm_sale_main_hl", ""),
                        main_sub_title=session_state.get("comm_sale_main_sub", "특급 상권"),
                        price_spec_text=session_state.get("comm_sale_price_spec", ""),
                        **_ckw
                    )
                else:
                    img = render_commercial_lease_thumbnail(
                        top_badge_text=session_state.get("comm_lease_top_badge", ""),
                        catchphrase_top=session_state.get("comm_lease_cp_top", ""),
                        main_title=session_state.get("comm_lease_main_title", "상가 임대"),
                        catchphrase_bot=session_state.get("comm_lease_cp_bot", ""),
                        spec_line1=session_state.get("comm_lease_spec1", ""),
                        spec_line2=session_state.get("comm_lease_spec2", ""),
                        **_ckw
                    )
            elif prop_type == "house":
                _hd = get_design_by_name(session_state.get("house_thumb_design_selector", "🌲 클린 에메랄드 그린 (공장·토지)"))
                _hl = _layout_map.get(session_state.get("house_thumb_layout_selector", ""), "top_panoramic")
                _hr = float(session_state.get("house_thumb_photo_width_slider", 68)) / 100.0
                img = render_thumbnail(
                    bg_image=session_state.get("saved_house_uploaded_bg"),
                    item_no=session_state.get("house_item_no", ""),
                    main_title=session_state.get("house_main_title", "주택 매물"),
                    sub_title=session_state.get("house_sub_title", ""),
                    feature_text=session_state.get("house_feature_text", ""),
                    trade_type=session_state.get("house_trade_type", "매매"),
                    price_text=session_state.get("house_price_text", ""),
                    spec_lines=[session_state.get(f"house_spec{i}", "") for i in range(1, 6)],
                    layout_mode=_hl,
                    photo_width_ratio=_hr,
                    primary_color=_hd["primary_color"],
                    accent_color=_hd["accent_color"],
                    card_bg=_hd.get("card_bg"),
                    overlay_image=_hd.get("overlay_image_path"),
                    design_id=_hd.get("id", ""),
                )
            elif prop_type == "factory":
                _fd = get_design_by_name(session_state.get("factory_thumb_design_selector", "🌊 모던 사파이어 블루 (신축·세련)"))
                _fl = _layout_map.get(session_state.get("factory_thumb_layout_selector", ""), "top_panoramic")
                _fr = float(session_state.get("factory_thumb_photo_width_slider", 68)) / 100.0
                img = render_thumbnail(
                    bg_image=session_state.get("saved_factory_uploaded_bg"),
                    item_no=session_state.get("factory_item_no", ""),
                    main_title=session_state.get("factory_main_title", "공장/창고 매물"),
                    sub_title=session_state.get("factory_sub_title", ""),
                    feature_text=session_state.get("factory_feature_text", ""),
                    trade_type=session_state.get("factory_trade_type", "매매"),
                    price_text=session_state.get("factory_price_text", ""),
                    spec_lines=[session_state.get(f"factory_spec{i}", "") for i in range(1, 6)],
                    layout_mode=_fl,
                    photo_width_ratio=_fr,
                    primary_color=_fd["primary_color"],
                    accent_color=_fd["accent_color"],
                    card_bg=_fd.get("card_bg"),
                    overlay_image=_fd.get("overlay_image_path"),
                    design_id=_fd.get("id", ""),
                )
            else:
                _ad = get_design_by_name(session_state.get("apt_thumb_design_selector", "💎 프리미엄 웨이브 블루 (아파트 추천)"))
                _al = _layout_map.get(session_state.get("apt_thumb_layout_selector", ""), "top_panoramic")
                _ar = float(session_state.get("apt_thumb_photo_width_slider", 68)) / 100.0
                img = render_thumbnail(
                    bg_image=session_state.get("saved_apt_uploaded_bg_bytes") or session_state.get("saved_apt_uploaded_bg"),
                    item_no=session_state.get("item_no", ""),
                    main_title=session_state.get("main_title", "사상 중흥S-클래스"),
                    sub_title=session_state.get("sub_title", ""),
                    feature_text=session_state.get("feature_text", ""),
                    trade_type=session_state.get("thumb_trade_type", "매매"),
                    price_text=session_state.get("thumb_price_text", ""),
                    spec_lines=[session_state.get(f"spec_line{i}", "") for i in range(1, 6)],
                    layout_mode=_al,
                    photo_width_ratio=_ar,
                    primary_color=_ad["primary_color"],
                    accent_color=_ad["accent_color"],
                    card_bg=_ad.get("card_bg"),
                    overlay_image=_ad.get("overlay_image_path"),
                    design_id=_ad.get("id", ""),
                )
            thumb_bytes = _pil_to_jpg_bytes(img)
        except Exception:
            thumb_bytes = b""

    # 2. 창문부착용 A4 포스터 바이트 수집 (캐시 우선, 부재 시 온더플라이 렌더링)
    poster_bytes = None
    if session_state.get(f"_bundle_poster_bytes_{prop_type}"):
        poster_bytes = session_state[f"_bundle_poster_bytes_{prop_type}"][0]
    else:
        try:
            from thumbnail_generator import render_a4_window_poster
            p_title = session_state.get(f"poster_{prop_type}_main_title") or session_state.get("main_title", "추천 매물")
            p_price = session_state.get(f"poster_{prop_type}_price") or session_state.get("thumb_price_text", "")
            p_trade = session_state.get(f"poster_{prop_type}_trade_type") or session_state.get("thumb_trade_type", "매매")
            p_sub = session_state.get(f"poster_{prop_type}_sub_title") or session_state.get("sub_title", "")
            p_feat = session_state.get(f"poster_{prop_type}_feature") or session_state.get("feature_text", "")
            img_p = render_a4_window_poster(
                item_no=str(session_state.get("item_no" if prop_type == "apt" else f"{prop_type}_item_no", "") or "").strip(),
                main_title=p_title,
                sub_title=p_sub,
                feature_text=p_feat,
                trade_type=p_trade,
                price_text=p_price,
                is_commercial=(prop_type == "comm")
            )
            bp = io.BytesIO()
            img_p.save(bp, format="PNG", quality=95)
            poster_bytes = bp.getvalue()
        except Exception:
            poster_bytes = b""

    # 3. 완성된 표(.html) 통합 파일 바이트 수집 (최신 세션 입력값 우선, 없으면 캐시 사용)
    html_bytes = None
    if session_state.get(f"_bundle_html_bytes_{prop_type}"):
        html_bytes = session_state[f"_bundle_html_bytes_{prop_type}"][0]
    else:
        try:
            from property_ad_spec import (
                generate_blog_html_table,
                get_house_spec_table_data,
                get_factory_spec_table_data,
                generate_standalone_blog_html_file,
                DEFAULT_SPEC,
            )
            from commercial_ad_spec import generate_commercial_blog_html_table, DEFAULT_COMMERCIAL_SPEC_LEASE
            if prop_type == "comm":
                is_sale_ad = "매매" in str(session_state.get("comm_ad_mode", ""))
                live_comm = {
                    k: session_state.get(f"comm_ad_{k}", v)
                    for k, v in DEFAULT_COMMERCIAL_SPEC_LEASE.items()
                }
                live_comm["comm_mode"] = "sale" if is_sale_ad else "lease"
                for extra_k in ("deposit_rent_summary", "loan_amount", "actual_investment", "yield_rate"):
                    if f"comm_ad_{extra_k}" in session_state:
                        live_comm[extra_k] = session_state.get(f"comm_ad_{extra_k}", "")
                t_html = generate_commercial_blog_html_table(live_comm)
            elif prop_type == "house":
                live_house = {
                    k: session_state.get(f"house_ad_{k}", "")
                    for k in (
                        "location", "area_land", "area_gross", "floor_info", "room_bath",
                        "direction", "heating", "parking", "move_in_date", "approval_date",
                        "building_use", "maintenance_fee", "price_text", "trade_type",
                        "office_name", "office_owner", "office_reg_no", "office_address",
                        "office_phone", "include_office_info", "assistant_name", "assistant_phone",
                    )
                }
                t_html = generate_blog_html_table(live_house, items=get_house_spec_table_data(live_house))
            elif prop_type == "factory":
                live_factory = {
                    k: session_state.get(f"factory_ad_{k}", "")
                    for k in (
                        "location", "area_land", "area_gross", "zoning", "building_use",
                        "height", "hoist", "power", "direction", "parking", "move_in_date",
                        "approval_date", "trade_type", "price_text",
                        "office_name", "office_owner", "office_reg_no", "office_address",
                        "office_phone", "include_office_info", "assistant_name", "assistant_phone",
                    )
                }
                t_html = generate_blog_html_table(live_factory, items=get_factory_spec_table_data(live_factory))
            else:
                live_apt = {
                    k: session_state.get(f"ad_{k}", v)
                    for k, v in DEFAULT_SPEC.items()
                }
                t_html = generate_blog_html_table(live_apt)
            html_bytes = generate_standalone_blog_html_file(t_html, title=f"중개대상물표시_{clean_type}_{clean_no}")
        except Exception:
            html_bytes = b"<!DOCTYPE html><html><body></body></html>"

    # 4. 이미지 ➔ HTML 변환 파일 수집 (선택/신규 기능)
    img_html_bytes = None
    img_html_filename = None
    if session_state.get(f"_bundle_image_html_bytes_{prop_type}"):
        img_html_bytes, img_html_filename = session_state[f"_bundle_image_html_bytes_{prop_type}"]

    # 개별 파일 리스트 구성 [(파일명, 바이트, MIME)]
    indiv_files: List[Tuple[str, bytes, str]] = []
    file_list: List[str] = []
    if thumb_bytes:
        fn_thumb = "썸네일.jpg"
        indiv_files.append((fn_thumb, thumb_bytes, "image/jpeg"))
        file_list.append(fn_thumb)
    if poster_bytes:
        fn_poster = "창문부착용.png"
        indiv_files.append((fn_poster, poster_bytes, "image/png"))
        file_list.append(fn_poster)
    if html_bytes:
        fn_html = "중개대상물정보.html"
        indiv_files.append((fn_html, html_bytes, "text/html;charset=utf-8"))
        file_list.append(fn_html)
    if img_html_bytes:
        fn_img_html = img_html_filename or "브리핑.html"
        if fn_img_html in file_list:
            fn_img_html = "브리핑.html"
        indiv_files.append((fn_img_html, img_html_bytes, "text/html;charset=utf-8"))
        file_list.append(fn_img_html)

    if session_state is not None and isinstance(session_state, dict) and session_state.get("_return_indiv_only"):
        return indiv_files  # type: ignore[return-value]

    # ZIP 압축 생성 (기존 단위테스트 및 하위 호환 유지)
    zip_buffer = io.BytesIO()
    is_4in1 = bool(img_html_bytes)
    zip_filename = f"{clean_type}_{clean_no}_결과물{'4종' if is_4in1 else '3종'}_{today_str}.zip"
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for fn, fbytes, _ in indiv_files:
            zf.writestr(fn, fbytes)

    return zip_buffer.getvalue(), zip_filename, file_list


def collect_bundle_individual_files(prop_type: str, session_state: Any, item_no: str = None) -> List[Tuple[str, bytes, str]]:
    """압축(ZIP) 없이 개별 다운로드할 결과물 [(파일명, 바이트, MIME), ...] 목록을 반환합니다."""
    snap = dict(session_state) if session_state is not None else {}
    snap["_return_indiv_only"] = True
    return build_3in1_bundle_zip(prop_type, snap, item_no)  # type: ignore[return-value]


def _trigger_direct_multi_download(files: List[Tuple[str, bytes, str]]) -> None:
    """압축(ZIP) 없이 브라우저 다운로드 폴더로 개별 파일들을 순차 자동 다운로드합니다."""
    import streamlit.components.v1 as components

    payload = [
        {
            "name": fname,
            "b64": base64.b64encode(data).decode("ascii"),
            "mime": mime,
        }
        for fname, data, mime in files
        if data
    ]
    if not payload:
        return
    nonce = time.time_ns()
    files_json = json.dumps(payload, ensure_ascii=False)
    html_code = f"""<!DOCTYPE html>
<html><body><script>
// trigger_nonce: {nonce}
(function() {{
  const files = {files_json};
  function b64ToBlob(b64, mime) {{
    const bin = atob(b64);
    const len = bin.length;
    const arr = new Uint8Array(len);
    for (let i = 0; i < len; i++) arr[i] = bin.charCodeAt(i);
    return new Blob([arr], {{ type: mime }});
  }}
  files.forEach((f, idx) => {{
    setTimeout(() => {{
      const blob = b64ToBlob(f.b64, f.mime);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = f.name;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 20000);
    }}, idx * 320);
  }});
}})();
</script></body></html>"""
    components.html(html_code, height=0, width=0)


def render_quick_save_bar(prop_type: str, key_prefix: str, custom_title: str = None):
    """
    썸네일, 창문부착용 포스터, 중개대상물표시 작업 완료 영역에 배치되는 올인원 액션 바:
    1) [좌측] 💾 3종 세트 보관함 저장 (JSON) - 매물종류_매물번호_저장날짜.json
    2) [우측] 📦 결과물 3종 세트 일괄 다운로드 (ZIP) - 썸네일PNG + A4포스터PNG + 완성된표.html
    """
    import streamlit as st

    type_label = PROP_TYPE_LABELS.get(prop_type, prop_type)
    today_str = datetime.datetime.now().strftime("%Y%m%d")

    # 자동 매물번호 감지
    auto_no = "001"
    if prop_type == "apt":
        auto_no = str(st.session_state.get("item_no") or st.session_state.get("poster_apt_item_no") or "2664012103")
    elif prop_type == "comm":
        auto_no = str(st.session_state.get("comm_item_no") or st.session_state.get("poster_comm_item_no") or "HD01")
    elif prop_type == "house":
        auto_no = str(st.session_state.get("house_item_no") or st.session_state.get("poster_house_item_no") or "H01")
    elif prop_type == "factory":
        auto_no = str(st.session_state.get("factory_item_no") or st.session_state.get("poster_factory_item_no") or "F01")

    # 이미지 변환 파일 존재 여부 확인 (3종 / 4종 판별)
    has_img_html = bool(st.session_state.get(f"_bundle_image_html_bytes_{prop_type}"))
    mode_label = "4종 세트" if has_img_html else "3종 세트"
    mode_badge = "4종 원클릭 올인원" if has_img_html else "3종 원클릭 올인원"
    mode_desc = "①썸네일 + ②창문부착용 포스터 + ③완성된 표(.html) + ④변환된 이미지(.html)" if has_img_html else "①썸네일 + ②창문부착용 포스터 + ③완성된 표(.html)"

    # 헤더 및 안내
    title_text = custom_title or f"💾 [{type_label}] {mode_label} 올인원 액션 바 (보관 & 일괄 다운로드)"
    st.markdown(f"""
    <div style="background: linear-gradient(135deg, #FFF7ED 0%, #FFEDD5 100%); border: 1.5px solid #F97316; border-radius: 8px; padding: 12px 16px; margin: 18px 0 10px 0;">
        <div style="display:flex; justify-content:space-between; align-items:center;">
            <div>
                <b style="font-size: 15px; color: #9A3412;">{title_text}</b><br/>
                <span style="font-size: 13px; color: #7C2D12;">
                    💡 현재 작업하신 <b>{type_label}</b>의 <b>{mode_desc}</b>가 한 번에 세트로 보관 및 일괄 다운로드됩니다!
                </span>
            </div>
            <span style="background:#EA580C; color:#fff; font-size:12px; font-weight:700; padding:3px 10px; border-radius:12px;">{mode_badge}</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    c_qb1, c_qb2, c_qb3 = st.columns([1.1, 1.3, 1.4])
    with c_qb1:
        qsave_key = f"{key_prefix}_qsave_no"
        qsave_sig_key = f"_last_qsave_no_sig_{key_prefix}"
        qsave_sig = (prop_type, auto_no)
        if st.session_state.get(qsave_sig_key) != qsave_sig:
            st.session_state[qsave_key] = auto_no
            st.session_state[qsave_sig_key] = qsave_sig
        cur_no = st.text_input("매물번호 확인/수정", value=auto_no, key=qsave_key, placeholder="매물번호")
    with c_qb2:
        cur_memo = st.text_input("간단 메모 (선택)", key=f"{key_prefix}_qsave_memo", placeholder="예: 급매, 소유자 통화완료")

    preview_name = generate_listing_filename(cur_no, prop_type, today_str)

    with c_qb3:
        st.markdown(f"<div style='font-size:12px; color:#6B7280; margin-top:2px;'>보관 파일명: <code style='color:#C2410C; font-weight:700;'>{preview_name}</code></div>", unsafe_allow_html=True)

    # 2대 핵심 액션 버튼 (좌: 보관함 저장, 우: 결과물 3종/4종 ZIP 일괄 다운로드)
    c_act1, c_act2 = st.columns(2)
    with c_act1:
        if st.button(f"💾 [{type_label}] {mode_label} 보관함에 저장하기", type="primary", use_container_width=True, key=f"{key_prefix}_btn_do_qsave"):
            t_d, p_d, a_d, a_no = collect_current_session_data(prop_type, st.session_state)
            f_no = cur_no.strip() if cur_no.strip() else a_no
            s_ok, s_msg, s_fn = save_listing_record(
                item_no=f_no,
                prop_type=prop_type,
                thumbnail_data=t_d,
                poster_data=p_d,
                ad_spec_data=a_d,
                status="진행중",
                memo=cur_memo.strip(),
                custom_date_str=today_str
            )
            if s_ok:
                st.toast(f"🎉 {s_msg}", icon="💾")
                st.success(f"🎉 {s_msg} (상단 '📁 매물보관함'에서 언제든 1초 만에 불러올 수 있습니다!)")
            else:
                st.error(f"⚠️ {s_msg}")

    with c_act2:
        dl_btn_key = f"{key_prefix}_btn_dl_bundle_direct"
        dl_btn_label = (
            f"📥 [{type_label}] 결과물 4종 일괄 다운로드"
            if has_img_html
            else f"📥 [{type_label}] 결과물 3종 일괄 다운로드"
        )
        st.markdown(
            f"""<style>
            .st-key-{dl_btn_key} button {{
                background-color: #F48A26 !important;
                color: white !important;
                border: none !important;
                border-radius: 10px !important;
                padding: 14px 24px !important;
                font-size: 16px !important;
                font-weight: 700 !important;
                box-shadow: 0 4px 14px rgba(244, 138, 38, 0.35) !important;
                transition: all 0.2s ease-in-out !important;
                width: 100% !important;
            }}
            .st-key-{dl_btn_key} button:hover {{
                background-color: #E27917 !important;
                box-shadow: 0 6px 20px rgba(244, 138, 38, 0.45) !important;
                transform: translateY(-1px) !important;
            }}
            </style>""",
            unsafe_allow_html=True,
        )
        if st.button(dl_btn_label, use_container_width=True, key=dl_btn_key):
            indiv_files = collect_bundle_individual_files(prop_type, st.session_state, cur_no)
            _trigger_direct_multi_download(indiv_files)
            st.toast(
                f"📥 압축 없이 {len(indiv_files)}종 개별 파일 다운로드를 시작합니다! "
                "(브라우저 상단에 '여러 파일 다운로드 허용'이 뜨면 [허용]을 1회 눌러주세요)",
                icon="📥",
            )

    if has_img_html:
        st.markdown("<div style='font-size:12px; color:#1E40AF; margin-top:4px;'>📌 <b>4종 개별파일 일괄 다운로드 항목 (압축 없음):</b> ① 썸네일.jpg + ② 창문부착용.png + ③ 중개대상물정보.html + ④ 브리핑.html</div>", unsafe_allow_html=True)
    else:
        st.markdown("<div style='font-size:12px; color:#4B5563; margin-top:4px;'>📌 <b>3종 개별파일 일괄 다운로드 항목 (압축 없음):</b> ① 썸네일.jpg + ② 창문부착용.png + ③ 중개대상물정보.html <span style='color:#2563EB;'>(※ 중개대상물표 옆 칸에 이미지를 올리시면 4종 세트로 자동 포함되어 일괄 다운로드됩니다!)</span></div>", unsafe_allow_html=True)
