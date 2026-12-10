"""
구글 드라이브 / 구글 시트 영구 매물보관함 연동 모듈 (gsheet_storage.py)
- 대표님 구글 드라이브 내 구글 스프레드시트('매물보관함' 시트)에 매물 데이터를 영구 저장합니다.
- 장점:
  1) Streamlit Cloud가 재시작·업데이트되어도 매물 데이터가 100% 영구 보존됩니다.
  2) 구글 드라이브에서 엑셀처럼 한눈에 매물 목록을 확인·검색·백업할 수 있습니다.
  3) 개인 Gmail 서비스 계정 용량 제한(storageQuotaExceeded) 문제를 원천 회피합니다.
  4) PC·모바일 어디서 접속해도 실시간으로 동일한 매물 보관함이 동기화됩니다.
"""

import os
import re
import json
import time
import datetime
from typing import Dict, Any, List, Tuple, Optional

# gspread / google-auth는 실제 보관함 사용 시에만 지연 로딩(Lazy Import)하여 앱 로그인 속도를 대폭 단축합니다.
gspread = None
Credentials = None
HAS_GSHEET_LIBS = None

_WS_CACHE: Dict[str, Any] = {"key": None, "ws": None, "ts": 0.0}
_RECORDS_CACHE: Dict[str, Any] = {"records": None, "ts": 0.0}
_WS_CACHE_TTL = 600.0
_RECORDS_CACHE_TTL = 60.0


def _ensure_gsheet_libs() -> bool:
    global gspread, Credentials, HAS_GSHEET_LIBS
    if HAS_GSHEET_LIBS is None:
        try:
            import gspread as _gspread
            from google.oauth2.service_account import Credentials as _Credentials
            gspread = _gspread
            Credentials = _Credentials
            HAS_GSHEET_LIBS = True
        except ImportError:
            gspread = None
            Credentials = None
            HAS_GSHEET_LIBS = False
    return bool(HAS_GSHEET_LIBS)


def invalidate_gsheet_cache():
    """저장·삭제·상태변경 또는 수동 새로고침 시 시트 목록 캐시를 즉시 비웁니다."""
    _RECORDS_CACHE["records"] = None
    _RECORDS_CACHE["ts"] = 0.0

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WORKSHEET_NAME = "매물보관함"

SHEET_HEADERS = [
    "파일명",
    "저장일시",
    "매물종류",
    "매물번호",
    "상태",
    "매물명",
    "거래형태",
    "가격",
    "소재지",
    "메모",
    "전체데이터JSON",
]

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
]


def _extract_sheet_id(url_or_id: str) -> str:
    """구글 시트 URL 또는 시트 ID 문자열에서 순수 Spreadsheet ID만 추출합니다."""
    if not url_or_id:
        return ""
    s = str(url_or_id).strip()
    m = re.search(r"/spreadsheets/d/([a-zA-Z0-9\-_]+)", s)
    if m:
        return m.group(1)
    # 이미 순수 ID 형태라면 그대로 반환
    if re.match(r"^[a-zA-Z0-9\-_]{20,}$", s):
        return s
    return ""


def _normalize_sa_dict(raw: Any) -> Optional[Dict[str, Any]]:
    """서비스 계정 딕셔너리 또는 JSON 문자열을 정규화합니다."""
    if not raw:
        return None
    if isinstance(raw, str):
        s = raw.strip().lstrip("\ufeff")
        if not s:
            return None
        data = None
        # 1차: strict=False로 파싱 (TOML """ 큰따옴표 사용 시 \n이 실제 줄바꿈으로 풀린 경우도 자동 복구)
        try:
            data = json.loads(s, strict=False)
        except Exception:
            # 2차: 앞뒤에 안내 문구(예: '({ ... })')가 남아있는 경우 모든 '{' 시작 위치에서 순차 파싱 시도
            end_i = s.rfind("}")
            if end_i != -1:
                search_pos = 0
                while True:
                    start_i = s.find("{", search_pos)
                    if start_i == -1 or start_i >= end_i:
                        break
                    try:
                        cand = json.loads(s[start_i:end_i + 1], strict=False)
                        if isinstance(cand, dict) and cand.get("client_email") and cand.get("private_key"):
                            data = cand
                            break
                    except Exception:
                        pass
                    search_pos = start_i + 1
            if data is None:
                return None
    else:
        try:
            data = dict(raw)
        except Exception:
            return None

    if not isinstance(data, dict) or not data.get("client_email") or not data.get("private_key"):
        return None

    # TOML/환경변수 복사 시 '\n' 이스케이프가 문자열 그대로 들어온 경우 복원
    pk = str(data["private_key"])
    if "\\n" in pk:
        data["private_key"] = pk.replace("\\n", "\n")
    return data


def _find_secret_ci(secrets_obj: Any, candidate_keys: Tuple[str, ...]) -> Any:
    """대소문자 및 앞뒤 공백을 무시하고 st.secrets에서 키 값을 찾습니다."""
    try:
        key_map = {str(k).strip().lower(): k for k in secrets_obj.keys()}
    except Exception:
        key_map = {}
    for ck in candidate_keys:
        if ck in secrets_obj:
            return secrets_obj[ck]
        real_k = key_map.get(ck.lower())
        if real_k is not None:
            return secrets_obj[real_k]
    return None


def load_gsheet_config() -> Tuple[str, str, Optional[Dict[str, Any]]]:
    """
    Streamlit Secrets, 환경변수, 로컬 파일에서 구글 시트 URL/ID와 서비스 계정 정보를 로드합니다.
    반환: (sheet_id, sheet_url, service_account_dict)
    """
    raw_url = os.environ.get("GOOGLE_SHEET_URL", "").strip() or os.environ.get("GOOGLE_SHEET_ID", "").strip()
    sa_dict = _normalize_sa_dict(
        os.environ.get("GCP_SERVICE_ACCOUNT_JSON", "") or os.environ.get("GOOGLE_CREDENTIALS_JSON", "")
    )

    try:
        import streamlit as st
        if hasattr(st, "secrets"):
            if not raw_url:
                v_url = _find_secret_ci(st.secrets, ("GOOGLE_SHEET_URL", "GOOGLE_SHEET_ID", "GSHEET_URL"))
                if v_url:
                    raw_url = str(v_url).strip()

            if not sa_dict:
                v_sa = _find_secret_ci(
                    st.secrets,
                    (
                        "gcp_service_account",
                        "google_service_account",
                        "GCP_SERVICE_ACCOUNT",
                        "GCP_SERVICE_ACCOUNT_JSON",
                        "GOOGLE_CREDENTIALS_JSON",
                        "GOOGLE_SERVICE_ACCOUNT_JSON",
                        "SERVICE_ACCOUNT_JSON",
                    ),
                )
                if v_sa is not None:
                    sa_dict = _normalize_sa_dict(v_sa)

            # 혹시 사용자가 [gcp_service_account] 대신 다른 섹션 이름이나 문자열 키로 넣었더라도
            # 내부에 client_email + private_key가 있으면 자동 인식
            if not sa_dict:
                try:
                    for k in st.secrets.keys():
                        val = st.secrets[k]
                        cand = _normalize_sa_dict(val)
                        if cand:
                            sa_dict = cand
                            break
                except Exception:
                    pass
    except Exception:
        pass

    # 로컬 PC에서 프로젝트 폴더에 service_account.json / google_credentials.json 을 둔 경우 자동 인식
    if not sa_dict:
        for fn in ("service_account.json", "google_credentials.json", "gcp_service_account.json"):
            fp = os.path.join(BASE_DIR, fn)
            if os.path.exists(fp):
                try:
                    with open(fp, "r", encoding="utf-8") as f:
                        sa_dict = _normalize_sa_dict(json.load(f))
                    if sa_dict:
                        break
                except Exception:
                    pass

    sheet_id = _extract_sheet_id(raw_url)
    sheet_url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/edit" if sheet_id else ""
    return sheet_id, sheet_url, sa_dict


def is_gsheet_configured() -> bool:
    """구글 시트 영구 보관함 설정이 완료되어 있는지 여부를 반환합니다."""
    sheet_id, _, sa_dict = load_gsheet_config()
    if not (sheet_id and sa_dict):
        return False
    return _ensure_gsheet_libs()


def _get_worksheet():
    """인증된 gspread 워크시트('매물보관함')를 반환하고 헤더를 자동 초기화합니다. (10분 메모리 캐시 적용)"""
    if not _ensure_gsheet_libs():
        raise RuntimeError("gspread / google-auth 패키지가 설치되지 않았습니다.")

    sheet_id, _, sa_dict = load_gsheet_config()
    if not sheet_id or not sa_dict:
        raise RuntimeError("구글 시트 URL 또는 서비스 계정 키가 설정되지 않았습니다.")

    cache_key = (sheet_id, str(sa_dict.get("client_email", "")))
    now = time.time()
    if (
        _WS_CACHE.get("key") == cache_key
        and _WS_CACHE.get("ws") is not None
        and (now - _WS_CACHE.get("ts", 0.0)) < _WS_CACHE_TTL
    ):
        return _WS_CACHE["ws"]

    creds = Credentials.from_service_account_info(sa_dict, scopes=SCOPES)
    gc = gspread.authorize(creds)
    sh = gc.open_by_key(sheet_id)

    try:
        ws = sh.worksheet(WORKSHEET_NAME)
    except Exception:
        # 첫 번째 시트가 비어있으면 이름을 '매물보관함'으로 변경해 재사용, 아니면 새 시트 생성
        try:
            first_ws = sh.sheet1
            existing_vals = first_ws.get_all_values()
            if not existing_vals or (len(existing_vals) == 1 and not any(existing_vals[0])):
                first_ws.update_title(WORKSHEET_NAME)
                ws = first_ws
            else:
                ws = sh.add_worksheet(title=WORKSHEET_NAME, rows=1000, cols=len(SHEET_HEADERS))
        except Exception:
            ws = sh.add_worksheet(title=WORKSHEET_NAME, rows=1000, cols=len(SHEET_HEADERS))

    # 1행 헤더 확인 및 자동 세팅
    header_row = ws.row_values(1)
    if header_row[:len(SHEET_HEADERS)] != SHEET_HEADERS:
        ws.update(values=[SHEET_HEADERS], range_name="A1:K1")

    _WS_CACHE["key"] = cache_key
    _WS_CACHE["ws"] = ws
    _WS_CACHE["ts"] = now
    return ws


def _diagnose_missing_sa() -> str:
    """비밀 값을 절대 노출하지 않고 Secrets의 서비스 계정 JSON 형식 오류 원인만 진단합니다."""
    try:
        import streamlit as st
        if not hasattr(st, "secrets"):
            return "구글 서비스 계정 키(GCP_SERVICE_ACCOUNT_JSON) 미설정"
        raw_val = _find_secret_ci(
            st.secrets,
            (
                "GCP_SERVICE_ACCOUNT_JSON",
                "GOOGLE_CREDENTIALS_JSON",
                "GOOGLE_SERVICE_ACCOUNT_JSON",
                "SERVICE_ACCOUNT_JSON",
                "gcp_service_account",
                "google_service_account",
            ),
        )
        if raw_val is None:
            return "구글 서비스 계정 키(GCP_SERVICE_ACCOUNT_JSON) 미설정"
        if isinstance(raw_val, str):
            s = raw_val.strip()
            if not s:
                return "GCP_SERVICE_ACCOUNT_JSON 값이 비어 있습니다."
            start_i, end_i = s.find("{"), s.rfind("}")
            if start_i == -1 or end_i <= start_i:
                return "GCP_SERVICE_ACCOUNT_JSON 안에 '{ ... }' 중괄호 JSON이 완전하지 않습니다. 1~13줄 전체를 다시 붙여넣어 주세요."
            try:
                obj = json.loads(s[start_i:end_i + 1], strict=False)
                if not isinstance(obj, dict) or not obj.get("client_email") or not obj.get("private_key"):
                    return "GCP_SERVICE_ACCOUNT_JSON 안에 client_email 또는 private_key 항목이 빠져 있습니다."
            except Exception as je:
                return f"GCP_SERVICE_ACCOUNT_JSON 형식 오류 ({je.msg if hasattr(je, 'msg') else type(je).__name__}) — 1~13줄 전체를 다시 복사해 붙여넣어 주세요."
        return "구글 서비스 계정 키(GCP_SERVICE_ACCOUNT_JSON) 형식을 다시 확인해 주세요."
    except Exception:
        return "구글 서비스 계정 키(gcp_service_account) 미설정"


def check_gsheet_connection() -> Tuple[bool, str, str]:
    """
    구글 시트 연결 상태를 점검합니다. (캐시된 목록이 있으면 추가 API 호출 없이 즉시 반환)
    반환: (연결여부, 안내메시지, 시트URL)
    """
    sheet_id, sheet_url, sa_dict = load_gsheet_config()
    if not sa_dict and not sheet_id:
        return False, "구글 시트 미설정 (Streamlit Secrets에 서비스 계정과 시트 주소를 등록해 주세요)", ""
    if not sa_dict:
        return False, _diagnose_missing_sa(), sheet_url
    if not sheet_id:
        return False, "구글 시트 주소(GOOGLE_SHEET_URL) 미설정", ""
    if not _ensure_gsheet_libs():
        return False, "gspread 라이브러리 설치 대기 중", sheet_url

    # 최근 60초 이내 조회된 목록 캐시가 있으면 중복 네트워크 호출 0회로 즉시 반환
    now = time.time()
    if _RECORDS_CACHE.get("records") is not None and (now - _RECORDS_CACHE.get("ts", 0.0)) < _RECORDS_CACHE_TTL:
        cnt = len(_RECORDS_CACHE["records"])
        return True, f"구글 드라이브(구글 시트) 영구 보관함 연동됨 · 보관 {cnt}건", sheet_url

    sa_email = sa_dict.get("client_email", "")
    try:
        ok_list, recs = gsheet_list_records(force_refresh=True)
        if ok_list:
            return True, f"구글 드라이브(구글 시트) 영구 보관함 연동됨 · 보관 {len(recs)}건", sheet_url
        ws = _get_worksheet()
        all_rows = ws.col_values(1)
        count = max(0, len([r for r in all_rows[1:] if str(r).strip()]))
        return True, f"구글 드라이브(구글 시트) 영구 보관함 연동됨 · 보관 {count}건", sheet_url
    except Exception as e:
        err_type = type(e).__name__
        err_str = str(e).strip()
        resp_text = ""
        try:
            if hasattr(e, "response") and e.response is not None:
                resp_text = str(getattr(e.response, "text", "") or "").strip()
        except Exception:
            pass
        combined = f"{err_str} {resp_text}".strip()

        if "has not been used" in combined or "SERVICE_DISABLED" in combined or "is disabled" in combined:
            return False, "Google Cloud에서 'Google Sheets API' 사용 설정이 필요합니다! (구글 클라우드 콘솔 → API 및 서비스 → Google Sheets API '사용' 클릭)", sheet_url
        if isinstance(e, PermissionError) or "403" in combined or "Permission" in combined or "PERMISSION_DENIED" in combined:
            return False, f"구글 시트 공유 권한 필요 ({err_type}): 시트 우측 상단 [공유]에서 '{sa_email}'을 편집자로 추가했는지 확인해 주세요!", sheet_url
        if err_type == "SpreadsheetNotFound" or "404" in combined or "not found" in combined.lower():
            return False, f"구글 시트를 찾을 수 없습니다 ({err_type}): GOOGLE_SHEET_URL 주소가 정확한지, '{sa_email}'에 편집자 공유가 되었는지 확인해 주세요.", sheet_url
        detail = err_str or resp_text or repr(e)
        return False, f"구글 시트 연결 오류 ({err_type}): {detail[:180]}", sheet_url


def _record_to_row(filename: str, record_payload: Dict[str, Any]) -> List[str]:
    summary = record_payload.get("summary", {}) or {}
    return [
        str(filename),
        str(record_payload.get("saved_at", "")),
        str(record_payload.get("prop_type_label", "아파트")),
        str(record_payload.get("item_no", "")),
        str(record_payload.get("status", "진행중")),
        str(summary.get("main_title", filename)),
        str(summary.get("trade_type", "매매")),
        str(summary.get("price_text", "")),
        str(summary.get("location", "")),
        str(record_payload.get("memo", "")),
        json.dumps(record_payload, ensure_ascii=False),
    ]


def gsheet_save_record(filename: str, record_payload: Dict[str, Any]) -> Tuple[bool, str]:
    """매물 1건을 구글 시트에 저장(이미 같은 파일명이 있으면 해당 행 업데이트)합니다."""
    try:
        ws = _get_worksheet()
        row_values = _record_to_row(filename, record_payload)
        col_a = ws.col_values(1)
        target_row_idx = None
        for idx, val in enumerate(col_a, start=1):
            if idx == 1:
                continue
            if str(val).strip() == filename:
                target_row_idx = idx
                break

        if target_row_idx is not None:
            ws.update(values=[row_values], range_name=f"A{target_row_idx}:K{target_row_idx}")
        else:
            ws.append_row(row_values, value_input_option="RAW")
        invalidate_gsheet_cache()
        return True, f"매물 [{filename}] 구글 시트 영구 보관 완료!"
    except Exception as e:
        return False, f"구글 시트 저장 실패: {e}"


def _parse_saved_ts(saved_at: str) -> float:
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y%m%d"):
        try:
            return datetime.datetime.strptime(str(saved_at).strip(), fmt).timestamp()
        except Exception:
            continue
    return 0.0


def gsheet_list_records(force_refresh: bool = False) -> Tuple[bool, List[Dict[str, Any]]]:
    """구글 시트에 저장된 전체 매물 목록을 최신순으로 반환합니다. (60초 캐시 적용)"""
    now = time.time()
    if (
        not force_refresh
        and _RECORDS_CACHE.get("records") is not None
        and (now - _RECORDS_CACHE.get("ts", 0.0)) < _RECORDS_CACHE_TTL
    ):
        return True, list(_RECORDS_CACHE["records"])
    try:
        ws = _get_worksheet()
        all_rows = ws.get_all_values()
        records = []
        for idx, row in enumerate(all_rows):
            if idx == 0 or not row or not str(row[0]).strip():
                continue
            # 부족한 열 패딩
            padded = row + [""] * max(0, len(SHEET_HEADERS) - len(row))
            fn = padded[0].strip()
            saved_at = padded[1].strip()
            prop_label = padded[2].strip() or "아파트"
            item_no = padded[3].strip()
            status = padded[4].strip() or "진행중"
            main_title = padded[5].strip() or fn
            trade_type = padded[6].strip() or "매매"
            price_text = padded[7].strip()
            location = padded[8].strip()
            memo = padded[9].strip()

            prop_type = "apt"
            raw_obj = None
            if padded[10]:
                try:
                    raw_obj = json.loads(padded[10])
                    prop_type = raw_obj.get("prop_type", "apt")
                except Exception:
                    raw_obj = None
            else:
                prop_type = {"아파트": "apt", "상가": "comm", "주택": "house", "공장": "factory"}.get(prop_label, "apt")

            rec_entry = {
                "filename": fn,
                "file_id": fn.replace(".json", ""),
                "item_no": item_no,
                "prop_type": prop_type,
                "prop_type_label": prop_label,
                "status": status,
                "memo": memo,
                "saved_at": saved_at,
                "mtime": _parse_saved_ts(saved_at) or float(idx),
                "main_title": main_title,
                "price_text": price_text,
                "location": location,
                "trade_type": trade_type,
            }
            if isinstance(raw_obj, dict):
                rec_entry["_raw_record"] = raw_obj
            records.append(rec_entry)
        records.sort(key=lambda x: x["mtime"], reverse=True)
        _RECORDS_CACHE["records"] = list(records)
        _RECORDS_CACHE["ts"] = now
        return True, records
    except Exception:
        return False, []


def gsheet_load_record(filename: str) -> Tuple[bool, Optional[Dict[str, Any]]]:
    """지정된 파일명의 매물 전체 JSON 데이터를 구글 시트에서 불러옵니다."""
    try:
        ws = _get_worksheet()
        col_a = ws.col_values(1)
        for idx, val in enumerate(col_a, start=1):
            if idx == 1:
                continue
            if str(val).strip() == filename:
                row = ws.row_values(idx)
                if len(row) >= 11 and row[10]:
                    return True, json.loads(row[10])
                return False, None
        return False, None
    except Exception:
        return False, None


def gsheet_delete_record(filename: str) -> Tuple[bool, str]:
    """지정된 파일명의 행을 구글 시트에서 삭제합니다."""
    try:
        ws = _get_worksheet()
        col_a = ws.col_values(1)
        for idx, val in enumerate(col_a, start=1):
            if idx == 1:
                continue
            if str(val).strip() == filename:
                ws.delete_rows(idx)
                invalidate_gsheet_cache()
                return True, f"매물 [{filename}] 구글 시트에서 삭제 완료!"
        return False, "구글 시트에 해당 파일이 없습니다."
    except Exception as e:
        return False, f"구글 시트 삭제 실패: {e}"


def gsheet_update_status(filename: str, new_status: str) -> Tuple[bool, str]:
    """구글 시트의 매물 상태(진행중/거래완료/보류)를 업데이트합니다."""
    try:
        ws = _get_worksheet()
        col_a = ws.col_values(1)
        for idx, val in enumerate(col_a, start=1):
            if idx == 1:
                continue
            if str(val).strip() == filename:
                row = ws.row_values(idx)
                padded = row + [""] * max(0, len(SHEET_HEADERS) - len(row))
                padded[4] = new_status
                if padded[10]:
                    try:
                        obj = json.loads(padded[10])
                        obj["status"] = new_status
                        padded[10] = json.dumps(obj, ensure_ascii=False)
                    except Exception:
                        pass
                ws.update(values=[padded[:len(SHEET_HEADERS)]], range_name=f"A{idx}:K{idx}")
                invalidate_gsheet_cache()
                return True, f"상태 [{new_status}] 변경 완료!"
        return False, "구글 시트에 해당 파일이 없습니다."
    except Exception as e:
        return False, f"상태 변경 실패: {e}"


def gsheet_export_all_records() -> Tuple[bool, List[Tuple[str, Dict[str, Any]]]]:
    """ZIP 백업을 위해 구글 시트의 모든 매물 JSON 데이터를 한 번에 읽어옵니다."""
    try:
        ws = _get_worksheet()
        all_rows = ws.get_all_values()
        out = []
        for idx, row in enumerate(all_rows):
            if idx == 0 or len(row) < 11 or not row[0].strip() or not row[10].strip():
                continue
            try:
                out.append((row[0].strip(), json.loads(row[10])))
            except Exception:
                continue
        return True, out
    except Exception:
        return False, []
