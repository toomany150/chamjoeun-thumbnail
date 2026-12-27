import streamlit as st
import streamlit.components.v1 as components
import io
import os
import re
import base64
import sys
import importlib

# ----------------------------------------------------
# ⚡ [최고속 로그인 우선 처리] 무거운 모듈 로딩 전에 페이지 설정 & 로그인 화면 즉시 출력
# ----------------------------------------------------
st.set_page_config(
    page_title="부동산 블로그 썸네일 & 네이버광고",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded"
)

VALID_PASSWORDS = ["참좋은1234", "4989"]

if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated:
    st.markdown("""
    <style>
        html, body, [class*="css"] {
            font-family: 'Malgun Gothic', 'Apple SD Gothic Neo', -apple-system, BlinkMacSystemFont, system-ui, sans-serif;
        }
        .stAppDeployButton, [data-testid="stAppDeployButton"], [data-testid="manage-app-button"] {
            display: none !important;
        }
        div[data-baseweb="input"] {
            background-color: #FFFFFF !important;
            border: 1.8px solid #CBD5E0 !important;
            border-radius: 8px !important;
        }
        div[data-baseweb="input"]:focus-within {
            border-color: #F48A26 !important;
            box-shadow: 0 0 0 3px rgba(244, 138, 38, 0.25) !important;
        }
        /* 크롬 비밀번호 관리자('비밀번호를 업데이트하시겠습니까?') 팝업 원천 차단 + 입력문자 점(••••) 마스킹 유지 */
        div[data-baseweb="input"] input {
            -webkit-text-security: disc !important;
        }
    </style>
    """, unsafe_allow_html=True)

    col_l1, col_l2, col_l3 = st.columns([1, 1.4, 1])
    with col_l2:
        st.markdown("<br/><br/>", unsafe_allow_html=True)
        with st.container():
            st.markdown("""
            <div style="text-align: center; margin-bottom: 20px;">
                <span style="font-size: 45px;">🏢</span>
                <h2 style="margin: 10px 0 5px 0; color: #1E2022; font-weight: 800;">참좋은공인중개사</h2>
                <h4 style="margin: 0; color: #F48A26; font-weight: 700;">썸네일 & 네이버광고 올인원 마스터</h4>
                <p style="color: #6C757D; font-size: 14px; margin-top: 8px;">
                    보안 접속을 위해 설정된 접속 코드를 입력해주세요.
                </p>
            </div>
            """, unsafe_allow_html=True)

            input_pw = st.text_input(
                "접속 코드 입력",
                type="default",
                autocomplete="off",
                placeholder="접속 코드 입력 (예: 4989)",
                key="login_access_code_input",
                help="설정된 접근 코드를 입력해주세요."
            )
            submit_btn = st.button("🔓 로그인하여 시작하기", type="primary", use_container_width=True)
            quick_btn = st.button("⚡ 원클릭 빠른 입장 (4989 자동 인증)", use_container_width=True, help="클릭 한 번으로 바로 입장합니다.")

            if quick_btn or submit_btn or (input_pw and input_pw.strip() in VALID_PASSWORDS):
                if quick_btn or (input_pw and input_pw.strip() in VALID_PASSWORDS):
                    st.session_state.authenticated = True
                    st.rerun()
                elif submit_btn:
                    if not input_pw:
                        st.warning("비밀번호(4989)를 입력하시거나 위 [⚡ 원클릭 빠른 입장] 버튼을 눌러주세요.")
                    else:
                        st.error("비밀번호가 일치하지 않습니다. (기본 비밀번호: 4989)")

            st.markdown("""
            <div style="text-align: center; margin-top: 25px; color: #4A5568; font-size: 13px; line-height: 1.5;">
                🔒 참좋은공인중개사사무소 (대표 신제환 ☎ 010-9667-4201)<br/>
                📍 부산광역시 사상구 강선로 9, 1층 (등록번호: 제 26530-2026-00009 호)<br/>
                PC & 스마트폰 모바일 동시 지원
            </div>
            """, unsafe_allow_html=True)
    st.stop()

# 🛡️ [멀티탭 위젯 상태 영구 보존 - Tab-Scoped Shadow Backup]
# Streamlit의 _remove_stale_widgets가 비활성 탭의 위젯 ID를 삭제하면 _old_state[user_key]에 남아 있던
# 초기 기본값('좀비 값', 예: '부산광역시 사상구 괘법동', '1층 / 지상 5층', '🏢 아파트')이 되살아납니다.
# 직전 실행에서 실제로 화면에 렌더링된 탭의 위젯 키만 백업 딕셔너리(_persisted_form_backup)에 미러링하고,
# 그 외 비활성 탭의 모든 키는 백업에서 무조건 덮어써서 좀비 기본값 부활을 100% 원천 봉쇄합니다.
_PERSIST_PREFIXES = (
    "active_", "ad_", "comm_ad_", "comm_lease_", "comm_sale_", "comm_item_no", "comm_thumb_",
    "comm_office_", "comm_assistant_", "comm_deal_", "comm_input_naver_", "comm_custom_", "comm_poster_",
    "house_ad_", "house_item_no", "house_main_", "house_sub_", "house_feature_",
    "house_trade_", "house_price_", "house_spec", "house_show_", "house_footer_",
    "house_office_", "house_assistant_", "house_deal_", "house_input_naver_", "house_thumb_", "house_custom_", "house_poster_",
    "factory_ad_", "factory_item_no", "factory_main_", "factory_sub_", "factory_feature_",
    "factory_trade_", "factory_price_", "factory_spec", "factory_show_", "factory_footer_",
    "factory_office_", "factory_assistant_", "factory_deal_", "factory_input_naver_", "factory_thumb_", "factory_custom_", "factory_poster_",
    "apt_thumb_", "apt_deal_", "apt_poster_", "apt_custom_", "poster_", "item_no", "main_title", "sub_title", "feature_text",
    "thumb_", "spec_line", "office_tel_input", "assistant_phone_input",
    "input_naver_", "quick_save_", "storage_input_", "img_conv_main_",
    "sold_text", "sold_bg_color", "sold_text_color", "sold_opacity", "sold_scale",
)
_PERSIST_EXCLUDE_SUBSTRS = (
    "btn", "uploader", "_pdf", "_file", "_dl", "qsave", "picker_ui", "code_ui",
)
_TAB_OWNED_PREFIXES = {
    ("📋 중개대상물표시", "🏢 아파트"): ("active_ad_sub", "ad_", "input_naver_"),
    ("📋 중개대상물표시", "🏡 주택"): ("active_ad_sub", "ad_house_item_no_input", "house_ad_", "house_input_naver_"),
    ("📋 중개대상물표시", "🏬 상가"): ("active_ad_sub", "ad_comm_item_no_input", "comm_ad_", "comm_input_naver_"),
    ("📋 중개대상물표시", "🏭 공장"): ("active_ad_sub", "ad_factory_item_no_input", "factory_ad_", "factory_input_naver_"),
    ("🖼️ 썸네일", "🏢 아파트"): ("active_thumb_sub", "apt_thumb_", "apt_deal_", "item_no", "main_title", "sub_title", "feature_text", "thumb_", "spec_line", "office_tel_input", "assistant_phone_input"),
    ("🖼️ 썸네일", "🏡 주택"): ("active_thumb_sub", "house_item_no", "house_main_", "house_sub_", "house_feature_", "house_trade_", "house_price_", "house_spec", "house_show_", "house_footer_", "house_office_", "house_assistant_", "house_deal_", "house_thumb_"),
    ("🖼️ 썸네일", "🏬 상가"): ("active_thumb_sub", "comm_thumb_", "comm_lease_", "comm_sale_", "comm_item_no", "comm_office_", "comm_assistant_", "comm_deal_"),
    ("🖼️ 썸네일", "🏭 공장"): ("active_thumb_sub", "factory_item_no", "factory_main_", "factory_sub_", "factory_feature_", "factory_trade_", "factory_price_", "factory_spec", "factory_show_", "factory_footer_", "factory_office_", "factory_assistant_", "factory_deal_", "factory_thumb_"),
    ("🖨️ 창문부착용A4", "🏢 아파트"): ("active_poster_sub", "poster_apt_", "apt_poster_", "apt_custom_"),
    ("🖨️ 창문부착용A4", "🏡 주택"): ("active_poster_sub", "poster_house_", "house_poster_", "house_custom_"),
    ("🖨️ 창문부착용A4", "🏬 상가"): ("active_poster_sub", "poster_comm_", "comm_poster_", "comm_custom_"),
    ("🖨️ 창문부착용A4", "🏭 공장"): ("active_poster_sub", "poster_factory_", "factory_poster_", "factory_custom_"),
    ("🖼️ 이미지➔HTML 변환", None): ("img_conv_main_",),
    ("📁 매물보관함", None): ("storage_input_",),
    ("🏷️ 판매완료", None): ("sold_",),
}


def _is_persistable_key(k: str) -> bool:
    return k.startswith(_PERSIST_PREFIXES) and not any(ex in k for ex in _PERSIST_EXCLUDE_SUBSTRS)


def _key_owned_by_tab(k: str, tab_sig) -> bool:
    if k == "active_main_tab":
        return True
    if not tab_sig:
        return False
    prefixes = _TAB_OWNED_PREFIXES.get(tab_sig, ())
    if not prefixes:
        return False
    # ad_comm_item_no_input 등 타 매물번호 입력창이 아파트('ad_')에 잘못 매칭되지 않도록 보호
    if tab_sig == ("📋 중개대상물표시", "🏢 아파트") and k in ("ad_comm_item_no_input", "ad_house_item_no_input", "ad_factory_item_no_input"):
        return False
    return k.startswith(prefixes)


def _backup_set(key: str, val):
    """비위젯 백업 딕셔너리에 값을 함께 기록합니다 (크로스탭 동기화·초기화 시 백업 최신화)."""
    try:
        if isinstance(val, (str, bool, int, float)) and _is_persistable_key(key):
            fb = st.session_state.get("_persisted_form_backup")
            if isinstance(fb, dict):
                fb[key] = val
    except Exception:
        pass


_form_backup = st.session_state.get("_persisted_form_backup")
if not isinstance(_form_backup, dict):
    _form_backup = {}
    st.session_state["_persisted_form_backup"] = _form_backup

_last_rendered_tab_sig = st.session_state.get("_last_rendered_tab_sig")

# 1단계: 직전 실행에서 실제로 렌더링되어 사용자가 편집할 수 있었던 탭의 위젯 값만 백업에 미러링
if _last_rendered_tab_sig is not None:
    for _pk in list(st.session_state.keys()):
        if _is_persistable_key(_pk) and _key_owned_by_tab(_pk, _last_rendered_tab_sig):
            try:
                _pv = st.session_state[_pk]
            except Exception:
                continue
            if isinstance(_pv, (str, bool, int, float)):
                _form_backup[_pk] = _pv

# 2단계: 직전 실행에서 렌더링되지 않았던(비활성) 탭의 모든 키를 백업에서 무조건 복원 (좀비 초기값 부활 100% 차단!)
for _bk, _bv in list(_form_backup.items()):
    if _last_rendered_tab_sig is None or not _key_owned_by_tab(_bk, _last_rendered_tab_sig):
        try:
            st.session_state[_bk] = _bv
        except Exception:
            pass


def _should_auto_fuse(last_sig: str, art_val: str, pdf_part: str) -> bool:
    """탭 이동으로 file_uploader가 비워졌을 때(NO_PDF) 이미 크롤링한 매물이 자동 재크롤링되어 수동 입력을 덮어쓰는 현상을 차단합니다."""
    art_c = str(art_val or "").strip()
    cur_sig = f"{art_c}|{pdf_part}" if (art_c or pdf_part != "NO_PDF") else ""
    if not cur_sig or str(last_sig or "") == cur_sig:
        return False
    if pdf_part == "NO_PDF" and art_c and str(last_sig or "").startswith(f"{art_c}|"):
        return False
    return True

from PIL import Image
import subprocess

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import thumbnail_generator
import property_ad_spec
import commercial_ad_spec
import document_parser
import naver_crawler
import design_manager
import storage_manager
# GitHub 자동 배포(Streamlit Cloud 핫리로드) 시 파일이 실제로 바뀐 모듈만 1회 안전 리로드 (평소 클릭 시 캐시 100% 유지)
for _mod in (thumbnail_generator, property_ad_spec, commercial_ad_spec, document_parser, naver_crawler, design_manager, storage_manager):
    try:
        _mf = getattr(_mod, "__file__", None)
        if _mf and os.path.exists(_mf):
            _mt = os.path.getmtime(_mf)
            _prev_mt = getattr(_mod, "_loaded_file_mtime", None)
            _needs_reload = (_prev_mt is not None and _prev_mt != _mt)
            if _prev_mt is None:
                if (_mod is thumbnail_generator and (not getattr(_mod, "_LEGAL_M2_ONLY_V1", False) or not getattr(_mod, "_THUMB_DESIGN_MODE_V2", False))) or \
                   (_mod is document_parser and (not hasattr(_mod, "parse_commercial_proposal_pdf") or not getattr(_mod, "_BLDG_REGISTER_PRIORITY_V2", False))) or \
                   (_mod is naver_crawler and not hasattr(_mod, "fetch_zoning_by_pnu")) or \
                   (_mod is property_ad_spec and (_mod.DEFAULT_SPEC.get("include_office_info") is not False or any(it.get("id") == "households" and it.get("title") != "총세대수" for it in getattr(_mod, "AD_SPEC_FIELDS", [])))) or \
                   (_mod is storage_manager and not getattr(_mod, "_BUNDLE_SNAPSHOT_FIX_V2", False)) or \
                   (_mod is commercial_ad_spec and (_mod.DEFAULT_COMMERCIAL_SPEC_LEASE.get("current_use") != "" or _mod.DEFAULT_COMMERCIAL_SPEC_LEASE.get("include_office_info") is not False or _mod.DEFAULT_COMMERCIAL_SPEC_LEASE.get("facility_info") != "")):
                    _needs_reload = True
            if _needs_reload:
                importlib.reload(_mod)
            _mod._loaded_file_mtime = os.path.getmtime(_mf)
    except Exception:
        pass
ASSETS_DIR = getattr(thumbnail_generator, "ASSETS_DIR", os.path.join(BASE_DIR, "assets"))





from design_manager import (
    load_all_designs,
    save_custom_design,
    delete_design,
    get_design_by_name,
    import_design_from_json,
    import_design_from_image,
    reset_default_designs,
    export_all_designs_json
)
from thumbnail_generator import (
    render_thumbnail,
    render_commercial_lease_thumbnail,
    render_commercial_sale_thumbnail,
    render_a4_window_poster,
    render_sold_overlay_image,
    sanitize_area_to_m2,
    ASSETS_DIR
)

# 썸네일·창문부착용A4 세션에 기존 '평' 단위 문구가 남아있을 경우 법정 계량단위(㎡)로 즉시 자동 정제
_M2_SANITIZE_PREFIXES = (
    "comm_lease_", "comm_sale_", "poster_",
    "house_spec", "house_feature_", "house_sub_",
    "factory_spec", "factory_feature_", "factory_sub_",
    "spec_line", "feature_text", "sub_title",
)
for _mk in list(st.session_state.keys()):
    if _mk.startswith(_M2_SANITIZE_PREFIXES) and not any(ex in _mk for ex in _PERSIST_EXCLUDE_SUBSTRS):
        _mv = st.session_state.get(_mk)
        if isinstance(_mv, str) and "평" in _mv:
            _cleaned_mv = sanitize_area_to_m2(_mv)
            if _cleaned_mv != _mv:
                try:
                    st.session_state[_mk] = _cleaned_mv
                except Exception:
                    pass
                _backup_set(_mk, _cleaned_mv)
if isinstance(_form_backup, dict):
    for _mk, _mv in list(_form_backup.items()):
        if _mk.startswith(_M2_SANITIZE_PREFIXES) and isinstance(_mv, str) and "평" in _mv:
            _form_backup[_mk] = sanitize_area_to_m2(_mv)
from property_ad_spec import (
    DEFAULT_SPEC,
    SAMPLE_APT_SPEC,
    BLANK_SPEC,
    OFFICE_SPEC,
    SPEC_ITEMS_META,
    format_area_text,
    get_ordered_spec_table_data,
    get_house_spec_table_data,
    get_factory_spec_table_data,
    generate_blog_html_table,
    generate_standalone_blog_html_file,
    generate_clipboard_text,
    generate_naver_ad_guide_text,
    render_spec_table_image
)
from commercial_ad_spec import (
    DEFAULT_COMMERCIAL_SPEC_LEASE,
    DEFAULT_COMMERCIAL_SPEC_SALE,
    format_commercial_area_text,
    get_commercial_spec_table_data,
    generate_commercial_blog_html_table,
    generate_commercial_clipboard_text,
    generate_commercial_naver_ad_guide_text,
    render_commercial_spec_table_image
)
from document_parser import (
    parse_official_document,
    parse_single_or_multi_document,
    parse_raw_script_document,
    parse_building_register_title,
    parse_building_register_exclusive,
    merge_building_registers,
    merge_building_and_land_documents,
    merge_crawled_and_document_data,
    format_location_dong_only,
    format_commercial_location_dong_only,
    identify_document_type,
    extract_pages_text_from_pdf,
    parse_commercial_proposal_pdf,
    parse_commercial_proposal_text
)
from naver_crawler import (
    crawl_naver_article,
    parse_naver_clipboard_text,
    extract_article_number,
    format_thumb_price,
    format_price_manwon,
    extract_maintenance_fee_and_detail,
    normalize_direction_kr,
    normalize_move_in_date
)
try:
    from storage_manager import (
        render_tab_storage,
        restore_listing_to_session,
        save_listing_record,
        collect_current_session_data,
        render_quick_save_bar
    )
except Exception as _sm_err:
    try:
        import importlib
        import storage_manager
        importlib.reload(storage_manager)
        from storage_manager import (
            render_tab_storage,
            restore_listing_to_session,
            save_listing_record,
            collect_current_session_data,
            render_quick_save_bar
        )
    except Exception as _sm_err2:
        def render_tab_storage(*args, **kwargs):
            st.error(f"보관함 모듈 로드 오류: {_sm_err2}")
        def restore_listing_to_session(*args, **kwargs): return False
        def save_listing_record(*args, **kwargs): return (False, "보관함 모듈 로드 실패", "")
        def collect_current_session_data(*args, **kwargs): return ({}, {}, {}, "001")
        def render_quick_save_bar(*args, **kwargs): pass

from collections import OrderedDict

@st.cache_resource
def _get_shared_image_render_cache():
    return OrderedDict()

_IMAGE_RENDER_CACHE = _get_shared_image_render_cache()
_MAX_IMAGE_CACHE_SIZE = 64

def _make_render_cache_key(val):
    if val is None or isinstance(val, (str, int, float, bool)):
        return val
    if isinstance(val, (list, tuple)):
        return tuple(_make_render_cache_key(x) for x in val)
    if isinstance(val, dict):
        return tuple(sorted((str(k), _make_render_cache_key(v)) for k, v in val.items()))
    if hasattr(val, "name") and hasattr(val, "size"):
        return ("UploadedFile", getattr(val, "name", ""), getattr(val, "size", 0))
    if isinstance(val, Image.Image):
        return ("PIL", val.size, val.mode, id(val))
    return str(val)

def _wrap_cached_image_renderer(fn):
    """12개 서브탭의 고화질 PIL 이미지 렌더링 및 PNG 압축을 메모리에 캐싱하여 화면 전환/입력 속도를 10배 이상 가속합니다."""
    def wrapper(*args, **kwargs):
        try:
            key = (fn.__name__, _make_render_cache_key(args), _make_render_cache_key(kwargs))
        except Exception:
            key = None

        if key is not None and key in _IMAGE_RENDER_CACHE:
            _IMAGE_RENDER_CACHE.move_to_end(key)
            return _IMAGE_RENDER_CACHE[key]

        try:
            img = fn(*args, **kwargs)
        except Exception as e:
            import traceback
            import inspect
            print(f"[ERROR in {fn.__name__}]: {e}")
            traceback.print_exc()
            try:
                sig = inspect.signature(fn)
                has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
                if not has_var_kw:
                    valid_kw = {k: v for k, v in kwargs.items() if k in sig.parameters}
                    img = fn(*args, **valid_kw)
                else:
                    raise e
            except Exception:
                raise e
        if isinstance(img, Image.Image):
            orig_save = img.save
            buf = io.BytesIO()
            orig_save(buf, format="PNG", quality=95)
            cached_png = buf.getvalue()

            def _fast_save(fp, format=None, **save_params):
                if (format is None or str(format).upper() == "PNG") and hasattr(fp, "write"):
                    fp.write(cached_png)
                else:
                    orig_save(fp, format=format, **save_params)

            img.save = _fast_save
            img._cached_png_bytes = cached_png

        if key is not None:
            _IMAGE_RENDER_CACHE[key] = img
            while len(_IMAGE_RENDER_CACHE) > _MAX_IMAGE_CACHE_SIZE:
                _IMAGE_RENDER_CACHE.popitem(last=False)
        return img
    return wrapper

render_thumbnail = _wrap_cached_image_renderer(render_thumbnail)
render_commercial_lease_thumbnail = _wrap_cached_image_renderer(render_commercial_lease_thumbnail)
render_commercial_sale_thumbnail = _wrap_cached_image_renderer(render_commercial_sale_thumbnail)
render_a4_window_poster = _wrap_cached_image_renderer(render_a4_window_poster)
render_spec_table_image = _wrap_cached_image_renderer(render_spec_table_image)
render_commercial_spec_table_image = _wrap_cached_image_renderer(render_commercial_spec_table_image)

def render_direct_download_button(image_bytes: bytes, file_name: str, button_label: str, bg_color: str = "#F48A26") -> str:
    """브라우저 네이티브에서 100% 즉시 다운로드되는 HTML base64 링크를 생성합니다."""
    clean_name = re.sub(r'[\\/*?:"<>|]', "", file_name).strip()
    b64_data = base64.b64encode(image_bytes).decode()
    return f"""
    <div style="margin: 8px 0 14px 0;">
        <a href="data:image/png;base64,{b64_data}" download="{clean_name}" 
           style="display: block; text-align: center; background-color: {bg_color}; color: #FFFFFF !important; 
                  padding: 14px 20px; border-radius: 9px; font-weight: 700; text-decoration: none; 
                  font-size: 15px; box-shadow: 0 4px 12px rgba(244,138,38,0.3); transition: all 0.2s ease-in-out;">
           {button_label}
        </a>
    </div>
    """

def render_direct_print_button(image_bytes: bytes, file_name: str, button_label: str = "창문부착용A4바로출력", bg_color: str = "#1E293B") -> str:
    """브라우저의 인쇄 대화상자(Ctrl+P)를 즉시 호출하여 A4 용지에 꽉 차게 출력하는 고화질 인쇄 버튼을 생성합니다."""
    clean_name = re.sub(r'[\\/*?:"<>|\'\"]', "", file_name).strip()
    b64_data = base64.b64encode(image_bytes).decode()
    uid = abs(hash(file_name + str(len(image_bytes)))) % 1000000

    # inline onclick 에서 큰따옴표 충돌이 전혀 발생하지 않도록 작은따옴표와 DOM 엘리먼트 생성 방식으로 완벽 격리
    js_code = (
        "(function(){"
        "try{"
        f"var ta=document.getElementById('print_data_{uid}');"
        "if(!ta)return;"
        "var b64=ta.value;"
        "var iframe=document.createElement('iframe');"
        "iframe.style.position='fixed';"
        "iframe.style.right='0';"
        "iframe.style.bottom='0';"
        "iframe.style.width='0';"
        "iframe.style.height='0';"
        "iframe.style.border='0';"
        "document.body.appendChild(iframe);"
        "var doc=iframe.contentWindow.document;"
        "doc.open();"
        "doc.write('<!DOCTYPE html><html><head><title>Print</title><style>@page{size:A4 portrait;margin:0;}body{margin:0;padding:0;display:flex;justify-content:center;align-items:center;background:#fff;}img{width:100%;height:auto;max-height:100vh;object-fit:contain;}</style></head><body></body></html>');"
        "doc.close();"
        "var img=doc.createElement('img');"
        "img.src='data:image/png;base64,'+b64;"
        "img.onload=function(){"
        "setTimeout(function(){"
        "try{"
        "iframe.contentWindow.focus();"
        "iframe.contentWindow.print();"
        "}catch(err){window.print();}"
        "},300);"
        "};"
        "doc.body.appendChild(img);"
        "setTimeout(function(){try{document.body.removeChild(iframe);}catch(e){}},60000);"
        "}catch(e){alert('인쇄 호출 중 오류가 발생했습니다: '+e);}"
        "})();"
    )

    clean_text = button_label.replace("🖨️", "").replace("[원클릭 즉시 인쇄]", "").replace("(Ctrl+P)", "").strip()
    if not clean_text:
        clean_text = "창문부착용A4바로출력"

    return f"""<div style="margin: 8px 0 14px 0;">
<textarea id="print_data_{uid}" style="display:none;">{b64_data}</textarea>
<button id="print_btn_{uid}" onclick="{js_code}" style="width: 100%; display: flex; align-items: center; justify-content: center; gap: 8px; text-align: center; background-color: {bg_color}; color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important; padding: 15px 20px; border-radius: 9px; font-weight: 800; border: 1.5px solid #475569; cursor: pointer; font-size: 17px; box-shadow: 0 4px 14px rgba(15,23,42,0.35); transition: all 0.2s ease-in-out;">
<span style="font-size: 20px; color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important;">🖨️</span>
<span style="color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important; font-weight: 800; font-size: 17px; letter-spacing: -0.3px;">{clean_text}</span>
</button>
</div>"""

def render_blog_html_action_bar(table_html: str, filename_base: str, key_prefix: str):
    """
    네이버 블로그(스마트에디터 ONE)에 메모장 변환 과정 없이 바로 표 서식을 넣는 올인원 컨트롤러:
    1) [좌측] 📋 원클릭 '완성된 표' 서식 복사 (클릭 후 블로그 글쓰기 창에서 바로 Ctrl+V 하면 표 디자인 그대로 안착!)
    2) [우측] 💾 완성된 표(.html) 통합 파일 다운로드 (메모장 열기·붙여넣기·저장 1~3단계를 하나로 통합한 완성형 파일)
    """
    clean_name = re.sub(r'[\\/*?:"<>|\'\"]', '', filename_base).strip()
    if not clean_name:
        clean_name = "중개대상물정보.html"
    if not clean_name.lower().endswith(".html"):
        clean_name += ".html"

    html_file_bytes = generate_standalone_blog_html_file(table_html, title=clean_name.replace(".html", ""))
    b64_html = base64.b64encode(table_html.encode("utf-8")).decode("ascii")
    btn_html_dl_key = f"{key_prefix}_html_file_dl"

    st.markdown(f"""
    <style>
    div.st-key-{btn_html_dl_key} {{
        margin: 0 !important;
        padding: 0 !important;
        height: 48px !important;
    }}
    div.st-key-{btn_html_dl_key} button {{
        background: #0F172A !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        font-weight: 800 !important;
        font-size: 14.5px !important;
        height: 48px !important;
        min-height: 48px !important;
        max-height: 48px !important;
        border-radius: 9px !important;
        border: none !important;
        box-shadow: 0 4px 12px rgba(15,23,42,0.25) !important;
        width: 100% !important;
        box-sizing: border-box !important;
        padding: 0 14px !important;
        margin: 0 !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        transition: all 0.2s ease-in-out !important;
    }}
    div.st-key-{btn_html_dl_key} button:hover {{
        background: #1E293B !important;
        transform: translateY(-2px) !important;
    }}
    div.st-key-{btn_html_dl_key} button p,
    div.st-key-{btn_html_dl_key} button span {{
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        font-weight: 800 !important;
        font-size: 14.5px !important;
        line-height: 1 !important;
        margin: 0 !important;
        padding: 0 !important;
    }}
    </style>
    """, unsafe_allow_html=True)

    col_bh1, col_bh2 = st.columns([1.15, 1], gap="small")
    with col_bh1:
        rich_copy_iframe = f"""
        <!DOCTYPE html>
        <html>
        <head>
        <meta charset="utf-8">
        <style>
            * {{ margin: 0; padding: 0; box-sizing: border-box; }}
            html, body {{
                margin: 0;
                padding: 0;
                height: 48px;
                overflow: hidden;
                background: transparent;
                font-family: -apple-system, BlinkMacSystemFont, "Pretendard", "Malgun Gothic", sans-serif;
            }}
            .rich-copy-btn {{
                width: 100%;
                height: 48px;
                min-height: 48px;
                max-height: 48px;
                display: flex;
                align-items: center;
                justify-content: center;
                gap: 6px;
                background-color: #2563EB;
                color: #FFFFFF;
                padding: 0 14px;
                border-radius: 9px;
                font-weight: 800;
                font-size: 14.5px;
                border: none;
                cursor: pointer;
                box-shadow: 0 4px 12px rgba(37,99,235,0.28);
                transition: all 0.2s ease-in-out;
            }}
            .rich-copy-btn:hover {{
                background-color: #1D4ED8;
            }}
        </style>
        </head>
        <body>
        <button id="richBtn" class="rich-copy-btn" onclick="copyRichTable()">
            <span>📋</span>
            <span id="richBtnText">완성된 표 원클릭 복사 (블로그에 바로 Ctrl+V)</span>
        </button>
        <div id="hiddenRenderBox" contenteditable="true" style="position:fixed; left:-99999px; top:0; width:780px; opacity:0; pointer-events:none;"></div>
        <script>
        function copyRichTable() {{
            var rawHtml = decodeURIComponent(escape(window.atob('{b64_html}')));
            var box = document.getElementById('hiddenRenderBox');
            var btn = document.getElementById('richBtn');
            var btnTxt = document.getElementById('richBtnText');
            box.innerHTML = rawHtml;

            var copied = false;
            try {{
                var range = document.createRange();
                range.selectNodeContents(box);
                var sel = window.getSelection();
                sel.removeAllRanges();
                sel.addRange(range);
                copied = document.execCommand('copy');
                sel.removeAllRanges();
            }} catch (e) {{
                copied = false;
            }}

            if (copied) {{
                showSuccess(btn, btnTxt);
            }} else if (navigator.clipboard && window.ClipboardItem) {{
                var blobHtml = new Blob([rawHtml], {{ type: 'text/html' }});
                var blobText = new Blob([box.innerText || rawHtml], {{ type: 'text/plain' }});
                var item = new ClipboardItem({{ 'text/html': blobHtml, 'text/plain': blobText }});
                navigator.clipboard.write([item]).then(function() {{
                    showSuccess(btn, btnTxt);
                }}).catch(function() {{
                    alert('표 복사에 실패했습니다. 우측의 [.html 통합 파일 다운로드] 버튼을 이용해주세요.');
                }});
            }} else {{
                alert('표 복사에 실패했습니다. 우측의 [.html 통합 파일 다운로드] 버튼을 이용해주세요.');
            }}
        }}
        function showSuccess(btn, btnTxt) {{
            btn.style.backgroundColor = '#10B981';
            btnTxt.innerText = '✅ 복사 완료! 블로그 글쓰기 창에서 Ctrl+V 하세요!';
            setTimeout(function() {{
                btn.style.backgroundColor = '#2563EB';
                btnTxt.innerText = '완성된 표 원클릭 복사 (블로그에 바로 Ctrl+V)';
            }}, 3500);
        }}
        </script>
        </body>
        </html>
        """
        components.html(rich_copy_iframe, height=48)

    with col_bh2:
        st.download_button(
            label=f"💾 완성된 표(.html) 통합 파일 다운로드",
            data=html_file_bytes,
            file_name=clean_name,
            mime="text/html",
            key=btn_html_dl_key,
            use_container_width=True,
            help="메모장 열기·붙여넣기·저장(1~3번) 과정이 모두 통합된 완성형 .html 파일을 즉시 다운로드합니다."
        )

    st.markdown("""
    <div style="font-size: 12.5px; color: #1E293B; background: #EFF6FF; border: 1px solid #BFDBFE; padding: 10px 14px; border-radius: 8px; margin-top: 8px; margin-bottom: 12px; line-height: 1.55;">
        ✨ <b>메모장 작업 없이 네이버 블로그에 바로 올리는 3가지 방법:</b><br/>
        ① <b>[가장 빠름 - 1초 완성]</b> 좌측 파란색 <b>[📋 완성된 표 원클릭 복사]</b> 클릭 ➔ 네이버 블로그 글쓰기 창에서 바로 <b>붙여넣기(Ctrl+V)</b> 하면 회색 배경·주황 번호 표가 그대로 들어갑니다!<br/>
        ② <b>[하나의 .html 파일로 받기]</b> 우측 검정색 <b>[💾 완성된 표(.html) 통합 파일 다운로드]</b> 클릭 ➔ 다운로드된 파일을 더블클릭해 열고 복사 후 블로그에 붙여넣기<br/>
        ③ <b>[사진 파일 하나로 바로 올리기]</b> 바로 위 <b>[💾 1080px 중개대상물 표시 카드 저장 (.png)]</b>으로 받은 이미지 파일을 블로그에 사진 첨부하듯 그대로 올리기
    </div>
    """, unsafe_allow_html=True)


def _normalize_image_to_png_data_uri(raw_bytes: bytes, max_width: int = 2000):
    """
    업로드된 이미지(JPG/WEBP/GIF/PNG)를 네이버 블로그 클립보드(image/png)에 100% 호환되는
    표준 PNG 바이트 및 data:image/png;base64 URI로 변환합니다. (EXIF 회전 보정 포함)
    """
    from PIL import Image, ImageOps
    try:
        im = Image.open(io.BytesIO(raw_bytes))
        im = ImageOps.exif_transpose(im)
        w, h = im.size
        if w > max_width:
            ratio = max_width / float(w)
            im = im.resize((max_width, int(h * ratio)), Image.LANCZOS)
            w, h = im.size
        if im.mode not in ("RGB", "RGBA"):
            im = im.convert("RGBA" if "A" in im.getbands() else "RGB")
        buf = io.BytesIO()
        im.save(buf, format="PNG", optimize=True)
        png_bytes = buf.getvalue()
        b64 = base64.b64encode(png_bytes).decode("ascii")
        return f"data:image/png;base64,{b64}", png_bytes, w, h
    except Exception:
        b64 = base64.b64encode(raw_bytes).decode("ascii")
        return f"data:image/png;base64,{b64}", raw_bytes, 1080, 1080


def build_standalone_image_html_bytes(
    data_uri: str,
    title: str = "매물 이미지",
    align_val: str = "center",
    max_w_val: str = "100%",
    radius_val: str = "8px",
    alt_text: str = "매물 이미지"
) -> bytes:
    """
    [이미지 ➔ HTML 변환기 전용] 네이버 블로그 스마트에디터 ONE 정책에 완벽 호환되는
    순수 이미지(image/png) 클립보드 복사 버튼이 내장된 완성형 .html 파일을 생성합니다.
    (※ text/html에 Base64 data: URI 이미지를 함께 실으면 네이버가 '허용되지 않는 형식의 이미지'로
     차단하므로, 반드시 순수 image/png 바이너리만 클립보드에 기록합니다.)
    """
    inner_img_html = (
        f'<div style="text-align: {align_val}; margin: 0; padding: 0;">'
        f'<img id="blogTargetImg" src="{data_uri}" alt="{alt_text}" '
        f'style="max-width: {max_w_val}; width: auto; height: auto; border-radius: {radius_val}; '
        f'box-shadow: 0 4px 16px rgba(0,0,0,0.12); display: inline-block;" />'
        f'</div>'
    )
    standalone_html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<style>
  body {{
    font-family: -apple-system, BlinkMacSystemFont, 'Malgun Gothic', '맑은 고딕', sans-serif;
    background-color: #F1F5F9;
    margin: 0;
    padding: 30px 20px;
  }}
  .guide-box {{
    max-width: 780px;
    margin: 0 auto 20px auto;
    background: #FFFFFF;
    border: 2px solid #2563EB;
    border-radius: 12px;
    padding: 18px 22px;
    box-shadow: 0 4px 12px rgba(37,99,235,0.12);
    text-align: center;
  }}
  .btn-row {{
    display: flex;
    gap: 10px;
    flex-wrap: wrap;
    justify-content: center;
  }}
  .copy-btn {{
    flex: 2;
    min-width: 240px;
    padding: 15px 20px;
    background-color: #2563EB;
    color: #FFFFFF;
    font-size: 16.5px;
    font-weight: 800;
    border: none;
    border-radius: 8px;
    cursor: pointer;
    box-shadow: 0 4px 10px rgba(37,99,235,0.3);
    transition: all 0.2s;
  }}
  .copy-btn:hover {{
    background-color: #1D4ED8;
  }}
  .dl-btn {{
    flex: 1;
    min-width: 180px;
    padding: 15px 16px;
    background-color: #0F172A;
    color: #FFFFFF;
    font-size: 15px;
    font-weight: 700;
    border: none;
    border-radius: 8px;
    text-decoration: none;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    box-sizing: border-box;
    cursor: pointer;
  }}
  .dl-btn:hover {{
    background-color: #1E293B;
  }}
  .local-tip {{
    display: none;
    margin-top: 12px;
    padding: 12px 14px;
    background: #FFFBEB;
    border: 1.5px solid #F59E0B;
    border-radius: 8px;
    color: #92400E;
    font-size: 13.5px;
    font-weight: 600;
    line-height: 1.55;
    text-align: left;
  }}
  .table-wrap {{
    max-width: 780px;
    margin: 0 auto;
    background: #FFFFFF;
    padding: 14px;
    border-radius: 10px;
    box-shadow: 0 4px 16px rgba(15,23,42,0.06);
    text-align: {align_val};
    transition: box-shadow 0.25s, border-color 0.25s;
    border: 2px solid transparent;
  }}
  .table-wrap.highlight {{
    border-color: #2563EB;
    box-shadow: 0 0 0 4px rgba(37,99,235,0.22);
  }}
  .table-wrap img {{
    max-width: 100%;
    height: auto;
  }}
</style>
</head>
<body>
<div class="guide-box">
  <div style="font-size: 15px; font-weight: 700; color: #1E293B; margin-bottom: 10px;">
    💡 아래 파란색 버튼을 누르신 뒤, <b>네이버 블로그 글쓰기 창에서 붙여넣기(Ctrl+V)</b> 하시면 이미지가 바로 올라갑니다!
  </div>
  <div class="btn-row">
    <button id="copyTableBtn" class="copy-btn" onclick="copyRenderedTable()">
      📋 이 이미지 전체 복사하기 (클릭 후 블로그에 Ctrl+V)
    </button>
    <a class="dl-btn" href="{data_uri}" download="{title}.png">
      💾 PNG 이미지 저장
    </a>
  </div>
  <div id="localFileTip" class="local-tip">
    ⚠️ <b>PC 로컬 파일(file://) 크롬 보안 정책 안내:</b><br/>
    크롬 브라우저 보안 정책상 내 컴퓨터에 저장된 <code>.html</code> 파일에서는 버튼 자동 이미지 복사가 차단됩니다.<br/>
    👉 <b>해결 방법 ①:</b> 아래 이미지 위에서 <b>마우스 오른쪽 클릭 ➔ [이미지 복사]</b> 후 네이버 블로그에서 <b>Ctrl+V</b> 하시면 경고창 없이 100% 바로 올라갑니다!<br/>
    👉 <b>해결 방법 ②:</b> 웹 프로그램(<code>chamjoeun-thumb.streamlit.app</code>) 화면의 파란색 복사 버튼은 <b>1클릭으로 바로 복사</b>됩니다.
  </div>
</div>
<div id="blogTableTarget" class="table-wrap">
{inner_img_html}
</div>
<script>
var cachedPngBlob = null;
function dataUriToPngBlob(uri) {{
  var parts = uri.split(',');
  var bin = atob(parts[1]);
  var arr = new Uint8Array(bin.length);
  for (var i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
  return new Blob([arr], {{ type: 'image/png' }});
}}
function preparePngBlob() {{
  var img = document.getElementById('blogTargetImg');
  if (!img) return;
  try {{
    if (img.src.indexOf('data:image/png') === 0) {{
      cachedPngBlob = dataUriToPngBlob(img.src);
      return;
    }}
    if (img.complete && img.naturalWidth > 0) {{
      var c = document.createElement('canvas');
      c.width = img.naturalWidth;
      c.height = img.naturalHeight;
      c.getContext('2d').drawImage(img, 0, 0);
      c.toBlob(function(b) {{ if (b) cachedPngBlob = b; }}, 'image/png');
    }}
  }} catch (e) {{}}
}}
window.addEventListener('load', preparePngBlob);
setTimeout(preparePngBlob, 100);

function showSuccess() {{
  var btn = document.getElementById('copyTableBtn');
  btn.innerText = '✅ 이미지 복사 완료! 이제 네이버 블로그 글쓰기 창에서 Ctrl+V를 누르세요!';
  btn.style.backgroundColor = '#10B981';
  setTimeout(function() {{
    btn.innerText = '📋 이 이미지 전체 복사하기 (클릭 후 블로그에 Ctrl+V)';
    btn.style.backgroundColor = '#2563EB';
  }}, 3500);
}}

function showLocalRightClickGuide() {{
  var tip = document.getElementById('localFileTip');
  var wrap = document.getElementById('blogTableTarget');
  if (tip) tip.style.display = 'block';
  if (wrap) {{
    wrap.classList.add('highlight');
    wrap.scrollIntoView({{ behavior: 'smooth', block: 'center' }});
  }}
}}

function copyRenderedTable() {{
  var img = document.getElementById('blogTargetImg');
  if (!cachedPngBlob && img && img.src.indexOf('data:image/png') === 0) {{
    try {{ cachedPngBlob = dataUriToPngBlob(img.src); }} catch (e) {{}}
  }}
  // 네이버 블로그 SmartEditor ONE은 text/html 내 Base64 이미지를 차단하므로
  // 반드시 순수 image/png 바이너리만 클립보드에 기록해야 경고 없이 정상 업로드됩니다.
  if (navigator.clipboard && window.ClipboardItem && cachedPngBlob) {{
    try {{
      navigator.clipboard.write([new ClipboardItem({{ 'image/png': cachedPngBlob }})]).then(function() {{
        showSuccess();
      }}).catch(function() {{
        showLocalRightClickGuide();
      }});
      return;
    }} catch (e) {{}}
  }}
  showLocalRightClickGuide();
}}
</script>
</body>
</html>"""
    return standalone_html.encode("utf-8")


def render_image_copy_guide_box(
    data_uri: str,
    align_val: str = "center",
    max_w_val: str = "100%",
    radius_val: str = "8px",
    alt_text: str = "매물 이미지",
    compact: bool = False
):
    """
    Streamlit 화면 안에 [이 이미지 전체 복사하기] 파란색 안내 박스를 직접 렌더링합니다.
    (순수 image/png 바이너리만 클립보드에 기록하여 네이버 블로그 '허용되지 않는 형식의 이미지' 차단을 원천 해결)
    """
    pad_box = "12px 16px" if compact else "16px 20px"
    font_guide = "13px" if compact else "14.5px"
    font_btn = "14px" if compact else "16px"
    pad_btn = "11px 16px" if compact else "14px 22px"
    iframe_h = 128 if compact else 152

    inner_img_html = (
        f'<div style="text-align: {align_val}; margin: 0; padding: 0;">'
        f'<img id="blogTargetImg" src="{data_uri}" alt="{alt_text}" '
        f'style="max-width: {max_w_val}; width: auto; height: auto; border-radius: {radius_val}; display: inline-block;" />'
        f'</div>'
    )
    box_html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<style>
  body {{
    font-family: -apple-system, BlinkMacSystemFont, 'Malgun Gothic', '맑은 고딕', sans-serif;
    margin: 0;
    padding: 4px;
    background: transparent;
    overflow: hidden;
  }}
  .guide-box {{
    background: #FFFFFF;
    border: 2px solid #2563EB;
    border-radius: 12px;
    padding: {pad_box};
    box-shadow: 0 3px 10px rgba(37,99,235,0.12);
    text-align: center;
  }}
  .copy-btn {{
    display: inline-block;
    width: 100%;
    padding: {pad_btn};
    background-color: #2563EB;
    color: #FFFFFF;
    font-size: {font_btn};
    font-weight: 800;
    border: none;
    border-radius: 8px;
    cursor: pointer;
    box-shadow: 0 4px 10px rgba(37,99,235,0.28);
    transition: all 0.2s;
  }}
  .copy-btn:hover {{ background-color: #1D4ED8; }}
  .offscreen-target {{
    position: fixed;
    left: -99999px;
    top: 0;
    opacity: 0.01;
    pointer-events: none;
  }}
</style>
</head>
<body>
<div class="guide-box">
  <div style="font-size: {font_guide}; font-weight: 700; color: #1E293B; margin-bottom: 10px; line-height: 1.4;">
    💡 아래 파란색 버튼을 누르신 뒤, <b>네이버 블로그 글쓰기 창에서 붙여넣기(Ctrl+V)</b> 하시면 경고 없이 이미지가 바로 올라갑니다!
  </div>
  <button id="copyTableBtn" class="copy-btn" onclick="copyRenderedTable()">
    📋 이 이미지 전체 복사하기 (클릭 후 블로그에 Ctrl+V)
  </button>
</div>
<div id="blogTableTarget" class="offscreen-target">
{inner_img_html}
</div>
<script>
var cachedPngBlob = null;
function dataUriToPngBlob(uri) {{
  var parts = uri.split(',');
  var bin = atob(parts[1]);
  var arr = new Uint8Array(bin.length);
  for (var i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
  return new Blob([arr], {{ type: 'image/png' }});
}}
function preparePngBlob() {{
  var img = document.getElementById('blogTargetImg');
  if (!img) return;
  try {{
    if (img.src.indexOf('data:image/png') === 0) {{
      cachedPngBlob = dataUriToPngBlob(img.src);
      return;
    }}
    if (img.complete && img.naturalWidth > 0) {{
      var c = document.createElement('canvas');
      c.width = img.naturalWidth;
      c.height = img.naturalHeight;
      c.getContext('2d').drawImage(img, 0, 0);
      c.toBlob(function(b) {{ if (b) cachedPngBlob = b; }}, 'image/png');
    }}
  }} catch (e) {{}}
}}
window.addEventListener('load', preparePngBlob);
setTimeout(preparePngBlob, 100);

function showSuccess() {{
  var btn = document.getElementById('copyTableBtn');
  btn.innerText = '✅ 이미지 복사 완료! 이제 네이버 블로그 글쓰기 창에서 Ctrl+V를 누르세요!';
  btn.style.backgroundColor = '#10B981';
  setTimeout(function() {{
    btn.innerText = '📋 이 이미지 전체 복사하기 (클릭 후 블로그에 Ctrl+V)';
    btn.style.backgroundColor = '#2563EB';
  }}, 3500);
}}

function copyRenderedTable() {{
  var img = document.getElementById('blogTargetImg');
  if (!cachedPngBlob && img && img.src.indexOf('data:image/png') === 0) {{
    try {{ cachedPngBlob = dataUriToPngBlob(img.src); }} catch (e) {{}}
  }}
  // 네이버 블로그는 Base64 HTML(text/html) 붙여넣기를 보안상 차단하므로
  // 순수 image/png 바이너리만 클립보드에 복사합니다.
  if (navigator.clipboard && window.ClipboardItem && cachedPngBlob) {{
    try {{
      navigator.clipboard.write([new ClipboardItem({{ 'image/png': cachedPngBlob }})]).then(function() {{
        showSuccess();
      }}).catch(function() {{
        alert('브라우저 클립보드 권한이 차단되었습니다. 아래 미리보기 이미지 위에서 마우스 우클릭 → [이미지 복사] 후 블로그에 Ctrl+V 해주세요.');
      }});
      return;
    }} catch (e) {{}}
  }}
  alert('아래 미리보기 이미지 위에서 마우스 우클릭 → [이미지 복사] 후 블로그에 Ctrl+V 해주세요.');
}}
</script>
</body>
</html>"""
    components.html(box_html, height=iframe_h)


def render_image_to_html_converter(prop_type: str, key_prefix: str, item_no: str = "001", clean_trade: str = "매매"):
    """
    중개대상물 표 옆에 나란히 배치되는 [이미지 ➔ HTML 변환기] 컴포넌트:
    1) 사용자가 이미지(사진, 평면도, 홍보물 등)를 업로드하면 Base64 data URI HTML 코드로 즉시 변환
    2) 변환된 이미지 미리보기 및 완성된 HTML 소스 코드 제공
    3) [📋 이 표(이미지) 전체 복사하기] 원클릭 복사 박스 (블로그 글쓰기에 Ctrl+V 즉시 반영)
    4) [📋 HTML 코드 복사] 및 [💾 변환된 이미지 HTML (.html) 다운로드] 제공
    5) [📦 4종 일괄 다운로드(ZIP)] 번들 세션에 자동 포함 등록
    """
    prop_labels = {"apt": "아파트", "comm": "상가", "house": "주택", "factory": "공장"}
    type_label = prop_labels.get(prop_type, prop_type)
    clean_no = re.sub(r'[^\w\s-]', '', str(item_no)).strip() or "001"

    st.markdown(f"""
    <div style="background: linear-gradient(135deg, #F8FAFC 0%, #EEF2F6 100%); border: 1.5px dashed #2563EB; border-radius: 10px; padding: 14px 16px; margin-bottom: 10px;">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
            <b style="font-size: 15px; color: #1E3A8A;">🖼️ 이미지 ➔ HTML 변환기</b>
            <span style="background: #2563EB; color: #FFFFFF; font-size: 11px; font-weight: 700; padding: 2.5px 8px; border-radius: 10px;">블로그 서식</span>
        </div>
        <p style="font-size: 12px; color: #475569; margin: 0; line-height: 1.5;">
            매물 사진이나 홍보 이미지를 올리시면 네이버 블로그에 바로 들어가는 <b>반응형 HTML 코드</b>로 즉시 변환되며, 아래 <b>[📦 4종 일괄 다운로드]</b>에도 자동 포함됩니다.
        </p>
    </div>
    """, unsafe_allow_html=True)

    uploaded_file = st.file_uploader(
        f"[{type_label}] 변환할 이미지 선택 (PNG, JPG, WebP)",
        type=["png", "jpg", "jpeg", "webp", "gif"],
        key=f"{key_prefix}_img_uploader",
        help="블로그 본문에 이미지 파일 대신 HTML 코드로 직접 삽입하고 싶을 때 사용하세요."
    )

    if uploaded_file is not None:
        try:
            img_bytes = uploaded_file.getvalue()
            # 네이버 블로그 클립보드(image/png) 100% 호환 표준 PNG로 자동 정규화
            data_uri, norm_png_bytes, _, _ = _normalize_image_to_png_data_uri(img_bytes)

            # 블로그 본문 삽입용 반응형 HTML 스니펫
            html_snippet = f'''<div style="text-align: center; margin: 20px 0; padding: 10px 0;">
    <img src="{data_uri}" alt="{type_label} 매물 이미지" style="max-width: 100%; height: auto; border-radius: 8px; box-shadow: 0 4px 14px rgba(0,0,0,0.12); display: inline-block;" />
</div>'''

            # 독립 실행형 전체 HTML 파일 바이트 (상단 '이 표(이미지) 전체 복사하기' 파란 버튼 포함)
            standalone_bytes = build_standalone_image_html_bytes(
                data_uri=data_uri,
                title="브리핑",
                align_val="center",
                max_w_val="100%",
                radius_val="8px",
                alt_text=f"{type_label} No.{clean_no} 브리핑"
            )
            html_filename = "브리핑.html"

            # 4종 일괄 다운로드 번들 캐시에 등록
            st.session_state[f"_bundle_image_html_bytes_{prop_type}"] = (standalone_bytes, html_filename)
            st.session_state[f"_bundle_image_html_code_{prop_type}"] = html_snippet

            # 상단 원클릭 [이 표(이미지) 전체 복사하기] 파란색 박스
            render_image_copy_guide_box(
                data_uri=data_uri,
                align_val="center",
                max_w_val="100%",
                radius_val="8px",
                alt_text=f"{type_label} No.{clean_no} 매물 이미지",
                compact=True
            )

            # 이미지 미리보기
            st.image(img_bytes, caption=f"변환 완료: {uploaded_file.name} ({len(img_bytes)//1024:,} KB)", use_container_width=True)

            c_conv1, c_conv2 = st.columns(2)
            with c_conv1:
                b64_snip = base64.b64encode(html_snippet.encode("utf-8")).decode("ascii")
                copy_img_html_iframe = f"""
                <!DOCTYPE html>
                <html>
                <head>
                <meta charset="utf-8">
                <style>
                    body {{ margin: 0; padding: 0; overflow: hidden; }}
                    .copy-btn {{
                        width: 100%;
                        height: 38px;
                        background-color: #2563EB;
                        color: white;
                        border: none;
                        border-radius: 6px;
                        font-family: -apple-system, BlinkMacSystemFont, 'Malgun Gothic', sans-serif;
                        font-size: 13px;
                        font-weight: 700;
                        display: flex;
                        justify-content: center;
                        align-items: center;
                        gap: 6px;
                        cursor: pointer;
                        box-shadow: 0 2px 6px rgba(37,99,235,0.25);
                        transition: all 0.2s;
                    }}
                    .copy-btn:hover {{ background-color: #1D4ED8; }}
                </style>
                </head>
                <body>
                <button id="copyImgBtn" class="copy-btn" onclick="copySnippet()">
                    <span>📋</span><span id="copyImgTxt">HTML 코드 복사</span>
                </button>
                <script>
                function copySnippet() {{
                    var text = decodeURIComponent(escape(window.atob('{b64_snip}')));
                    if (navigator.clipboard) {{
                        navigator.clipboard.writeText(text).then(function() {{
                            var b = document.getElementById('copyImgBtn');
                            var t = document.getElementById('copyImgTxt');
                            b.style.backgroundColor = '#10B981';
                            t.innerText = '✅ 복사 완료!';
                            setTimeout(function() {{
                                b.style.backgroundColor = '#2563EB';
                                t.innerText = 'HTML 코드 복사';
                            }}, 2500);
                        }});
                    }}
                }}
                </script>
                </body>
                </html>
                """
                components.html(copy_img_html_iframe, height=42)

            with c_conv2:
                st.download_button(
                    label="💾 이미지 HTML (.html) 다운로드",
                    data=standalone_bytes,
                    file_name=html_filename,
                    mime="text/html",
                    key=f"{key_prefix}_dl_img_html_btn",
                    use_container_width=True,
                    help="Base64로 이미지가 내장된 독립 실행형 .html 파일을 다운로드합니다."
                )

            st.success("✅ 이미지가 HTML 코드로 변환 완료되었습니다! 아래 올인원 바에서 [📦 4종 일괄 다운로드]도 가능합니다.")

        except Exception as e:
            st.error(f"이미지 변환 중 오류: {e}")
    else:
        # 파일이 없을 때는 이전 세션 정리
        if f"_bundle_image_html_bytes_{prop_type}" in st.session_state:
            del st.session_state[f"_bundle_image_html_bytes_{prop_type}"]
        if f"_bundle_image_html_code_{prop_type}" in st.session_state:
            del st.session_state[f"_bundle_image_html_code_{prop_type}"]
        st.info("💡 위 칸에 이미지 파일을 올리시면 블로그용 HTML 코드가 즉시 생성됩니다.")


def render_copy_button(text_to_copy: str, button_label: str, btn_id: str = "") -> str:
    """텍스트/HTML을 클립보드로 복사하는 원클릭 복사 버튼 컴포넌트입니다."""
    if not btn_id:
        btn_id = f"copy_{abs(hash(button_label)) % 100000}"
    # 줄바꿈 및 특수문자, HTML 태그를 온전하게 전달하기 위해 base64로 인코딩
    b64_text = base64.b64encode(text_to_copy.encode("utf-8")).decode("ascii")
    
    return f"""
    <div style="margin: 8px 0 14px 0;">
        <button id="{btn_id}" onclick="
            (function() {{
                try {{
                    var text = decodeURIComponent(escape(window.atob('{b64_text}')));
                    if (navigator.clipboard && window.isSecureContext) {{
                        navigator.clipboard.writeText(text).then(function() {{
                            var b = document.getElementById('{btn_id}');
                            var old = b.innerText;
                            b.innerText = '✅ 클립보드 복사 완료!';
                            b.style.backgroundColor = '#10B981';
                            setTimeout(function() {{ b.innerText = old; b.style.backgroundColor = '#3182CE'; }}, 2000);
                        }}).catch(function() {{ fallbackCopy('{btn_id}', text); }});
                    }} else {{
                        fallbackCopy('{btn_id}', text);
                    }}
                }} catch (e) {{
                    alert('복사에 실패했습니다. 텍스트를 직접 복사해주세요.');
                }}
                function fallbackCopy(id, val) {{
                    var ta = document.createElement('textarea');
                    ta.value = val;
                    ta.style.position = 'fixed';
                    ta.style.left = '-9999px';
                    document.body.appendChild(ta);
                    ta.select();
                    try {{
                        document.execCommand('copy');
                        var b = document.getElementById(id);
                        var old = b.innerText;
                        b.innerText = '✅ 클립보드 복사 완료!';
                        b.style.backgroundColor = '#10B981';
                        setTimeout(function() {{ b.innerText = old; b.style.backgroundColor = '#3182CE'; }}, 2000);
                    }} catch (err) {{
                        alert('복사 권한이 제한되었습니다. 텍스트를 직접 드래그하여 복사해주세요.');
                    }}
                    document.body.removeChild(ta);
                }}
            }})();
        " style="width: 100%; display: block; text-align: center; background-color: #3182CE; color: #FFFFFF !important; 
                 padding: 13px 18px; border-radius: 8px; font-weight: 700; border: none; cursor: pointer;
                 font-size: 15px; box-shadow: 0 4px 10px rgba(49,130,206,0.3); transition: all 0.2s ease-in-out;">
            {button_label}
        </button>
    </div>
    """

def _encode_image_to_jpg_bytes(img: Image.Image, quality: int = 95) -> bytes:
    """PIL 이미지를 투명 배경 없이 선명한 고화질 JPG 바이트(4:4:4 subsampling=0)로 인코딩합니다."""
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.split()[-1])
        rgb_img = bg
    elif img.mode != "RGB":
        rgb_img = img.convert("RGB")
    else:
        rgb_img = img
    buf = io.BytesIO()
    rgb_img.save(buf, format="JPEG", quality=quality, subsampling=0, optimize=True)
    return buf.getvalue()


def render_pc_save_button(file_bytes: bytes, filename: str, label: str, uid_key: str, bg_color: str = "#FF4B4B", text_color: str = "#FFFFFF") -> str:
    """
    썸네일 이미지 파일 저장 전용 컨트롤러:
    - 웹/클라우드 환경에서 100% 안정적으로 동작하는 브라우저 다운로드 버튼
    - 48px 최적 높이와 100% 너비, 프리미엄 버튼 디자인 적용
    """
    clean_name = re.sub(r'[\\/*?:"<>|\'\"]', '', filename).strip()
    if not clean_name:
        clean_name = "thumbnail.jpg"
    lower_name = clean_name.lower()
    if lower_name.endswith((".jpg", ".jpeg")):
        mime_type = "image/jpeg"
    elif lower_name.endswith(".png"):
        mime_type = "image/png"
    else:
        clean_name += ".png"
        mime_type = "image/png"
    
    clean_label = label.replace("(기본 다운로드)", "").strip()
    if not (clean_label.startswith("📥") or clean_label.startswith("💾") or clean_label.startswith("📂")):
        clean_label = f"📥 {clean_label}"

    btn_dl_key = f"btn_dl_{uid_key}"

    st.markdown(f"""
    <style>
    div.st-key-{btn_dl_key} button {{
        background: {bg_color} !important;
        color: {text_color} !important;
        -webkit-text-fill-color: {text_color} !important;
        font-weight: 800 !important;
        font-size: 15.5px !important;
        height: 48px !important;
        min-height: 48px !important;
        border-radius: 9px !important;
        border: none !important;
        box-shadow: 0 4px 14px rgba(255,75,75,0.3) !important;
        width: 100% !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        transition: all 0.2s ease-in-out !important;
    }}
    div.st-key-{btn_dl_key} button:hover {{
        filter: brightness(1.1) !important;
        transform: translateY(-2px) !important;
        box-shadow: 0 6px 16px rgba(255,75,75,0.4) !important;
    }}
    div.st-key-{btn_dl_key} button p,
    div.st-key-{btn_dl_key} button span {{
        color: {text_color} !important;
        -webkit-text-fill-color: {text_color} !important;
        font-weight: 800 !important;
        font-size: 15.5px !important;
    }}
    </style>
    """, unsafe_allow_html=True)

    st.download_button(
        label=clean_label,
        data=file_bytes,
        file_name=clean_name,
        mime=mime_type,
        key=btn_dl_key,
        use_container_width=True,
        help="클릭하시면 이미지 파일이 PC에 즉시 다운로드 저장됩니다."
    )

    st.markdown("""
    <div style="font-size: 12px; color: #64748B; background: #F8FAFC; border: 1px solid #E2E8F0; padding: 9px 13px; border-radius: 6px; margin-top: 4px; line-height: 1.45;">
        💡 <b>바탕화면 등 원하는 위치로 저장 팁:</b> 브라우저(크롬/엣지) 설정 ➔ <b>'다운로드'</b> ➔ <b>'다운로드 전에 각 파일의 저장 위치 확인'</b>을 켜두시면 매번 원하는 폴더를 선택하실 수 있습니다.
    </div>
    """, unsafe_allow_html=True)
    return ""

def render_poster_action_bar(
    file_bytes: bytes,
    filename: str,
    key_prefix: str,
    title_label: str = "150dpi 고화질 A4포스터 파일저장"
) -> str:
    """
    창문 전단지용 A4 포스터 전용 컨트롤러 (150 DPI 최적화 규격: 1240 x 1754 px):
    - [📥 150DPI A4 포스터 저장] + [🖨️ 창문부착용 즉시 인쇄] 2칸 대칭 레이아웃
    - 두 버튼의 너비, 높이(48px), 모서리 라운드(9px) 및 폰트를 완벽하게 동일하게 맞춤
    """
    clean_name = re.sub(r'[\\/*?:"<>|\'\"]', '', filename).strip()
    if not clean_name:
        clean_name = "poster_a4.png"
    if not clean_name.lower().endswith(".png"):
        clean_name += ".png"
    
    btn_p_dl_key = f"{key_prefix}_p_save_dl"
    pr_b64 = base64.b64encode(file_bytes).decode("ascii")

    # 1. 컬럼 밖에서 공통 CSS 선언 (컬럼 내부에 st.markdown이 들어가서 상단이 어긋나는 현상 원천 차단)
    st.markdown(f"""
    <style>
    /* 좌측 다운로드 버튼 래퍼 및 버튼 높이 48px 완전 고정 */
    div.st-key-{btn_p_dl_key} {{
        margin: 0 !important;
        padding: 0 !important;
        height: 48px !important;
    }}
    div.st-key-{btn_p_dl_key} button {{
        background: #2563EB !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        font-weight: 800 !important;
        font-size: 15px !important;
        height: 48px !important;
        min-height: 48px !important;
        max-height: 48px !important;
        border-radius: 9px !important;
        border: none !important;
        box-shadow: 0 4px 12px rgba(37,99,235,0.28) !important;
        width: 100% !important;
        box-sizing: border-box !important;
        padding: 0 16px !important;
        margin: 0 !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        transition: all 0.2s ease-in-out !important;
    }}
    div.st-key-{btn_p_dl_key} button:hover {{
        background: #1D4ED8 !important;
        filter: brightness(1.08) !important;
        transform: translateY(-2px) !important;
        box-shadow: 0 6px 16px rgba(37,99,235,0.38) !important;
    }}
    div.st-key-{btn_p_dl_key} button p,
    div.st-key-{btn_p_dl_key} button span {{
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        font-weight: 800 !important;
        font-size: 15px !important;
        line-height: 1 !important;
        margin: 0 !important;
        padding: 0 !important;
    }}
    /* 우측 iframe 컨테이너의 상하 마진 제거 및 48px 정확 일치 */
    div[data-testid="stCustomComponentV1"] {{
        margin: 0 !important;
        padding: 0 !important;
        height: 48px !important;
        line-height: 0 !important;
    }}
    div[data-testid="stCustomComponentV1"] iframe {{
        height: 48px !important;
        min-height: 48px !important;
        max-height: 48px !important;
        margin: 0 !important;
        padding: 0 !important;
        display: block !important;
        border: none !important;
    }}
    </style>
    """, unsafe_allow_html=True)

    # 2. 두 칸 나란히 배치 (gap="small"로 단정하고 깔끔한 간격 유지)
    col_p1, col_p2 = st.columns([1, 1], gap="small")

    with col_p1:
        st.download_button(
            label="📥 150DPI A4 포스터 파일 저장",
            data=file_bytes,
            file_name=clean_name,
            mime="image/png",
            key=btn_p_dl_key,
            use_container_width=True,
            help="150 DPI 최적화 A4 포스터 이미지 파일을 PC에 즉시 다운로드 저장합니다."
        )

    with col_p2:
        print_html = f"""
        <!DOCTYPE html>
        <html>
        <head>
        <meta charset="utf-8">
        <style>
            * {{ margin: 0; padding: 0; box-sizing: border-box; }}
            html, body {{
                margin: 0;
                padding: 0;
                height: 48px;
                overflow: hidden;
                background: transparent;
                font-family: -apple-system, BlinkMacSystemFont, "Pretendard", "Segoe UI", sans-serif;
            }}
            .print-btn {{
                width: 100%;
                height: 48px;
                min-height: 48px;
                max-height: 48px;
                box-sizing: border-box;
                display: flex;
                align-items: center;
                justify-content: center;
                gap: 8px;
                background-color: #0F172A;
                color: #FFFFFF;
                padding: 0 16px;
                border-radius: 9px;
                font-weight: 800;
                font-size: 15px;
                border: none;
                cursor: pointer;
                box-shadow: 0 4px 12px rgba(15,23,42,0.25);
                transition: all 0.2s ease-in-out;
            }}
            .print-btn:hover {{
                background-color: #1E293B;
                transform: translateY(-2px);
                box-shadow: 0 6px 16px rgba(15,23,42,0.35);
            }}
        </style>
        </head>
        <body>
        <button class="print-btn" onclick="openPrintWindow()">
            <span style="font-size: 16px;">🖨️</span>
            <span>창문부착용 즉시 인쇄 (Ctrl+P)</span>
        </button>
        <script>
        function openPrintWindow() {{
            var w = window.open('', '_blank', 'width=850,height=1100');
            if (!w) {{
                alert('브라우저에서 팝업이 차단되었습니다. 주소창 우측에서 팝업 허용을 눌러주세요.');
                return;
            }}
            w.document.open();
            w.document.write('<!DOCTYPE html><html><head><title>A4 포스터 인쇄</title><style>@page{{size:A4 portrait;margin:0;}}body{{margin:0;padding:0;display:flex;justify-content:center;align-items:center;background:#fff;}}img{{width:100%;height:auto;max-height:100vh;object-fit:contain;}}</style></head><body><img src="data:image/png;base64,{pr_b64}" onload="setTimeout(function(){{window.print();}},250);"/></body></html>');
            w.document.close();
        }}
        </script>
        </body>
        </html>
        """
        components.html(print_html, height=48)

    st.markdown("""
    <div style="font-size: 12px; color: #64748B; background: #F8FAFC; border: 1px solid #E2E8F0; padding: 9px 13px; border-radius: 6px; margin-top: 6px; margin-bottom: 8px; line-height: 1.45;">
        💡 <b>바탕화면 등 원하는 위치로 저장 팁:</b> 브라우저(크롬/엣지) 설정 ➔ <b>'다운로드'</b> ➔ <b>'다운로드 전에 각 파일의 저장 위치 확인'</b>을 켜두시면 매번 원하는 폴더를 선택하실 수 있습니다.
    </div>
    """, unsafe_allow_html=True)
    return ""

def render_download_save_controller(
    file_bytes: bytes,
    default_filename: str,
    label_download: str,
    key_prefix: str,
    is_poster: bool = False,
    print_bytes: bytes = None,
    print_label: str = "출력",
    print_bg: str = "#1E293B"
):
    """
    1) 포스터인 경우: A4 포스터 초고화질 파일 저장 + 원클릭 즉시 인쇄 지원
    2) 썸네일인 경우: PC의 지정 폴더로 즉시 다운로드되는 스마트 저장 버튼 지원
    """
    if is_poster:
        render_poster_action_bar(
            file_bytes=file_bytes,
            filename=default_filename,
            key_prefix=key_prefix,
            title_label="150dpi 고화질 A4포스터 파일저장"
        )
    else:
        render_pc_save_button(
            file_bytes=file_bytes,
            filename=default_filename,
            label=label_download,
            uid_key=key_prefix,
            bg_color="#FF4B4B",
            text_color="#FFFFFF"
        )

def render_deal_done_controller(key_prefix: str, default_color: str = "#FF0101"):
    """
    거래완료 표시 체크박스 + 색상 선택 피커 + HEX 코드 직접 입력 칸을 가로로 정돈하여 렌더링하고 동기화합니다.
    - 기본 색상: #FF0101 (요청하신 선명한 레드)
    - 색상 피커와 직접 코드 입력 칸 실시간 양방향 연동
    """
    deal_done_key = f"{key_prefix}_deal_done"
    color_key = f"{key_prefix}_deal_color"
    code_key = f"{key_prefix}_deal_hex_code"

    # 이전 네이비(#1E3A8A) 또는 구버전 레드가 남아있거나 없는 경우 #FF0101로 업데이트
    if color_key not in st.session_state or st.session_state[color_key] in ["#1E3A8A", "#DC2626"]:
        st.session_state[color_key] = default_color

    cur_color = st.session_state.get(color_key, default_color)
    if not str(cur_color).startswith("#"):
        cur_color = f"#{cur_color}"
    cur_color = cur_color.upper()

    if code_key not in st.session_state or st.session_state[code_key] in ["#1E3A8A", "#DC2626"]:
        st.session_state[code_key] = cur_color

    c_deal1, c_deal2, c_deal3 = st.columns([1.1, 0.9, 1.2])
    with c_deal1:
        st.checkbox(
            "거래완료 표시",
            key=deal_done_key,
            help="체크 시 썸네일 중앙에 거래완료 배지가 큼직하게 부착됩니다."
        )

    with c_deal2:
        picked = st.color_picker(
            "배지 색상",
            value=cur_color,
            key=f"{key_prefix}_picker_ui",
            help="색상 팔레트에서 선택"
        )
        if picked and picked.upper() != cur_color:
            st.session_state[color_key] = picked.upper()
            st.session_state[code_key] = picked.upper()
            st.rerun()

    with c_deal3:
        typed = st.text_input(
            "색상 코드(HEX)",
            value=st.session_state.get(code_key, cur_color),
            key=f"{key_prefix}_code_ui",
            placeholder="#FF0101",
            help="직접 색상 코드 입력 (예: #FF0101 또는 ff0101)"
        )
        if typed:
            norm_code = typed.strip()
            if not norm_code.startswith("#"):
                norm_code = f"#{norm_code}"
            norm_code = norm_code.upper()
            if re.match(r"^#[0-9A-F]{6}$", norm_code) and norm_code != cur_color:
                st.session_state[color_key] = norm_code
                st.session_state[code_key] = norm_code
                st.rerun()

    return st.session_state.get(deal_done_key, False), st.session_state.get(color_key, default_color)

def render_design_and_layout_controls(key_prefix: str, default_design_name: str = "🍊 참좋은 시그니처 오렌지 (기본)"):
    """
    디자인 모드 & 레이아웃 모드 컨트롤러:
    - 좌측: 디자인 모드 (외부 파일 가져오기, 직접 테마 등록, 마음에 안 드는 디자인 즉시 삭제)
    - 우측: 레이아웃 모드 (와이드 사선형, 상하 파노라마형, 표준 사선형)
    """
    col_dm, col_ly = st.columns([1.1, 1.1])
    
    all_designs = load_all_designs()
    design_names = [d["name"] for d in all_designs]
    
    def_idx = 0
    if default_design_name in design_names:
        def_idx = design_names.index(default_design_name)

    sel_key = f"{key_prefix}_design_selector"
    if sel_key in st.session_state and st.session_state[sel_key] not in design_names:
        st.session_state[sel_key] = design_names[def_idx if def_idx < len(design_names) else 0]
    
    with col_dm:
        st.markdown("<b style='font-size:15px; color:#1E2022;'>🎨 디자인 모드</b> <span style='font-size:12px; color:#718096;'>(현장 사진 제외 테마/그래픽)</span>", unsafe_allow_html=True)
        
        # 선택 드롭다운과 즉시 삭제 버튼을 한 줄에 배치
        c_sel, c_del = st.columns([3.8, 1.2])
        with c_sel:
            sel_design_name = st.selectbox(
                "디자인 모드 선택",
                options=design_names,
                index=def_idx if def_idx < len(design_names) else 0,
                key=sel_key,
                label_visibility="collapsed"
            )
        with c_del:
            if st.button("🗑️ 삭제", key=f"{key_prefix}_del_cur_btn", help="선택한 디자인 모드를 목록에서 삭제합니다.", use_container_width=True):
                ok, msg = delete_design(sel_design_name)
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

        selected_design = get_design_by_name(sel_design_name)
        
        # ➕ 새 디자인 모드 추가 / 외부 디자인 파일 가져오기 / 백업 관리
        with st.expander("➕ 새 디자인 추가 / 외부 디자인 파일 가져오기", expanded=False):
            tab_imp_file, tab_make_new, tab_export = st.tabs([
                "📁 외부 파일 가져오기",
                "🎨 직접 색상 등록",
                "💾 백업 및 복원"
            ])
            
            with tab_imp_file:
                st.markdown("<span style='font-size:12px; color:#4A5568;'>외부 디자인 파일(<b>.json 설정 파일</b> 또는 <b>.png/.jpg 디자인 프레임/오버레이 이미지</b>)을 가져와 새 디자인 모드로 등록할 수 있습니다.</span>", unsafe_allow_html=True)
                uploaded_design_file = st.file_uploader(
                    "외부 디자인 파일 선택 (.json, .png, .jpg)",
                    type=["json", "png", "jpg", "jpeg"],
                    key=f"{key_prefix}_up_design_file"
                )
                if uploaded_design_file is not None:
                    fname = uploaded_design_file.name
                    if fname.lower().endswith(".json"):
                        if st.button("📥 JSON 디자인 설정 테마 가져오기", key=f"{key_prefix}_btn_imp_json", type="primary", use_container_width=True):
                            content_str = uploaded_design_file.getvalue().decode("utf-8", errors="ignore")
                            ok, msg = import_design_from_json(content_str)
                            if ok:
                                st.success(msg)
                                st.rerun()
                            else:
                                st.error(msg)
                    else:
                        img_design_name = st.text_input(
                            "등록할 디자인 모드 이름",
                            value=os.path.splitext(fname)[0],
                            key=f"{key_prefix}_img_dname"
                        )
                        c_p1, c_p2 = st.columns(2)
                        with c_p1:
                            img_pri = st.color_picker("메인 포인트 색상", "#F48A26", key=f"{key_prefix}_img_pri")
                        with c_p2:
                            img_acc = st.color_picker("서브 보조 색상", "#EB5E28", key=f"{key_prefix}_img_acc")
                            
                        if st.button("🖼️ 디자인 프레임 이미지로 등록하기", key=f"{key_prefix}_btn_imp_img", type="primary", use_container_width=True):
                            if img_design_name.strip():
                                saved = import_design_from_image(
                                    name=img_design_name.strip(),
                                    image_bytes=uploaded_design_file.getvalue(),
                                    filename=fname,
                                    primary_hex=img_pri,
                                    accent_hex=img_acc
                                )
                                st.success(f"🎉 '{saved['name']}' 디자인이 영구 저장되었습니다!")
                                st.rerun()
                            else:
                                st.warning("디자인 모드 이름을 입력해주세요.")
                                
            with tab_make_new:
                st.markdown("<span style='font-size:12px; color:#4A5568;'>원하는 테마 색상을 직접 지정하여 새 디자인 모드를 등록하면 <b>영구 저장되어 다음 실행 시에도 유지</b>됩니다.</span>", unsafe_allow_html=True)
                new_d_name = st.text_input("새 디자인 이름", placeholder="예: 봄맞이 핑크 에디션", key=f"{key_prefix}_new_d_name")
                cd1, cd2 = st.columns(2)
                with cd1:
                    new_pri_color = st.color_picker("메인 포인트 색상", "#F48A26", key=f"{key_prefix}_new_d_pri")
                with cd2:
                    new_acc_color = st.color_picker("서브 보조 색상", "#EB5E28", key=f"{key_prefix}_new_d_acc")
                
                if st.button("💾 이 디자인 영구 저장하기", key=f"{key_prefix}_save_design_btn", use_container_width=True, type="primary"):
                    if new_d_name.strip():
                        saved = save_custom_design(new_d_name.strip(), new_pri_color, new_acc_color)
                        st.success(f"🎉 '{saved['name']}' 디자인이 영구 저장되었습니다!")
                        st.rerun()
                    else:
                        st.warning("디자인 이름을 입력해주세요.")
                        
            with tab_export:
                st.markdown("<span style='font-size:12px; color:#4A5568;'>현재 등록된 모든 디자인을 외부 파일(.json)로 저장하거나, 삭제했던 기본 디자인을 복원할 수 있습니다.</span>", unsafe_allow_html=True)
                designs_json_str = export_all_designs_json()
                st.download_button(
                    "💾 현재 모든 디자인 테마 파일(.json) 내보내기",
                    data=designs_json_str,
                    file_name="chamjoeun_designs_backup.json",
                    mime="application/json",
                    key=f"{key_prefix}_btn_exp_json",
                    use_container_width=True
                )
                if st.button("🔄 삭제된 기본 디자인 전체 복원", key=f"{key_prefix}_btn_reset_defs", use_container_width=True):
                    reset_default_designs()
                    st.success("기본 디자인 테마가 모두 원상 복구되었습니다.")
                    st.rerun()

    with col_ly:
        st.markdown("<b style='font-size:15px; color:#1E2022;'>📐 레이아웃 모드</b>", unsafe_allow_html=True)
        layout_options = {
            "상하 파노라마형 (전경 극대화)": "top_panoramic",
            "와이드 사선형 (실내 추천)": "side_wide",
            "표준 사선형 (외관 5:5)": "side_standard",
        }
        selected_layout_label = st.radio(
            "레이아웃 모드",
            options=list(layout_options.keys()),
            index=0,
            horizontal=True,
            key=f"{key_prefix}_layout_selector",
            label_visibility="collapsed"
        )
        layout_mode = layout_options[selected_layout_label]
        
        photo_width_ratio = 0.68
        if layout_mode == "side_wide":
            photo_width_ratio_pct = st.slider(
                "📷 사진 가로 비중 (와이드 조절)",
                min_value=50,
                max_value=76,
                value=68,
                step=2,
                format="%d%%",
                key=f"{key_prefix}_photo_width_slider"
            )
            photo_width_ratio = photo_width_ratio_pct / 100.0
            
    return selected_design, layout_mode, photo_width_ratio


# 세련된 커스텀 CSS 적용 & 모바일 터치 최적화
st.markdown("""
<style>
    html, body, [class*="css"] {
        font-family: 'Malgun Gothic', 'Apple SD Gothic Neo', 'Pretendard', -apple-system, BlinkMacSystemFont, system-ui, Roboto, sans-serif;
    }
    
    /* 사이드바 스타일링 */
    [data-testid="stSidebar"] {
        background-color: #F8F9FB;
        border-right: 1px solid #E5E8EB;
    }
    
    /* 메인 컨테이너 패딩: Streamlit 상단 메뉴바(Share 등)에 가려지지 않도록 상단 여백 확보 */
    .block-container {
        padding-top: 4.0rem !important;
        padding-bottom: 2.5rem;
    }
    
    /* Deploy 버튼 및 불필요한 클라우드 메뉴 숨기기 */
    .stAppDeployButton, [data-testid="stAppDeployButton"], [data-testid="manage-app-button"] {
        display: none !important;
    }
    
    /* ==================================================== */
    /* 🌟 최상위 메인 3대 메뉴 탭: 크기 3배 (38px), 간격 3배 (50px) */
    /* ==================================================== */
    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > div[role="tablist"],
    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > [data-baseweb="tab-list"] {
        gap: 14px !important;
        background-color: #F8FAFC !important;
        padding: 12px 16px !important;
        border-radius: 18px !important;
        margin-bottom: 26px !important;
        display: flex !important;
        align-items: center !important;
        border: 1.5px solid #E2E8F0 !important;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.04) !important;
        overflow-x: auto !important;
    }

    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > div[role="tablist"] > div[role="tab"],
    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > [data-baseweb="tab-list"] > [data-baseweb="tab"] {
        height: 66px !important;
        min-height: 66px !important;
        padding: 0 18px !important;
        border-radius: 14px !important;
        background-color: transparent !important;
        transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1) !important;
        border: 2px solid transparent !important;
        cursor: pointer !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        white-space: nowrap !important;
    }

    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > div[role="tablist"] > div[role="tab"] *,
    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > div[role="tablist"] > div[role="tab"] p,
    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > [data-baseweb="tab-list"] > [data-baseweb="tab"] * {
        font-size: 25px !important;
        font-weight: 800 !important;
        line-height: 1.3 !important;
        color: #475569 !important;
        letter-spacing: -0.5px !important;
    }

    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > div[role="tablist"] > div[role="tab"][aria-selected="true"],
    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > [data-baseweb="tab-list"] > [data-baseweb="tab"][aria-selected="true"] {
        background-color: #FFFFFF !important;
        border: 2.5px solid #F48A26 !important;
        box-shadow: 0 6px 20px rgba(244, 138, 38, 0.18) !important;
    }

    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > div[role="tablist"] > div[role="tab"][aria-selected="true"] *,
    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > div[role="tablist"] > div[role="tab"][aria-selected="true"] p,
    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > [data-baseweb="tab-list"] > [data-baseweb="tab"][aria-selected="true"] * {
        color: #F48A26 !important;
        font-weight: 900 !important;
    }

    /* 📌 하위 서브 탭 (tab-panel 내부: 아파트/주택/상가/공장 등은 단정하고 깔끔한 17px) */
    div[data-testid="stTabPanel"] div[data-testid="stTabs"] div[role="tablist"],
    div[role="tabpanel"] div[data-testid="stTabs"] div[role="tablist"],
    [data-baseweb="tab-panel"] [data-baseweb="tab-list"] {
        gap: 12px !important;
        background-color: #EDF2F7 !important;
        padding: 8px 14px !important;
        border-radius: 12px !important;
        margin-bottom: 20px !important;
        border: 1px solid #E2E8F0 !important;
        box-shadow: none !important;
    }

    div[data-testid="stTabPanel"] div[data-testid="stTabs"] div[role="tablist"] div[role="tab"],
    div[role="tabpanel"] div[data-testid="stTabs"] div[role="tablist"] div[role="tab"],
    [data-baseweb="tab-panel"] [data-baseweb="tab"] {
        height: 48px !important;
        min-height: 48px !important;
        padding: 0 22px !important;
        border-radius: 9px !important;
        background-color: transparent !important;
        border: 1.5px solid transparent !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
    }

    div[data-testid="stTabPanel"] div[data-testid="stTabs"] div[role="tablist"] div[role="tab"] *,
    div[data-testid="stTabPanel"] div[data-testid="stTabs"] div[role="tablist"] div[role="tab"] p,
    [data-baseweb="tab-panel"] [data-baseweb="tab"] * {
        font-size: 17px !important;
        font-weight: 700 !important;
        line-height: 1.2 !important;
        color: #4A5568 !important;
        letter-spacing: normal !important;
    }

    div[data-testid="stTabPanel"] div[data-testid="stTabs"] div[role="tablist"] div[role="tab"][aria-selected="true"],
    [data-baseweb="tab-panel"] [data-baseweb="tab"][aria-selected="true"] {
        background-color: #FFFFFF !important;
        border: 1.5px solid #F48A26 !important;
        box-shadow: 0 2px 8px rgba(244, 138, 38, 0.15) !important;
    }

    div[data-testid="stTabPanel"] div[data-testid="stTabs"] div[role="tablist"] div[role="tab"][aria-selected="true"] *,
    div[data-testid="stTabPanel"] div[data-testid="stTabs"] div[role="tablist"] div[role="tab"][aria-selected="true"] p,
    [data-baseweb="tab-panel"] [data-baseweb="tab"][aria-selected="true"] * {
        color: #F48A26 !important;
        font-weight: 800 !important;
    }

    /* 기본 밑줄/인디케이터 완전히 제거 */
    div[data-testid="stTabs"] .react-aria-SelectionIndicator,
    [data-baseweb="tab-highlight"],
    [data-baseweb="tab-border"] {
        display: none !important;
    }
    div[data-testid="stTabs"] div[role="tablist"]::after {
        display: none !important;
    }

    /* 배지 스타일 */
    .spec-badge {
        display: inline-block;
        padding: 4px 10px;
        border-radius: 20px;
        font-size: 13px;
        font-weight: 600;
        margin-right: 6px;
        margin-bottom: 6px;
    }
    .badge-orange {
        background-color: #FFF2E8;
        color: #F48A26;
        border: 1px solid #FFD5B2;
    }
    .badge-gray {
        background-color: #F1F3F5;
        color: #495057;
    }
    .badge-red {
        background-color: #FDE8E8;
        color: #E02424;
        border: 1px solid #F8B4B4;
    }
    .badge-green {
        background-color: #DEF7EC;
        color: #03543F;
        border: 1px solid #BCF0DA;
    }
    
    /* 다운로드 버튼 강조 (모바일 터치 최적화) */
    .stDownloadButton > button {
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
    }
    .stDownloadButton > button:hover {
        background-color: #E27917 !important;
        box-shadow: 0 6px 20px rgba(244, 138, 38, 0.45) !important;
        transform: translateY(-1px) !important;
    }

    /* 카드 박스 */
    .info-card {
        background: #FFFFFF;
        border: 1px solid #E5E8EB;
        border-radius: 12px;
        padding: 16px 20px;
        margin-bottom: 15px;
        box-shadow: 0 2px 6px rgba(0,0,0,0.03);
    }

    /* 입력 필드 (text_input, selectbox) 눈에 확 띄는 선명한 흰색 박스 + 테두리 */
    div[data-baseweb="input"], div[data-baseweb="select"] > div {
        background-color: #FFFFFF !important;
        border: 1.8px solid #CBD5E0 !important;
        border-radius: 8px !important;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.06) !important;
        transition: all 0.2s ease-in-out !important;
    }
    div[data-baseweb="input"]:hover, div[data-baseweb="select"] > div:hover {
        border-color: #F48A26 !important;
    }
    div[data-baseweb="input"]:focus-within, div[data-baseweb="select"] > div:focus-within {
        border-color: #F48A26 !important;
        box-shadow: 0 0 0 3px rgba(244, 138, 38, 0.25) !important;
    }
    input.st-bc, input {
        color: #1A202C !important;
        font-weight: 600 !important;
        font-size: 15px !important;
    }

    /* 점검표 테이블 행 */
    .check-row {
        border-bottom: 1px solid #E9ECEF;
        padding: 10px 0;
        display: flex;
        flex-direction: column;
        gap: 4px;
    }
    .check-label {
        font-size: 14px;
        font-weight: 700;
        color: #333D4B;
    }
    .check-val {
        font-size: 15px;
        color: #191F28;
        font-weight: 600;
    }
    .check-guide {
        font-size: 12px;
        color: #8B95A1;
    }
</style>
""", unsafe_allow_html=True)

# (로그인 잠금 장치는 최상단에서 무거운 모듈 로딩 전에 초고속 처리 완료)


# ----------------------------------------------------
# 📌 세션 상태(Session State) 초기화
# ----------------------------------------------------

# 1. 썸네일 관련 상태 (매물번호는 대표님 개인 매물장 번호 입력용이므로 기본 빈칸)
_LEGACY_DEFAULT_ITEM_NOS = {"No. APT001", "No. COMM-01", "No. HOUSE-01", "No. FACTORY-01", "No. H-001", "No. FACT-001", "No. 001", "No. OP-302"}
if "item_no" not in st.session_state or st.session_state.item_no in _LEGACY_DEFAULT_ITEM_NOS:
    st.session_state.item_no = ""
if "main_title" not in st.session_state:
    st.session_state.main_title = "사상 중흥S-클래스"
if "sub_title" not in st.session_state:
    st.session_state.sub_title = "그랜드센트럴"
if "feature_text" not in st.session_state:
    st.session_state.feature_text = "좋은 집, 더 나은 생활의 시작"
if "thumb_trade_type" not in st.session_state:
    st.session_state.thumb_trade_type = "매매"
if "thumb_price_text" not in st.session_state:
    st.session_state.thumb_price_text = "6억2천"
if "spec_line1" not in st.session_state:
    st.session_state.spec_line1 = "105동 / 25층(로얄층)"
if "spec_line2" not in st.session_state:
    st.session_state.spec_line2 = "공급 111.42㎡ / 전용 79.85㎡"
if "spec_line3" not in st.session_state:
    st.session_state.spec_line3 = "아파트 매매·전세·월세"
if "spec_line4" not in st.session_state:
    st.session_state.spec_line4 = "즉시입주"
if "spec_line5" not in st.session_state:
    st.session_state.spec_line5 = "남동향 (거실 기준)"
if "thumb_show_footer" not in st.session_state:
    st.session_state.thumb_show_footer = True
if "thumb_footer_text" not in st.session_state:
    st.session_state.thumb_footer_text = ""

# 거래완료 배지 옵션 상태 (기본값: #FF0101)
DEFAULT_DEAL_COLOR = "#FF0101"

for deal_prefix in ["apt", "house", "comm", "factory"]:
    done_k = f"{deal_prefix}_deal_done"
    color_k = f"{deal_prefix}_deal_color"
    hex_k = f"{deal_prefix}_deal_hex_code"
    if done_k not in st.session_state:
        st.session_state[done_k] = False
    if color_k not in st.session_state or st.session_state[color_k] in ["#DC2626", "#1E3A8A"]:
        st.session_state[color_k] = DEFAULT_DEAL_COLOR
    if hex_k not in st.session_state or st.session_state[hex_k] in ["#DC2626", "#1E3A8A"]:
        st.session_state[hex_k] = st.session_state[color_k]

# 2. 네이버 광고 & 대상중개물 표시 16개 점검 항목 상태 (신소장님 사상 중흥S-클래스 세팅값)
for k, v in DEFAULT_SPEC.items():
    if f"ad_{k}" not in st.session_state:
        st.session_state[f"ad_{k}"] = v
if "ad_include_office_info" not in st.session_state:
    st.session_state.ad_include_office_info = False
if "ad_assistant_name" not in st.session_state:
    st.session_state.ad_assistant_name = ""
if "ad_assistant_phone" not in st.session_state:
    st.session_state.ad_assistant_phone = ""

# 썸네일 프리셋 적용 함수
def apply_preset(p_type):
    if p_type == "living":
        st.session_state.item_no = ""
        st.session_state.main_title = "사상 중흥S-클래스"
        st.session_state.sub_title = "그랜드센트럴"
        st.session_state.feature_text = "좋은 집, 더 나은 생활의 시작"
        st.session_state.thumb_trade_type = "매매"
        st.session_state.thumb_price_text = "6억2천"
        st.session_state.spec_line1 = "105동 / 25층(로얄층)"
        st.session_state.spec_line2 = "공급 111.42㎡ / 전용 79.85㎡"
        st.session_state.spec_line3 = "아파트 매매·전세·월세"
        st.session_state.spec_line4 = "즉시입주"
        st.session_state.spec_line5 = "남동향 (거실 기준)"
        
        # 2단계 점검표도 함께 동기화
        st.session_state.ad_location = "부산광역시 사상구 덕포동 795 (사상 중흥S-클래스 105동)"
        st.session_state.ad_area_supply = "111.42"
        st.session_state.ad_area_exclusive = "79.85"
        st.session_state.ad_floor_info = "25 / 36층"
        st.session_state.ad_room_bath = "방 3 / 욕실 2개"
        st.session_state.ad_maintenance_fee = "18만 원"
        st.session_state.ad_maintenance_detail = "공용관리비 약 13만원 (수도/전기/가스 별도)"
        st.session_state.ad_trade_type = "매매"
        st.session_state.ad_price_text = "6억 2,000만 원"
        st.session_state.ad_direction = "남동향 (거실 기준)"
        st.session_state.ad_entrance_type = "계단식"
        st.session_state.ad_heating = "개별난방 / 도시가스"
        st.session_state.ad_move_in_date = "즉시입주"
        st.session_state.ad_parking = "총 1,685대 (세대당 1.07대)"
        st.session_state.ad_households = "331세대 (총 1,572세대)"
        st.session_state.ad_building_use = "공동주택 (아파트)"
        st.session_state.ad_approval_date = "2023년 07월 28일"
    elif p_type == "op":
        st.session_state.item_no = ""
        st.session_state.main_title = "해운대 센텀스퀘어"
        st.session_state.sub_title = "하이엔드 오피스텔"
        st.session_state.feature_text = "초역세권 + 풀옵션 프리미엄"
        st.session_state.thumb_trade_type = "전세"
        st.session_state.thumb_price_text = "2억 4천"
        st.session_state.spec_line1 = "A동 / 18층(고층)"
        st.session_state.spec_line2 = "계약 68㎡ / 전용 42㎡"
        st.session_state.spec_line3 = "방 1.5룸 / 욕실 1"
        st.session_state.spec_line4 = "협의 입주 가능"
        st.session_state.spec_line5 = "동향 (시티뷰 조망)"

        st.session_state.ad_location = "부산광역시 해운대구 우동 1515 (센텀스퀘어)"
        st.session_state.ad_area_supply = "68.20"
        st.session_state.ad_area_exclusive = "42.15"
        st.session_state.ad_floor_info = "18 / 32층"
        st.session_state.ad_room_bath = "방 1.5룸 / 욕실 1개"
        st.session_state.ad_maintenance_fee = "15만 원"
        st.session_state.ad_maintenance_detail = "공용관리비 10만원 + 개별사용량"
        st.session_state.ad_trade_type = "전세"
        st.session_state.ad_price_text = "2억 4,000만 원"
        st.session_state.ad_direction = "동향 (거실 기준)"
        st.session_state.ad_entrance_type = "복도식"
        st.session_state.ad_heating = "개별난방 / 도시가스"
        st.session_state.ad_move_in_date = "협의 입주 가능"
        st.session_state.ad_parking = "총 450대 (세대당 1.1대)"
        st.session_state.ad_households = "120세대 (총 380세대)"
        st.session_state.ad_building_use = "업무시설 (오피스텔)"
        st.session_state.ad_approval_date = "2021년 05월 12일"

# 3. 상가 썸네일 관련 상태 (임차 & 매매)
if "comm_thumb_mode" not in st.session_state:
    st.session_state.comm_thumb_mode = "🔑 상가 임차 (월세)"
if "comm_item_no" not in st.session_state or st.session_state.comm_item_no in _LEGACY_DEFAULT_ITEM_NOS:
    st.session_state.comm_item_no = ""

# 임차 썸네일 세션 상태
if "comm_lease_top_badge" not in st.session_state:
    st.session_state.comm_lease_top_badge = "사상역 초역세권 · 무권리 추천매물"
if "comm_lease_cp_top" not in st.session_state:
    st.session_state.comm_lease_cp_top = "유동인구 1등! 대로변 1층"
if "comm_lease_main_title" not in st.session_state:
    st.session_state.comm_lease_main_title = "코너 상가 임차"
if "comm_lease_cp_bot" not in st.session_state:
    st.session_state.comm_lease_cp_bot = "가시성 최고! 즉시 입점 가능"
if "comm_lease_pin_bubble" not in st.session_state:
    st.session_state.comm_lease_pin_bubble = "목 좋은 자리!"
if "comm_lease_show_pin" not in st.session_state:
    st.session_state.comm_lease_show_pin = True
if "comm_lease_spec1" not in st.session_state:
    st.session_state.comm_lease_spec1 = "전용 82.64㎡ | 보증금 3,000만 / 월 180만"
if "comm_lease_spec2" not in st.session_state:
    st.session_state.comm_lease_spec2 = "추천 : 카페 · 음식점 · 판매점"
if "comm_lease_show_footer" not in st.session_state:
    st.session_state.comm_lease_show_footer = True
if "comm_lease_office" not in st.session_state:
    st.session_state.comm_lease_office = "참좋은 공인중개사사무소"
if "comm_lease_broker" not in st.session_state:
    st.session_state.comm_lease_broker = "황금터잡이 신소장"

# 매매 썸네일 세션 상태
if "comm_sale_top_left" not in st.session_state:
    st.session_state.comm_sale_top_left = "사상 핵심상권 매매"
if "comm_sale_top_right" not in st.session_state:
    st.session_state.comm_sale_top_right = "우량 임차인 성업중"
if "comm_sale_show_chart" not in st.session_state:
    st.session_state.comm_sale_show_chart = True
if "comm_sale_main_hl" not in st.session_state:
    st.session_state.comm_sale_main_hl = "확정 수익률 6.8%"
if "comm_sale_main_sub" not in st.session_state:
    st.session_state.comm_sale_main_sub = "안정적인 알짜 상가 매매"
if "comm_sale_price_spec" not in st.session_state:
    st.session_state.comm_sale_price_spec = "매매가 15억 | 보증금 8천 / 월수익 650만 | 실투자금 6억"
if "comm_sale_show_footer" not in st.session_state:
    st.session_state.comm_sale_show_footer = True
if "comm_sale_office" not in st.session_state:
    st.session_state.comm_sale_office = "참좋은 공인중개사사무소"
if "comm_sale_broker" not in st.session_state:
    st.session_state.comm_sale_broker = "황금터잡이 신소장"

# 4. 상가 중개대상물 표시 항목 상태 (임차 & 매매)
if "comm_ad_mode" not in st.session_state:
    st.session_state.comm_ad_mode = "🔑 상가 임대차 (월세)"
for k, v in DEFAULT_COMMERCIAL_SPEC_LEASE.items():
    if f"comm_ad_{k}" not in st.session_state:
        st.session_state[f"comm_ad_{k}"] = v
for k, v in DEFAULT_COMMERCIAL_SPEC_SALE.items():
    if f"comm_ad_{k}" not in st.session_state:
        st.session_state[f"comm_ad_{k}"] = v

# 항상 최신 공인중개사 등록증 정보(강선로 9, 2026-00009 호)로 세션 강제 동기화 (기존 세션 유지 시 구정보 덮어쓰기)
OFFICE_REFRESH_MAP = {
    "office_name": "참좋은공인중개사사무소",
    "office_owner": "신제환",
    "office_reg_no": "제 26530-2026-00009 호",
    "office_address": "부산광역시 사상구 강선로 9, 1층",
    "office_phone": "010-9667-4201"
}
for ok, ov in OFFICE_REFRESH_MAP.items():
    cur_val = str(st.session_state.get(f"ad_{ok}", ""))
    if not cur_val or "2021-00045" in cur_val or "사상로 200" in cur_val or "051-911-8249" in cur_val:
        st.session_state[f"ad_{ok}"] = ov
    cur_comm = str(st.session_state.get(f"comm_ad_{ok}", ""))
    if not cur_comm or "2021-00045" in cur_comm or "사상로 200" in cur_comm or "051-911-8249" in cur_comm:
        st.session_state[f"comm_ad_{ok}"] = ov

for tel_k in ["office_tel_input", "comm_office_tel_input", "house_office_tel", "factory_office_tel"]:
    if st.session_state.get(tel_k) in [None, "", "051-911-8249"]:
        st.session_state[tel_k] = "010-9667-4201"

# 5. 주택 세션 상태 (썸네일 & 중개대상물)
if "house_item_no" not in st.session_state or st.session_state.house_item_no in _LEGACY_DEFAULT_ITEM_NOS:
    st.session_state.house_item_no = ""
if "house_main_title" not in st.session_state:
    st.session_state.house_main_title = "사상 덕포동 단독주택"
if "house_sub_title" not in st.session_state:
    st.session_state.house_sub_title = "마당 넓은 올수리 2층 주택"
if "house_feature_text" not in st.session_state:
    st.session_state.house_feature_text = ""
if "house_trade_type" not in st.session_state:
    st.session_state.house_trade_type = "매매"
if "house_price_text" not in st.session_state:
    st.session_state.house_price_text = "3억 8천"
if "house_spec1" not in st.session_state:
    st.session_state.house_spec1 = "지상 2층 / 단독주택"
if "house_spec2" not in st.session_state:
    st.session_state.house_spec2 = "대지 148.7㎡ / 연면적 99.2㎡"
if "house_spec3" not in st.session_state:
    st.session_state.house_spec3 = "방 4개 / 욕실 2개"
if "house_spec4" not in st.session_state:
    st.session_state.house_spec4 = "즉시입주"
if "house_spec5" not in st.session_state:
    st.session_state.house_spec5 = "정남향 (일조권 풍부)"
if "house_show_footer" not in st.session_state:
    st.session_state.house_show_footer = True
if "house_footer_text" not in st.session_state:
    st.session_state.house_footer_text = ""
if "house_assistant_phone" not in st.session_state:
    st.session_state.house_assistant_phone = ""
if "house_office_tel" not in st.session_state:
    st.session_state.house_office_tel = "010-9667-4201"

# 6. 공장/창고 세션 상태 (썸네일 & 중개대상물)
if "factory_item_no" not in st.session_state or st.session_state.factory_item_no in _LEGACY_DEFAULT_ITEM_NOS:
    st.session_state.factory_item_no = ""
if "factory_main_title" not in st.session_state:
    st.session_state.factory_main_title = "사상 감전동 특급 공장"
if "factory_sub_title" not in st.session_state:
    st.session_state.factory_sub_title = "트레일러 진입 최상 / 역세권"
if "factory_feature_text" not in st.session_state:
    st.session_state.factory_feature_text = ""
if "factory_trade_type" not in st.session_state:
    st.session_state.factory_trade_type = "월세"
if "factory_price_text" not in st.session_state:
    st.session_state.factory_price_text = "보3,000/월250"
if "factory_spec1" not in st.session_state:
    st.session_state.factory_spec1 = "단층 공장 (층고 8m)"
if "factory_spec2" not in st.session_state:
    st.session_state.factory_spec2 = "대지 660㎡ / 연면적 396㎡"
if "factory_spec3" not in st.session_state:
    st.session_state.factory_spec3 = "동력 150kW / 호이스트 5T"
if "factory_spec4" not in st.session_state:
    st.session_state.factory_spec4 = "즉시입주"
if "factory_spec5" not in st.session_state:
    st.session_state.factory_spec5 = "마당 넓음 · 주차 8대 가능"
if "factory_show_footer" not in st.session_state:
    st.session_state.factory_show_footer = True
if "factory_footer_text" not in st.session_state:
    st.session_state.factory_footer_text = ""
if "factory_assistant_phone" not in st.session_state:
    st.session_state.factory_assistant_phone = ""
if "factory_office_tel" not in st.session_state:
    st.session_state.factory_office_tel = "010-9667-4201"

# 아파트 및 상가 사무실/담당자 연락처 기본 세션
if "office_tel_input" not in st.session_state:
    st.session_state.office_tel_input = "010-9667-4201"
if "assistant_phone_input" not in st.session_state:
    st.session_state.assistant_phone_input = ""
if "comm_office_tel_input" not in st.session_state:
    st.session_state.comm_office_tel_input = "010-9667-4201"
if "comm_assistant_phone_input" not in st.session_state:
    st.session_state.comm_assistant_phone_input = ""


def apply_comm_preset(p_type):
    if p_type == "lease":
        st.session_state.comm_thumb_mode = "🔑 상가 임차 (월세)"
        st.session_state.comm_lease_top_badge = "사상역 초역세권 · 무권리 추천매물"
        st.session_state.comm_lease_cp_top = "유동인구 1등! 대로변 1층"
        st.session_state.comm_lease_main_title = "코너 상가 임차"
        st.session_state.comm_lease_cp_bot = "가시성 최고! 즉시 입점 가능"
        st.session_state.comm_lease_pin_bubble = "목 좋은 자리!"
        st.session_state.comm_lease_show_pin = True
        st.session_state.comm_lease_spec1 = "전용 82.64㎡ | 보증금 3,000만 / 월 180만"
        st.session_state.comm_lease_spec2 = "추천 : 카페 · 음식점 · 판매점"
        for k, v in DEFAULT_COMMERCIAL_SPEC_LEASE.items():
            st.session_state[f"comm_ad_{k}"] = v
            _backup_set(f"comm_ad_{k}", v)
    elif p_type == "sale":
        st.session_state.comm_thumb_mode = "💰 상가 매매 (수익형)"
        st.session_state.comm_sale_top_left = "사상 핵심상권 매매"
        st.session_state.comm_sale_top_right = "우량 임차인 성업중"
        st.session_state.comm_sale_show_chart = True
        st.session_state.comm_sale_main_hl = "확정 수익률 6.8%"
        st.session_state.comm_sale_main_sub = "안정적인 알짜 상가 매매"
        st.session_state.comm_sale_price_spec = "매매가 15억 | 보증금 8천 / 월수익 650만 | 실투자금 6억"
        for k, v in DEFAULT_COMMERCIAL_SPEC_SALE.items():
            st.session_state[f"comm_ad_{k}"] = v
            _backup_set(f"comm_ad_{k}", v)

if "comm_lease_main_title" not in st.session_state:
    apply_comm_preset("lease")
if "comm_sale_main_sub" not in st.session_state:
    apply_comm_preset("sale")

def _on_apt_maint_fee_change():
    """월 관리비 입력 시 숫자만 입력해도 '월 23만 원'으로 보정하고, 네이버 문구 통째로 붙여넣기 시 세부내역까지 자동 분리"""
    raw_in = str(st.session_state.get("ad_maintenance_fee", "")).strip()
    if not raw_in:
        return
    if re.fullmatch(r"\d+(?:\.\d+)?", raw_in):
        raw_in = f"월 {raw_in}만 원"
    fee_c, det_c = extract_maintenance_fee_and_detail(raw_fee=raw_in, text_content=raw_in)
    if fee_c:
        if not fee_c.startswith("월") and ("만" in fee_c or re.search(r"\d+\s*원", fee_c)):
            fee_c = f"월 {fee_c}"
        st.session_state.ad_maintenance_fee = fee_c
    if det_c:
        cur_det = str(st.session_state.get("ad_maintenance_detail", "")).strip()
        if not cur_det or any(kw in raw_in for kw in ["관리규약", "포함", "부과", "공용"]) or "실사용량 별도 부과" in cur_det:
            st.session_state.ad_maintenance_detail = det_c


def _on_comm_maint_fee_change():
    """상가 월 관리비 입력 시 숫자 보정 및 세부내역 자동 분리"""
    raw_in = str(st.session_state.get("comm_ad_maintenance_fee", "")).strip()
    if not raw_in:
        return
    if re.fullmatch(r"\d+(?:\.\d+)?", raw_in):
        raw_in = f"월 {raw_in}만 원"
    fee_c, det_c = extract_maintenance_fee_and_detail(raw_fee=raw_in, text_content=raw_in, is_commercial=True)
    if fee_c:
        if not fee_c.startswith("월") and ("만" in fee_c or re.search(r"\d+\s*원", fee_c)):
            fee_c = f"월 {fee_c}"
        st.session_state.comm_ad_maintenance_fee = fee_c
    if det_c:
        cur_det = str(st.session_state.get("comm_ad_maintenance_detail", "")).strip()
        if not cur_det or any(kw in raw_in for kw in ["관리규약", "포함", "부과", "공용", "미표기", "실사용량", "없음"]):
            st.session_state.comm_ad_maintenance_detail = det_c


def safe_set_session_state(key: str, val: any):
    """위젯이 이미 화면에 렌더링된 이후 session_state를 변경할 때 발생하는 StreamlitWidgetAlreadyInstantiatedError 원천 방지"""
    try:
        st.session_state[key] = val
    except Exception:
        pass
    try:
        if isinstance(val, (str, bool, int, float)) and key.startswith(_PERSIST_PREFIXES) and not any(ex in key for ex in _PERSIST_EXCLUDE_SUBSTRS):
            _fb = st.session_state.get("_persisted_form_backup")
            if isinstance(_fb, dict):
                _fb[key] = val
    except Exception:
        pass

def queue_state_update(action_type: str, data: dict = None, preset: str = None, clean_previous: bool = True, success_msg: str = None, error_msg: str = None, target_tab: str = None):
    """
    StreamlitWidgetAlreadyInstantiatedError 원천 차단을 위한 지연 상태 반영 큐.
    Streamlit은 위젯이 렌더링된 후 session_state를 변경하면 즉시 치명적 예외가 발생하므로,
    큐에 작업을 담은 뒤 즉시 rerun()하여 위젯이 생성되기 전 최상단에서 일괄 반영합니다.
    target_tab을 지정하면 rerun 후에도 사용자가 작업하던 탭이 그대로 유지됩니다.
    """
    st.session_state["_pending_state_action"] = {
        "action": action_type,
        "data": data,
        "preset": preset,
        "clean_previous": clean_previous,
        "success_msg": success_msg,
        "error_msg": error_msg,
        "target_tab": target_tab
    }
    # 자동 탭 복원 설정 (rerun 후에도 작업 중이던 탭으로 즉시 자동 이동)
    if target_tab:
        if "보관함" in target_tab:
            st.session_state["_override_main_tab"] = "📁 매물보관함"
            st.session_state["_restore_tab_target"] = {"main": "매물보관함", "sub": ""}
        elif "상가" in target_tab:
            st.session_state["_override_main_tab"] = "📋 중개대상물표시"
            st.session_state["_override_ad_sub"] = "🏬 상가"
            st.session_state["_restore_tab_target"] = {"main": "중개대상물표시", "sub": "상가"}
        elif "아파트" in target_tab:
            st.session_state["_override_main_tab"] = "📋 중개대상물표시"
            st.session_state["_override_ad_sub"] = "🏢 아파트"
            st.session_state["_restore_tab_target"] = {"main": "중개대상물표시", "sub": "아파트"}
        elif "주택" in target_tab:
            st.session_state["_override_main_tab"] = "📋 중개대상물표시"
            st.session_state["_override_ad_sub"] = "🏡 주택"
            st.session_state["_restore_tab_target"] = {"main": "중개대상물표시", "sub": "주택"}
        elif "공장" in target_tab:
            st.session_state["_override_main_tab"] = "📋 중개대상물표시"
            st.session_state["_override_ad_sub"] = "🏭 공장"
            st.session_state["_restore_tab_target"] = {"main": "중개대상물표시", "sub": "공장"}
    elif action_type == "restore_listing" and data:
        p_label = data.get("prop_type_label", "아파트")
        if "상가" in p_label:
            st.session_state["_override_main_tab"] = "📋 중개대상물표시"
            st.session_state["_override_ad_sub"] = "🏬 상가"
            st.session_state["_restore_tab_target"] = {"main": "중개대상물표시", "sub": "상가"}
        elif "주택" in p_label:
            st.session_state["_override_main_tab"] = "📋 중개대상물표시"
            st.session_state["_override_ad_sub"] = "🏡 주택"
            st.session_state["_restore_tab_target"] = {"main": "중개대상물표시", "sub": "주택"}
        elif "공장" in p_label:
            st.session_state["_override_main_tab"] = "📋 중개대상물표시"
            st.session_state["_override_ad_sub"] = "🏭 공장"
            st.session_state["_restore_tab_target"] = {"main": "중개대상물표시", "sub": "공장"}
        else:
            st.session_state["_override_main_tab"] = "📋 중개대상물표시"
            st.session_state["_override_ad_sub"] = "🏢 아파트"
            st.session_state["_restore_tab_target"] = {"main": "중개대상물표시", "sub": "아파트"}
    elif "comm" in action_type:
        st.session_state["_override_main_tab"] = "📋 중개대상물표시"
        st.session_state["_override_ad_sub"] = "🏬 상가"
        st.session_state["_restore_tab_target"] = {"main": "중개대상물표시", "sub": "상가"}
    elif "apt" in action_type and not clean_previous:
        st.session_state["_override_main_tab"] = "📋 중개대상물표시"
        st.session_state["_override_ad_sub"] = "🏢 아파트"
        st.session_state["_restore_tab_target"] = {"main": "중개대상물표시", "sub": "아파트"}
    st.rerun()

def _invalidate_bundle_cache(prop_type: str):
    """신규 매물 불러오기/초기화 시 이전 매물의 3종 ZIP 캐시가 새 매물에 섞여 다운로드되지 않도록 즉시 비웁니다."""
    for _bk in (
        f"_bundle_thumb_bytes_{prop_type}",
        f"_bundle_poster_bytes_{prop_type}",
        f"_bundle_html_bytes_{prop_type}",
        f"_bundle_card_bytes_{prop_type}",
    ):
        st.session_state.pop(_bk, None)


def clear_property_specs():
    """중개사무소 정보(참좋은공인중개사 신제환 대표)는 100% 안전하게 유지하고, 매물 정보만 깨끗하게 초기화합니다."""
    _invalidate_bundle_cache("apt")
    for k, v in BLANK_SPEC.items():
        if k in OFFICE_SPEC:
            continue # 신제환 소장님 고유 중개사무소 정보는 유지
        safe_set_session_state(f"ad_{k}", v)
    safe_set_session_state("item_no", "")
    safe_set_session_state("poster_apt_item_no", "")
    safe_set_session_state("ad_apt_item_no_input", "")
    safe_set_session_state("main_title", "")
    safe_set_session_state("sub_title", "")
    safe_set_session_state("feature_text", "")
    safe_set_session_state("thumb_trade_type", "매매")
    safe_set_session_state("thumb_price_text", "")
    safe_set_session_state("spec_line1", "")
    safe_set_session_state("spec_line2", "")
    safe_set_session_state("spec_line3", "")
    safe_set_session_state("spec_line4", "즉시입주")
    safe_set_session_state("spec_line5", "")

def _sync_item_no_widgets(prop_type: str, new_no: str):
    """신규 매물 크롤링/불러오기/수동입력 시 썸네일·창문부착용A4·점검표 상단 매물번호·보관함·퀵세이브 바를 모두 즉시 동기화합니다."""
    clean_no = str(new_no or "").strip()
    if prop_type == "comm":
        safe_set_session_state("comm_item_no", clean_no)
        safe_set_session_state("poster_comm_item_no", clean_no)
        safe_set_session_state("ad_comm_item_no_input", clean_no)
    elif prop_type == "house":
        safe_set_session_state("house_item_no", clean_no)
        safe_set_session_state("poster_house_item_no", clean_no)
        safe_set_session_state("ad_house_item_no_input", clean_no)
    elif prop_type == "factory":
        safe_set_session_state("factory_item_no", clean_no)
        safe_set_session_state("poster_factory_item_no", clean_no)
        safe_set_session_state("ad_factory_item_no_input", clean_no)
    else:
        safe_set_session_state("item_no", clean_no)
        safe_set_session_state("poster_apt_item_no", clean_no)
        safe_set_session_state("ad_apt_item_no_input", clean_no)

    if clean_no:
        safe_set_session_state("quick_save_item_no", clean_no)
        safe_set_session_state("storage_input_item_no", clean_no)
        for k in list(st.session_state.keys()):
            if str(k).endswith("_qsave_no"):
                safe_set_session_state(k, clean_no)


def _on_ad_item_no_change(prop_type: str):
    """중개대상물표시 상단 [매물번호 : ] 입력 변경 시 썸네일·창문부착용A4 물건번호로 즉시 동기화"""
    in_key = f"ad_{prop_type}_item_no_input"
    new_val = str(st.session_state.get(in_key, "") or "").strip()
    _sync_item_no_widgets(prop_type, new_val)


def render_ad_item_no_field(prop_type: str):
    """중개대상물표시 점검항목 제목 바로 아래에 [매물번호 : ] 입력칸을 표시 (썸네일·창문부착용A4 연동, 표/카드에는 미표시)"""
    master_key = "item_no" if prop_type == "apt" else f"{prop_type}_item_no"
    in_key = f"ad_{prop_type}_item_no_input"
    sig_key = f"_last_ad_item_no_sig_{prop_type}"
    cur_master = str(st.session_state.get(master_key, "") or "").strip()
    if st.session_state.get(sig_key) != cur_master or in_key not in st.session_state:
        st.session_state[in_key] = cur_master
        st.session_state[sig_key] = cur_master

    c_lbl, c_inp = st.columns([0.95, 2.55])
    with c_lbl:
        st.markdown(
            "<div style='padding-top:8px; font-weight:800; font-size:14.5px; color:#1A365D;'>🏷️ 매물번호 :</div>",
            unsafe_allow_html=True,
        )
    with c_inp:
        st.text_input(
            "매물번호",
            key=in_key,
            label_visibility="collapsed",
            placeholder="개인 매물장 번호 입력 (예: 부상임HB114 · 썸네일/A4 물건번호 자동 연동)",
            on_change=_on_ad_item_no_change,
            args=(prop_type,),
        )
    st.caption("※ 입력한 매물번호는 **썸네일 · 창문부착용A4의 물건번호**로 자동 연동되며, 중개대상물표시 표·카드에는 표시되지 않습니다.")


def _sync_apt_ad_to_thumb_poster():
    """아파트 중개대상물표시 수정 시 썸네일·창문부착용A4 공통 항목을 실시간 자동 반영"""
    loc = str(st.session_state.get("ad_location", "") or "").strip()
    if loc and "(" in loc and ")" in loc:
        m_p = re.search(r"\(([^()]{2,60})\)\s*$", loc)
        if m_p:
            inner = m_p.group(1).strip()
            dong_m = re.search(r"((?:제)?\d+동(?:\s*(?:제)?\d+호)?)$", inner)
            if dong_m:
                base_t = inner[:dong_m.start()].strip()
                sub_t = dong_m.group(1).strip()
                if base_t:
                    st.session_state["main_title"] = base_t
                    st.session_state["poster_apt_main_title"] = base_t
                if sub_t:
                    st.session_state["sub_title"] = sub_t
                    st.session_state["poster_apt_sub_title"] = sub_t
            elif inner:
                st.session_state["main_title"] = inner
                st.session_state["poster_apt_main_title"] = inner

    sup = str(st.session_state.get("ad_area_supply", "") or "").strip()
    exc = str(st.session_state.get("ad_area_exclusive", "") or "").strip()
    if exc:
        st.session_state["spec_line2"] = f"공급 {sup or exc}㎡ / 전용 {exc}㎡"

    fl = str(st.session_state.get("ad_floor_info", "") or "").strip()
    if fl:
        st.session_state["spec_line1"] = fl

    rb = str(st.session_state.get("ad_room_bath", "") or "").strip()
    if rb:
        st.session_state["spec_line3"] = rb

    tr = str(st.session_state.get("ad_trade_type", "") or "").strip()
    if tr:
        st.session_state["thumb_trade_type"] = tr
        st.session_state["poster_apt_trade_type"] = tr

    pr = str(st.session_state.get("ad_price_text", "") or "").strip()
    if pr:
        tp = format_thumb_price(pr)
        st.session_state["thumb_price_text"] = tp
        st.session_state["poster_apt_price"] = tp

    dr = str(st.session_state.get("ad_direction", "") or "").strip()
    if dr:
        st.session_state["spec_line5"] = normalize_direction_kr(dr)

    mv = str(st.session_state.get("ad_move_in_date", "") or "").strip()
    if mv:
        st.session_state["spec_line4"] = mv

    ap = str(st.session_state.get("ad_assistant_phone", "") or "").strip()
    if ap:
        st.session_state["assistant_phone_input"] = ap
    for _sk in ("main_title", "sub_title", "poster_apt_main_title", "poster_apt_sub_title", "spec_line1", "spec_line2", "spec_line3", "spec_line4", "spec_line5", "thumb_trade_type", "poster_apt_trade_type", "thumb_price_text", "poster_apt_price", "assistant_phone_input"):
        if _sk in st.session_state:
            _backup_set(_sk, st.session_state[_sk])


def _sync_comm_ad_to_thumb_poster():
    """상가 중개대상물표시 수정 시 상가 썸네일·창문부착용A4 공통 항목을 실시간 자동 반영"""
    tr = str(st.session_state.get("comm_ad_trade_type", "") or "").strip()
    is_sale = "매매" in tr
    loc = str(st.session_state.get("comm_ad_location", "") or "").strip()
    dong_short = ""
    if loc:
        dm = re.search(r"([가-힣0-9]+(?:동\d*가|동|읍|면|리))\b", loc)
        dong_short = dm.group(1) if dm else loc.split()[-1]

    exc = str(st.session_state.get("comm_ad_area_exclusive", "") or "").strip()
    py_val = ""
    try:
        if exc:
            exc_f = float(exc.replace(",", ""))
            exc_disp = f"{int(exc_f)}" if exc_f.is_integer() else f"{exc_f:.2f}".rstrip("0").rstrip(".")
            py_val = f"전용 {exc_disp}㎡"
    except Exception:
        if exc:
            py_val = f"전용 {exc}㎡"

    pr = str(st.session_state.get("comm_ad_price_text", "") or "").strip()
    prem = str(st.session_state.get("comm_ad_premium_fee", "") or "").strip()
    rec = str(st.session_state.get("comm_ad_recommended_use", "") or "").strip()
    struct = str(st.session_state.get("comm_ad_structure", "") or "").strip()

    if not is_sale:
        if dong_short:
            st.session_state["comm_lease_main_title"] = f"{dong_short} 상가 임차"
            st.session_state["comm_lease_top_badge"] = f"{dong_short} 추천 매물 · {prem}" if prem else f"{dong_short} 추천 매물"
        if py_val and pr:
            st.session_state["comm_lease_spec1"] = f"{py_val} | {pr}"
        elif pr:
            st.session_state["comm_lease_spec1"] = pr
        elif py_val:
            st.session_state["comm_lease_spec1"] = py_val
        if rec:
            st.session_state["comm_lease_spec2"] = f"추천 : {rec}"
    else:
        if dong_short:
            st.session_state["comm_sale_top_left"] = f"{dong_short} 상가 매매"
            st.session_state["comm_sale_main_sub"] = f"안정적인 {dong_short} 상가 매매"
        if pr:
            parts = [f"매매가 {pr}"]
            if struct:
                parts.append(struct)
            if py_val:
                parts.append(py_val)
            st.session_state["comm_sale_price_spec"] = " | ".join(parts)

    ap = str(st.session_state.get("comm_ad_assistant_phone", "") or "").strip()
    if ap:
        st.session_state["comm_assistant_phone"] = ap
    for _sk in ("comm_lease_main_title", "comm_lease_top_badge", "comm_lease_spec1", "comm_lease_spec2", "comm_sale_top_left", "comm_sale_main_sub", "comm_sale_price_spec", "comm_assistant_phone"):
        if _sk in st.session_state:
            _backup_set(_sk, st.session_state[_sk])


def _sync_house_ad_to_thumb_poster():
    """주택 중개대상물표시 수정 시 주택 썸네일·창문부착용A4 공통 항목을 실시간 자동 반영"""
    tr = str(st.session_state.get("house_ad_trade_type", "") or "").strip()
    if tr:
        st.session_state["house_trade_type"] = tr
        st.session_state["poster_house_trade_type"] = tr
    pr = str(st.session_state.get("house_ad_price_text", "") or "").strip()
    if pr:
        tp = format_thumb_price(pr)
        st.session_state["house_price_text"] = tp
        st.session_state["poster_house_price"] = tp
    fl = str(st.session_state.get("house_ad_floor_info", "") or "").strip()
    if fl:
        st.session_state["house_spec1"] = fl
    land = str(st.session_state.get("house_ad_area_land", "") or "").strip()
    gross = str(st.session_state.get("house_ad_area_gross", "") or "").strip()
    if land or gross:
        st.session_state["house_spec2"] = f"대지 {land}㎡ / 연면적 {gross}㎡" if (land and gross) else f"면적 {land or gross}㎡"
    rb = str(st.session_state.get("house_ad_room_bath", "") or "").strip()
    if rb:
        st.session_state["house_spec3"] = rb
    mv = str(st.session_state.get("house_ad_move_in_date", "") or "").strip()
    if mv:
        st.session_state["house_spec4"] = mv
    dr = str(st.session_state.get("house_ad_direction", "") or "").strip()
    if dr:
        st.session_state["house_spec5"] = normalize_direction_kr(dr)
    ft = str(st.session_state.get("house_ad_feature", "") or "").strip()
    if ft:
        st.session_state["house_feature_text"] = ft
        st.session_state["poster_house_feature"] = ft
    ap = str(st.session_state.get("house_ad_as_phone", "") or "").strip()
    if ap:
        st.session_state["house_assistant_phone"] = ap
    for _sk in ("house_trade_type", "poster_house_trade_type", "house_price_text", "poster_house_price", "house_spec1", "house_spec2", "house_spec3", "house_spec4", "house_spec5", "house_feature_text", "poster_house_feature", "house_assistant_phone"):
        if _sk in st.session_state:
            _backup_set(_sk, st.session_state[_sk])


def _sync_factory_ad_to_thumb_poster():
    """공장 중개대상물표시 수정 시 공장 썸네일·창문부착용A4 공통 항목을 실시간 자동 반영"""
    tr = str(st.session_state.get("factory_ad_trade_type", "") or "").strip()
    if tr:
        st.session_state["factory_trade_type"] = tr
        st.session_state["poster_factory_trade_type"] = tr
    pr = str(st.session_state.get("factory_ad_price_text", "") or "").strip()
    if pr:
        tp = format_thumb_price(pr)
        st.session_state["factory_price_text"] = tp
        st.session_state["poster_factory_price"] = tp
    ht = str(st.session_state.get("factory_ad_height", "") or "").strip()
    if ht:
        st.session_state["factory_spec1"] = ht
    land = str(st.session_state.get("factory_ad_area_land", "") or "").strip()
    gross = str(st.session_state.get("factory_ad_area_gross", "") or "").strip()
    if land or gross:
        st.session_state["factory_spec2"] = f"대지 {land}㎡ / 연면적 {gross}㎡" if (land and gross) else f"면적 {land or gross}㎡"
    hoist = str(st.session_state.get("factory_ad_hoist", "") or "").strip()
    if hoist:
        st.session_state["factory_spec3"] = hoist
    pwr = str(st.session_state.get("factory_ad_power", "") or "").strip()
    if pwr:
        st.session_state["factory_spec4"] = pwr
    mv = str(st.session_state.get("factory_ad_move_in_date", "") or "").strip()
    if mv:
        st.session_state["factory_spec5"] = mv
    ap = str(st.session_state.get("factory_ad_as_phone", "") or "").strip()
    if ap:
        st.session_state["factory_assistant_phone"] = ap
    for _sk in ("factory_trade_type", "poster_factory_trade_type", "factory_price_text", "poster_factory_price", "factory_spec1", "factory_spec2", "factory_spec3", "factory_spec4", "factory_spec5", "factory_assistant_phone"):
        if _sk in st.session_state:
            _backup_set(_sk, st.session_state[_sk])


def apply_crawled_or_doc_data(data: dict, clean_previous: bool = True):
    """크롤링 데이터 또는 공적서류 분석 데이터를 16대 점검항목 및 썸네일 세션에 일괄 주입합니다."""
    if not data:
        return
    _invalidate_bundle_cache("apt")

    # 신규 매물 등록 시 이전 매물 잔여 데이터(이전 매물 가격, 관리비, 준공일 등)가 섞이지 않도록 초기화
    # 단, 단편적인 정보(예: 관리비만 복사 등)일 때는 기존에 입력된 귀한 정보가 지워지지 않도록 보호
    has_major_fields = any(data.get(k) for k in ["price_text", "location", "area_exclusive", "dong_name", "main_title"])
    if clean_previous and has_major_fields:
        clear_property_specs()

    # 1. 16대 점검항목 적용
    if data.get("location"):
        dong_loc_apt = format_location_dong_only(str(data["location"]))
        if dong_loc_apt:
            safe_set_session_state("ad_location", dong_loc_apt)
    if data.get("area_exclusive"): safe_set_session_state("ad_area_exclusive", str(data["area_exclusive"]))
    if data.get("area_supply"): safe_set_session_state("ad_area_supply", str(data["area_supply"]))
    elif data.get("area_exclusive"): safe_set_session_state("ad_area_supply", str(data["area_exclusive"]))
    if data.get("floor_info"): safe_set_session_state("ad_floor_info", str(data["floor_info"]))
    if data.get("room_bath"): safe_set_session_state("ad_room_bath", str(data["room_bath"]))
    if data.get("building_use"): safe_set_session_state("ad_building_use", str(data["building_use"]))
    
    # 사용승인일 (공부상 미확인 시 '공부상 미기재'로 안전 처리)
    if data.get("approval_date") and str(data["approval_date"]).strip() not in ["-", "미상", "확인불가"]:
        safe_set_session_state("ad_approval_date", str(data["approval_date"]))
    elif clean_previous:
        safe_set_session_state("ad_approval_date", "공부상 미기재")

    # 세대수 (해당면적 세대수)
    if data.get("households") and str(data["households"]).strip() not in ["-", "미상", "확인불가"]:
        safe_set_session_state("ad_households", str(data["households"]))
    elif clean_previous:
        safe_set_session_state("ad_households", "공부상 미기재")

    # 총주차대수 (건축물대장 공부상 '총 0대'는 대장 원본 그대로 반영, 미기재 시에만 '공부상 미기재' 안전 처리)
    if data.get("parking"):
        p_str = str(data["parking"]).strip()
        if data.get("parking_from_register") and p_str != "-":
            safe_set_session_state("ad_parking", p_str)
        elif p_str in ["0대", "총 0대", "없음", "-"]:
            safe_set_session_state("ad_parking", "공부상 미기재 (주차불가)")
        else:
            safe_set_session_state("ad_parking", p_str)
    elif clean_previous:
        safe_set_session_state("ad_parking", "공부상 미기재")

    if data.get("trade_type"): safe_set_session_state("ad_trade_type", str(data["trade_type"]))
    if data.get("price_text"): safe_set_session_state("ad_price_text", str(data["price_text"]))
    if data.get("direction"): safe_set_session_state("ad_direction", normalize_direction_kr(str(data["direction"])))
    if data.get("entrance_type"): safe_set_session_state("ad_entrance_type", str(data["entrance_type"]))
    if data.get("heating"): safe_set_session_state("ad_heating", str(data["heating"]))
    if data.get("move_in_date"): safe_set_session_state("ad_move_in_date", normalize_move_in_date(str(data["move_in_date"])))
    if data.get("maintenance_fee"): safe_set_session_state("ad_maintenance_fee", str(data["maintenance_fee"]))
    if data.get("maintenance_detail"):
        safe_set_session_state("ad_maintenance_detail", str(data["maintenance_detail"]))
    elif data.get("maintenance_fee"):
        _, auto_d = extract_maintenance_fee_and_detail(raw_fee=str(data["maintenance_fee"]))
        if auto_d:
            safe_set_session_state("ad_maintenance_detail", auto_d)
    if data.get("deposit_sub"): safe_set_session_state("ad_deposit_sub", str(data["deposit_sub"]))

    # 2. 썸네일 탭 연동 (매물번호는 대표님 개인 매물장 번호이므로 크롤링 번호로 덮어쓰지 않고 빈칸 유지)
    crawled_no = str(data.get("article_no") or data.get("atclNo") or "").strip()
    if crawled_no:
        safe_set_session_state("_last_crawled_article_no_apt", crawled_no)
    if data.get("main_title"): safe_set_session_state("main_title", str(data["main_title"]))
    if data.get("sub_title"): safe_set_session_state("sub_title", str(data["sub_title"]))
    if data.get("feature_text"): safe_set_session_state("feature_text", str(data["feature_text"]))
    if data.get("thumb_trade_type"): safe_set_session_state("thumb_trade_type", str(data["thumb_trade_type"]))
    elif data.get("trade_type"): safe_set_session_state("thumb_trade_type", str(data["trade_type"]))
    if data.get("thumb_price_text"): safe_set_session_state("thumb_price_text", str(data["thumb_price_text"]))
    elif data.get("price_text"):
        safe_set_session_state("thumb_price_text", format_thumb_price(str(data["price_text"])))
    if data.get("spec_line1"): safe_set_session_state("spec_line1", str(data["spec_line1"]))
    elif data.get("floor_info"): safe_set_session_state("spec_line1", str(data["floor_info"]))
    if data.get("spec_line2"): safe_set_session_state("spec_line2", str(data["spec_line2"]))
    elif data.get("area_exclusive"):
        s_area = data.get("area_supply", data["area_exclusive"])
        safe_set_session_state("spec_line2", f"공급 {s_area}㎡ / 전용 {data['area_exclusive']}㎡")
    if data.get("spec_line3"): safe_set_session_state("spec_line3", str(data["spec_line3"]))
    elif data.get("room_bath"): safe_set_session_state("spec_line3", str(data["room_bath"]))
    if data.get("spec_line4"): safe_set_session_state("spec_line4", str(data["spec_line4"]))
    elif data.get("move_in_date"): safe_set_session_state("spec_line4", str(data["move_in_date"]))
    if data.get("spec_line5"): safe_set_session_state("spec_line5", normalize_direction_kr(str(data["spec_line5"])))
    elif data.get("direction"): safe_set_session_state("spec_line5", normalize_direction_kr(str(data["direction"])))

def _parse_uploaded_official_docs(uploaded_files):
    """업로드된 공적서류(건축물대장 일반/표제부/전유부, 토지이용계획원, 토지대장) PDF들을 일괄 분석·융합합니다."""
    if not uploaded_files:
        return "", {}
    files = list(uploaded_files)
    if len(files) == 1:
        p_type, p_res, _ = parse_official_document(files[0], files[0].name)
        return p_type, (p_res or {})

    title_data, exclusive_data, land_use_data, land_reg_data, other_bldg_data = {}, {}, {}, {}, {}
    types_found = []
    for u_file in files:
        p_type, p_res, _ = parse_official_document(u_file, u_file.name)
        types_found.append(p_type)
        if not p_res:
            continue
        if "토지이용계획" in p_type:
            land_use_data.update(p_res)
        elif "토지대장" in p_type:
            land_reg_data.update(p_res)
        elif "전유부" in p_type:
            exclusive_data.update(p_res)
        elif "표제부" in p_type or "총괄" in p_type:
            title_data.update(p_res)
        else:
            other_bldg_data.update(p_res)

    if title_data and exclusive_data:
        b_merged = merge_building_registers(title_data, exclusive_data)
    elif title_data:
        b_merged = title_data
    elif exclusive_data:
        b_merged = exclusive_data
    elif other_bldg_data:
        b_merged = other_bldg_data
    else:
        b_merged = {}

    if b_merged and (land_use_data or land_reg_data):
        res = merge_building_and_land_documents(b_merged, land_use_data=land_use_data, land_reg_data=land_reg_data)
        if land_use_data and land_reg_data:
            lbl = "건축물대장 + 토지이용계획원 + 토지대장 융합"
        elif land_use_data:
            lbl = "건축물대장 + 토지이용계획원 융합"
        else:
            lbl = "건축물대장 + 토지대장 융합"
        return lbl, res
    if b_merged:
        lbl = "집합건축물대장 (표제부+전유부)" if (title_data and exclusive_data) else ("표제부" if title_data else "건축물대장")
        return lbl, b_merged
    if land_use_data and land_reg_data:
        res = dict(land_reg_data)
        if land_use_data.get("zone_region"): res["zone_region"] = land_use_data["zone_region"]
        if land_use_data.get("zone_district"): res["zone_district"] = land_use_data["zone_district"]
        return "토지이용계획원 + 토지대장 융합", res
    if land_use_data:
        return "토지이용계획확인원", land_use_data
    if land_reg_data:
        return "토지대장", land_reg_data
    return ", ".join(types_found), other_bldg_data


def _on_comm_price_change():
    """상가 거래 가격 입력 시 기본단위 '만원' 자동 정규화 + 썸네일/포스터 동기화"""
    raw = str(st.session_state.get("comm_ad_price_text", "") or "").strip()
    if raw:
        st.session_state["comm_ad_price_text"] = format_price_manwon(
            raw, st.session_state.get("comm_ad_trade_type", "")
        )
    _sync_comm_ad_to_thumb_poster()


def apply_commercial_crawled_or_doc_data(data: dict, clean_previous: bool = True):
    """크롤링 데이터 또는 공적서류 분석 데이터를 상가 18대 점검항목 및 상가 썸네일 세션에 일괄 주입합니다."""
    if not data:
        return
    _invalidate_bundle_cache("comm")

    has_major = any(data.get(k) for k in ["price_text", "location", "area_exclusive", "floor_info", "building_use", "structure", "zone_region", "zone_district"])
    _COMM_SAMPLE_CLEAR_KEYS = [
        "location", "area_exclusive", "area_contract", "floor_info",
        "price_text", "premium_fee", "direction", "move_in_date",
        "current_use", "recommended_use", "building_use",
        "zone_region", "zone_district", "structure",
        "approval_date", "parking", "maintenance_fee",
        "maintenance_detail", "facility_info",
    ]
    if clean_previous and has_major:
        # 신규 상가 불러오기 시 이전 예시/잔여 데이터 누수 방지 (층수·업종·권리금·설비 등 공란 초기화)
        for _rk in _COMM_SAMPLE_CLEAR_KEYS:
            safe_set_session_state(f"comm_ad_{_rk}", "")
    else:
        # 공적서류 단독 업로드 등 부분 반영 시에도 초기 추천 예시(예: '1층 / 지상 5층' 등)가 실제 매물에 섞여 남지 않도록 자동 정제
        for _rk in _COMM_SAMPLE_CLEAR_KEYS:
            _sk = f"comm_ad_{_rk}"
            _cur_v = str(st.session_state.get(_sk, "") or "").strip()
            _sample_vals = {
                str(DEFAULT_COMMERCIAL_SPEC_LEASE.get(_rk, "") or "").strip(),
                str(DEFAULT_COMMERCIAL_SPEC_SALE.get(_rk, "") or "").strip(),
            }
            _sample_vals.discard("")
            if _cur_v and _cur_v in _sample_vals:
                safe_set_session_state(_sk, "")

    # 1. 상가 필수 점검항목 적용 (매물번호는 개인 매물장 번호용이므로 네이버 크롤링 번호로 덮어쓰지 않음)
    comm_crawled_no = str(data.get("article_no") or data.get("atclNo") or "").strip()
    if comm_crawled_no:
        safe_set_session_state("_last_crawled_article_no_comm", comm_crawled_no)

    # 01. 소재지: 상가는 '동'까지만 깔끔하게 표기 ('일반상가', 타 중개사무소 주소 원천 차단)
    if data.get("location"):
        dong_loc = format_commercial_location_dong_only(str(data["location"]))
        if dong_loc:
            safe_set_session_state("comm_ad_location", dong_loc)

    # 02. 면적 (전용/계약): 매물번호 기준 우선(융합 단계에서 적용)
    if data.get("area_exclusive"):
        safe_set_session_state("comm_ad_area_exclusive", str(data["area_exclusive"]))
    if data.get("area_supply"):
        safe_set_session_state("comm_ad_area_contract", str(data["area_supply"]))
    elif data.get("area_contract"):
        safe_set_session_state("comm_ad_area_contract", str(data["area_contract"]))
    elif data.get("area_exclusive"):
        safe_set_session_state("comm_ad_area_contract", str(data["area_exclusive"]))

    # 03. 층수
    _fl_clean = str(data.get("floor_info") or "").strip()
    if _fl_clean and _fl_clean not in ["-", "- / -", "-/-"]:
        safe_set_session_state("comm_ad_floor_info", _fl_clean)

    # 13. 건축물 용도 (매물번호 기준 우선, 없으면 건축물대장)
    if data.get("building_use"):
        b_use = str(data["building_use"]).strip()
        if b_use and not b_use.startswith("토지") and b_use not in ["일반상가", "상가"]:
            safe_set_session_state("comm_ad_building_use", b_use)

    # 14. 용도지역 / 용도지구 (토지이용계획원 기준 우선, 없으면 매물번호)
    if data.get("zone_region"):
        safe_set_session_state("comm_ad_zone_region", str(data["zone_region"]).strip())
    if data.get("zone_district"):
        safe_set_session_state("comm_ad_zone_district", str(data["zone_district"]).strip())

    # 15. 주구조 (건축물대장 기준 우선, 없으면 매물번호)
    if data.get("structure"):
        safe_set_session_state("comm_ad_structure", str(data["structure"]).strip())

    # 16. 사용승인일 (건축물대장 기준 우선, 없으면 매물번호)
    if data.get("approval_date") and str(data["approval_date"]).strip() not in ["-", "미상", "확인불가"]:
        safe_set_session_state("comm_ad_approval_date", str(data["approval_date"]).strip())
    elif clean_previous:
        safe_set_session_state("comm_ad_approval_date", "공부상 미기재")

    # 11. 총주차대수 (건축물대장 기준 최우선: 공부상 '총 0대'도 대장 기준으로 정확히 반영, 없으면 매물번호)
    if data.get("parking"):
        _pk_s = str(data["parking"]).strip()
        if data.get("parking_from_register") and _pk_s != "-":
            safe_set_session_state("comm_ad_parking", _pk_s)
        elif _pk_s not in ["-", "0대", "총 0대", "없음"]:
            safe_set_session_state("comm_ad_parking", _pk_s)
        elif clean_previous:
            safe_set_session_state("comm_ad_parking", "공부상 미기재 (주차불가)")
    elif clean_previous:
        safe_set_session_state("comm_ad_parking", "공부상 미기재 (주차불가)")

    # 06. 거래 형태 & 07. 거래 가격 (기본단위: 만원)
    if data.get("trade_type"):
        safe_set_session_state("comm_ad_trade_type", str(data["trade_type"]))
    if data.get("price_text"):
        fmt_p = format_price_manwon(str(data["price_text"]), str(data.get("trade_type", "")))
        safe_set_session_state("comm_ad_price_text", fmt_p)

    # 08. 권리금 유무: 매물번호 기준, 해당 내용 없으면 공란('') (단 공적서류 부분 보강 시에는 기존 입력 권리금 보존)
    if clean_previous or "premium_fee" in data:
        prem_in = str(data.get("premium_fee") or "").strip()
        safe_set_session_state("comm_ad_premium_fee", prem_in)

    # 09. 방향 & 10. 입점가능일
    if data.get("direction"):
        d_val = normalize_direction_kr(str(data["direction"]))
        if "출입구" not in d_val:
            d_val = re.sub(r"\s*\(.*?\)", "", d_val).strip() + " (주된 출입구 기준)"
        safe_set_session_state("comm_ad_direction", d_val)
    if data.get("move_in_date"):
        safe_set_session_state("comm_ad_move_in_date", normalize_move_in_date(str(data["move_in_date"])))

    # 05. 관리비 & 세부내역
    if data.get("maintenance_fee"):
        safe_set_session_state("comm_ad_maintenance_fee", str(data["maintenance_fee"]))
    if data.get("maintenance_detail"):
        safe_set_session_state("comm_ad_maintenance_detail", str(data["maintenance_detail"]))
    elif data.get("maintenance_fee"):
        _, auto_cd = extract_maintenance_fee_and_detail(raw_fee=str(data["maintenance_fee"]), is_commercial=True)
        if auto_cd:
            safe_set_session_state("comm_ad_maintenance_detail", auto_cd)

    if data.get("restroom"):
        safe_set_session_state("comm_ad_restroom", str(data["restroom"]))

    # 12. 현재 업종 및 추천 업종은 항상 공란 유지
    safe_set_session_state("comm_ad_current_use", "")
    safe_set_session_state("comm_ad_recommended_use", "")

    fac_parts = []
    if data.get("facility_info"):
        fac_parts.append(str(data["facility_info"]).strip())
    if data.get("elevator"):
        elev_str = str(data["elevator"]).strip()
        if elev_str and elev_str not in ["없음", "0대", "-"]:
            joined_so_far = ", ".join(fac_parts)
            if "승강기" not in joined_so_far and "엘리베이터" not in joined_so_far:
                fac_parts.append(elev_str)
    if fac_parts:
        safe_set_session_state("comm_ad_facility_info", ", ".join(fac_parts))

    # 2. 상가 썸네일(임차 / 매매) 탭 실시간 연동
    is_sale_mode = "매매" in st.session_state.get("comm_ad_trade_type", "")
    py_val = ""
    try:
        if data.get("area_exclusive"):
            exc_f = float(str(data["area_exclusive"]).replace(",", ""))
            exc_disp = f"{int(exc_f)}" if exc_f.is_integer() else f"{exc_f:.2f}".rstrip("0").rstrip(".")
            py_val = f"전용 {exc_disp}㎡"
    except Exception:
        if data.get("area_exclusive"):
            py_val = f"전용 {data['area_exclusive']}㎡"

    m_tit_raw = data.get("main_title", "")
    loc_full = st.session_state.get("comm_ad_location", "") or data.get("location", "")
    if m_tit_raw and m_tit_raw not in ["상가", "일반상가", "근린상가", "상가건물", "점포", "사무실"]:
        loc_short = m_tit_raw
    elif loc_full:
        dong_m = re.search(r'([가-힣0-9]+(?:동\d*가|동|읍|면|리))\b', loc_full)
        loc_short = dong_m.group(1) if dong_m else (loc_full.split(" ")[-1] if loc_full else "상가")
    else:
        loc_short = "상가"

    prem_val = st.session_state.get("comm_ad_premium_fee", "").strip()

    if not is_sale_mode:
        if loc_short:
            safe_set_session_state("comm_lease_main_title", f"{loc_short} 상가 임차")
            badge_txt = f"{loc_short} 추천 매물 · {prem_val}" if prem_val else f"{loc_short} 추천 매물"
            safe_set_session_state("comm_lease_top_badge", badge_txt)
        price_summary = st.session_state.get("comm_ad_price_text", "")
        if py_val and price_summary:
            safe_set_session_state("comm_lease_spec1", f"{py_val} | {price_summary}")
        elif py_val:
            safe_set_session_state("comm_lease_spec1", py_val)
    else:
        if loc_short:
            safe_set_session_state("comm_sale_top_left", f"{loc_short} 상가 매매")
            safe_set_session_state("comm_sale_main_sub", f"안정적인 {loc_short} 상가 매매")
        price_summary = st.session_state.get("comm_ad_price_text", "")
        if price_summary:
            safe_set_session_state("comm_sale_price_spec", f"매매가 {price_summary} | {st.session_state.get('comm_ad_structure', '철근콘크리트')} | {py_val}")


def apply_house_crawled_or_doc_data(data: dict, clean_previous: bool = True):
    """크롤링 + 공적서류 융합 데이터를 주택 점검표 및 주택 썸네일에 일괄 주입합니다."""
    if not data:
        return
    _invalidate_bundle_cache("house")
    h_no = str(data.get("article_no") or data.get("atclNo") or "").strip()
    if h_no:
        safe_set_session_state("_last_crawled_article_no_house", h_no)
    if data.get("location"):
        dong_loc_h = format_location_dong_only(str(data["location"]))
        if dong_loc_h:
            safe_set_session_state("house_ad_location", dong_loc_h)
    if data.get("area_land"):
        safe_set_session_state("house_ad_area_land", str(data["area_land"]))
    if data.get("area_total") or data.get("area_supply") or data.get("area_exclusive"):
        safe_set_session_state("house_ad_area_gross", str(data.get("area_total") or data.get("area_supply") or data.get("area_exclusive")))
    if data.get("floor_info"):
        safe_set_session_state("house_ad_floor_info", str(data["floor_info"]))
        safe_set_session_state("house_spec1", str(data["floor_info"]))
    if data.get("room_bath"):
        safe_set_session_state("house_ad_room_bath", str(data["room_bath"]))
        safe_set_session_state("house_spec3", str(data["room_bath"]))
    if data.get("maintenance_fee"):
        safe_set_session_state("house_ad_maintenance_fee", str(data["maintenance_fee"]))
    if data.get("trade_type"):
        safe_set_session_state("house_ad_trade_type", str(data["trade_type"]))
        safe_set_session_state("house_trade_type", str(data["trade_type"]))
    if data.get("price_text"):
        fmt_hp = format_price_manwon(str(data["price_text"]), str(data.get("trade_type", "")))
        safe_set_session_state("house_ad_price_text", fmt_hp)
        safe_set_session_state("house_price_text", format_thumb_price(fmt_hp))
    if data.get("direction"):
        d_h = normalize_direction_kr(str(data["direction"]))
        safe_set_session_state("house_ad_direction", d_h)
        safe_set_session_state("house_spec5", d_h)
    if data.get("parking"):
        safe_set_session_state("house_ad_parking", str(data["parking"]))
    if data.get("heating"):
        safe_set_session_state("house_ad_heating", str(data["heating"]))
    if data.get("move_in_date"):
        mv_h = normalize_move_in_date(str(data["move_in_date"]))
        safe_set_session_state("house_ad_move_in_date", mv_h)
        safe_set_session_state("house_spec4", mv_h)
    if data.get("building_use"):
        safe_set_session_state("house_ad_building_use", str(data["building_use"]))
    if data.get("structure"):
        safe_set_session_state("house_ad_structure", str(data["structure"]))
    if data.get("approval_date"):
        safe_set_session_state("house_ad_approval_date", str(data["approval_date"]))
    if data.get("feature_text"):
        safe_set_session_state("house_ad_feature", str(data["feature_text"]))
        safe_set_session_state("house_feature_text", str(data["feature_text"]))
    if data.get("main_title"):
        safe_set_session_state("house_main_title", str(data["main_title"]))


def apply_factory_crawled_or_doc_data(data: dict, clean_previous: bool = True):
    """크롤링 + 공적서류 융합 데이터를 공장/창고 점검표 및 공장 썸네일에 일괄 주입합니다."""
    if not data:
        return
    _invalidate_bundle_cache("factory")
    f_no = str(data.get("article_no") or data.get("atclNo") or "").strip()
    if f_no:
        safe_set_session_state("_last_crawled_article_no_factory", f_no)
    if data.get("location"):
        dong_loc_f = format_location_dong_only(str(data["location"]))
        if dong_loc_f:
            safe_set_session_state("factory_ad_location", dong_loc_f)
    if data.get("area_land"):
        safe_set_session_state("factory_ad_area_land", str(data["area_land"]))
    if data.get("area_total") or data.get("area_supply") or data.get("area_exclusive"):
        safe_set_session_state("factory_ad_area_gross", str(data.get("area_total") or data.get("area_supply") or data.get("area_exclusive")))
    z_reg = str(data.get("zone_region") or "").strip()
    z_dist = str(data.get("zone_district") or "").strip()
    if z_reg or z_dist:
        safe_set_session_state("factory_ad_zoning", f"{z_reg} / {z_dist}".strip(" /"))
    if data.get("building_use"):
        safe_set_session_state("factory_ad_building_use", str(data["building_use"]))
    if data.get("structure"):
        safe_set_session_state("factory_ad_structure", str(data["structure"]))
    if data.get("trade_type"):
        safe_set_session_state("factory_ad_trade_type", str(data["trade_type"]))
        safe_set_session_state("factory_trade_type", str(data["trade_type"]))
    if data.get("price_text"):
        fmt_fp = format_price_manwon(str(data["price_text"]), str(data.get("trade_type", "")))
        safe_set_session_state("factory_ad_price_text", fmt_fp)
        safe_set_session_state("factory_price_text", format_thumb_price(fmt_fp))
    if data.get("maintenance_fee"):
        safe_set_session_state("factory_ad_maintenance_fee", str(data["maintenance_fee"]))
    if data.get("parking"):
        safe_set_session_state("factory_ad_parking", str(data["parking"]))
    if data.get("move_in_date"):
        mv_f = normalize_move_in_date(str(data["move_in_date"]))
        safe_set_session_state("factory_ad_move_in_date", mv_f)
        safe_set_session_state("factory_spec5", mv_f)
    if data.get("approval_date"):
        safe_set_session_state("factory_ad_approval_date", str(data["approval_date"]))
    if data.get("direction"):
        safe_set_session_state("factory_ad_direction", normalize_direction_kr(str(data["direction"])))
    if data.get("main_title"):
        safe_set_session_state("factory_main_title", str(data["main_title"]))

def apply_commercial_proposal_data(data: dict):
    """고객제안서(상가 입지·상권 통합 브리핑) PDF 분석 결과를 상가 썸네일 문구 및 빈 중개대상물 항목에 반영합니다. (사진은 제외)"""
    if not data:
        return
    _invalidate_bundle_cache("comm")

    is_sale = bool(data.get("is_sale", False))
    safe_set_session_state("comm_thumb_mode", "💰 상가 매매 (수익형)" if is_sale else "🔑 상가 임차 (월세)")

    for tk in (
        "comm_lease_top_badge", "comm_lease_cp_top", "comm_lease_main_title",
        "comm_lease_cp_bot", "comm_lease_pin_bubble", "comm_lease_spec1", "comm_lease_spec2",
        "comm_sale_top_left", "comm_sale_top_right", "comm_sale_main_hl",
        "comm_sale_main_sub", "comm_sale_price_spec",
    ):
        if data.get(tk):
            safe_set_session_state(tk, str(data[tk]).strip())

    # 상가 창문전단지 A4 문구도 함께 최신화
    if not is_sale:
        if data.get("comm_lease_main_title"):
            safe_set_session_state("poster_comm_l_title", str(data["comm_lease_main_title"]).strip())
        if data.get("comm_lease_cp_top"):
            safe_set_session_state("poster_comm_l_sub", str(data["comm_lease_cp_top"]).strip())
        if data.get("comm_lease_top_badge"):
            safe_set_session_state("poster_comm_l_feat", str(data["comm_lease_top_badge"]).strip())
        if data.get("comm_lease_spec1"):
            safe_set_session_state("poster_comm_l_price", str(data["comm_lease_spec1"]).strip())
    else:
        if data.get("comm_sale_main_sub"):
            safe_set_session_state("poster_comm_s_title", str(data["comm_sale_main_sub"]).strip())
        if data.get("comm_sale_top_left"):
            safe_set_session_state("poster_comm_s_sub", str(data["comm_sale_top_left"]).strip())
        if data.get("comm_sale_main_hl"):
            safe_set_session_state("poster_comm_s_price", str(data["comm_sale_main_hl"]).strip())

    # 중개대상물표시에서 비어 있거나 기본 예시 그대로인 항목만 안전 보강 (기존 입력값은 덮어쓰지 않음)
    _ad_fill_map = [
        ("location", "comm_ad_location"),
        ("area_exclusive", "comm_ad_area_exclusive"),
        ("area_contract", "comm_ad_area_contract"),
        ("floor_info", "comm_ad_floor_info"),
        ("price_text", "comm_ad_price_text"),
        ("parking", "comm_ad_parking"),
        ("structure", "comm_ad_structure"),
        ("approval_date", "comm_ad_approval_date"),
        ("recommended_use", "comm_ad_recommended_use"),
        ("zone_region", "comm_ad_zone_region"),
        ("zone_district", "comm_ad_zone_district"),
    ]
    for src_k, dst_k in _ad_fill_map:
        new_v = str(data.get(src_k) or "").strip()
        if not new_v:
            continue
        cur_v = str(st.session_state.get(dst_k, "") or "").strip()
        sample_v = str(DEFAULT_COMMERCIAL_SPEC_LEASE.get(src_k, "") or "").strip()
        if not cur_v or cur_v in ("-", "공부상 미기재", "공부상 미기재 (주차불가)") or (sample_v and cur_v == sample_v):
            safe_set_session_state(dst_k, new_v)


# ====================================================
# 🛡️ [위젯 충돌 원천 차단] 지연 상태 큐 최상단 일괄 처리기
# 위젯(Tab 1, Tab 2 등)이 렌더링되기 전 최상단에서 세션 스테이트를 안전하게 업데이트합니다.
# ====================================================
if "_pending_state_action" in st.session_state and st.session_state["_pending_state_action"]:
    pending_act = st.session_state.pop("_pending_state_action")
    act_type = pending_act.get("action")
    if act_type == "apply_apt":
        apply_crawled_or_doc_data(pending_act["data"], clean_previous=pending_act.get("clean_previous", True))
    elif act_type == "apply_comm":
        apply_commercial_crawled_or_doc_data(pending_act["data"], clean_previous=pending_act.get("clean_previous", True))
    elif act_type == "apply_comm_proposal":
        apply_commercial_proposal_data(pending_act["data"])
    elif act_type == "apply_house":
        apply_house_crawled_or_doc_data(pending_act["data"], clean_previous=pending_act.get("clean_previous", True))
    elif act_type == "apply_factory":
        apply_factory_crawled_or_doc_data(pending_act["data"], clean_previous=pending_act.get("clean_previous", True))
    elif act_type == "restore_listing":
        r_data = pending_act.get("data") or {}
        _invalidate_bundle_cache(r_data.get("prop_type", "apt"))
        restore_listing_to_session(pending_act["data"], safe_set_session_state)
        r_no = str(r_data.get("item_no") or "").strip()
        if r_no:
            _sync_item_no_widgets(r_data.get("prop_type", "apt"), r_no)
    elif act_type == "clear_apt":
        clear_property_specs()
    elif act_type == "preset_apt":
        apply_preset(pending_act["preset"])
    elif act_type == "preset_comm":
        apply_comm_preset(pending_act["preset"])

    if pending_act.get("target_tab"):
        st.session_state["target_main_tab"] = pending_act["target_tab"]

    if pending_act.get("success_msg"):
        if "comm" in act_type:
            st.session_state["last_comm_applied_msg"] = pending_act["success_msg"]
        else:
            st.session_state["last_applied_msg"] = pending_act["success_msg"]
    if pending_act.get("error_msg"):
        st.session_state["last_applied_err"] = pending_act["error_msg"]


# -------------------------
# 상단 타이틀 & 모바일 접속 안내
# -------------------------
col_h1, col_h2 = st.columns([1.85, 1.15])
with col_h1:
    st.markdown("""
    <div style="display: flex; align-items: center; gap: 12px; margin-bottom: 5px;">
        <span style="font-size: 32px;">🏢</span>
        <div>
            <h2 style="margin: 0; font-weight: 800; color: #1E2022; font-size: 24px;">부동산 블로그 썸네일 & 네이버광고</h2>
            <p style="margin: 3px 0 0 0; color: #2D3748; font-size: 13.5px; line-height: 1.5;">
                🏢 <b>참좋은공인중개사사무소</b> (대표: 신제환 ☎ 010-9667-4201) &nbsp;|&nbsp; 📍 <b>소재지:</b> 부산광역시 사상구 강선로 9, 1층 &nbsp;|&nbsp; 📜 <b>등록번호:</b> 제 26530-2026-00009 호
            </p>
        </div>
    </div>
    """, unsafe_allow_html=True)
with col_h2:
    c_hb0, c_hb1, c_hb2 = st.columns([1.28, 1.02, 0.9])
    with c_hb0:
        if st.button("🔄 새물건분석(초기화)", key="btn_top_reset_new_property", type="primary", use_container_width=True, help="로그인은 유지하고 기존 매물 내용·사진·첨부파일을 F5 새로고침처럼 깨끗하게 초기화합니다."):
            _keep_sub = st.session_state.get("_chosen_prop_sub") or st.session_state.get("active_ad_sub") or "🏢 아파트"
            for _rk in list(st.session_state.keys()):
                if _rk != "authenticated":
                    try:
                        st.session_state.pop(_rk, None)
                    except Exception:
                        pass
            st.session_state["authenticated"] = True
            st.session_state["_override_main_tab"] = "📋 중개대상물표시"
            st.session_state["_override_ad_sub"] = _keep_sub
            _reset_msg = "🔄 새 물건 분석을 위해 모든 입력값·사진·서류가 깨끗하게 초기화되었습니다!"
            if "상가" in _keep_sub:
                st.session_state["last_comm_applied_msg"] = _reset_msg
            else:
                st.session_state["last_applied_msg"] = _reset_msg
            st.rerun()
    with c_hb1:
        if st.button("📁 매물보관함", use_container_width=True, help="저장된 매물 목록을 조회하고 1초 만에 불러옵니다."):
            st.session_state["_override_main_tab"] = "📁 매물보관함"
            st.session_state["_restore_tab_target"] = {"main": "매물보관함", "sub": ""}
            st.rerun()
    with c_hb2:
        if st.button("🔒 로그아웃", use_container_width=True):
            st.session_state.authenticated = False
            st.rerun()

# ----------------------------------------------------
# ⚡ 스마트 자동완성 콘솔 헬퍼 함수 (중개대상물 표시 탭 전용)
# 요구사항 2번: 썸네일에서는 이 마스터 콘솔 안내문구가 나오지 않습니다.
# 요구사항 3번: [새 매물 빈 양식 초기화], [사상 중흥 예시], [센텀 오피스텔 예시] 3개 버튼은 완전 삭제되었습니다.
# ----------------------------------------------------
def render_smart_autocomplete_console(target_prop_type="apt"):
    """네이버 복사 텍스트 / 건축물대장 스크립트·PDF / 매물번호 크롤링 1초 자동완성 콘솔"""
    with st.expander("⚡ [원클릭 1초 스마트 자동완성 콘솔] 네이버 복사 텍스트 / 건축물대장 스크립트 / 매물번호 입력", expanded=False):
        st.markdown("""
        <div style="font-size:13.5px; color:#1A365D; background:#F0F7FF; border:1.5px solid #90CDF4; padding:10px 14px; border-radius:8px; margin-bottom:10px;">
            🚀 <b>네이버 매물 화면 복사 텍스트</b>나 <b>건축물대장 텍스트(스크립트)·PDF</b>를 넣으시면 
            점검항목과 썸네일 데이터가 즉시 0.1초 만에 자동 완성됩니다!
        </div>
        """, unsafe_allow_html=True)

        top_tab_num, top_tab_clip, top_tab_script, top_tab_save = st.tabs([
            "🔍 네이버 매물번호 / URL 크롤링",
            "📋 네이버 화면 복사 텍스트 붙여넣기 (가장 확실 & 추천)",
            "📄 건축물대장 텍스트(스크립트) & PDF 업로드",
            "💾 현재 매물 보관함에 즉시 저장"
        ])

        with top_tab_num:
            c_top_n1, c_top_n2 = st.columns([2.5, 1])
            with c_top_n1:
                top_article_val = st.text_input(
                    "네이버 매물 번호 또는 URL",
                    placeholder="예: 2428591234 또는 URL",
                    key="top_input_article_no"
                )
            with c_top_n2:
                st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
                top_btn_crawl = st.button("🚀 실시간 크롤링 시도", type="primary", use_container_width=True, key="top_btn_crawl_run")

            top_crawl_bldg_doc = st.file_uploader(
                "📄 [선택] 건축물대장(표제부/전유부) PDF 함께 올리기 (대장 기준 최우선 반영)",
                type=["pdf"],
                accept_multiple_files=True,
                help="매물번호와 건축물대장 PDF를 함께 올리시면, 가격/방향 등은 네이버에서 가져오고 소재지/면적/층수/주차/세대수/준공일 등 법적 필수 항목은 건축물대장 기준으로 100% 최우선 반영됩니다.",
                key="top_crawl_with_bldg_doc_pdf"
            )

            if top_btn_crawl:
                if top_article_val.strip():
                    with st.spinner("네이버 부동산 매물 정보 실시간 조회 중..."):
                        is_ok, msg, c_data = crawl_naver_article(top_article_val.strip())
                        if is_ok:
                            applied_data = c_data
                            extra_note = ""
                            if top_crawl_bldg_doc:
                                with st.spinner("함께 업로드된 건축물대장 PDF 분석 및 대장 최우선 병합 중..."):
                                    try:
                                        if len(top_crawl_bldg_doc) == 1:
                                            _, doc_res, _ = parse_official_document(top_crawl_bldg_doc[0], top_crawl_bldg_doc[0].name)
                                        else:
                                            t_data, e_data, o_data = {}, {}, {}
                                            for uf in top_crawl_bldg_doc:
                                                p_t, p_r, _ = parse_official_document(uf, uf.name)
                                                if "전유부" in p_t: e_data.update(p_r)
                                                elif "표제부" in p_t: t_data.update(p_r)
                                                else: o_data.update(p_r)
                                            if t_data and e_data:
                                                doc_res = merge_building_registers(t_data, e_data)
                                            else:
                                                doc_res = {**t_data, **e_data, **o_data}
                                        if doc_res:
                                            applied_data = merge_crawled_and_document_data(c_data, doc_res)
                                            extra_note = " 🏛️ [건축물대장 최우선 반영 완료: 법적 항목 100% 대장 기준]"
                                    except Exception as doc_err:
                                        extra_note = f" (※ 건축물대장 분석 알림: {doc_err})"

                            action_key = f"apply_{target_prop_type}"
                            queue_state_update(action_key, data=applied_data, clean_previous=True, success_msg=f"🎉 {msg}{extra_note} 즉시 자동 반영되었습니다.")
                        else:
                            st.error(f"⚠️ {msg}")
                else:
                    st.warning("매물 번호 또는 링크 URL을 입력해주세요.")

        with top_tab_clip:
            top_clip_text = st.text_area(
                "네이버 매물 상세 복사 텍스트",
                height=110,
                placeholder="예:\n사상 중흥S-클래스 105동 매매 6억 2,000만원\n아파트 공급 111.42㎡ / 전용 79.85㎡, 25/36층, 남동향\n관리비 18만원...",
                key="top_input_naver_clip"
            )
            if st.button("⚡ 붙여넣은 텍스트 0.1초 분석 & 점검표 즉시 자동완성", type="primary", use_container_width=True, key="top_btn_parse_clip"):
                if top_clip_text.strip():
                    parsed_c = parse_naver_clipboard_text(top_clip_text)
                    if parsed_c:
                        queue_state_update("apply_apt", data=parsed_c, clean_previous=True, success_msg=f"🎉 매물 [{parsed_c.get('main_title', '매물')}] 분석 완료! 점검항목과 썸네일에 즉시 자동 반영되었습니다.")
                    else:
                        st.warning("붙여넣은 텍스트에서 매물 정보를 식별하지 못했습니다. 내용을 확인해주세요.")
                else:
                    st.warning("네이버 매물 텍스트를 먼저 붙여넣어 주세요.")

        with top_tab_script:
            top_doc_tab1, top_doc_tab2 = st.tabs([
                "📋 대장 텍스트 통째로 붙여넣기 (정부24/세움터)",
                "📁 대장 PDF 파일 업로드"
            ])
            with top_doc_tab1:
                top_script_text = st.text_area(
                    "건축물대장 열람 복사 텍스트 (스크립트)",
                    height=120,
                    placeholder="대지위치: 부산시 사상구 덕포동 795\n건축물명칭: 사상 중흥S-클래스 제105동 제2501호\n층별: 25층\n전유부분 면적: 79.85㎡...",
                    key="top_input_script_doc"
                )
                if st.button("🔍 붙여넣은 대장 스크립트 분석 & 즉시 적용", type="primary", use_container_width=True, key="top_btn_parse_script"):
                    if top_script_text.strip():
                        doc_lbl, parsed_doc = parse_raw_script_document(top_script_text)
                        if parsed_doc:
                            queue_state_update("apply_apt", data=parsed_doc, clean_previous=True, success_msg=f"🎉 [{doc_lbl}] 분석 완료! 점검표와 썸네일에 즉시 반영되었습니다.")
                        else:
                            st.warning("대장 텍스트에서 건축물 정보를 식별하지 못했습니다.")
                    else:
                        st.warning("대장 텍스트를 먼저 붙여넣어 주세요.")

            with top_doc_tab2:
                top_uploaded_pdfs = st.file_uploader(
                    "건축물대장 PDF 파일 (복수 선택 지원 - 표제부+전유부 자동 병합)",
                    type=["pdf"],
                    accept_multiple_files=True,
                    key="top_pdf_uploader_key"
                )
                if top_uploaded_pdfs:
                    if st.button("🚀 업로드된 PDF 정밀 분석 & 즉시 적용", type="primary", use_container_width=True, key="top_btn_parse_pdf"):
                        try:
                            if len(top_uploaded_pdfs) == 1:
                                p_t, p_res, _ = parse_official_document(top_uploaded_pdfs[0], top_uploaded_pdfs[0].name)
                                if p_res:
                                    queue_state_update("apply_apt", data=p_res, clean_previous=True, success_msg=f"🎉 [{p_t}] 분석 완료! 즉시 반영되었습니다.")
                                else:
                                    st.error("⚠️ PDF 파일에서 텍스트를 추출하지 못했습니다. 정부24/세움터 보안(DRM) 문서인 경우 첫 번째 탭 [📋 대장 텍스트 통째로 붙여넣기]에 열람 화면 텍스트를 복사(Ctrl+C)하여 넣어주세요!")
                            else:
                                title_data = {}
                                exclusive_data = {}
                                other_data = {}
                                for f in top_uploaded_pdfs:
                                    p_t, p_r, _ = parse_official_document(f, f.name)
                                    if "표제부" in p_t:
                                        title_data.update(p_r)
                                    elif "전유부" in p_t:
                                        exclusive_data.update(p_r)
                                    else:
                                        other_data.update(p_r)
                                if title_data and exclusive_data:
                                    merged = merge_building_registers(title_data, exclusive_data)
                                    queue_state_update("apply_apt", data=merged, clean_previous=True, success_msg="🎉 [집합건축물대장 표제부+전유부 통합] 분석 완료! 즉시 반영되었습니다.")
                                elif title_data:
                                    queue_state_update("apply_apt", data=title_data, clean_previous=True, success_msg="🎉 [집합건축물대장 표제부] 분석 완료! 즉시 반영되었습니다.")
                                elif exclusive_data:
                                    queue_state_update("apply_apt", data=exclusive_data, clean_previous=True, success_msg="🎉 [집합건축물대장 전유부] 분석 완료! 즉시 반영되었습니다.")
                                elif other_data:
                                    queue_state_update("apply_apt", data=other_data, clean_previous=True, success_msg="🎉 공적서류 분석 완료! 즉시 반영되었습니다.")
                                else:
                                    st.error("⚠️ 업로드된 PDF 파일들에서 텍스트를 추출하지 못했습니다. 정부24/세움터 보안(DRM) 문서인 경우 첫 번째 탭 [📋 대장 텍스트 통째로 붙여넣기]에 열람 화면 텍스트를 복사(Ctrl+C)하여 넣어주세요!")
                        except Exception as e:
                            st.error(f"PDF 분석 오류: {e}")

        with top_tab_save:
            from storage_manager import generate_listing_filename, PROP_TYPE_LABELS
            c_qs1, c_qs2, c_qs3 = st.columns([1, 1.4, 1.4])
            p_label = PROP_TYPE_LABELS.get(target_prop_type, target_prop_type)
            with c_qs1:
                st.markdown(f"<div style='margin-top:28px;'>🏢 <b>종류:</b> <span style='color:#ED8936; font-weight:700;'>{p_label}</span></div>", unsafe_allow_html=True)
            with c_qs2:
                if target_prop_type == "apt":
                    q_def_no = str(st.session_state.get("item_no") or st.session_state.get("poster_apt_item_no") or "001")
                else:
                    q_def_no = str(st.session_state.get(f"{target_prop_type}_item_no") or st.session_state.get(f"poster_{target_prop_type}_item_no") or st.session_state.get("item_no") or "001")
                q_sync_sig = (target_prop_type, q_def_no)
                if st.session_state.get("_last_quick_save_no_sig") != q_sync_sig:
                    st.session_state["quick_save_item_no"] = q_def_no
                    st.session_state["_last_quick_save_no_sig"] = q_sync_sig
                q_item_no = st.text_input("보관할 매물번호 (또는 관리번호)", value=q_def_no, key="quick_save_item_no", placeholder="예: 2664012103")
            with c_qs3:
                q_memo = st.text_input("간단 메모 (선택)", key="quick_save_memo", placeholder="예: 급매, 소유자 입주협의")
            
            p_fn = generate_listing_filename(q_item_no, target_prop_type)
            st.markdown(f"""
            <div style="background:#F7FAFC; border:1px solid #E2E8F0; padding:8px 12px; border-radius:6px; margin: 6px 0 12px 0;">
                🏷️ <b>저장 파일명:</b> <code style="color:#2B6CB0; font-weight:700;">{p_fn}</code> 
                <span style="font-size:12px; color:#718096;">(썸네일 + 창문부착용 포스터 + 중개대상물 정보가 함께 저장됩니다)</span>
            </div>
            """, unsafe_allow_html=True)
            if st.button("💾 이 매물 지금 보관함에 즉시 저장하기", type="primary", use_container_width=True, key="btn_quick_save_submit"):
                t_d, p_d, a_d, a_no = collect_current_session_data(target_prop_type, st.session_state)
                f_no = q_item_no.strip() if q_item_no.strip() else a_no
                s_ok, s_msg, s_fn = save_listing_record(
                    item_no=f_no,
                    prop_type=target_prop_type,
                    thumbnail_data=t_d,
                    poster_data=p_d,
                    ad_spec_data=a_d,
                    status="진행중",
                    memo=q_memo.strip()
                )
                if s_ok:
                    st.toast(f"🎉 {s_msg}", icon="💾")
                    st.success(f"🎉 {s_msg} (상단 '📁 매물보관함'에서 언제든 1초 만에 불러올 수 있습니다!)")
                else:
                    st.error(f"⚠️ {s_msg}")

# ----------------------------------------------------
# 🌟 요구사항 4번: 최상위 2대 메인 탭 (■ "썸네일" / ■ "중개대상물표시")
# ----------------------------------------------------
if st.session_state.get("last_applied_msg"):
    st.success(st.session_state["last_applied_msg"])

# ----------------------------------------------------
# 🏡 주택 점검표 기본값 세션 초기화
# ----------------------------------------------------
if "house_ad_location" not in st.session_state: st.session_state.house_ad_location = "부산광역시 사상구 덕포동"
if "house_ad_area_land" not in st.session_state: st.session_state.house_ad_area_land = "192.0"
if "house_ad_area_gross" not in st.session_state: st.session_state.house_ad_area_gross = "145.2"
if "house_ad_floor_info" not in st.session_state: st.session_state.house_ad_floor_info = "지상 2층 / 지하 0층"
if "house_ad_room_bath" not in st.session_state: st.session_state.house_ad_room_bath = "방 4 / 욕실 2개"
if "house_ad_maintenance_fee" not in st.session_state: st.session_state.house_ad_maintenance_fee = "자체관리 (수도/전기/가스 실사용량 별도)"
if "house_ad_trade_type" not in st.session_state: st.session_state.house_ad_trade_type = "매매"
if "house_ad_price_text" not in st.session_state: st.session_state.house_ad_price_text = "3억 8,000만 원"
if "house_ad_direction" not in st.session_state: st.session_state.house_ad_direction = "남향 (거실 기준)"
if "house_ad_parking" not in st.session_state: st.session_state.house_ad_parking = "총 1대 가능 (마당/자주식)"
if "house_ad_heating" not in st.session_state: st.session_state.house_ad_heating = "개별난방 / 도시가스"
if "house_ad_move_in_date" not in st.session_state: st.session_state.house_ad_move_in_date = "즉시입주"
if "house_ad_building_use" not in st.session_state: st.session_state.house_ad_building_use = "단독주택"
if "house_ad_structure" not in st.session_state: st.session_state.house_ad_structure = "벽돌구조 / 연와조"
if "house_ad_approval_date" not in st.session_state: st.session_state.house_ad_approval_date = "1998년 05월 12일"
if "house_ad_feature" not in st.session_state: st.session_state.house_ad_feature = "마당 넓음 · 올리모델링 완료"
if "house_ad_include_office" not in st.session_state: st.session_state.house_ad_include_office = False
if "house_ad_as_name" not in st.session_state: st.session_state.house_ad_as_name = ""
if "house_ad_as_phone" not in st.session_state: st.session_state.house_ad_as_phone = ""

# ----------------------------------------------------
# 🏭 공장 점검표 기본값 세션 초기화
# ----------------------------------------------------
if "factory_ad_location" not in st.session_state: st.session_state.factory_ad_location = "부산광역시 사상구 삼락동 사상공단"
if "factory_ad_area_land" not in st.session_state: st.session_state.factory_ad_area_land = "826.5"
if "factory_ad_area_gross" not in st.session_state: st.session_state.factory_ad_area_gross = "550.0"
if "factory_ad_zoning" not in st.session_state: st.session_state.factory_ad_zoning = "일반공업지역 / 공장용지"
if "factory_ad_building_use" not in st.session_state: st.session_state.factory_ad_building_use = "공장 (제조업소)"
if "factory_ad_height" not in st.session_state: st.session_state.factory_ad_height = "처마 8.5m / 최고 9.5m"
if "factory_ad_hoist" not in st.session_state: st.session_state.factory_ad_hoist = "5톤 1기 완비"
if "factory_ad_power" not in st.session_state: st.session_state.factory_ad_power = "150kW 수전설비"
if "factory_ad_road" not in st.session_state: st.session_state.factory_ad_road = "8m 포장도로 (츄레라/트레일러 진입 원활)"
if "factory_ad_trade_type" not in st.session_state: st.session_state.factory_ad_trade_type = "매매"
if "factory_ad_price_text" not in st.session_state: st.session_state.factory_ad_price_text = "18억 5,000만 원"
if "factory_ad_maintenance_fee" not in st.session_state: st.session_state.factory_ad_maintenance_fee = "자체관리"
if "factory_ad_parking" not in st.session_state: st.session_state.factory_ad_parking = "옥외 마당 5대 이상"
if "factory_ad_move_in_date" not in st.session_state: st.session_state.factory_ad_move_in_date = "즉시입주"
if "factory_ad_approval_date" not in st.session_state: st.session_state.factory_ad_approval_date = "2015년 10월 20일"
if "factory_ad_direction" not in st.session_state: st.session_state.factory_ad_direction = "남향 (주출입구 기준)"
if "factory_ad_include_office" not in st.session_state: st.session_state.factory_ad_include_office = False
if "factory_ad_as_name" not in st.session_state: st.session_state.factory_ad_as_name = ""
if "factory_ad_as_phone" not in st.session_state: st.session_state.factory_ad_as_phone = ""


# ====================================================
# [ 탭 1-1 ] 아파트 썸네일 생성기
# ====================================================
def render_tab_apt_thumb():

    col_t_left, col_t_right = st.columns([1.25, 0.75])
    
    with col_t_left:
        # 빠른 추천 프리셋
        col_apr1, col_apr2, col_apr3 = st.columns([1, 1, 1])
        with col_apr1:
            if st.button("⚡ 사상 중흥S-클래스 (기본 예시)", use_container_width=True, key="btn_preset_apt_living"):
                apply_preset("living")
                st.session_state["saved_apt_uploaded_bg"] = None
                st.session_state["apt_thumb_design_selector"] = "💎 프리미엄 웨이브 블루 (아파트 추천)"
                st.session_state["apt_thumb_layout_selector"] = "상하 파노라마형 (전경 극대화)"
                st.rerun()
        with col_apr2:
            if st.button("⚡ 센텀스퀘어 오피스텔 예시", use_container_width=True, key="btn_preset_apt_op"):
                apply_preset("op")
                st.session_state["saved_apt_uploaded_bg"] = None
                st.session_state["apt_thumb_design_selector"] = "🌊 모던 사파이어 블루 (신축·세련)"
                st.rerun()
        with col_apr3:
            st.caption("👈 버튼을 누르면 추천 예시가 즉시 채워집니다.")

        # 요구사항 1번: 레이아웃 모드를 우측으로 이동하고 좌측에 디자인 모드 배치 (영구 저장 지원)
        selected_design, layout_mode, photo_width_ratio = render_design_and_layout_controls("apt_thumb", default_design_name="💎 프리미엄 웨이브 블루 (아파트 추천)")

        # 사진 업로드
        uploaded_bg = st.file_uploader(
            "📸 현장 사진 업로드 (스마트폰 촬영 사진 즉시 지원)",
            type=["jpg", "jpeg", "png", "webp"],
            key="thumb_file_uploader"
        )
        if uploaded_bg:
            st.session_state["saved_apt_uploaded_bg"] = uploaded_bg
            try:
                uploaded_bg.seek(0)
                st.session_state["saved_apt_uploaded_bg_bytes"] = uploaded_bg.getvalue()
                uploaded_bg.seek(0)
            except Exception:
                pass
        else:
            uploaded_bg = st.session_state.get("saved_apt_uploaded_bg_bytes") or st.session_state.get("saved_apt_uploaded_bg")

        with st.expander("🔍 사진 위치 / 확대 미세 조정", expanded=False):
            c_z1, c_z2, c_z3 = st.columns(3)
            with c_z1:
                bg_zoom = st.slider("사진 확대/축소", 0.6, 2.0, 1.0, 0.05)
            with c_z2:
                bg_offset_x = st.slider("사진 좌우 이동 (px)", -450, 450, 0, 10)
            with c_z3:
                bg_offset_y = st.slider("사진 상하 이동 (px)", -450, 450, 0, 10)

        # 썸네일 렌더링
        spec_lines = [
            st.session_state.spec_line1,
            st.session_state.spec_line2,
            st.session_state.spec_line3,
            st.session_state.spec_line4,
            st.session_state.spec_line5
        ]
        
        with st.spinner("고화질 썸네일 렌더링 중..."):
            thumbnail_img = render_thumbnail(
                bg_image=uploaded_bg,
                item_no=st.session_state.item_no,
                main_title=st.session_state.main_title,
                sub_title=st.session_state.sub_title,
                feature_text=st.session_state.feature_text,
                trade_type=st.session_state.thumb_trade_type,
                price_text=st.session_state.thumb_price_text,
                spec_lines=spec_lines,
                layout_mode=layout_mode,
                photo_width_ratio=photo_width_ratio,
                bg_offset_x=bg_offset_x,
                bg_offset_y=bg_offset_y,
                bg_zoom=bg_zoom,
                show_footer=st.session_state.thumb_show_footer,
                footer_text=st.session_state.thumb_footer_text,
                primary_color=selected_design["primary_color"],
                accent_color=selected_design["accent_color"],
                card_bg=selected_design["card_bg"],
                overlay_image=selected_design.get("overlay_image_path"),
                design_id=selected_design.get("id", ""),
                deal_done=st.session_state.get("apt_deal_done", False),
                deal_color=st.session_state.get("apt_deal_color", "#FF0101")
            )

        st.session_state["saved_apt_thumb_img"] = thumbnail_img
        st.image(thumbnail_img, caption="블로그 썸네일 실시간 완성 미리보기 (1080 x 1080 px)", use_container_width=True)

    with col_t_right:
        st.markdown("### 🛠️ 썸네일 텍스트 수정")
        st.text_input("🏷️ 물건 번호", key="item_no")
        st.text_input("🏢 메인 타이틀 (아파트명)", key="main_title")
        st.text_input("📍 서브 타이틀 (동/단지명)", key="sub_title")
        st.text_input("✨ 매물 핵심 특징", key="feature_text", placeholder="직접 입력하세요 (예: 1572세대 대단지 아파트)")
        
        c_tr1, c_tr2 = st.columns([1, 1.3])
        with c_tr1:
            trade_opts = ["매매", "전세", "월세", "분양", "급매"]
            if st.session_state.thumb_trade_type not in trade_opts:
                trade_opts.append(st.session_state.thumb_trade_type)
            st.selectbox("거래 형태", trade_opts, key="thumb_trade_type")
        with c_tr2:
            st.text_input("금액 (예: 6억2천)", key="thumb_price_text")

        st.markdown("#### 📋 5대 스펙 텍스트")
        st.text_input("1행: 해당동 / 층수", key="spec_line1")
        st.text_input("2행: 공급/전용면적", key="spec_line2")
        st.text_input("3행: 방/욕실 수", key="spec_line3")
        st.text_input("4행: 입주시기", key="spec_line4")
        st.text_input("5행: 방향 및 특징", key="spec_line5")

        st.markdown("#### 🚩 매물 상태 (거래완료 표시)")
        render_deal_done_controller("apt")

        st.markdown("#### 🏢 하단 띠지 (중개사무소 정보)")
        st.checkbox(
            "하단 띠지 표시 (체크 해제 시 전체 사진 영역 확장)",
            key="thumb_show_footer",
            help="소공 또는 타 중개사 협업 시 띠지 없이 매물 사진만 1080px 꽉 차게 내보낼 수 있습니다."
        )
        if st.session_state.thumb_show_footer:
            st.text_input(
                "띠지 문구 (소공/직원 커스텀 문구 가능)",
                key="thumb_footer_text",
                placeholder="미입력 시: 참좋은공인중개사사무소 (대표 신제환) ☎ 010-9667-4201"
            )
            c_f_tel1, c_f_tel2 = st.columns(2)
            with c_f_tel1:
                st.text_input(
                    "사무실 연락처 (창문 전단지용)",
                    key="office_tel_input",
                    value=st.session_state.get("office_tel_input", "010-9667-4201"),
                    help="창문 포스터 하단 띠지에 '사무실 연락처 : [번호]' 로 표시됩니다."
                )
            with c_f_tel2:
                st.text_input(
                    "📱 담당자 연락처 (창문 전단지용)",
                    key="assistant_phone_input",
                    value=st.session_state.get("assistant_phone_input", ""),
                    placeholder="예: 010-9667-4201",
                    help="연락처를 넣으시면 창문 전단지에 '담당자 : 연락처' 강조 배지가 들어갑니다."
                )

        # 1. 썸네일 이미지 다운로드 바이트 (고화질 JPG)
        img_bytes = _encode_image_to_jpg_bytes(thumbnail_img, quality=95)

        clean_title = re.sub(r'[^\w\s-]', '', (st.session_state.main_title or "매물")).strip().replace(" ", "_")
        clean_price = re.sub(r'[^\w\s-]', '', (st.session_state.thumb_price_text or "")).strip().replace(" ", "")
        download_filename = f"부동산썸네일_{clean_title}_{st.session_state.thumb_trade_type}_{clean_price}.jpg"

        st.session_state["_bundle_thumb_bytes_apt"] = (img_bytes, download_filename)

        st.markdown("<hr style='margin: 15px 0 12px 0;'/>", unsafe_allow_html=True)
        st.markdown("### 📥 썸네일 파일 저장")

        render_pc_save_button(
            file_bytes=img_bytes,
            filename=download_filename,
            label="💾 1080x1080 썸네일 저장 (.jpg)",
            uid_key="apt_thumb_down",
            bg_color="#FF4B4B",
            text_color="#FFFFFF"
        )

        render_quick_save_bar(prop_type="apt", key_prefix="apt_thumb_bottom")

        st.info("💡 아파트 썸네일을 만드셨다면, 상단의 **'🖨️ 창문부착용A4'** 또는 **'📋 중개대상물표시'** 탭을 클릭하여 포스터 출력과 네이버 광고 서식을 바로 확인하세요!")


# ====================================================
# [ 탭 2 ] 상가 썸네일 생성기 (임차 & 매매 2대 모드)
# ====================================================


# ====================================================
# [ 탭 1-2 ] 주택 썸네일 생성기 (단독·다가구·전원주택)
# ====================================================
def render_tab_house_thumb():
    col_t_left, col_t_right = st.columns([1.25, 0.75])
    
    with col_t_left:
        # 빠른 추천 프리셋
        col_hpr1, col_hpr2, col_hpr3 = st.columns([1, 1, 1])
        with col_hpr1:
            if st.button("⚡ 덕포동 마당 단독주택 (매매)", use_container_width=True, key="btn_preset_house_1"):
                st.session_state.house_item_no = ""
                st.session_state.house_main_title = "사상 덕포동 단독주택"
                st.session_state.house_sub_title = "햇살 가득 남향 코너 마당"
                st.session_state.house_feature_text = "대지 192㎡ · 올리모델링 완료"
                st.session_state.house_trade_type = "매매"
                st.session_state.house_price_text = "3억 8천"
                st.session_state.house_spec1 = "지상 2층 / 단독주택"
                st.session_state.house_spec2 = "대지 192㎡ / 연면적 145㎡"
                st.session_state.house_spec3 = "방 4개 / 욕실 2개 (마당有)"
                st.session_state.house_spec4 = "즉시입주"
                st.session_state.house_spec5 = "정남향 / 주차 1대 가능"
                # 점검표도 동기화
                st.session_state.house_ad_location = "부산광역시 사상구 덕포동"
                st.session_state.house_ad_price_text = "3억 8,000만 원"
                st.session_state.house_ad_trade_type = "매매"
                st.session_state.house_ad_area_land = "192.0"
                st.session_state.house_ad_area_gross = "145.2"
                st.session_state.house_ad_floor_info = "지상 2층 / 지하 0층"
                st.session_state.house_ad_room_bath = "방 4 / 욕실 2개"
                st.session_state.house_ad_direction = "남향 (거실 기준)"
                st.session_state.house_ad_parking = "총 1대 (마당/자주식)"
                st.session_state.house_ad_move_in_date = "즉시입주"
                st.rerun()
        with col_hpr2:
            if st.button("⚡ 모라동 올리모델링 주택 (매매)", use_container_width=True, key="btn_preset_house_2"):
                st.session_state.house_item_no = ""
                st.session_state.house_main_title = "사상 모라동 리모델링 주택"
                st.session_state.house_sub_title = "역세권 도보 5분 생활권"
                st.session_state.house_feature_text = "샤시·배관 올교체 첫입주"
                st.session_state.house_trade_type = "매매"
                st.session_state.house_price_text = "2억 9천"
                st.session_state.house_spec1 = "지상 2층 단독주택"
                st.session_state.house_spec2 = "대지 132㎡ / 연면적 98㎡"
                st.session_state.house_spec3 = "방 3개 / 욕실 2개"
                st.session_state.house_spec4 = "즉시입주"
                st.session_state.house_spec5 = "남동향 / 일조권 우수"
                # 점검표도 동기화
                st.session_state.house_ad_location = "부산광역시 사상구 모라동"
                st.session_state.house_ad_price_text = "2억 9,000만 원"
                st.session_state.house_ad_trade_type = "매매"
                st.session_state.house_ad_area_land = "132.0"
                st.session_state.house_ad_area_gross = "98.5"
                st.session_state.house_ad_floor_info = "지상 2층 / 지하 0층"
                st.session_state.house_ad_room_bath = "방 3 / 욕실 2개"
                st.session_state.house_ad_direction = "남동향 (거실 기준)"
                st.session_state.house_ad_parking = "인근 거주자 우선 주차"
                st.session_state.house_ad_move_in_date = "즉시입주"
                st.rerun()
        with col_hpr3:
            st.caption("👈 버튼을 누르면 추천 주택 예시가 즉시 채워집니다.")

        # 요구사항 1번: 디자인모드 및 레이아웃 모드
        selected_design, layout_mode, photo_width_ratio = render_design_and_layout_controls("house_thumb", default_design_name="🌲 클린 에메랄드 그린 (공장·토지)")

        # 사진 업로드
        uploaded_house_bg = st.file_uploader(
            "📸 주택 현장 실물/외관 사진 업로드 (스마트폰 촬영 사진 즉시 지원)",
            type=["jpg", "jpeg", "png", "webp"],
            key="house_thumb_uploader"
        )
        if uploaded_house_bg:
            st.session_state["saved_house_uploaded_bg"] = uploaded_house_bg
            try:
                uploaded_house_bg.seek(0)
                st.session_state["saved_house_uploaded_bg_bytes"] = uploaded_house_bg.getvalue()
                uploaded_house_bg.seek(0)
            except Exception:
                pass
        else:
            uploaded_house_bg = st.session_state.get("saved_house_uploaded_bg_bytes") or st.session_state.get("saved_house_uploaded_bg")

        with st.expander("🔍 사진 위치 / 확대 미세 조정", expanded=False):
            h_z1, h_z2, h_z3 = st.columns(3)
            with h_z1:
                house_bg_zoom = st.slider("사진 확대/축소", 0.6, 2.0, 1.0, 0.05, key="house_bg_zoom")
            with h_z2:
                house_bg_ox = st.slider("사진 좌우 이동 (px)", -450, 450, 0, 10, key="house_bg_ox")
            with h_z3:
                house_bg_oy = st.slider("사진 상하 이동 (px)", -450, 450, 0, 10, key="house_bg_oy")

        # 썸네일 렌더링
        house_specs = [
            st.session_state.house_spec1,
            st.session_state.house_spec2,
            st.session_state.house_spec3,
            st.session_state.house_spec4,
            st.session_state.house_spec5
        ]

        with st.spinner("고화질 주택 썸네일 렌더링 중..."):
            house_thumb_img = render_thumbnail(
                bg_image=uploaded_house_bg,
                item_no=st.session_state.house_item_no,
                main_title=st.session_state.house_main_title,
                sub_title=st.session_state.house_sub_title,
                feature_text=st.session_state.house_feature_text,
                trade_type=st.session_state.house_trade_type,
                price_text=st.session_state.house_price_text,
                spec_lines=house_specs,
                layout_mode=layout_mode,
                photo_width_ratio=photo_width_ratio,
                bg_offset_x=house_bg_ox,
                bg_offset_y=house_bg_oy,
                bg_zoom=house_bg_zoom,
                show_footer=st.session_state.house_show_footer,
                footer_text=st.session_state.house_footer_text,
                primary_color=selected_design["primary_color"],
                accent_color=selected_design["accent_color"],
                card_bg=selected_design["card_bg"],
                overlay_image=selected_design.get("overlay_image_path"),
                design_id=selected_design.get("id", ""),
                deal_done=st.session_state.get("house_deal_done", False),
                deal_color=st.session_state.get("house_deal_color", "#FF0101")
            )

        st.image(house_thumb_img, caption="주택 블로그 썸네일 실시간 미리보기 (1080 x 1080 px)", use_container_width=True)

    with col_t_right:
        st.markdown("### 🛠️ 주택 썸네일 텍스트 수정")
        st.text_input("🏷️ 물건 번호", key="house_item_no")
        st.text_input("🏡 메인 타이틀 (주택명)", key="house_main_title")
        st.text_input("📍 서브 타이틀 (동/지역명)", key="house_sub_title")
        st.text_input("✨ 매물 핵심 특징", key="house_feature_text", placeholder="직접 입력하세요 (예: 대지 148㎡ · 올리모델링 첫입주)")

        c_ht1, c_ht2 = st.columns([1, 1.3])
        with c_ht1:
            h_trade_opts = ["매매", "전세", "월세", "급매"]
            if st.session_state.house_trade_type not in h_trade_opts:
                h_trade_opts.append(st.session_state.house_trade_type)
            st.selectbox("거래 형태", h_trade_opts, key="house_trade_type")
        with c_ht2:
            st.text_input("금액 (예: 3억 8천)", key="house_price_text")

        st.markdown("#### 📋 5대 스펙 텍스트")
        st.text_input("1행: 층수 / 구조", key="house_spec1")
        st.text_input("2행: 대지 / 연면적", key="house_spec2")
        st.text_input("3행: 방/욕실 수 (마당 등)", key="house_spec3")
        st.text_input("4행: 입주시기", key="house_spec4")
        st.text_input("5행: 방향 및 주차", key="house_spec5")

        st.markdown("#### 🚩 매물 상태 (거래완료 표시)")
        render_deal_done_controller("house")

        st.markdown("#### 🏢 하단 띠지 (중개사무소 정보)")
        st.checkbox("하단 띠지 표시 (체크 해제 시 전체 사진 영역 확장)", key="house_show_footer")
        if st.session_state.house_show_footer:
            st.text_input("띠지 문구 (소공/직원 커스텀 가능)", key="house_footer_text", placeholder="미입력 시: 참좋은공인중개사사무소 (대표 신제환) ☎ 010-9667-4201")
            c_hf1, c_hf2 = st.columns(2)
            with c_hf1:
                st.text_input("사무실 연락처 (창문 전단지용)", key="house_office_tel", value=st.session_state.get("house_office_tel", "010-9667-4201"))
            with c_hf2:
                st.text_input("📱 담당자 연락처 (창문 전단지용)", key="house_assistant_phone", value=st.session_state.get("house_assistant_phone", ""), placeholder="예: 010-9667-4201")

        # 다운로드 바이트 (고화질 JPG)
        h_thumb_bytes = _encode_image_to_jpg_bytes(house_thumb_img, quality=95)

        clean_h_title = re.sub(r'[^\w\s-]', '', (st.session_state.house_main_title or "주택")).strip().replace(" ", "_")
        clean_h_price = re.sub(r'[^\w\s-]', '', (st.session_state.house_price_text or "")).strip().replace(" ", "")
        h_down_name = f"주택썸네일_{clean_h_title}_{st.session_state.house_trade_type}_{clean_h_price}.jpg"

        st.session_state["_bundle_thumb_bytes_house"] = (h_thumb_bytes, h_down_name)

        st.markdown("<hr style='margin: 15px 0 12px 0;'/>", unsafe_allow_html=True)
        st.markdown("### 📥 출력 및 저장 옵션")

        render_download_save_controller(
            file_bytes=h_thumb_bytes,
            default_filename=h_down_name,
            label_download="📥 1080x1080 주택 썸네일 저장 (.jpg)",
            key_prefix="house_thumb_down"
        )

        render_quick_save_bar(prop_type="house", key_prefix="house_thumb_bottom")


# ====================================================
# [ 탭 1-3 ] 상가 썸네일 생성기 (임차 & 매매 2대 모드)
# ====================================================
def render_tab_comm_thumb():

    col_ct_left, col_ct_right = st.columns([1.25, 0.75])
    
    with col_ct_left:
        # 상가 모드 선택 (임차 vs 매매)
        c_mode_opts = ["🔑 상가 임차 (월세)", "💰 상가 매매 (수익형)"]
        selected_comm_mode = st.radio(
            "상가 매물 유형 선택",
            options=c_mode_opts,
            index=0 if "임차" in st.session_state.comm_thumb_mode else 1,
            horizontal=True,
            key="comm_thumb_mode_selector"
        )
        st.session_state.comm_thumb_mode = selected_comm_mode
        is_sale_mode = "매매" in selected_comm_mode

        if st.session_state.get("last_comm_proposal_msg"):
            st.success(st.session_state.pop("last_comm_proposal_msg"))

        with st.expander("📄 고객제안서(상권 브리핑) PDF로 썸네일 문구 자동 완성 (사진 제외)", expanded=True):
            st.caption("상가 입지·상권 통합 브리핑 PDF를 올리면 교통·배후세대·임대조건·추천업종 TOP 3를 분석해 썸네일 문구를 1초 만에 채워줍니다. (※ PDF 속 사진은 가져오지 않습니다)")
            up_comm_proposal_pdf = st.file_uploader(
                "📄 고객제안서 PDF 파일 업로드",
                type=["pdf"],
                key="comm_proposal_pdf_uploader",
                help="상가 입지·상권 통합 브리핑 PDF를 드래그하거나 선택하세요. 사진은 제외하고 문구만 썸네일에 자동 입력됩니다."
            )
            if up_comm_proposal_pdf is not None:
                prop_sig = f"{up_comm_proposal_pdf.name}_{up_comm_proposal_pdf.size}"
                reapply_prop = st.button("⚡ 제안서 내용으로 썸네일 문구 다시 채우기", key="btn_reapply_comm_proposal", use_container_width=True)
                if st.session_state.get("last_comm_proposal_pdf_sig") != prop_sig or reapply_prop:
                    with st.spinner("고객제안서 PDF 상권·입지·추천업종 분석 중..."):
                        try:
                            up_comm_proposal_pdf.seek(0)
                            prop_parsed = parse_commercial_proposal_pdf(up_comm_proposal_pdf)
                            st.session_state["last_comm_proposal_pdf_sig"] = prop_sig
                            if prop_parsed:
                                st.session_state["last_comm_proposal_msg"] = f"🎉 고객제안서 [{up_comm_proposal_pdf.name}] 분석 완료! 입지·배후세대·임대조건·추천업종 문구가 썸네일에 자동 반영되었습니다. (사진 제외)"
                                queue_state_update("apply_comm_proposal", data=prop_parsed)
                            else:
                                st.warning("⚠️ PDF에서 상권/입지 텍스트를 추출하지 못했습니다. 텍스트가 포함된 고객제안서 PDF인지 확인해 주세요.")
                        except Exception as prop_err:
                            st.error(f"고객제안서 PDF 분석 중 오류가 발생했습니다: {prop_err}")

        # 빠른 추천 프리셋
        col_cpr1, col_cpr2, col_cpr3 = st.columns([1, 1, 1])
        with col_cpr1:
            if st.button("⚡ 사상역 코너 상가 임차 예시", use_container_width=True):
                apply_comm_preset("lease")
                st.rerun()
        with col_cpr2:
            if st.button("⚡ 사상 핵심상권 상가 매매 예시", use_container_width=True):
                apply_comm_preset("sale")
                st.rerun()
        with col_cpr3:
            st.caption("👈 버튼을 누르면 추천 예시가 즉시 채워집니다.")

        # 요구사항 1번: 상가 디자인모드 및 레이아웃 모드
        selected_comm_design, comm_layout_mode, comm_photo_ratio = render_design_and_layout_controls("comm_thumb", default_design_name="👑 럭셔리 다크 골드 (고급·수익형)")

        # 내가 찍어온 사진 업로드
        uploaded_comm_bg = st.file_uploader(
            "📸 내가 찍어온 현장 상가 사진 업로드 (스마트폰 촬영 사진 즉시 지원)",
            type=["jpg", "jpeg", "png", "webp"],
            key="comm_bg_uploader_key"
        )
        if uploaded_comm_bg:
            st.session_state["saved_comm_uploaded_bg"] = uploaded_comm_bg
            try:
                uploaded_comm_bg.seek(0)
                st.session_state["saved_comm_uploaded_bg_bytes"] = uploaded_comm_bg.getvalue()
                uploaded_comm_bg.seek(0)
            except Exception:
                pass
        else:
            uploaded_comm_bg = st.session_state.get("saved_comm_uploaded_bg_bytes") or st.session_state.get("saved_comm_uploaded_bg")

        with st.expander("🔍 사진 위치 / 확대 미세 조정", expanded=False):
            cz1, cz2, cz3 = st.columns(3)
            with cz1:
                comm_bg_zoom = st.slider("사진 확대/축소", 0.6, 2.0, 1.0, 0.05, key="comm_bg_zoom_slider")
            with cz2:
                comm_bg_offset_x = st.slider("사진 좌우 이동 (px)", -450, 450, 0, 10, key="comm_bg_offset_x_slider")
            with cz3:
                comm_bg_offset_y = st.slider("사진 상하 이동 (px)", -450, 450, 0, 10, key="comm_bg_offset_y_slider")

        # 실시간 고화질 렌더링 (선택된 디자인 모드 & 레이아웃 모드 즉시 반영)
        _comm_theme_kwargs = {
            "primary_color": selected_comm_design["primary_color"],
            "accent_color": selected_comm_design["accent_color"],
            "card_bg": selected_comm_design.get("card_bg"),
            "banner_bg": selected_comm_design.get("banner_bg"),
            "overlay_image": selected_comm_design.get("overlay_image_path"),
            "design_id": selected_comm_design.get("id", ""),
            "layout_mode": comm_layout_mode,
            "photo_width_ratio": comm_photo_ratio,
        }
        with st.spinner("고화질 상가 썸네일 렌더링 중..."):
            if not is_sale_mode:
                comm_thumb_img = render_commercial_lease_thumbnail(
                    bg_image=uploaded_comm_bg,
                    top_badge_text=st.session_state.comm_lease_top_badge,
                    catchphrase_top=st.session_state.comm_lease_cp_top,
                    main_title=st.session_state.comm_lease_main_title,
                    catchphrase_bot=st.session_state.comm_lease_cp_bot,
                    pin_bubble_text=st.session_state.comm_lease_pin_bubble,
                    show_pin=st.session_state.comm_lease_show_pin,
                    spec_line1=st.session_state.comm_lease_spec1,
                    spec_line2=st.session_state.comm_lease_spec2,
                    bg_offset_x=comm_bg_offset_x,
                    bg_offset_y=comm_bg_offset_y,
                    bg_zoom=comm_bg_zoom,
                    show_footer=st.session_state.comm_lease_show_footer,
                    office_name=st.session_state.comm_lease_office,
                    broker_title=st.session_state.comm_lease_broker,
                    deal_done=st.session_state.get("comm_deal_done", False),
                    deal_color=st.session_state.get("comm_deal_color", "#FF0101"),
                    **_comm_theme_kwargs
                )
            else:
                comm_thumb_img = render_commercial_sale_thumbnail(
                    bg_image=uploaded_comm_bg,
                    top_badge_left=st.session_state.comm_sale_top_left,
                    top_badge_right=st.session_state.comm_sale_top_right,
                    show_chart_icon=st.session_state.comm_sale_show_chart,
                    main_highlight_title=st.session_state.comm_sale_main_hl,
                    main_sub_title=st.session_state.comm_sale_main_sub,
                    price_spec_text=st.session_state.comm_sale_price_spec,
                    bg_offset_x=comm_bg_offset_x,
                    bg_offset_y=comm_bg_offset_y,
                    bg_zoom=comm_bg_zoom,
                    show_footer=st.session_state.comm_sale_show_footer,
                    office_name=st.session_state.comm_sale_office,
                    broker_title=st.session_state.comm_sale_broker,
                    deal_done=st.session_state.get("comm_deal_done", False),
                    deal_color=st.session_state.get("comm_deal_color", "#FF0101"),
                    **_comm_theme_kwargs
                )

        st.session_state["saved_comm_thumb_img"] = comm_thumb_img
        caption_title = "실시간 완성 미리보기: 상가 임차 (1080 x 1080 px)" if not is_sale_mode else "실시간 완성 미리보기: 상가 매매 (1080 x 1080 px)"
        st.image(comm_thumb_img, caption=caption_title, use_container_width=True)

    with col_ct_right:
        st.text_input("🏷️ 물건 번호 (매물번호)", key="comm_item_no")
        if not is_sale_mode:
            st.markdown("### 🛠️ 상가 임차 텍스트 수정")
            st.text_input("🏷️ 상단 캡슐 뱃지 문구", key="comm_lease_top_badge")
            st.text_input("📢 상단 강조 카피 (1행)", key="comm_lease_cp_top")
            st.text_input("🏬 메인 타이틀 (골드 3D)", key="comm_lease_main_title")
            st.text_input("✨ 하단 서브 카피 (2행)", key="comm_lease_cp_bot")
            
            st.markdown("#### 📍 중앙 골드 핀 & 말풍선")
            st.checkbox("3D 골드 위치 핀 및 말풍선 표시", key="comm_lease_show_pin")
            if st.session_state.comm_lease_show_pin:
                st.text_input("말풍선 문구", key="comm_lease_pin_bubble")

            st.markdown("#### 📋 다크 글래스모피즘 스펙 박스")
            st.text_input("스펙 1행 (전용면적 | 보증금/월세)", key="comm_lease_spec1")
            st.text_input("스펙 2행 (추천 업종 / 특징)", key="comm_lease_spec2")

            st.markdown("#### 🚩 매물 상태 (거래완료 표시)")
            render_deal_done_controller("comm")

            st.markdown("#### 🏢 하단 띠지 정보")
            st.checkbox("하단 띠지 표시", key="comm_lease_show_footer")
            if st.session_state.comm_lease_show_footer:
                c_of1, c_of2 = st.columns(2)
                with c_of1:
                    st.text_input("사무소 상호", key="comm_lease_office")
                with c_of2:
                    st.text_input("소장명 / 직책", key="comm_lease_broker")
        else:
            st.markdown("### 🛠️ 상가 매매 텍스트 수정")
            c_sb1, c_sb2 = st.columns(2)
            with c_sb1:
                st.text_input("🏷️ 상단 좌측 골드 뱃지", key="comm_sale_top_left")
            with c_sb2:
                st.text_input("🏷️ 상단 좌측 다크 뱃지", key="comm_sale_top_right")

            st.checkbox("상단 우측 골드 차트/빌딩 아이콘 표시", key="comm_sale_show_chart")

            st.text_input("💰 메인 하이라이트 (수익률 등 골드 대형)", key="comm_sale_main_hl")
            st.text_input("🏬 메인 서브 타이틀 (화이트 볼드)", key="comm_sale_main_sub")

            st.markdown("#### 📊 하단 스펙 인포 바")
            st.text_input("금액 및 투자 스펙 요약", key="comm_sale_price_spec")

            st.markdown("#### 🚩 매물 상태 (거래완료 표시)")
            render_deal_done_controller("comm")

            st.markdown("#### 🏢 하단 띠지 정보")
            st.checkbox("하단 띠지 표시", key="comm_sale_show_footer")
            if st.session_state.comm_sale_show_footer:
                c_of1, c_of2 = st.columns(2)
                with c_of1:
                    st.text_input("사무소 상호", key="comm_sale_office")
                with c_of2:
                    st.text_input("소장명 / 직책", key="comm_sale_broker")

        # 1. 상가 썸네일 다운로드 바이트 (고화질 JPG)
        img_bytes = _encode_image_to_jpg_bytes(comm_thumb_img, quality=95)

        mode_tag = "상가임차" if not is_sale_mode else "상가매매"
        comm_clean_title = re.sub(r'[^\w\s-]', '', (st.session_state.comm_lease_main_title if not is_sale_mode else st.session_state.comm_sale_main_sub)).strip().replace(" ", "_")
        comm_filename = f"{mode_tag}_{comm_clean_title}.jpg"

        st.session_state["_bundle_thumb_bytes_comm"] = (img_bytes, comm_filename)

        st.markdown("<hr style='margin: 15px 0 12px 0;'/>", unsafe_allow_html=True)
        st.markdown("### 📥 출력 및 저장 옵션")

        render_download_save_controller(
            file_bytes=img_bytes,
            default_filename=comm_filename,
            label_download=f"📥 1080x1080 {mode_tag} 썸네일 저장 (.jpg)",
            key_prefix="comm_thumb_down"
        )

        render_quick_save_bar(prop_type="comm", key_prefix="comm_thumb_bottom")

        st.info("💡 상가 썸네일과 포스터를 만드셨다면, 상단의 **'🏪 ④ 상가 중개대상물 표시'** 탭을 클릭하여 상가 전용 네이버 광고 체크리스트 및 블로그 서식을 확인하세요!")


# ====================================================
# [ 탭 3 ] 아파트 네이버 광고 & 대상중개물 표시 생성기
# (신소장님 지정 16개 순서 완벽 적용)
# ====================================================


# ====================================================
# [ 탭 1-4 ] 공장 / 창고 썸네일 생성기
# ====================================================
def render_tab_factory_thumb():
    col_t_left, col_t_right = st.columns([1.25, 0.75])
    
    with col_t_left:
        # 빠른 추천 프리셋
        col_fpr1, col_fpr2, col_fpr3 = st.columns([1, 1, 1])
        with col_fpr1:
            if st.button("⚡ 사상공단 1급 제조공장 (매매)", use_container_width=True, key="btn_preset_factory_1"):
                st.session_state.factory_item_no = "No. F-001"
                st.session_state.factory_main_title = "사상공단 1급 제조공장"
                st.session_state.factory_sub_title = "대형 츄레라 진입 · 호이스트 5톤"
                st.session_state.factory_feature_text = "대지 826㎡ · 동력 150kW 완비"
                st.session_state.factory_trade_type = "매매"
                st.session_state.factory_price_text = "18억 5천"
                st.session_state.factory_spec1 = "일반공업지역 / 공장용지"
                st.session_state.factory_spec2 = "대지 826㎡ / 연면적 550㎡"
                st.session_state.factory_spec3 = "호이스트 5T 1기 / 층고 9.5m"
                st.session_state.factory_spec4 = "동력 150kW / 진입로 8m"
                st.session_state.factory_spec5 = "즉시가동 협의가능"
                # 점검표도 동기화
                st.session_state.factory_ad_location = "부산광역시 사상구 삼락동 사상공단"
                st.session_state.factory_ad_trade_type = "매매"
                st.session_state.factory_ad_price_text = "18억 5,000만 원"
                st.session_state.factory_ad_area_land = "826.5"
                st.session_state.factory_ad_area_gross = "550.0"
                st.session_state.factory_ad_height = "처마 8.5m / 최고 9.5m"
                st.session_state.factory_ad_hoist = "5톤 1기 완비"
                st.session_state.factory_ad_power = "150kW 수전설비"
                st.session_state.factory_ad_road = "8m 포장도로 (츄레라 진입 원활)"
                st.session_state.factory_ad_parking = "옥외 마당 5대 이상"
                st.session_state.factory_ad_move_in_date = "즉시입주"
                st.rerun()
        with col_fpr2:
            if st.button("⚡ 강서 대저동 신축 창고 (임대)", use_container_width=True, key="btn_preset_factory_2"):
                st.session_state.factory_item_no = "No. F-002"
                st.session_state.factory_main_title = "강서 대저동 신축 물류창고"
                st.session_state.factory_sub_title = "IC 5분 / 대형 트럭 진입 원활"
                st.session_state.factory_feature_text = "마당 넓음 · 캐노피 설치 완료"
                st.session_state.factory_trade_type = "월세"
                st.session_state.factory_price_text = "보3,000/월250"
                st.session_state.factory_spec1 = "제2종근생(제조업소/창고)"
                st.session_state.factory_spec2 = "대지 660㎡ / 연면적 396㎡"
                st.session_state.factory_spec3 = "층고 8m / 바닥 에폭시 완비"
                st.session_state.factory_spec4 = "동력 30kW / 진입로 8m"
                st.session_state.factory_spec5 = "단독 마당 · 주차 8대"
                # 점검표도 동기화
                st.session_state.factory_ad_location = "부산광역시 강서구 대저동"
                st.session_state.factory_ad_trade_type = "월세"
                st.session_state.factory_ad_price_text = "보증금 3,000만 원 / 월 250만 원"
                st.session_state.factory_ad_area_land = "660.0"
                st.session_state.factory_ad_area_gross = "396.0"
                st.session_state.factory_ad_height = "처마 7.5m / 최고 8.5m"
                st.session_state.factory_ad_hoist = "무 (필요시 협의)"
                st.session_state.factory_ad_power = "30kW"
                st.session_state.factory_ad_road = "8m 아스팔트 포장도로"
                st.session_state.factory_ad_parking = "단독 마당 8대 가능"
                st.session_state.factory_ad_move_in_date = "즉시입주 가능"
                st.rerun()
        with col_fpr3:
            st.caption("👈 버튼을 누르면 추천 공장/창고 예시가 즉시 채워집니다.")

        # 요구사항 1번: 디자인모드 및 레이아웃 모드
        selected_design, layout_mode, photo_width_ratio = render_design_and_layout_controls("factory_thumb", default_design_name="🌊 모던 사파이어 블루 (신축·세련)")

        # 사진 업로드
        uploaded_factory_bg = st.file_uploader(
            "📸 공장/창고 현장 실물/외관 사진 업로드 (스마트폰 촬영 사진 즉시 지원)",
            type=["jpg", "jpeg", "png", "webp"],
            key="factory_thumb_uploader"
        )
        if uploaded_factory_bg:
            st.session_state["saved_factory_uploaded_bg"] = uploaded_factory_bg
        else:
            uploaded_factory_bg = st.session_state.get("saved_factory_uploaded_bg")

        with st.expander("🔍 사진 위치 / 확대 미세 조정", expanded=False):
            f_z1, f_z2, f_z3 = st.columns(3)
            with f_z1:
                factory_bg_zoom = st.slider("사진 확대/축소", 0.6, 2.0, 1.0, 0.05, key="factory_bg_zoom")
            with f_z2:
                factory_bg_ox = st.slider("사진 좌우 이동 (px)", -450, 450, 0, 10, key="factory_bg_ox")
            with f_z3:
                factory_bg_oy = st.slider("사진 상하 이동 (px)", -450, 450, 0, 10, key="factory_bg_oy")

        # 썸네일 렌더링
        factory_specs = [
            st.session_state.factory_spec1,
            st.session_state.factory_spec2,
            st.session_state.factory_spec3,
            st.session_state.factory_spec4,
            st.session_state.factory_spec5
        ]

        with st.spinner("고화질 공장 썸네일 렌더링 중..."):
            factory_thumb_img = render_thumbnail(
                bg_image=uploaded_factory_bg,
                item_no=st.session_state.factory_item_no,
                main_title=st.session_state.factory_main_title,
                sub_title=st.session_state.factory_sub_title,
                feature_text=st.session_state.factory_feature_text,
                trade_type=st.session_state.factory_trade_type,
                price_text=st.session_state.factory_price_text,
                spec_lines=factory_specs,
                layout_mode=layout_mode,
                photo_width_ratio=photo_width_ratio,
                bg_offset_x=factory_bg_ox,
                bg_offset_y=factory_bg_oy,
                bg_zoom=factory_bg_zoom,
                show_footer=st.session_state.factory_show_footer,
                footer_text=st.session_state.factory_footer_text,
                primary_color=selected_design["primary_color"],
                accent_color=selected_design["accent_color"],
                card_bg=selected_design["card_bg"],
                overlay_image=selected_design.get("overlay_image_path"),
                design_id=selected_design.get("id", ""),
                deal_done=st.session_state.get("factory_deal_done", False),
                deal_color=st.session_state.get("factory_deal_color", "#FF0101")
            )

        st.image(factory_thumb_img, caption="공장 블로그 썸네일 실시간 미리보기 (1080 x 1080 px)", use_container_width=True)

    with col_t_right:
        st.markdown("### 🛠️ 공장 썸네일 텍스트 수정")
        st.text_input("🏷️ 물건 번호", key="factory_item_no")
        st.text_input("🏭 메인 타이틀 (공장/창고명)", key="factory_main_title")
        st.text_input("📍 서브 타이틀 (동/공단명)", key="factory_sub_title")
        st.text_input("✨ 매물 핵심 특징", key="factory_feature_text", placeholder="직접 입력하세요 (예: 호이스트 5톤 + 전력 150kW 완비)")

        c_ft1, c_ft2 = st.columns([1, 1.3])
        with c_ft1:
            f_trade_opts = ["매매", "월세", "임대", "급매"]
            if st.session_state.factory_trade_type not in f_trade_opts:
                f_trade_opts.append(st.session_state.factory_trade_type)
            st.selectbox("거래 형태", f_trade_opts, key="factory_trade_type")
        with c_ft2:
            st.text_input("금액 (예: 18억 5천)", key="factory_price_text")

        st.markdown("#### 📋 5대 스펙 텍스트")
        st.text_input("1행: 용도지역 / 지목", key="factory_spec1")
        st.text_input("2행: 대지 / 연면적", key="factory_spec2")
        st.text_input("3행: 호이스트 / 층고", key="factory_spec3")
        st.text_input("4행: 동력 / 진입도로", key="factory_spec4")
        st.text_input("5행: 입주 및 주차", key="factory_spec5")

        st.markdown("#### 🚩 매물 상태 (거래완료 표시)")
        render_deal_done_controller("factory")

        st.markdown("#### 🏢 하단 띠지 (중개사무소 정보)")
        st.checkbox("하단 띠지 표시 (체크 해제 시 전체 사진 영역 확장)", key="factory_show_footer")
        if st.session_state.factory_show_footer:
            st.text_input("띠지 문구 (소공/직원 커스텀 가능)", key="factory_footer_text", placeholder="미입력 시: 참좋은공인중개사사무소 (대표 신제환) ☎ 010-9667-4201")
            c_ff1, c_ff2 = st.columns(2)
            with c_ff1:
                st.text_input("사무실 연락처 (창문 전단지용)", key="factory_office_tel", value=st.session_state.get("factory_office_tel", "010-9667-4201"))
            with c_ff2:
                st.text_input("📱 담당자 연락처 (창문 전단지용)", key="factory_assistant_phone", value=st.session_state.get("factory_assistant_phone", ""), placeholder="예: 010-9667-4201")

        # 다운로드 바이트 (고화질 JPG)
        f_thumb_bytes = _encode_image_to_jpg_bytes(factory_thumb_img, quality=95)

        clean_f_title = re.sub(r'[^\w\s-]', '', (st.session_state.factory_main_title or "공장")).strip().replace(" ", "_")
        clean_f_price = re.sub(r'[^\w\s-]', '', (st.session_state.factory_price_text or "")).strip().replace(" ", "")
        f_down_name = f"공장썸네일_{clean_f_title}_{st.session_state.factory_trade_type}_{clean_f_price}.jpg"

        st.session_state["_bundle_thumb_bytes_factory"] = (f_thumb_bytes, f_down_name)

        st.markdown("<hr style='margin: 15px 0 12px 0;'/>", unsafe_allow_html=True)
        st.markdown("### 📥 출력 및 저장 옵션")

        render_download_save_controller(
            file_bytes=f_thumb_bytes,
            default_filename=f_down_name,
            label_download="📥 1080x1080 공장 썸네일 저장 (.jpg)",
            key_prefix="factory_thumb_down"
        )

        render_quick_save_bar(prop_type="factory", key_prefix="factory_thumb_bottom")


# ====================================================
# [ 탭 1-2 ] 창문부착용 A4 포스터 전용 렌더러 (아파트, 주택, 상가, 공장)
# ====================================================

# --- 포스터 -> 썸네일 동기화 안전 콜백 함수들 ---
# Streamlit 규칙: 위젯 생성 전 실행되는 on_click 콜백에서 session_state를 변경해야 
# StreamlitWidgetAlreadyInstantiatedError 없이 안전하게 동기화가 반영됩니다.

def sync_poster_to_thumbnail_apt():
    p_item = st.session_state.get("poster_apt_item_no", st.session_state.get("item_no", ""))
    p_title = st.session_state.get("poster_apt_main_title", st.session_state.get("main_title", "사상 중흥S-클래스"))
    p_sub = st.session_state.get("poster_apt_sub_title", st.session_state.get("sub_title", "그랜드센트럴"))
    p_feat = st.session_state.get("poster_apt_feature", st.session_state.get("feature_text", ""))
    p_trade = st.session_state.get("poster_apt_trade_type", st.session_state.get("thumb_trade_type", "매매"))
    p_price = st.session_state.get("poster_apt_price", st.session_state.get("thumb_price_text", "6억2천"))

    st.session_state.item_no = p_item
    st.session_state.main_title = p_title
    st.session_state.sub_title = p_sub
    st.session_state.feature_text = p_feat
    st.session_state.thumb_trade_type = p_trade
    st.session_state.thumb_price_text = p_price
    if p_trade in ["매매", "전세", "월세", "분양", "급매"]:
        st.session_state.ad_trade_type = p_trade

    st.session_state["_last_apt_thumb_sig"] = (p_item, p_title, p_sub, p_feat, p_trade, p_price)
    st.session_state["_poster_apt_sync_success"] = True


def sync_poster_to_thumbnail_house():
    p_item = st.session_state.get("poster_house_item_no", st.session_state.get("house_item_no", ""))
    p_title = st.session_state.get("poster_house_main_title", st.session_state.get("house_main_title", "사상 덕포동 단독주택"))
    p_sub = st.session_state.get("poster_house_sub_title", st.session_state.get("house_sub_title", "2층 단독주택"))
    p_feat = st.session_state.get("poster_house_feature", st.session_state.get("house_feature_text", ""))
    p_trade = st.session_state.get("poster_house_trade_type", st.session_state.get("house_trade_type", "매매"))
    p_price = st.session_state.get("poster_house_price", st.session_state.get("house_price_text", "3억 8천"))

    st.session_state.house_item_no = p_item
    st.session_state.house_main_title = p_title
    st.session_state.house_sub_title = p_sub
    st.session_state.house_feature_text = p_feat
    st.session_state.house_trade_type = p_trade
    st.session_state.house_price_text = p_price
    if p_trade in ["매매", "전세", "월세", "분양", "단기"]:
        st.session_state.house_ad_trade_type = p_trade

    st.session_state["_last_house_thumb_sig"] = (p_item, p_title, p_sub, p_feat, p_trade, p_price)
    st.session_state["_poster_house_sync_success"] = True


def sync_poster_to_thumbnail_comm_lease():
    p_title = st.session_state.get("poster_comm_l_title", st.session_state.get("comm_lease_main_title", "코너 상가 임차"))
    p_sub = st.session_state.get("poster_comm_l_sub", st.session_state.get("comm_lease_cp_top", "유동인구 1등! 대로변 1층"))
    p_feat = st.session_state.get("poster_comm_l_feat", st.session_state.get("comm_lease_top_badge", "사상역 초역세권 · 무권리 추천매물"))
    p_price = st.session_state.get("poster_comm_l_price", st.session_state.get("comm_lease_spec1", "전용 82.64㎡ | 보증금 3,000만 / 월 180만"))

    st.session_state.comm_lease_main_title = p_title
    st.session_state.comm_lease_cp_top = p_sub
    st.session_state.comm_lease_top_badge = p_feat
    st.session_state.comm_lease_spec1 = p_price

    st.session_state["_last_comm_l_thumb_sig"] = (p_title, p_sub, p_feat, p_price)
    st.session_state["_poster_comm_l_sync_success"] = True


def sync_poster_to_thumbnail_comm_sale():
    p_title = st.session_state.get("poster_comm_s_title", st.session_state.get("comm_sale_main_sub", "안정적인 알짜 상가 매매"))
    p_sub = st.session_state.get("poster_comm_s_sub", st.session_state.get("comm_sale_top_left", "사상 핵심상권 매매"))
    p_price = st.session_state.get("poster_comm_s_price", st.session_state.get("comm_sale_main_hl", "확정 수익률 6.8%"))

    st.session_state.comm_sale_main_sub = p_title
    st.session_state.comm_sale_top_left = p_sub
    st.session_state.comm_sale_main_hl = p_price

    st.session_state["_last_comm_s_thumb_sig"] = (p_title, p_sub, p_price)
    st.session_state["_poster_comm_s_sync_success"] = True


def sync_poster_to_thumbnail_factory():
    p_item = st.session_state.get("poster_factory_item_no", st.session_state.get("factory_item_no", ""))
    p_title = st.session_state.get("poster_factory_main_title", st.session_state.get("factory_main_title", "사상 감전동 특급 공장"))
    p_sub = st.session_state.get("poster_factory_sub_title", st.session_state.get("factory_sub_title", "사상공단 대로변 인접"))
    p_feat = st.session_state.get("poster_factory_feature", st.session_state.get("factory_feature_text", ""))
    p_trade = st.session_state.get("poster_factory_trade_type", st.session_state.get("factory_trade_type", "매매"))
    p_price = st.session_state.get("poster_factory_price", st.session_state.get("factory_price_text", "18억 5천"))

    st.session_state.factory_item_no = p_item
    st.session_state.factory_main_title = p_title
    st.session_state.factory_sub_title = p_sub
    st.session_state.factory_feature_text = p_feat
    st.session_state.factory_trade_type = p_trade
    st.session_state.factory_price_text = p_price
    if p_trade in ["매매", "월세", "임대", "급매"]:
        st.session_state.factory_ad_trade_type = p_trade

    st.session_state["_last_factory_thumb_sig"] = (p_item, p_title, p_sub, p_feat, p_trade, p_price)
    st.session_state["_poster_factory_sync_success"] = True


def render_tab_apt_poster():
    st.markdown("""
    <div style="background-color: #F8F9FB; border-left: 4px solid #F48A26; padding: 12px 18px; border-radius: 6px; margin-bottom: 20px;">
        <span style="font-size: 15px; font-weight: 700; color: #1E2022;">
            🖨️ 아파트 중개사무소 창문 부착용 A4 브리핑 포스터 (150 DPI 최적화)
        </span><br/>
        <span style="font-size: 13px; color: #6C757D;">
            중개사무소 유리창에 부착 시 지나가는 고객의 시선을 사로잡는 인쇄용 브리핑 포스터입니다. 원클릭 즉시 인쇄(Ctrl+P) 또는 150DPI 고화질 저장이 지원됩니다.
        </span>
    </div>
    """, unsafe_allow_html=True)

    # 썸네일에서 변경된 내용이 있는 경우 포스터 입력 세션에 자동 반영
    thumb_sig = (
        st.session_state.get("item_no", ""),
        st.session_state.get("main_title", ""),
        st.session_state.get("sub_title", ""),
        st.session_state.get("feature_text", ""),
        st.session_state.get("thumb_trade_type", ""),
        st.session_state.get("thumb_price_text", "")
    )
    if st.session_state.get("_last_apt_thumb_sig") != thumb_sig or "poster_apt_main_title" not in st.session_state:
        st.session_state["poster_apt_item_no"] = st.session_state.get("item_no", "")
        st.session_state["poster_apt_main_title"] = st.session_state.get("main_title", "사상 중흥S-클래스")
        st.session_state["poster_apt_sub_title"] = st.session_state.get("sub_title", "그랜드센트럴")
        st.session_state["poster_apt_feature"] = st.session_state.get("feature_text", "")
        st.session_state["poster_apt_trade_type"] = st.session_state.get("thumb_trade_type", "매매")
        st.session_state["poster_apt_price"] = st.session_state.get("thumb_price_text", "6억2천")
        st.session_state["_last_apt_thumb_sig"] = thumb_sig

    col_l, col_r = st.columns([1.2, 1.1])
    
    uploaded_bg = st.session_state.get("saved_apt_uploaded_bg_bytes") or st.session_state.get("saved_apt_uploaded_bg")
    spec_lines = [
        st.session_state.spec_line1,
        st.session_state.spec_line2,
        st.session_state.spec_line3,
        st.session_state.spec_line4,
        st.session_state.spec_line5
    ]
    all_designs = load_all_designs()
    selected_design = all_designs[0] if all_designs else {
        "primary_color": "#F48A26",
        "accent_color": "#EB5E28",
        "card_bg": "#FFFFFF"
    }
    cur_dname = st.session_state.get("apt_thumb_design_selector")
    if cur_dname:
        selected_design = get_design_by_name(cur_dname)

    p_item = st.session_state.get("poster_apt_item_no", st.session_state.get("item_no", ""))
    p_title = st.session_state.get("poster_apt_main_title", st.session_state.get("main_title", "사상 중흥S-클래스"))
    p_sub = st.session_state.get("poster_apt_sub_title", st.session_state.get("sub_title", "그랜드센트럴"))
    p_feature = st.session_state.get("poster_apt_feature", st.session_state.get("feature_text", ""))
    p_trade = st.session_state.get("poster_apt_trade_type", st.session_state.get("thumb_trade_type", "매매"))
    p_price = st.session_state.get("poster_apt_price", st.session_state.get("thumb_price_text", "6억2천"))

    with col_l:
        with st.spinner("창문 부착용 150DPI A4 포스터 렌더링 중..."):
            a4_poster_img = render_a4_window_poster(
                bg_image=uploaded_bg,
                item_no=p_item,
                main_title=p_title,
                sub_title=p_sub,
                feature_text=p_feature,
                trade_type=p_trade,
                price_text=p_price,
                spec_lines=spec_lines,
                office_name=st.session_state.get("ad_office_name", "참좋은공인중개사사무소"),
                office_owner=st.session_state.get("ad_office_owner", "신제환"),
                office_phone=st.session_state.get("ad_office_phone", "010-9667-4201"),
                office_reg_no=st.session_state.get("ad_office_reg_no", "제 26530-2026-00009 호"),
                office_address=st.session_state.get("ad_office_address", "부산광역시 사상구 강선로 9, 1층"),
                is_commercial=False,
                office_tel=st.session_state.get("poster_apt_office_tel") or st.session_state.get("office_tel_input", "010-9667-4201"),
                assistant_phone=st.session_state.get("apt_custom_contact_text") or st.session_state.get("assistant_phone_input", "기타 상담문의"),
                primary_color_override=selected_design.get("primary_color", "#F48A26"),
                accent_color_override=selected_design.get("accent_color", "#EB5E28")
            )
        st.image(a4_poster_img, caption="아파트 창문 부착용 A4 포스터 (150 DPI 고화질)", use_container_width=True)
        
        st.markdown("""
        <div style="font-size:13px; color:#2D3748; background:#F8FAFC; border:1px solid #E2E8F0; padding:12px 14px; border-radius:8px; margin-top:12px; line-height:1.6;">
            💡 <b>창문 부착 인쇄 팁:</b><br/>
            1. 우측 <b>[원클릭 즉시 인쇄]</b>를 누르시면 프린터 인쇄창(Ctrl+P)이 즉시 호출됩니다.<br/>
            2. 인쇄 대화상자에서 용지 방향을 <b>'세로'</b>로 하시고 <b>'용지에 맞춤'</b>을 체크하시면 A4 용지에 여백 없이 선명히 인쇄됩니다!<br/>
            3. 인쇄 후 유리창 안쪽에 부착하시면 지나가는 고객의 시선을 100% 사로잡습니다.
        </div>
        """, unsafe_allow_html=True)

    with col_r:
        clean_title = re.sub(r'[\\/*?:"<>|]', "", p_title).strip()
        clean_price = re.sub(r'[\\/*?:"<>|]', "", p_price).strip()
        a4_filename = f"창문부착용_아파트포스터_{clean_title}_{clean_price}.png"
        
        a4_io = io.BytesIO()
        a4_poster_img.save(a4_io, format="PNG", quality=95)
        a4_bytes = a4_io.getvalue()

        st.session_state["_bundle_poster_bytes_apt"] = (a4_bytes, a4_filename)

        st.markdown("### 🖨️ 포스터 출력 및 파일 저장")
        render_download_save_controller(
            file_bytes=a4_bytes,
            default_filename=a4_filename,
            label_download="📥 150DPI A4 포스터 파일 저장",
            key_prefix="poster_page_apt",
            is_poster=True,
            print_bytes=a4_bytes
        )

        with st.expander("🛠️ 포스터 주요 문구 및 중개사무소 정보 간편 수정", expanded=True):
            st.text_input("🏷️ 물건 번호", key="poster_apt_item_no")
            st.text_input("🏢 메인 타이틀 (아파트명)", key="poster_apt_main_title")
            st.text_input("📍 서브 타이틀 (동/단지명)", key="poster_apt_sub_title")
            st.text_input("✨ 매물 핵심 특징", key="poster_apt_feature")
            
            cp1, cp2 = st.columns(2)
            with cp1:
                trade_opts = ["매매", "전세", "월세", "분양", "급매"]
                cur_trade = st.session_state.get("poster_apt_trade_type", "매매")
                t_idx = trade_opts.index(cur_trade) if cur_trade in trade_opts else 0
                st.selectbox("거래 형태", trade_opts, key="poster_apt_trade_type", index=t_idx)
            with cp2:
                st.text_input("금액", key="poster_apt_price")

            st.markdown("---")
            st.markdown("#### ☎️ 하단 연락처 및 상담 문의 문구")
            cp_tel1, cp_tel2 = st.columns(2)
            with cp_tel1:
                st.text_input(
                    "📞 대표 사무실 연락처",
                    key="poster_apt_office_tel",
                    value=st.session_state.get("poster_apt_office_tel") or st.session_state.get("office_tel_input", "010-9667-4201"),
                    help="포스터 하단 좌측 대형 옐로우 골드로 표시됩니다."
                )
            with cp_tel2:
                st.text_input(
                    "👤 우측 상담/담당자 문구 (직접 입력)",
                    key="apt_custom_contact_text",
                    value=st.session_state.get("apt_custom_contact_text", "기타 상담문의"),
                    placeholder="예: 담당자 하승원팀장 010-9605-1030 또는 기타 상담문의",
                    help="포스터 하단 우측 뱃지에 동일한 크기로 표시됩니다. 소속공인중개사 이름 및 직통번호를 자유롭게 입력하세요."
                )

            if st.session_state.pop("_poster_apt_sync_success", False):
                st.success("✅ 포스터 수정 내용이 썸네일과 점검 항목에 완벽하게 동기화되었습니다!")

            st.button(
                "🔄 포스터 수정 내용 썸네일과 동기화 적용",
                key="btn_sync_poster_apt",
                on_click=sync_poster_to_thumbnail_apt,
                use_container_width=True
            )

            render_quick_save_bar(prop_type="apt", key_prefix="apt_poster_bottom")


def render_tab_house_poster():
    st.markdown("""
    <div style="background-color: #F8F9FB; border-left: 4px solid #38A169; padding: 12px 18px; border-radius: 6px; margin-bottom: 20px;">
        <span style="font-size: 15px; font-weight: 700; color: #1E2022;">
            🖨️ 주택 / 빌라 / 원룸 중개사무소 창문 부착용 A4 포스터 (150 DPI 최적화)
        </span><br/>
        <span style="font-size: 13px; color: #6C757D;">
            중개사무소 유리창에 부착 시 지나가는 고객의 시선을 사로잡는 인쇄용 브리핑 포스터입니다. 원클릭 즉시 인쇄(Ctrl+P) 또는 150DPI 고화질 저장이 지원됩니다.
        </span>
    </div>
    """, unsafe_allow_html=True)

    # 썸네일에서 변경된 내용이 있는 경우 포스터 입력 세션에 자동 반영
    house_thumb_sig = (
        st.session_state.get("house_item_no", ""),
        st.session_state.get("house_main_title", ""),
        st.session_state.get("house_sub_title", ""),
        st.session_state.get("house_feature_text", ""),
        st.session_state.get("house_trade_type", ""),
        st.session_state.get("house_price_text", "")
    )
    if st.session_state.get("_last_house_thumb_sig") != house_thumb_sig or "poster_house_main_title" not in st.session_state:
        st.session_state["poster_house_item_no"] = st.session_state.get("house_item_no", "")
        st.session_state["poster_house_main_title"] = st.session_state.get("house_main_title", "사상 덕포동 단독주택")
        st.session_state["poster_house_sub_title"] = st.session_state.get("house_sub_title", "2층 단독주택")
        st.session_state["poster_house_feature"] = st.session_state.get("house_feature_text", "")
        st.session_state["poster_house_trade_type"] = st.session_state.get("house_trade_type", "매매")
        st.session_state["poster_house_price"] = st.session_state.get("house_price_text", "3억 8천")
        st.session_state["_last_house_thumb_sig"] = house_thumb_sig

    col_l, col_r = st.columns([1.2, 1.1])
    
    uploaded_house_bg = st.session_state.get("saved_house_uploaded_bg_bytes") or st.session_state.get("saved_house_uploaded_bg")
    house_specs = [
        st.session_state.house_spec1,
        st.session_state.house_spec2,
        st.session_state.house_spec3,
        st.session_state.house_spec4,
        st.session_state.house_spec5
    ]
    all_designs = load_all_designs()
    selected_design = all_designs[0] if all_designs else {
        "primary_color": "#38A169",
        "accent_color": "#276749",
        "card_bg": "#FFFFFF"
    }
    cur_dname = st.session_state.get("house_thumb_design_selector")
    if cur_dname:
        selected_design = get_design_by_name(cur_dname)

    p_h_item = st.session_state.get("poster_house_item_no", st.session_state.get("house_item_no", ""))
    p_h_title = st.session_state.get("poster_house_main_title", st.session_state.get("house_main_title", "사상 덕포동 단독주택"))
    p_h_sub = st.session_state.get("poster_house_sub_title", st.session_state.get("house_sub_title", "2층 단독주택"))
    p_h_feature = st.session_state.get("poster_house_feature", st.session_state.get("house_feature_text", ""))
    p_h_trade = st.session_state.get("poster_house_trade_type", st.session_state.get("house_trade_type", "매매"))
    p_h_price = st.session_state.get("poster_house_price", st.session_state.get("house_price_text", "3억 8천"))

    with col_l:
        with st.spinner("창문 부착용 150DPI A4 포스터 렌더링 중..."):
            house_a4_img = render_a4_window_poster(
                bg_image=uploaded_house_bg,
                item_no=p_h_item,
                main_title=p_h_title,
                sub_title=p_h_sub,
                feature_text=p_h_feature,
                trade_type=p_h_trade,
                price_text=p_h_price,
                spec_lines=house_specs,
                office_name=st.session_state.get("ad_office_name", "참좋은공인중개사사무소"),
                office_owner=st.session_state.get("ad_office_owner", "신제환"),
                office_phone=st.session_state.get("ad_office_phone", "010-9667-4201"),
                office_reg_no=st.session_state.get("ad_office_reg_no", "제 26530-2026-00009 호"),
                office_address=st.session_state.get("ad_office_address", "부산광역시 사상구 강선로 9, 1층"),
                is_commercial=False,
                office_tel=st.session_state.get("poster_house_office_tel") or st.session_state.get("house_office_tel", "010-9667-4201"),
                assistant_phone=st.session_state.get("house_custom_contact_text") or st.session_state.get("house_assistant_phone", "기타 상담문의"),
                primary_color_override=selected_design.get("primary_color", "#38A169"),
                accent_color_override=selected_design.get("accent_color", "#276749")
            )
        st.image(house_a4_img, caption="주택 창문 부착용 A4 포스터 (150 DPI 고화질)", use_container_width=True)

        st.markdown("""
        <div style="font-size:13px; color:#2D3748; background:#F8FAFC; border:1px solid #E2E8F0; padding:12px 14px; border-radius:8px; margin-top:12px; line-height:1.6;">
            💡 <b>창문 부착 인쇄 팁:</b><br/>
            1. 우측 <b>[원클릭 즉시 인쇄]</b>를 누르시면 프린터 인쇄창(Ctrl+P)이 즉시 호출됩니다.<br/>
            2. 인쇄 대화상자에서 용지 방향을 <b>'세로'</b>로 하시고 <b>'용지에 맞춤'</b>을 체크하시면 A4 용지에 여백 없이 선명히 인쇄됩니다!<br/>
            3. 인쇄 후 유리창 안쪽에 부착하시면 지나가는 고객의 시선을 100% 사로잡습니다.
        </div>
        """, unsafe_allow_html=True)

    with col_r:
        clean_title = re.sub(r'[\\/*?:"<>|]', "", p_h_title).strip()
        clean_price = re.sub(r'[\\/*?:"<>|]', "", p_h_price).strip()
        house_a4_name = f"창문부착용_주택포스터_{clean_title}_{clean_price}.png"

        h_a4_io = io.BytesIO()
        house_a4_img.save(h_a4_io, format="PNG", quality=95)
        house_a4_bytes = h_a4_io.getvalue()

        st.session_state["_bundle_poster_bytes_house"] = (house_a4_bytes, house_a4_name)

        st.markdown("### 🖨️ 포스터 출력 및 파일 저장")
        render_download_save_controller(
            file_bytes=house_a4_bytes,
            default_filename=house_a4_name,
            label_download="📥 150DPI A4 포스터 파일 저장",
            key_prefix="poster_page_house",
            is_poster=True,
            print_bytes=house_a4_bytes
        )

        with st.expander("🛠️ 포스터 주요 문구 및 중개사무소 정보 간편 수정", expanded=True):
            st.text_input("🏷️ 물건 번호", key="poster_house_item_no")
            st.text_input("🏡 메인 타이틀 (주택명)", key="poster_house_main_title")
            st.text_input("📍 서브 타이틀 (동/층/구조)", key="poster_house_sub_title")
            st.text_input("✨ 매물 핵심 특징", key="poster_house_feature")
            
            cp1, cp2 = st.columns(2)
            with cp1:
                trade_opts = ["매매", "전세", "월세", "분양", "단기"]
                cur_trade = st.session_state.get("poster_house_trade_type", "매매")
                t_idx = trade_opts.index(cur_trade) if cur_trade in trade_opts else 0
                st.selectbox("거래 형태", trade_opts, key="poster_house_trade_type", index=t_idx)
            with cp2:
                st.text_input("금액", key="poster_house_price")

            st.markdown("---")
            st.markdown("#### ☎️ 하단 연락처 및 상담 문의 문구")
            c_h_t1, c_h_t2 = st.columns(2)
            with c_h_t1:
                st.text_input(
                    "📞 대표 사무실 연락처",
                    key="poster_house_office_tel",
                    value=st.session_state.get("poster_house_office_tel") or st.session_state.get("house_office_tel", "010-9667-4201")
                )
            with c_h_t2:
                st.text_input("👤 우측 상담/담당자 문구 (직접 입력)", key="house_custom_contact_text", value=st.session_state.get("house_custom_contact_text", "기타 상담문의"), placeholder="예: 담당자 하승원팀장 010-9605-1030 또는 기타 상담문의")

            if st.session_state.pop("_poster_house_sync_success", False):
                st.success("✅ 주택 포스터 수정 내용이 썸네일과 점검 항목에 완벽하게 동기화되었습니다!")

            st.button(
                "🔄 포스터 수정 내용 썸네일과 동기화 적용",
                key="btn_sync_poster_house",
                on_click=sync_poster_to_thumbnail_house,
                use_container_width=True
            )

            render_quick_save_bar(prop_type="house", key_prefix="house_poster_bottom")


def render_tab_comm_poster():
    st.markdown("""
    <div style="background-color: #181C24; border-left: 4px solid #DAA844; padding: 12px 18px; border-radius: 6px; margin-bottom: 20px; color: #FFFFFF;">
        <span style="font-size: 15px; font-weight: 700; color: #DAA844;">
            🖨️ 상가 / 점포 / 빌딩 창문 부착용 A4 포스터 (150 DPI 최적화)
        </span><br/>
        <span style="font-size: 13px; color: #CBD5E0;">
            임차 상가 및 매매 상가 전용 브리핑 포스터입니다. 원클릭 즉시 인쇄(Ctrl+P) 또는 150DPI 고화질 저장이 지원됩니다.
        </span>
    </div>
    """, unsafe_allow_html=True)

    is_comm_sale = "매매" in st.session_state.get("comm_thumb_mode", "임대차")

    if not is_comm_sale:
        comm_l_thumb_sig = (
            st.session_state.get("comm_lease_main_title", "코너 상가 임차"),
            st.session_state.get("comm_lease_cp_top", "유동인구 1등! 대로변 1층"),
            st.session_state.get("comm_lease_top_badge", "사상역 초역세권 · 무권리 추천매물"),
            st.session_state.get("comm_lease_spec1", "전용 82.64㎡ | 보증금 3,000만 / 월 180만")
        )
        if st.session_state.get("_last_comm_l_thumb_sig") != comm_l_thumb_sig or "poster_comm_l_title" not in st.session_state:
            st.session_state["poster_comm_l_title"] = comm_l_thumb_sig[0]
            st.session_state["poster_comm_l_sub"] = comm_l_thumb_sig[1]
            st.session_state["poster_comm_l_feat"] = comm_l_thumb_sig[2]
            st.session_state["poster_comm_l_price"] = comm_l_thumb_sig[3]
            st.session_state["_last_comm_l_thumb_sig"] = comm_l_thumb_sig
    else:
        comm_s_thumb_sig = (
            st.session_state.get("comm_sale_main_sub", "안정적인 알짜 상가 매매"),
            st.session_state.get("comm_sale_top_left", "사상 핵심상권 매매"),
            st.session_state.get("comm_sale_main_hl", "확정 수익률 6.8%")
        )
        if st.session_state.get("_last_comm_s_thumb_sig") != comm_s_thumb_sig or "poster_comm_s_title" not in st.session_state:
            st.session_state["poster_comm_s_title"] = comm_s_thumb_sig[0]
            st.session_state["poster_comm_s_sub"] = comm_s_thumb_sig[1]
            st.session_state["poster_comm_s_price"] = comm_s_thumb_sig[2]
            st.session_state["_last_comm_s_thumb_sig"] = comm_s_thumb_sig

    col_l, col_r = st.columns([1.2, 1.1])
    
    # 썸네일 원본 사진 및 완성 썸네일 안전 로드
    raw_comm_photo = st.session_state.get("saved_comm_uploaded_bg_bytes") or st.session_state.get("saved_comm_uploaded_bg")
    saved_comm_thumb = st.session_state.get("saved_comm_thumb_img")

    # 만약 아직 썸네일이 렌더링된 적이 없다면 즉시 현재 디자인/레이아웃 설정으로 썸네일 자동 렌더링
    if saved_comm_thumb is None:
        try:
            _p_comm_design = get_design_by_name(st.session_state.get("comm_thumb_design_selector", "👑 럭셔리 다크 골드 (고급·수익형)"))
            _p_layout_map = {
                "상하 파노라마형 (전경 극대화)": "top_panoramic",
                "와이드 사선형 (실내 추천)": "side_wide",
                "표준 사선형 (외관 5:5)": "side_standard",
            }
            _p_comm_layout = _p_layout_map.get(st.session_state.get("comm_thumb_layout_selector", ""), "top_panoramic")
            _p_comm_ratio = float(st.session_state.get("comm_thumb_photo_width_slider", 68)) / 100.0
            _p_theme_kw = {
                "primary_color": _p_comm_design["primary_color"],
                "accent_color": _p_comm_design["accent_color"],
                "card_bg": _p_comm_design.get("card_bg"),
                "banner_bg": _p_comm_design.get("banner_bg"),
                "overlay_image": _p_comm_design.get("overlay_image_path"),
                "design_id": _p_comm_design.get("id", ""),
                "layout_mode": _p_comm_layout,
                "photo_width_ratio": _p_comm_ratio,
            }
            if not is_comm_sale:
                saved_comm_thumb = render_commercial_lease_thumbnail(
                    bg_image=raw_comm_photo,
                    top_badge_text=st.session_state.get("comm_lease_top_badge", "사상역 초역세권 · 무권리 추천매물"),
                    catchphrase_top=st.session_state.get("comm_lease_cp_top", "유동인구 1등! 대로변 1층"),
                    main_title=st.session_state.get("comm_lease_main_title", "코너 상가 임차"),
                    catchphrase_bot=st.session_state.get("comm_lease_cp_bot", "가시성 최고! 즉시 입점 가능"),
                    pin_bubble_text=st.session_state.get("comm_lease_pin_bubble", "목 좋은 자리!"),
                    show_pin=st.session_state.get("comm_lease_show_pin", True),
                    spec_line1=st.session_state.get("comm_lease_spec1", "전용 82.64㎡ | 보증금 3,000만 / 월 180만"),
                    spec_line2=st.session_state.get("comm_lease_spec2", "추천 : 카페 · 음식점 · 판매점"),
                    **_p_theme_kw
                )
            else:
                saved_comm_thumb = render_commercial_sale_thumbnail(
                    bg_image=raw_comm_photo,
                    top_badge_left=st.session_state.get("comm_sale_top_left", "사상 핵심상권 매매"),
                    top_badge_right=st.session_state.get("comm_sale_top_right", "우량 임차인 성업중"),
                    main_highlight_title=st.session_state.get("comm_sale_main_hl", "확정 수익률 6.8%"),
                    main_sub_title=st.session_state.get("comm_sale_main_sub", "안정적인 알짜 상가 매매"),
                    price_spec_text=st.session_state.get("comm_sale_price_spec", "매매가 15억 | 보증금 8천 / 월수익 650만"),
                    **_p_theme_kw
                )
            st.session_state["saved_comm_thumb_img"] = saved_comm_thumb
        except Exception:
            pass

    # 슬롯별 커스텀 이미지 로드 헬퍼
    def get_comm_slot_image_bytes(slot_idx, default_filename):
        custom_key = f"saved_comm_slot_{slot_idx}_bytes"
        if st.session_state.get(custom_key):
            return st.session_state[custom_key]
        def_path = os.path.join(ASSETS_DIR, default_filename)
        if os.path.exists(def_path):
            try:
                with open(def_path, "rb") as f:
                    return f.read()
            except Exception:
                pass
        return None

    # 포스터 사진 소스 결정 (기본: 썸네일과 동일하게 자동 연동 / 5개 슬롯 갤러리 / 완성 썸네일)
    default_comm_fn = "sample_comm_sale.jpg" if is_comm_sale else "sample_comm_lease.jpg"
    photo_choice = st.session_state.get("comm_poster_photo_choice", "🔄 썸네일과 동일하게 자동 연동 (사진·임차/매매 일치)")

    chosen_thumb = None
    chosen_bg = None

    if "썸네일과 동일하게" in photo_choice:
        chosen_bg = raw_comm_photo or get_comm_slot_image_bytes(2 if not is_comm_sale else 3, default_comm_fn)
    elif "슬롯 1" in photo_choice:
        chosen_bg = get_comm_slot_image_bytes(1, "sample_comm_corner_night.jpg")
    elif "슬롯 2" in photo_choice:
        chosen_bg = get_comm_slot_image_bytes(2, "sample_comm_lease.jpg")
    elif "슬롯 3" in photo_choice:
        chosen_bg = get_comm_slot_image_bytes(3, "sample_comm_sale.jpg")
    elif "슬롯 4" in photo_choice:
        chosen_bg = get_comm_slot_image_bytes(4, "sample_comm_modern_facade.jpg")
    elif "슬롯 5" in photo_choice:
        chosen_bg = get_comm_slot_image_bytes(5, default_comm_fn)
    elif "블로그 완성 썸네일" in photo_choice:
        chosen_thumb = saved_comm_thumb
        if chosen_thumb is None:
            chosen_bg = raw_comm_photo or get_comm_slot_image_bytes(2 if not is_comm_sale else 3, default_comm_fn)
    elif "썸네일에 넣었던 현장 사진" in photo_choice:
        chosen_bg = raw_comm_photo or get_comm_slot_image_bytes(2 if not is_comm_sale else 3, default_comm_fn)
    else:
        chosen_bg = raw_comm_photo or get_comm_slot_image_bytes(2 if not is_comm_sale else 3, default_comm_fn)

    if chosen_bg is None and chosen_thumb is None:
        chosen_bg = raw_comm_photo or get_comm_slot_image_bytes(2 if not is_comm_sale else 3, default_comm_fn)
    
    if not is_comm_sale:
        comm_a4_title = st.session_state.get("poster_comm_l_title", st.session_state.get("comm_lease_main_title", "코너 상가 임차"))
        comm_a4_sub = st.session_state.get("poster_comm_l_sub", st.session_state.get("comm_lease_cp_top", "유동인구 1등! 대로변 1층"))
        comm_a4_feature = st.session_state.get("poster_comm_l_feat", st.session_state.get("comm_lease_top_badge", "사상역 초역세권 · 무권리 추천매물"))
        comm_a4_trade = "임대"
        comm_spec1 = st.session_state.get("poster_comm_l_price", st.session_state.get("comm_lease_spec1", "전용 82.64㎡ | 보증금 3,000만 / 월 180만"))
        comm_a4_price = comm_spec1.split("|")[-1].strip() if "|" in comm_spec1 else comm_spec1
        comm_a4_specs = [
            comm_spec1,
            st.session_state.get("comm_lease_spec2", "추천 : 카페 · 음식점 · 판매점"),
            st.session_state.get("comm_lease_pin_bubble", "목 좋은 자리!"),
            "즉시입점",
            "도로변 가시성 우수"
        ]
    else:
        comm_a4_title = st.session_state.get("poster_comm_s_title", st.session_state.get("comm_sale_main_sub", "안정적인 알짜 상가 매매"))
        comm_a4_sub = st.session_state.get("poster_comm_s_sub", st.session_state.get("comm_sale_top_left", "사상 핵심상권 매매"))
        comm_a4_feature = st.session_state.get("comm_sale_top_right", "우량 임차인 성업중")
        comm_a4_trade = "매매"
        comm_a4_price = st.session_state.get("poster_comm_s_price", st.session_state.get("comm_sale_main_hl", "확정 수익률 6.8%"))
        comm_a4_specs = [
            st.session_state.get("comm_sale_price_spec", "매매가 15억 | 보증금 8천 / 월수익 650만"),
            comm_a4_price,
            "자주식 주차 및 승강기 완비",
            "안정적인 임대수익 보장",
            "사상 역세권 핵심 상권"
        ]

    # -------------------------------------------------------------
    # 🖨️ 상가 창문전단지용 4대 핵심 카드 (중개대상물표시정보 실시간 연동)
    # 1. 해당층 / 총층 (comm_ad_floor_info)
    # 2. 공급 및 전용면적 (comm_ad_area_exclusive, comm_ad_area_contract)
    # 3. 추천업종 (comm_ad_recommended_use / comm_lease_spec2) -> 방수/욕실수 대체!
    # 4. 방향 (comm_ad_direction)
    # -------------------------------------------------------------
    fl_val = str(st.session_state.get("comm_ad_floor_info", "")).strip()
    if not fl_val or fl_val == "-":
        fl_val = "1층 / 총 5층"

    exc_m2 = str(st.session_state.get("comm_ad_area_exclusive", "")).strip()
    con_m2 = str(st.session_state.get("comm_ad_area_contract", "")).strip()
    if exc_m2 and con_m2:
        try:
            exc_f = float(exc_m2.replace(",", ""))
            con_f = float(con_m2.replace(",", ""))
            exc_d = f"{int(exc_f)}" if exc_f.is_integer() else f"{exc_f:.2f}".rstrip("0").rstrip(".")
            con_d = f"{int(con_f)}" if con_f.is_integer() else f"{con_f:.2f}".rstrip("0").rstrip(".")
            area_val = f"전용 {exc_d}㎡ / 계약 {con_d}㎡"
        except Exception:
            area_val = f"전용 {exc_m2}㎡ / 계약 {con_m2}㎡"
    elif exc_m2:
        try:
            exc_f = float(exc_m2.replace(",", ""))
            exc_d = f"{int(exc_f)}" if exc_f.is_integer() else f"{exc_f:.2f}".rstrip("0").rstrip(".")
            area_val = f"전용 {exc_d}㎡"
        except Exception:
            area_val = f"전용 {exc_m2}㎡"
    else:
        s1 = sanitize_area_to_m2(st.session_state.get("comm_lease_spec1", ""))
        area_val = s1.split("|")[0].strip() if "|" in s1 else "전용 66.12㎡ / 계약 82.64㎡"

    recom_val = str(st.session_state.get("comm_ad_recommended_use", "")).strip()
    if not recom_val or recom_val == "-":
        s2 = st.session_state.get("comm_lease_spec2", "")
        if "추천" in s2:
            recom_val = re.sub(r"^추천\s*[:|]?\s*", "", s2).strip()
        elif s2:
            recom_val = s2.strip()
    if not recom_val:
        recom_val = "카페 · 음식점 · 판매점"

    dir_val = str(st.session_state.get("comm_ad_direction", "")).strip()
    if not dir_val or dir_val == "-":
        dir_val = "남향 (주된 출입구 기준)"

    comm_cards_sig = (
        st.session_state.get("comm_ad_floor_info", ""),
        st.session_state.get("comm_ad_area_exclusive", ""),
        st.session_state.get("comm_ad_area_contract", ""),
        st.session_state.get("comm_ad_recommended_use", ""),
        st.session_state.get("comm_ad_direction", "")
    )
    if st.session_state.get("_last_comm_cards_sig") != comm_cards_sig or "poster_comm_card_floor" not in st.session_state:
        st.session_state["poster_comm_card_floor"] = fl_val
        st.session_state["poster_comm_card_area"] = area_val
        st.session_state["poster_comm_card_recom"] = recom_val
        st.session_state["poster_comm_card_dir"] = dir_val
        st.session_state["_last_comm_cards_sig"] = comm_cards_sig

    comm_custom_cards = [
        ("해당층 / 총층", st.session_state.get("poster_comm_card_floor", fl_val)),
        ("공급 및 전용면적", st.session_state.get("poster_comm_card_area", area_val)),
        ("추천업종", st.session_state.get("poster_comm_card_recom", recom_val)),
        ("방향 (출입구 기준)", st.session_state.get("poster_comm_card_dir", dir_val))
    ]

    all_designs = load_all_designs()
    selected_comm_design = all_designs[0] if all_designs else {
        "primary_color": "#DAA844",
        "accent_color": "#B8860B",
        "card_bg": "#181C24"
    }
    cur_dname = st.session_state.get("comm_thumb_design_selector")
    if cur_dname:
        selected_comm_design = get_design_by_name(cur_dname)

    with col_l:
        with st.spinner("상가 창문 부착용 150DPI A4 포스터 렌더링 중..."):
            comm_a4_poster_img = render_a4_window_poster(
                thumbnail_img=chosen_thumb,
                bg_image=chosen_bg,
                item_no=st.session_state.get("comm_item_no", ""),
                main_title=comm_a4_title,
                sub_title=comm_a4_sub,
                feature_text=comm_a4_feature,
                trade_type=comm_a4_trade,
                price_text=comm_a4_price,
                spec_lines=comm_a4_specs,
                custom_cards=comm_custom_cards,
                office_name=st.session_state.get("comm_ad_office_name", "참좋은공인중개사사무소"),
                office_owner=st.session_state.get("comm_ad_office_owner", "신제환"),
                office_phone=st.session_state.get("comm_ad_office_phone", "010-9667-4201"),
                office_reg_no=st.session_state.get("comm_ad_office_reg_no", "제 26530-2026-00009 호"),
                office_address=st.session_state.get("comm_ad_office_address", "부산광역시 사상구 강선로 9, 1층"),
                is_commercial=True,
                bg_zoom=st.session_state.get("comm_poster_zoom_slider", 1.0),
                bg_offset_x=st.session_state.get("comm_poster_off_x", 0),
                bg_offset_y=st.session_state.get("comm_poster_off_y", 0),
                office_tel=st.session_state.get("poster_comm_office_tel") or st.session_state.get("comm_office_tel_input", "010-9667-4201"),
                assistant_phone=st.session_state.get("comm_custom_contact_text") or st.session_state.get("comm_assistant_phone_input", "기타 상담문의"),
                primary_color_override=selected_comm_design.get("primary_color", "#DAA844"),
                accent_color_override=selected_comm_design.get("accent_color", "#B8860B")
            )
        st.image(comm_a4_poster_img, caption="상가 유리창 부착용 A4 브리핑 포스터 (150 DPI 고화질)", use_container_width=True)

        st.markdown("""
        <div style="font-size:13px; color:#2D3748; background:#F8FAFC; border:1px solid #E2E8F0; padding:12px 14px; border-radius:8px; margin-top:12px; line-height:1.6;">
            💡 <b>창문 부착 인쇄 팁:</b><br/>
            1. 우측 <b>[원클릭 즉시 인쇄]</b>를 누르시면 프린터 인쇄창(Ctrl+P)이 즉시 호출됩니다.<br/>
            2. 인쇄 대화상자에서 용지 방향을 <b>'세로'</b>로 하시고 <b>'용지에 맞춤'</b>을 체크하시면 A4 용지에 여백 없이 선명히 인쇄됩니다!<br/>
            3. 인쇄 후 유리창 안쪽에 부착하시면 지나가는 고객의 시선을 100% 사로잡습니다.
        </div>
        """, unsafe_allow_html=True)

    with col_r:
        clean_comm_title = re.sub(r'[\\/*?:"<>|]', "", comm_a4_title).strip()
        clean_comm_price = re.sub(r'[\\/*?:"<>|]', "", comm_a4_price).strip()
        comm_a4_name = f"창문부착용_상가포스터_{clean_comm_title}_{clean_comm_price}.png"

        c_a4_io = io.BytesIO()
        comm_a4_poster_img.save(c_a4_io, format="PNG", quality=95)
        comm_a4_bytes = c_a4_io.getvalue()

        st.session_state["_bundle_poster_bytes_comm"] = (comm_a4_bytes, comm_a4_name)

        st.markdown("### 🖨️ 포스터 출력 및 파일 저장")
        render_download_save_controller(
            file_bytes=comm_a4_bytes,
            default_filename=comm_a4_name,
            label_download="📥 150DPI A4 포스터 파일 저장",
            key_prefix="poster_page_comm",
            is_poster=True,
            print_bytes=comm_a4_bytes
        )

        with st.expander("🖼️ 창문 포스터 배경 이미지 (썸네일 자동 연동 & 5개 슬롯 갤러리)", expanded=True):
            slot_options = [
                "🔄 썸네일과 동일하게 자동 연동 (사진·임차/매매 일치)",
                "🎨 블로그 완성 썸네일 전체 (디자인 포함)",
                "📸 썸네일에 넣었던 현장 사진",
                "☕ 슬롯 2: 세련된 1층 코너 카페·상가",
                "🏢 슬롯 3: 모던 글래스 상가 빌딩",
                "🏬 슬롯 1: 야경 코너 상가 빌딩",
                "🛍️ 슬롯 4: 모던 스트리트 상가 전경",
                "📁 슬롯 5: 소장님 직접 등록 상가 사진"
            ]
            current_choice = st.session_state.get("comm_poster_photo_choice", slot_options[0])
            c_idx = slot_options.index(current_choice) if current_choice in slot_options else 0
            st.radio(
                "포스터에 넣을 배경 이미지 선택",
                slot_options,
                index=c_idx,
                key="comm_poster_photo_choice"
            )

            st.markdown("---")
            st.markdown("#### 📂 5개 슬롯 사진 등록 및 교체 (원클릭 이미지 칸)")
            st.caption("각 슬롯별로 원하시는 상가 현장 사진을 자유롭게 업로드하여 영구 저장 및 교체할 수 있습니다.")

            slot_tabs = st.tabs(["슬롯 1", "슬롯 2", "슬롯 3", "슬롯 4", "슬롯 5"])
            slot_defaults = [
                ("sample_comm_corner_night.jpg", "야경 코너 상가"),
                ("sample_comm_lease.jpg", "세련된 1층 코너 카페·상가"),
                ("sample_comm_sale.jpg", "모던 글래스 상가 빌딩"),
                ("sample_comm_modern_facade.jpg", "모던 스트리트"),
                ("sample_comm_lease.jpg", "직접 등록 슬롯")
            ]

            for s_idx, (stab, (def_fn, slot_label)) in enumerate(zip(slot_tabs, slot_defaults), start=1):
                with stab:
                    c_up1, c_up2 = st.columns([1.1, 1.9])
                    s_bytes = get_comm_slot_image_bytes(s_idx, def_fn)
                    with c_up1:
                        if s_bytes:
                            st.image(s_bytes, caption=f"슬롯 {s_idx} 현재 사진", use_container_width=True)
                    with c_up2:
                        up_f = st.file_uploader(
                            f"슬롯 {s_idx} 새 사진 등록",
                            type=["jpg", "jpeg", "png", "webp"],
                            key=f"comm_slot_{s_idx}_file_uploader"
                        )
                        if up_f:
                            st.session_state[f"saved_comm_slot_{s_idx}_bytes"] = up_f.getvalue()
                            st.success(f"🎉 슬롯 {s_idx}에 새 사진이 성공적으로 등록되었습니다!")
                        if st.session_state.get(f"saved_comm_slot_{s_idx}_bytes"):
                            if st.button(f"🔄 슬롯 {s_idx} 초기화", key=f"btn_reset_slot_{s_idx}"):
                                st.session_state.pop(f"saved_comm_slot_{s_idx}_bytes", None)
                                st.rerun()

            st.markdown("---")
            st.markdown("#### 🔍 사진 구도 및 위치 미세 조정")
            st.slider("사진 확대/축소", 0.6, 2.0, 1.0, 0.05, key="comm_poster_zoom_slider")
            c_pz1, c_pz2 = st.columns(2)
            with c_pz1:
                st.slider("사진 좌우 이동 (px)", -400, 400, 0, 10, key="comm_poster_off_x")
            with c_pz2:
                st.slider("사진 상하 이동 (px)", -400, 400, 0, 10, key="comm_poster_off_y")

        with st.expander("📋 상가 창문전단지 4대 핵심 카드 개별 수정 (해당층·면적·추천업종·방향)", expanded=True):
            st.caption("중개대상물표시 정보에서 실시간으로 자동 연동되었습니다. 전단지 출력에 맞게 각 항목을 자유롭게 직접 수정할 수 있습니다.")
            c_crd1, c_crd2 = st.columns(2)
            with c_crd1:
                st.text_input("🏢 ① 해당층 / 총층", key="poster_comm_card_floor", help="중개대상물 04번 해당층 정보 자동 연동")
                st.text_input("🏷️ ③ 추천업종 (방수/욕실수 대체)", key="poster_comm_card_recom", help="중개대상물 12번 추천업종 정보 자동 연동")
            with c_crd2:
                st.text_input("📐 ② 공급 및 전용면적", key="poster_comm_card_area", help="중개대상물 02번 면적 정보 자동 연동")
                st.text_input("🧭 ④ 방향 (출입구 기준)", key="poster_comm_card_dir", help="중개대상물 09번 방향 정보 자동 연동")

            if st.button("🔄 중개대상물표시 원본 데이터로 다시 불러오기", key="btn_comm_cards_reload", use_container_width=True):
                st.session_state["poster_comm_card_floor"] = fl_val
                st.session_state["poster_comm_card_area"] = area_val
                st.session_state["poster_comm_card_recom"] = recom_val
                st.session_state["poster_comm_card_dir"] = dir_val
                st.rerun()

        with st.expander("🛠️ 상가 포스터 주요 문구 간편 수정", expanded=True):
            st.markdown("#### ☎️ 하단 연락처 및 상담 문의 문구")
            c_cm_t1, c_cm_t2 = st.columns(2)
            with c_cm_t1:
                st.text_input(
                    "📞 대표 사무실 연락처",
                    key="poster_comm_office_tel",
                    value=st.session_state.get("poster_comm_office_tel") or st.session_state.get("comm_office_tel_input", "010-9667-4201"),
                    help="포스터 하단 좌측 대형 옐로우 골드로 표시됩니다."
                )
            with c_cm_t2:
                st.text_input(
                    "👤 우측 상담/담당자 문구 (직접 입력)",
                    key="comm_custom_contact_text",
                    value=st.session_state.get("comm_custom_contact_text", "기타 상담문의"),
                    placeholder="예: 담당자 하승원팀장 010-9605-1030 또는 기타 상담문의",
                    help="포스터 하단 우측 뱃지에 동일한 크기로 표시됩니다. 소속공인중개사 이름 및 직통번호를 자유롭게 입력하세요."
                )
            st.markdown("---")
            if not is_comm_sale:
                st.text_input("🏢 상가 메인 타이틀", key="poster_comm_l_title")
                st.text_input("📍 상단 강조 카피", key="poster_comm_l_sub")
                st.text_input("✨ 캡슐 뱃지 문구", key="poster_comm_l_feat")
                st.text_input("💰 1행 스펙 (보증금/월세)", key="poster_comm_l_price")
                if st.session_state.pop("_poster_comm_l_sync_success", False):
                    st.success("✅ 상가 임대 문구가 썸네일에 완벽하게 동기화되었습니다!")
                st.button(
                    "🔄 임대 상가 포스터 수정 동기화",
                    key="btn_sync_poster_comm_l",
                    on_click=sync_poster_to_thumbnail_comm_lease,
                    use_container_width=True
                )
            else:
                st.text_input("🏢 매매 상가 메인 타이틀", key="poster_comm_s_title")
                st.text_input("📍 상단 좌측 뱃지", key="poster_comm_s_sub")
                st.text_input("💰 메인 강조 문구 (수익률)", key="poster_comm_s_price")
                if st.session_state.pop("_poster_comm_s_sync_success", False):
                    st.success("✅ 상가 매매 문구가 썸네일에 완벽하게 동기화되었습니다!")
                st.button(
                    "🔄 매매 상가 포스터 수정 동기화",
                    key="btn_sync_poster_comm_s",
                    on_click=sync_poster_to_thumbnail_comm_sale,
                    use_container_width=True
                )

            render_quick_save_bar(prop_type="comm", key_prefix="comm_poster_bottom")


def render_tab_factory_poster():
    st.markdown("""
    <div style="background-color: #F8F9FB; border-left: 4px solid #3182CE; padding: 12px 18px; border-radius: 6px; margin-bottom: 20px;">
        <span style="font-size: 15px; font-weight: 700; color: #1E2022;">
            🖨️ 공장 / 창고 / 나대지 창문 부착용 A4 포스터 (150 DPI 최적화)
        </span><br/>
        <span style="font-size: 13px; color: #6C757D;">
            중개사무소 유리창에 부착 시 지나가는 고객의 시선을 사로잡는 인쇄용 브리핑 포스터입니다. 원클릭 즉시 인쇄(Ctrl+P) 또는 150DPI 고화질 저장이 지원됩니다.
        </span>
    </div>
    """, unsafe_allow_html=True)

    # 썸네일에서 변경된 내용이 있는 경우 포스터 입력 세션에 자동 반영
    factory_thumb_sig = (
        st.session_state.get("factory_item_no", ""),
        st.session_state.get("factory_main_title", ""),
        st.session_state.get("factory_sub_title", ""),
        st.session_state.get("factory_feature_text", ""),
        st.session_state.get("factory_trade_type", ""),
        st.session_state.get("factory_price_text", "")
    )
    if st.session_state.get("_last_factory_thumb_sig") != factory_thumb_sig or "poster_factory_main_title" not in st.session_state:
        st.session_state["poster_factory_item_no"] = st.session_state.get("factory_item_no", "")
        st.session_state["poster_factory_main_title"] = st.session_state.get("factory_main_title", "사상 감전동 특급 공장")
        st.session_state["poster_factory_sub_title"] = st.session_state.get("factory_sub_title", "사상공단 대로변 인접")
        st.session_state["poster_factory_feature"] = st.session_state.get("factory_feature_text", "")
        st.session_state["poster_factory_trade_type"] = st.session_state.get("factory_trade_type", "매매")
        st.session_state["poster_factory_price"] = st.session_state.get("factory_price_text", "18억 5천")
        st.session_state["_last_factory_thumb_sig"] = factory_thumb_sig

    col_l, col_r = st.columns([1.2, 1.1])
    
    uploaded_factory_bg = st.session_state.get("saved_factory_uploaded_bg")
    factory_specs = [
        st.session_state.factory_spec1,
        st.session_state.factory_spec2,
        st.session_state.factory_spec3,
        st.session_state.factory_spec4,
        st.session_state.factory_spec5
    ]
    all_designs = load_all_designs()
    selected_design = all_designs[0] if all_designs else {
        "primary_color": "#3182CE",
        "accent_color": "#2B6CB0",
        "card_bg": "#FFFFFF"
    }
    cur_dname = st.session_state.get("factory_thumb_design_selector")
    if cur_dname:
        selected_design = get_design_by_name(cur_dname)

    p_f_item = st.session_state.get("poster_factory_item_no", st.session_state.get("factory_item_no", ""))
    p_f_title = st.session_state.get("poster_factory_main_title", st.session_state.get("factory_main_title", "사상 감전동 특급 공장"))
    p_f_sub = st.session_state.get("poster_factory_sub_title", st.session_state.get("factory_sub_title", "사상공단 대로변 인접"))
    p_f_feature = st.session_state.get("poster_factory_feature", st.session_state.get("factory_feature_text", ""))
    p_f_trade = st.session_state.get("poster_factory_trade_type", st.session_state.get("factory_trade_type", "매매"))
    p_f_price = st.session_state.get("poster_factory_price", st.session_state.get("factory_price_text", "18억 5천"))

    with col_l:
        with st.spinner("창문 부착용 150DPI A4 포스터 렌더링 중..."):
            factory_a4_img = render_a4_window_poster(
                bg_image=uploaded_factory_bg,
                item_no=p_f_item,
                main_title=p_f_title,
                sub_title=p_f_sub,
                feature_text=p_f_feature,
                trade_type=p_f_trade,
                price_text=p_f_price,
                spec_lines=factory_specs,
                office_name=st.session_state.get("ad_office_name", "참좋은공인중개사사무소"),
                office_owner=st.session_state.get("ad_office_owner", "신제환"),
                office_phone=st.session_state.get("ad_office_phone", "010-9667-4201"),
                office_reg_no=st.session_state.get("ad_office_reg_no", "제 26530-2026-00009 호"),
                office_address=st.session_state.get("ad_office_address", "부산광역시 사상구 강선로 9, 1층"),
                is_commercial=False,
                office_tel=st.session_state.get("poster_factory_office_tel") or st.session_state.get("factory_office_tel", "010-9667-4201"),
                assistant_phone=st.session_state.get("factory_custom_contact_text") or st.session_state.get("factory_assistant_phone", "기타 상담문의"),
                primary_color_override=selected_design.get("primary_color", "#3182CE"),
                accent_color_override=selected_design.get("accent_color", "#2B6CB0")
            )
        st.image(factory_a4_img, caption="공장 창문 부착용 A4 포스터 (150 DPI 고화질)", use_container_width=True)

        st.markdown("""
        <div style="font-size:13px; color:#2D3748; background:#F8FAFC; border:1px solid #E2E8F0; padding:12px 14px; border-radius:8px; margin-top:12px; line-height:1.6;">
            💡 <b>창문 부착 인쇄 팁:</b><br/>
            1. 우측 <b>[원클릭 즉시 인쇄]</b>를 누르시면 프린터 인쇄창(Ctrl+P)이 즉시 호출됩니다.<br/>
            2. 인쇄 대화상자에서 용지 방향을 <b>'세로'</b>로 하시고 <b>'용지에 맞춤'</b>을 체크하시면 A4 용지에 여백 없이 선명히 인쇄됩니다!<br/>
            3. 인쇄 후 유리창 안쪽에 부착하시면 지나가는 고객의 시선을 100% 사로잡습니다.
        </div>
        """, unsafe_allow_html=True)

    with col_r:
        clean_f_title = re.sub(r'[\\/*?:"<>|]', "", p_f_title).strip()
        clean_f_price = re.sub(r'[\\/*?:"<>|]', "", p_f_price).strip()
        factory_a4_name = f"창문부착용_공장포스터_{clean_f_title}_{clean_f_price}.png"

        f_a4_io = io.BytesIO()
        factory_a4_img.save(f_a4_io, format="PNG", quality=95)
        factory_a4_bytes = f_a4_io.getvalue()

        st.session_state["_bundle_poster_bytes_factory"] = (factory_a4_bytes, factory_a4_name)

        st.markdown("### 🖨️ 포스터 출력 및 파일 저장")
        render_download_save_controller(
            file_bytes=factory_a4_bytes,
            default_filename=factory_a4_name,
            label_download="📥 150DPI A4 포스터 파일 저장",
            key_prefix="poster_page_factory",
            is_poster=True,
            print_bytes=factory_a4_bytes
        )

        with st.expander("🛠️ 공장 포스터 주요 문구 간편 수정", expanded=True):
            st.text_input("🏷️ 물건 번호", key="poster_factory_item_no")
            st.text_input("🏭 메인 타이틀 (공장명)", key="poster_factory_main_title")
            st.text_input("📍 서브 타이틀 (위치/도로)", key="poster_factory_sub_title")
            st.text_input("✨ 매물 핵심 특징", key="poster_factory_feature")
            
            cp1, cp2 = st.columns(2)
            with cp1:
                trade_opts = ["매매", "월세", "임대", "급매"]
                cur_trade = st.session_state.get("poster_factory_trade_type", "매매")
                t_idx = trade_opts.index(cur_trade) if cur_trade in trade_opts else 0
                st.selectbox("거래 형태", trade_opts, key="poster_factory_trade_type", index=t_idx)
            with cp2:
                st.text_input("금액", key="poster_factory_price")

            st.markdown("---")
            st.markdown("#### ☎️ 하단 연락처 및 상담 문의 문구")
            c_fc_t1, c_fc_t2 = st.columns(2)
            with c_fc_t1:
                st.text_input(
                    "📞 대표 사무실 연락처",
                    key="poster_factory_office_tel",
                    value=st.session_state.get("poster_factory_office_tel") or st.session_state.get("factory_office_tel", "010-9667-4201")
                )
            with c_fc_t2:
                st.text_input("👤 우측 상담/담당자 문구 (직접 입력)", key="factory_custom_contact_text", value=st.session_state.get("factory_custom_contact_text", "기타 상담문의"), placeholder="예: 담당자 하승원팀장 010-9605-1030 또는 기타 상담문의")

            if st.session_state.pop("_poster_factory_sync_success", False):
                st.success("✅ 공장 포스터 수정 내용이 썸네일과 점검 항목에 완벽하게 동기화되었습니다!")

            st.button(
                "🔄 공장 포스터 수정 내용 동기화 적용",
                key="btn_sync_poster_factory",
                on_click=sync_poster_to_thumbnail_factory,
                use_container_width=True
            )

            render_quick_save_bar(prop_type="factory", key_prefix="factory_poster_bottom")


def _build_current_apt_snapshot() -> dict:
    """화면에 이미 입력/크롤링된 실제 아파트 매물 정보(초기 예시 제외)를 스냅샷으로 수집합니다."""
    is_default = (
        st.session_state.get("ad_price_text") == DEFAULT_SPEC.get("price_text")
        and st.session_state.get("ad_approval_date") == DEFAULT_SPEC.get("approval_date")
    )
    if is_default:
        return {}
    return {
        "location": st.session_state.get("ad_location", ""),
        "area_supply": st.session_state.get("ad_area_supply", ""),
        "area_exclusive": st.session_state.get("ad_area_exclusive", ""),
        "floor_info": st.session_state.get("ad_floor_info", ""),
        "room_bath": st.session_state.get("ad_room_bath", ""),
        "maintenance_fee": st.session_state.get("ad_maintenance_fee", ""),
        "maintenance_detail": st.session_state.get("ad_maintenance_detail", ""),
        "trade_type": st.session_state.get("ad_trade_type", ""),
        "price_text": st.session_state.get("ad_price_text", ""),
        "direction": st.session_state.get("ad_direction", ""),
        "entrance_type": st.session_state.get("ad_entrance_type", ""),
        "heating": st.session_state.get("ad_heating", ""),
        "move_in_date": st.session_state.get("ad_move_in_date", ""),
        "parking": st.session_state.get("ad_parking", ""),
        "households": st.session_state.get("ad_households", ""),
        "building_use": st.session_state.get("ad_building_use", ""),
        "approval_date": st.session_state.get("ad_approval_date", ""),
    }


def _build_current_comm_snapshot() -> dict:
    """화면에 이미 입력/크롤링된 실제 상가 매물 정보(초기 추천 예시 제외)를 스냅샷으로 수집합니다."""
    def _non_sample(field_k: str) -> str:
        cur = str(st.session_state.get(f"comm_ad_{field_k}", "") or "").strip()
        samples = {
            str(DEFAULT_COMMERCIAL_SPEC_LEASE.get(field_k, "") or "").strip(),
            str(DEFAULT_COMMERCIAL_SPEC_SALE.get(field_k, "") or "").strip(),
        }
        samples.discard("")
        return "" if cur in samples else cur

    snap = {
        "location": _non_sample("location"),
        "area_exclusive": _non_sample("area_exclusive"),
        "area_supply": _non_sample("area_contract"),
        "area_contract": _non_sample("area_contract"),
        "floor_info": _non_sample("floor_info"),
        "trade_type": str(st.session_state.get("comm_ad_trade_type", "") or "").strip(),
        "price_text": _non_sample("price_text"),
        "premium_fee": _non_sample("premium_fee"),
        "direction": _non_sample("direction"),
        "move_in_date": _non_sample("move_in_date"),
        "parking": _non_sample("parking"),
        "building_use": _non_sample("building_use"),
        "zone_region": _non_sample("zone_region"),
        "zone_district": _non_sample("zone_district"),
        "structure": _non_sample("structure"),
        "approval_date": _non_sample("approval_date"),
        "maintenance_fee": _non_sample("maintenance_fee"),
        "maintenance_detail": _non_sample("maintenance_detail"),
        "facility_info": _non_sample("facility_info"),
        "restroom": _non_sample("restroom"),
    }
    if not any(snap.get(k) for k in ("price_text", "area_exclusive", "location", "building_use")):
        return {}
    return snap


# ====================================================
# [ 탭 2-1 ] 아파트 네이버 광고 & 중개대상물 표시 생성기
# ====================================================
def render_tab_apt_ad():
    st.markdown("""
    <div style="background-color: #F8F9FB; border-left: 4px solid #F48A26; padding: 12px 18px; border-radius: 6px; margin-bottom: 20px;">
        <span style="font-size: 15px; font-weight: 700; color: #1E2022;">
            📝 아파트 매물 인터넷 표시·광고 점검표 (네이버 부동산 광고 입력 순서 16개 항목)
        </span><br/>
        <span style="font-size: 13px; color: #6C757D;">
            네이버 부동산 매물 등록창의 항목 순서와 1:1로 일치하여, 화면을 보면서 빠르고 정확하게 광고를 등록할 수 있습니다.
        </span>
    </div>
    """, unsafe_allow_html=True)

    # 최근 자동완성 성공 알림 배너
    if st.session_state.get("last_applied_msg"):
        st.success(st.session_state["last_applied_msg"])

    # ----------------------------------------------------
    # 🌐 [요구사항 2] 네이버 부동산 매물 연동 (복사 텍스트 & 매물번호)
    # ----------------------------------------------------
    with st.expander("🌐 [원클릭 1초 자동완성] 네이버 부동산 매물 연동 (클립보드 복사 & 매물번호)", expanded=True):
        st.markdown("""
        <div style="font-size:14px; color:#1A365D; background:#EBF8FF; border:1px solid #BEE3F8; padding:10px 14px; border-radius:8px; margin-bottom:12px;">
            🔗 네이버 부동산의 <b>화면 복사 텍스트</b>를 붙여넣거나 <b>매물 번호</b>를 입력하시면, 
            실시간으로 <b>매물명, 거래가격, 층수, 전용/공급면적, 방수, 방향, 주차대수, 준공일 등 16대 점검항목</b>과 <b>블로그 썸네일</b>을 1초 만에 자동 완성합니다!
        </div>
        """, unsafe_allow_html=True)

        tab_crawl_num, tab_crawl_txt = st.tabs([
            "🔍 네이버 매물번호 / URL 크롤링",
            "📋 네이버 화면 복사 텍스트 붙여넣기 (가장 확실 & 1초 완성! 추천)"
        ])

        with tab_crawl_num:
            c_cr_in, c_cr_btn = st.columns([2.5, 1])
            with c_cr_in:
                input_article_val = st.text_input(
                    "네이버 부동산 매물 번호 또는 URL",
                    placeholder="예: 2428591234 또는 https://fin.land.naver.com/articles/2428591234",
                    help="네이버 부동산 매물 번호(10자리 내외) 또는 브라우저 주소창 링크를 붙여넣으세요.",
                    key="input_naver_article_no"
                )
            with c_cr_btn:
                st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
                btn_do_crawl = st.button("🚀 1초 크롤링 시도", type="primary", use_container_width=True, key="btn_crawl_naver")

            up_crawl_bldg_doc = st.file_uploader(
                "📄 [선택] 건축물대장(표제부/전유부) PDF 함께 올리기 (건축물대장 기준 최우선 반영)",
                type=["pdf"],
                accept_multiple_files=True,
                help="매물 번호와 건축물대장 PDF를 함께 올리시면, 가격/방향/관리비 등은 네이버에서 가져오고 소재지/면적/층수/주차/세대수/준공일 등 법적 필수 항목은 건축물대장 기준으로 100% 최우선 반영됩니다.",
                key="crawl_with_bldg_doc_pdf"
            )

            # 매물번호만 입력하고 엔터를 치거나(공적장부 미첨부), PDF를 함께 올린 경우 모두 자동으로 크롤링(+대장 병합) 즉시 실행
            crawl_fuse_sig = ""
            pdf_sig_part = "NO_PDF"
            if input_article_val.strip() and extract_article_number(input_article_val.strip()):
                pdf_sig_part = "-".join([f"{f.name}_{f.size}" for f in up_crawl_bldg_doc]) if up_crawl_bldg_doc else "NO_PDF"
                crawl_fuse_sig = f"{input_article_val.strip()}|{pdf_sig_part}"
            auto_fuse_now = bool(crawl_fuse_sig) and _should_auto_fuse(
                st.session_state.get("last_crawl_fuse_sig", ""), input_article_val.strip(), pdf_sig_part
            )

            if btn_do_crawl or auto_fuse_now:
                if input_article_val.strip():
                    with st.spinner("네이버 부동산 매물 정보 실시간 조회 중..."):
                        is_ok, msg, c_data = crawl_naver_article(input_article_val.strip())
                        if is_ok:
                            applied_data = c_data
                            extra_note = ""
                            active_apt_pdfs = up_crawl_bldg_doc or st.session_state.get("doc_multi_pdf_uploader_key") or []
                            if active_apt_pdfs:
                                with st.spinner("함께 업로드된 건축물대장/토지이용계획원 PDF 분석 및 스마트 융합 중..."):
                                    try:
                                        _, doc_res = _parse_uploaded_official_docs(active_apt_pdfs)
                                        if doc_res:
                                            applied_data = merge_crawled_and_document_data(c_data, doc_res)
                                            extra_note = " 🏛️ [건축물대장·매물번호 스마트 융합 완료]"
                                    except Exception as doc_err:
                                        extra_note = f" (※ 공적서류 분석 알림: {doc_err})"
                            if crawl_fuse_sig:
                                st.session_state["last_crawl_fuse_sig"] = crawl_fuse_sig

                            maint_note = "" if applied_data.get("maintenance_fee") else " (※ 네이버 보안 정책상 관리비 금액만 암호화 분리되어 있어 부과기준만 먼저 채워졌습니다. 아래 '05. 월 관리비' 칸에 금액만 입력해 주세요!)"
                            queue_state_update("apply_apt", data=applied_data, clean_previous=True, success_msg=f"🎉 {msg}{extra_note} 16대 점검항목과 썸네일에 즉시 자동 반영되었습니다.{maint_note}", target_tab="📝 ③ 아파트 중개대상물 표시")
                        else:
                            if crawl_fuse_sig:
                                st.session_state["last_crawl_fuse_sig"] = crawl_fuse_sig
                            st.error(f"⚠️ {msg}")
                else:
                    st.warning("매물 번호 또는 매물 링크 URL을 입력해주세요.")

        with tab_crawl_txt:
            st.markdown("""
            <div style="font-size:13px; color:#2B6CB0; background:#EBF8FF; border:1px solid #BEE3F8; padding:8px 12px; border-radius:6px; margin-bottom:8px;">
                💡 <b>1초 자동완성 방법:</b> 네이버 부동산 매물 화면에서 마우스로 매물 정보 영역(매물명, 가격, 면적, 층수 등)을 드래그 복사(Ctrl+C)하여 아래에 붙여넣으세요! 네이버 봇 차단 없이 100% 즉시 반영됩니다.
            </div>
            """, unsafe_allow_html=True)
            clip_article_text = st.text_area(
                "네이버 부동산 매물 상세 복사 텍스트",
                height=120,
                placeholder="예:\n사상 중흥S-클래스 105동 매매 6억 2,000만원\n아파트 공급 111.42㎡ / 전용 79.85㎡, 25/36층, 남동향\n관리비 18만원, 방수/욕실수 3/2개...",
                key="input_naver_clip_text"
            )
            if st.button("⚡ 붙여넣은 매물 텍스트 0.1초 분석 & 16개 항목 즉시 적용", type="primary", use_container_width=True, key="btn_parse_clip_text"):
                if clip_article_text.strip():
                    parsed_clip = parse_naver_clipboard_text(clip_article_text)
                    if parsed_clip:
                        queue_state_update("apply_apt", data=parsed_clip, clean_previous=True, success_msg=f"🎉 네이버 매물 [{parsed_clip.get('main_title', '매물')}] 텍스트 분석 완료! 16대 점검항목과 썸네일에 즉시 자동 반영되었습니다.", target_tab="📝 ③ 아파트 중개대상물 표시")
                    else:
                        st.warning("붙여넣은 텍스트에서 매물 정보를 식별하지 못했습니다. 형식을 확인해주세요.")
                else:
                    st.warning("네이버 부동산 매물 상세 텍스트를 먼저 붙여넣어 주세요.")

    # ----------------------------------------------------
    # 📄 [요구사항 1] 공적서류 (집합건물 표제부/전유부, 토지대장) 자동 분석
    # ----------------------------------------------------
    with st.expander("📄 [원클릭 1초 자동완성] 건축물대장 (표제부 / 전유부) & 공적서류 분석", expanded=True):
        st.markdown("""
        <div style="font-size:14px; color:#2D3748; margin-bottom:10px;">
            정부24, 세움터, 일사편리에서 발급받은 <b>건축물대장(표제부/전유부)</b>, <b>토지대장</b>, <b>토지이용계획원</b> PDF 파일을 올리시면 
            <b>소재지, 면적, 층수, 용도, 준공일, 주차, 세대수</b>가 16개 항목에 1초 만에 자동 완성됩니다!<br/>
            <span style="color:#C53030; font-weight:700;">🏢 집합건물의 경우 표제부와 전유부를 함께 올리시면 건물 전체 정보와 호실 정보가 완벽하게 결합(Merge)됩니다.</span>
        </div>
        """, unsafe_allow_html=True)

        tab_doc_smart, tab_doc_split, tab_doc_txt = st.tabs([
            "📁 스마트 다중/통합 PDF 업로드 (표제부+전유부 자동 병합)",
            "🏢 표제부 & 🚪 전유부 2단계 분리 업로드 (집합건물 전용)",
            "📋 서류 텍스트 직접 붙여넣기 (정부24 보안문서 100% 대응)"
        ])

        # [탭 1] 스마트 통합/다중 업로드
        with tab_doc_smart:
            uploaded_docs = st.file_uploader(
                "건축물대장(표제부, 전유부) / 토지대장 PDF 서류를 드래그하여 놓으세요 (복수 선택 지원)",
                type=["pdf"],
                accept_multiple_files=True,
                help="표제부와 전유부 PDF를 2개 모두 선택하거나 드래그하시면 자동으로 각각 분석하여 하나의 완벽한 점검표로 병합합니다.",
                key="doc_multi_pdf_uploader_key"
            )
            if uploaded_docs:
                upload_sig = "-".join([f"{f.name}_{f.size}" for f in uploaded_docs])
                if st.session_state.get("last_smart_upload_sig") != upload_sig:
                    try:
                        with st.spinner("공적서류 정밀 분석 및 16대 항목 자동 반영 중..."):
                            doc_parsed_result = None
                            doc_parsed_type = ""
                            if len(uploaded_docs) == 1:
                                doc_parsed_type, doc_parsed_result, _ = parse_official_document(uploaded_docs[0], uploaded_docs[0].name)
                            else:
                                title_data = {}
                                exclusive_data = {}
                                land_use_data = {}
                                land_reg_data = {}
                                other_bldg_data = {}
                                types_found = []

                                for u_file in uploaded_docs:
                                    p_type, p_res, _ = parse_official_document(u_file, u_file.name)
                                    types_found.append(p_type)
                                    if "토지이용계획" in p_type:
                                        land_use_data.update(p_res)
                                    elif "토지대장" in p_type:
                                        land_reg_data.update(p_res)
                                    elif "전유부" in p_type:
                                        exclusive_data.update(p_res)
                                    elif "표제부" in p_type or "총괄" in p_type:
                                        title_data.update(p_res)
                                    else:
                                        other_bldg_data.update(p_res)

                                # 1단계: 건축물대장 통합
                                if title_data and exclusive_data:
                                    b_merged = merge_building_registers(title_data, exclusive_data)
                                elif title_data:
                                    b_merged = title_data
                                elif exclusive_data:
                                    b_merged = exclusive_data
                                elif other_bldg_data:
                                    b_merged = other_bldg_data
                                else:
                                    b_merged = {}

                                # 2단계: 건축물대장 + 토지서류 융합
                                if b_merged and (land_use_data or land_reg_data):
                                    doc_parsed_result = merge_building_and_land_documents(b_merged, land_use_data=land_use_data, land_reg_data=land_reg_data)
                                    doc_parsed_type = "건축물대장 + 토지서류 융합 분석 완료"
                                elif b_merged:
                                    doc_parsed_result = b_merged
                                    doc_parsed_type = "집합건축물대장 (표제부 + 전유부 통합완료)" if (title_data and exclusive_data) else ("표제부" if title_data else "건축물대장")
                                elif land_use_data:
                                    doc_parsed_result = land_use_data
                                    doc_parsed_type = "토지이용계획확인원"
                                elif land_reg_data:
                                    doc_parsed_result = land_reg_data
                                    doc_parsed_type = "토지대장"
                                else:
                                    doc_parsed_result = other_bldg_data
                                    doc_parsed_type = ", ".join(types_found)

                            st.session_state["last_smart_upload_sig"] = upload_sig
                            if doc_parsed_result:
                                # 상단 네이버 매물번호 칸에 번호가 입력되어 있으면, 자동으로 크롤링+건축물대장 스마트 융합 실행
                                # (예시값 6억 2,000만 원 / 2023년 07월 28일 잔존 및 OCR 주소 덮어쓰기 원천 방지)
                                pending_art_no = str(st.session_state.get("input_naver_article_no", "") or "").strip()
                                final_doc_payload = doc_parsed_result
                                final_clean_prev = False
                                final_msg = f"🎉 [{doc_parsed_type}] 분석 완료! 16대 점검항목과 썸네일에 1초 만에 즉시 반영되었습니다."

                                if pending_art_no and extract_article_number(pending_art_no):
                                    with st.spinner("입력된 네이버 매물번호 정보와 건축물대장 스마트 융합 중..."):
                                        c_ok, c_msg, c_data = crawl_naver_article(pending_art_no)
                                        if c_ok and c_data:
                                            final_doc_payload = merge_crawled_and_document_data(c_data, doc_parsed_result)
                                            final_clean_prev = True
                                            final_msg = f"🎉 {c_msg} + 🏛️ [{doc_parsed_type}] 스마트 융합 완료! (매매가격·방향은 네이버 기준, 공부상 법적 항목은 대장 우선 반영)"
                                        else:
                                            # 크롤링 실패 시에도 기본 예시값이 남지 않도록 체크
                                            if (
                                                st.session_state.get("ad_price_text") == DEFAULT_SPEC.get("price_text")
                                                and st.session_state.get("ad_approval_date") == DEFAULT_SPEC.get("approval_date")
                                            ):
                                                final_clean_prev = True
                                else:
                                    cur_snap = _build_current_apt_snapshot()
                                    if not cur_snap:
                                        final_clean_prev = True
                                    else:
                                        final_doc_payload = merge_crawled_and_document_data(cur_snap, doc_parsed_result)
                                        final_clean_prev = False

                                queue_state_update("apply_apt", data=final_doc_payload, clean_previous=final_clean_prev, success_msg=final_msg, target_tab="📝 ③ 아파트 중개대상물 표시")
                            else:
                                st.error("⚠️ 업로드하신 PDF 서류에서 텍스트를 읽어오지 못했습니다. 정부24/세움터의 위변조 방지 보안 인쇄(DRM) 전자문서이거나 스캔 이미지일 가능성이 높습니다. 정부24 열람 화면에서 마우스로 텍스트를 복사(Ctrl+C)하여 세 번째 [📋 서류 텍스트 직접 붙여넣기] 탭에 넣어주시면 0.1초 만에 완벽하게 분석됩니다!")
                    except Exception as e:
                        st.error(f"서류 분석 중 오류가 발생했습니다: {e}")

        # [탭 2] 표제부 & 전유부 분리 업로드
        with tab_doc_split:
            col_sp_title, col_sp_excl = st.columns(2)
            with col_sp_title:
                st.markdown("""
                <div style="background:#EBF8FF; border:1px solid #90CDF4; border-radius:8px; padding:8px 12px; margin-bottom:8px;">
                    <b>🏢 1. 표제부 (총괄표제부 / 표제부)</b><br/>
                    <span style="font-size:12px; color:#4A5568;">단지명, 최고층수, 총주차대수, 세대수, 준공일, 구조</span>
                </div>
                """, unsafe_allow_html=True)
                up_title_file = st.file_uploader("표제부 PDF 업로드", type=["pdf"], key="up_split_title")

            with col_sp_excl:
                st.markdown("""
                <div style="background:#FEFCBF; border:1px solid #ECC94B; border-radius:8px; padding:8px 12px; margin-bottom:8px;">
                    <b>🚪 2. 전유부 (각 동·호수)</b><br/>
                    <span style="font-size:12px; color:#4A5568;">해당 동, 호수, 해당층, 전용면적, 주거공용면적(공급면적)</span>
                </div>
                """, unsafe_allow_html=True)
                up_excl_file = st.file_uploader("전유부 PDF 업로드", type=["pdf"], key="up_split_excl")

            if up_title_file or up_excl_file:
                split_sig = f"{getattr(up_title_file, 'name', '')}_{getattr(up_title_file, 'size', '')}_{getattr(up_excl_file, 'name', '')}_{getattr(up_excl_file, 'size', '')}"
                if st.session_state.get("last_split_upload_sig") != split_sig:
                    try:
                        with st.spinner("표제부 및 전유부 정밀 분석 중..."):
                            t_data_sp = {}
                            e_data_sp = {}
                            if up_title_file:
                                _, t_data_sp, _ = parse_official_document(up_title_file, up_title_file.name)
                            if up_excl_file:
                                _, e_data_sp, _ = parse_official_document(up_excl_file, up_excl_file.name)

                            doc_parsed_res_sp = None
                            doc_type_sp = ""
                            if t_data_sp and e_data_sp:
                                doc_parsed_res_sp = merge_building_registers(t_data_sp, e_data_sp)
                                doc_type_sp = "집합건축물대장 (표제부 + 전유부 2단계 통합 완성)"
                            elif t_data_sp:
                                doc_parsed_res_sp = t_data_sp
                                doc_type_sp = "집합건축물대장 (표제부 단독)"
                            elif e_data_sp:
                                doc_parsed_res_sp = e_data_sp
                                doc_type_sp = "집합건축물대장 (전유부 단독)"

                            st.session_state["last_split_upload_sig"] = split_sig
                            if doc_parsed_res_sp:
                                pending_art_sp = str(st.session_state.get("input_naver_article_no", "") or "").strip()
                                final_sp_payload = doc_parsed_res_sp
                                final_sp_clean = False
                                final_sp_msg = f"🎉 [{doc_type_sp}] 분석 완료! 16대 점검항목과 썸네일에 즉시 자동 반영되었습니다."

                                if pending_art_sp and extract_article_number(pending_art_sp):
                                    with st.spinner("입력된 네이버 매물번호 정보와 건축물대장 스마트 융합 중..."):
                                        c_ok, c_msg, c_data = crawl_naver_article(pending_art_sp)
                                        if c_ok and c_data:
                                            final_sp_payload = merge_crawled_and_document_data(c_data, doc_parsed_res_sp)
                                            final_sp_clean = True
                                            final_sp_msg = f"🎉 {c_msg} + 🏛️ [{doc_type_sp}] 스마트 융합 완료!"
                                else:
                                    cur_snap_sp = _build_current_apt_snapshot()
                                    if not cur_snap_sp:
                                        final_sp_clean = True
                                    else:
                                        final_sp_payload = merge_crawled_and_document_data(cur_snap_sp, doc_parsed_res_sp)

                                queue_state_update("apply_apt", data=final_sp_payload, clean_previous=final_sp_clean, success_msg=final_sp_msg, target_tab="📝 ③ 아파트 중개대상물 표시")
                            else:
                                st.error("⚠️ 분리 업로드된 PDF 파일에서 텍스트를 감지하지 못했습니다. 보안(DRM) 문서인 경우 세 번째 [📋 서류 텍스트 직접 붙여넣기] 탭을 이용해주세요!")
                    except Exception as e:
                        st.error(f"분리 서류 분석 중 오류: {e}")

        # [탭 3] 텍스트 직접 붙여넣기
        with tab_doc_txt:
            sub_txt_tab1, sub_txt_tab2 = st.tabs([
                "📋 대장 전체 텍스트(스크립트) 통째로 붙여넣기 (가장 편리 & ⭐추천)",
                "🏢 표제부 & 🚪 전유부 2칸 분리 붙여넣기 (선택)"
            ])
            with sub_txt_tab1:
                st.markdown("""
                <div style="font-size:13px; color:#2D3748; background:#F7FAFC; border:1px solid #CBD5E0; padding:8px 12px; border-radius:6px; margin-bottom:8px;">
                    💡 <b>1초 자동 분석:</b> 정부24, 세움터, 일사편리에서 열람한 건축물대장 텍스트 전체(표제부/전유부/일반대장)를 마우스로 복사(Ctrl+C)하여 아래에 그대로 붙여넣으세요! 표제부와 전유부를 자동으로 인식하여 병합합니다.
                </div>
                """, unsafe_allow_html=True)
                raw_unified_txt = st.text_area(
                    "건축물대장 전체 열람 복사 텍스트 (스크립트)",
                    height=130,
                    placeholder="대지위치: 부산시 사상구 덕포동 795\n건축물명칭: 사상 중흥S-클래스 제105동 제2501호\n층별: 25층\n전유부분 면적: 79.85㎡\n사용승인일: 2023-07-28...",
                    key="txt_raw_unified_doc"
                )
                if st.button("🔍 붙여넣은 대장 텍스트 0.1초 통합 분석 & 즉시 적용", type="primary", key="btn_parse_unified_text", use_container_width=True):
                    if raw_unified_txt.strip():
                        u_doc_type, u_doc_res = parse_raw_script_document(raw_unified_txt)
                        if u_doc_res:
                            cur_snap_u = _build_current_apt_snapshot()
                            merged_u = merge_crawled_and_document_data(cur_snap_u, u_doc_res) if cur_snap_u else u_doc_res
                            queue_state_update("apply_apt", data=merged_u, clean_previous=(not bool(cur_snap_u)), success_msg=f"🎉 [{u_doc_type}] 분석 완료! 사용승인일·총주차대수 등 공부상 항목이 대장 기준으로 반영되었습니다.", target_tab="📝 ③ 아파트 중개대상물 표시")
                        else:
                            st.warning("붙여넣은 대장 텍스트에서 건축물 정보를 식별하지 못했습니다. 내용을 확인해주세요.")
                    else:
                        st.warning("건축물대장 텍스트를 먼저 붙여넣어 주세요.")

            with sub_txt_tab2:
                col_txt_t, col_txt_e = st.columns(2)
                with col_txt_t:
                    st.markdown("<b>🏢 표제부 텍스트</b>", unsafe_allow_html=True)
                    raw_title_txt = st.text_area(
                        "표제부 열람 텍스트",
                        height=100,
                        placeholder="대지위치: 부산시 사상구 덕포동 795\n건축물명칭: 사상 중흥S-클래스\n층수: 지상 36층 / 지하 3층\n세대수: 1,572세대\n주차대수: 1,685대\n사용승인일: 2023-07-28...",
                        key="txt_raw_title"
                    )
                with col_txt_e:
                    st.markdown("<b>🚪 전유부 텍스트</b>", unsafe_allow_html=True)
                    raw_excl_txt = st.text_area(
                        "전유부 열람 텍스트",
                        height=100,
                        placeholder="건축물명칭: 제105동 제2501호\n층별: 25층\n전유부분 면적: 79.85㎡\n공용부분(계단/복도): 31.57㎡...",
                        key="txt_raw_excl"
                    )

                if st.button("🔍 분리 입력된 표제부/전유부 텍스트 분석 및 즉시 적용", type="primary", key="btn_parse_split_text", use_container_width=True):
                    t_parsed = parse_building_register_title(raw_title_txt) if raw_title_txt.strip() else {}
                    e_parsed = parse_building_register_exclusive(raw_excl_txt) if raw_excl_txt.strip() else {}

                    doc_parsed_res_txt = None
                    doc_type_txt = ""
                    if t_parsed and e_parsed:
                        doc_parsed_res_txt = merge_building_registers(t_parsed, e_parsed)
                        doc_type_txt = "집합건축물대장 (표제부 + 전유부 텍스트 통합완료)"
                    elif t_parsed:
                        doc_parsed_res_txt = t_parsed
                        doc_type_txt = "집합건축물대장 (표제부 텍스트)"
                    elif e_parsed:
                        doc_parsed_res_txt = e_parsed
                        doc_type_txt = "집합건축물대장 (전유부 텍스트)"

                    if doc_parsed_res_txt:
                        cur_snap_t = _build_current_apt_snapshot()
                        merged_t = merge_crawled_and_document_data(cur_snap_t, doc_parsed_res_txt) if cur_snap_t else doc_parsed_res_txt
                        queue_state_update("apply_apt", data=merged_t, clean_previous=(not bool(cur_snap_t)), success_msg=f"🎉 [{doc_type_txt}] 분석 완료! 사용승인일·총주차대수 등 공부상 항목이 대장 기준으로 반영되었습니다.", target_tab="📝 ③ 아파트 중개대상물 표시")
                    else:
                        st.warning("붙여넣은 텍스트에서 건축물대장 정보를 식별하지 못했습니다. 내용을 확인해주세요.")

    # 썸네일 데이터에서 가져오기 및 퀵 컨트롤 버튼
    col_syn1, col_syn2, col_syn3 = st.columns([1, 1, 1])
    with col_syn1:
        if st.button("🔄 썸네일 입력값 동기화", use_container_width=True, help="1단계 썸네일에 입력한 층수, 가격, 날짜 등을 가져옵니다."):
            st.session_state.ad_trade_type = st.session_state.thumb_trade_type
            st.session_state.ad_price_text = st.session_state.thumb_price_text
            st.session_state.ad_floor_info = st.session_state.spec_line1
            st.session_state.ad_room_bath = st.session_state.spec_line3
            st.session_state.ad_move_in_date = st.session_state.spec_line4
            st.session_state.ad_direction = st.session_state.spec_line5
            st.success("썸네일 정보가 점검표에 반영되었습니다!")
            st.rerun()
    with col_syn2:
        if st.button("✨ 새 매물 빈 양식 만들기", use_container_width=True, help="새로운 매물을 등록할 수 있도록 모든 입력칸을 깨끗하게 비웁니다."):
            st.session_state.ad_location = ""
            st.session_state.ad_area_supply = ""
            st.session_state.ad_area_exclusive = ""
            st.session_state.ad_floor_info = ""
            st.session_state.ad_room_bath = ""
            st.session_state.ad_maintenance_fee = ""
            st.session_state.ad_maintenance_detail = ""
            st.session_state.ad_price_text = ""
            st.session_state.ad_deposit_sub = "- / -"
            st.session_state.ad_direction = ""
            st.session_state.ad_move_in_date = "즉시입주"
            st.session_state.ad_parking = ""
            st.session_state.ad_households = ""
            st.session_state.ad_building_use = "공동주택 (아파트)"
            st.session_state.ad_approval_date = ""
            st.info("입력칸이 초기화되었습니다. 새로운 매물 정보를 입력해주세요.")
            st.rerun()
    with col_syn3:
        if st.button("📋 사상 중흥S-클래스 예시 복원", use_container_width=True, help="기본 사상 중흥S-클래스 예시 데이터를 다시 채웁니다."):
            for k, v in DEFAULT_SPEC.items():
                st.session_state[f"ad_{k}"] = v
            st.success("기본 예시 데이터로 복원되었습니다.")
            st.rerun()

    # 좌우 컬럼 분할 (PC에서는 좌:입력 / 우:결과, 모바일에서는 위:입력 / 아래:결과)
    col_ad_input, col_ad_output = st.columns([1.1, 1.2])

    with col_ad_input:
        st.markdown("""
        <div style="background:#EBF8FF; border:1.5px solid #63B3ED; border-radius:10px; padding:12px 16px; margin-bottom:15px;">
            <div style="font-size:14px; font-weight:700; color:#2B6CB0; margin-bottom:3px;">
                ✏️ <b>입력 및 수정 방법</b>
            </div>
            <div style="font-size:13px; color:#2D3748; line-height:1.4;">
                아래 흰색 <b>네모 칸을 마우스로 클릭</b>하시면 글자를 바로 지우고 자유롭게 수정하실 수 있습니다!<br/>
                새로운 매물을 등록하시려면 상단의 <b>[✨ 새 매물 빈 양식 만들기]</b> 버튼을 누르시면 편리합니다.
            </div>
        </div>
        """, unsafe_allow_html=True)
        st.markdown("### 📋 16대 점검항목 입력 및 수정")
        render_ad_item_no_field("apt")

        # 1. 소재지
        st.markdown("""
        <div style="display:flex; justify-content:space-between; align-items:center;">
            <b>01. 소재지</b>
            <span class="spec-badge badge-red">동·리·지번 필수</span>
        </div>
        """, unsafe_allow_html=True)
        st.text_input(
            "소재지 주소 (지번주소 동까지만 자동 입력)",
            key="ad_location",
            on_change=_sync_apt_ad_to_thumb_poster,
            help="도로명주소 대신 지번주소 동까지만 자동 입력됩니다."
        )

        # 2. 공급/전용면적
        st.markdown("""
        <div style="display:flex; justify-content:space-between; align-items:center; margin-top: 10px;">
            <b>02. 공급 / 전용면적</b>
            <span class="spec-badge badge-orange">법정단위 ㎡ 표기 (평수 제외)</span>
        </div>
        """, unsafe_allow_html=True)
        c_ar1, c_ar2 = st.columns(2)
        with c_ar1:
            st.text_input("공급면적 (㎡)", key="ad_area_supply", on_change=_sync_apt_ad_to_thumb_poster)
        with c_ar2:
            st.text_input("전용면적 (㎡)", key="ad_area_exclusive", on_change=_sync_apt_ad_to_thumb_poster)
        
        # 실시간 면적 및 전용률 계산 프리뷰 (법정계량단위 ㎡ 단독 표기, 평형 제외)
        area_sum_m2, _ = format_area_text(st.session_state.ad_area_supply, st.session_state.ad_area_exclusive)
        st.markdown(f"""
        <div style="background:#F1F3F5; padding:6px 12px; border-radius:6px; font-size:13px; color:#495057; margin-bottom:8px;">
            📐 <b>계산 결과:</b> {area_sum_m2}
        </div>
        """, unsafe_allow_html=True)

        # 3. 해당층 / 총층
        st.markdown("""
        <div style="display:flex; justify-content:space-between; align-items:center; margin-top: 10px;">
            <b>03. 해당층 / 총층</b>
            <span class="spec-badge badge-green">저/중/고 표기가능</span>
        </div>
        """, unsafe_allow_html=True)
        st.text_input(
            "해당층 / 총층",
            key="ad_floor_info",
            on_change=_sync_apt_ad_to_thumb_poster,
            help="예: 25 / 36층 (아파트의 경우 의뢰인 요청 시 저/중/고층 대체 가능)"
        )

        # 4. 방수 / 욕실수
        st.markdown("""
        <div style="display:flex; justify-content:space-between; align-items:center; margin-top: 10px;">
            <b>04. 방수 / 욕실수</b>
            <span class="spec-badge badge-gray">대장 기준</span>
        </div>
        """, unsafe_allow_html=True)
        st.text_input(
            "방수 / 욕실수",
            key="ad_room_bath",
            on_change=_sync_apt_ad_to_thumb_poster,
            help="예: 3 / 2개"
        )

        # 5. 관리비
        st.markdown("""
        <div style="display:flex; justify-content:space-between; align-items:center; margin-top: 10px;">
            <b>05. 관리비 & 세부내역</b>
            <span class="spec-badge badge-red">월 10만원↑ 세부내역 필수</span>
        </div>
        """, unsafe_allow_html=True)
        c_mf1, c_mf2 = st.columns([1, 1.4])
        with c_mf1:
            st.text_input(
                "월 관리비 (숫자만 입력해도 자동 변환)",
                key="ad_maintenance_fee",
                placeholder="예: 23 또는 월 23만 원",
                on_change=_on_apt_maint_fee_change,
                help="숫자(예: 23)만 입력 후 엔터(Enter)를 치시거나 네이버 관리비 문구를 통째로 붙여넣으시면 세부내역까지 자동 완성됩니다."
            )
        with c_mf2:
            st.text_input(
                "세부내역 (알아보기 쉬운 분리 기재)",
                key="ad_maintenance_detail",
                placeholder="예: 관리규약 등에 따라 부과 (포함항목: 공용, 전기, 수도)",
                help="공용관리비와 개별 사용량(전기/수도/가스)을 명확히 구분하여 기재"
            )
        if not str(st.session_state.get("ad_maintenance_fee", "")).strip():
            st.caption("💡 네이버 매물번호 조회 시 네이버 보안 정책으로 관리비 금액만 암호화되어 비워집니다. 위 **월 관리비** 칸에 숫자(예: `23`)만 입력 후 **Enter**를 누르시면 즉시 반영됩니다!")

        # 6. 거래 형태 & 7. 가격
        st.markdown("""
        <div style="display:flex; justify-content:space-between; align-items:center; margin-top: 10px;">
            <b>06. 거래 형태 & 07. 가격</b>
            <span class="spec-badge badge-orange">정확한 가격 명시</span>
        </div>
        """, unsafe_allow_html=True)
        c_pr1, c_pr2 = st.columns([1, 1.4])
        with c_pr1:
            trade_opts_ad = ["매매", "전세", "월세", "단기임대"]
            if st.session_state.ad_trade_type not in trade_opts_ad:
                st.session_state.ad_trade_type = trade_opts_ad[0]
            st.selectbox("거래 형태", trade_opts_ad, key="ad_trade_type", on_change=_sync_apt_ad_to_thumb_poster)
        with c_pr2:
            st.text_input("거래 가격", key="ad_price_text", on_change=_sync_apt_ad_to_thumb_poster)
        
        st.text_input(
            "기보증금 / 월세 승계액",
            key="ad_deposit_sub",
            help="기보증금 또는 월세가 있는 경우 작성 (없으면 '- / -')"
        )

        # 8. 방향
        st.markdown("""
        <div style="display:flex; justify-content:space-between; align-items:center; margin-top: 10px;">
            <b>08. 방향 (기준 명시)</b>
            <span class="spec-badge badge-green">주실(거실) 기준</span>
        </div>
        """, unsafe_allow_html=True)
        st.text_input("방향", key="ad_direction", on_change=_sync_apt_ad_to_thumb_poster, help="예: 남동향 (거실 기준)")

        # 9. 현관구조 & 10. 난방
        c_et1, c_et2 = st.columns(2)
        with c_et1:
            st.markdown("<b>09. 현관구조</b>", unsafe_allow_html=True)
            entrance_opts = ["계단식", "복도식", "복합식"]
            cur_ent = str(st.session_state.get("ad_entrance_type") or "").strip()
            if cur_ent and cur_ent not in entrance_opts:
                entrance_opts = [cur_ent] + entrance_opts
            elif not cur_ent:
                st.session_state.ad_entrance_type = entrance_opts[0]
            st.selectbox("현관구조", entrance_opts, key="ad_entrance_type")
        with c_et2:
            st.markdown("<b>10. 난방(방식/연료)</b>", unsafe_allow_html=True)
            st.text_input("난방방식/연료", key="ad_heating")

        # 11. 입주가능일 & 12. 총주차대수
        c_mv1, c_mv2 = st.columns(2)
        with c_mv1:
            st.markdown("<b>11. 입주가능일</b>", unsafe_allow_html=True)
            st.text_input("입주가능일", key="ad_move_in_date", on_change=_sync_apt_ad_to_thumb_poster)
        with c_mv2:
            st.markdown("<b>12. 총주차대수</b>", unsafe_allow_html=True)
            st.text_input("총주차대수", key="ad_parking")

        # 13. 총세대수 & 14. 건축물 용도
        c_hs1, c_hs2 = st.columns(2)
        with c_hs1:
            st.markdown("<b>13. 총세대수</b>", unsafe_allow_html=True)
            st.text_input(
                "총세대수",
                key="ad_households",
                help="단지 총 세대수(예: 총 1,572세대)를 입력하거나 확인하세요."
            )
        with c_hs2:
            st.markdown("<b>14. 건축물 용도</b>", unsafe_allow_html=True)
            st.text_input("건축물 용도", key="ad_building_use")

        # 15. 사용승인일
        st.markdown("""
        <div style="display:flex; justify-content:space-between; align-items:center; margin-top: 10px;">
            <b>15. 사용승인일 (준공일)</b>
            <span class="spec-badge badge-red">대장 기준 필수</span>
        </div>
        """, unsafe_allow_html=True)
        st.text_input("사용승인일", key="ad_approval_date", help="건축물대장 상 사용승인일 기재 필수")

        # 16. 중개사무소 정보 (ON/OFF 선택 및 소공 지원)
        st.markdown("""
        <div style="display:flex; justify-content:space-between; align-items:center; margin-top: 15px; margin-bottom: 5px;">
            <b>16. 중개사무소 정보</b>
            <span class="spec-badge badge-green">ON/OFF 선택 가능</span>
        </div>
        """, unsafe_allow_html=True)

        st.checkbox(
            "✅ 중개사무소 정보 포함하기 (텍스트 및 카드 이미지에 반영)",
            key="ad_include_office_info",
            help="체크 해제 시 중개사무소 정보를 제외하고 순수 매물 정보(01~15번 항목)만 출력합니다."
        )

        if st.session_state.ad_include_office_info:
            c_of1, c_of2 = st.columns(2)
            with c_of1:
                st.text_input("중개사무소 명칭 (상호)", key="ad_office_name")
                st.text_input("대표 공인중개사 성명", key="ad_office_owner")
                st.text_input("사무실 연락처", key="ad_office_phone")
            with c_of2:
                st.text_input("중개등록번호", key="ad_office_reg_no")
                st.text_input("사무소 소재지", key="ad_office_address")

            st.markdown("""
            <div style="display:flex; justify-content:space-between; align-items:center; margin-top: 15px; margin-bottom: 5px;">
                <b>17. 소속공인중개사(소공) 담당자 정보</b>
                <span class="spec-badge badge-gray">선택 입력</span>
            </div>
            """, unsafe_allow_html=True)
            c_as1, c_as2 = st.columns(2)
            with c_as1:
                st.text_input("소공/담당자 성명", key="ad_assistant_name", placeholder="예: 하승원 소속공인중개사")
            with c_as2:
                st.text_input("담당자 직통 연락처", key="ad_assistant_phone", on_change=_sync_apt_ad_to_thumb_poster, placeholder="예: 010-5552-5265")
        else:
            st.info("ℹ️ 중개사무소 정보가 제외되었습니다. 순수 매물 스펙(01~15번 항목)만 출력됩니다. (소공 및 협력 중개사 활용 가능)")


    # 우측: 1080px 중개대상물 표시 카드 (최우선 간소화 뷰)
    with col_ad_output:
        st.markdown("### 🖼️ 1080px 중개대상물 표시 카드")
        st.caption("블로그 본문 및 SNS에 바로 활용하는 1:1 정방형 1080px 고화질 명시사항 카드입니다.")

        # 현재 입력 데이터 딕셔너리 구축
        current_spec_data = {
            "location": st.session_state.ad_location,
            "area_supply": st.session_state.ad_area_supply,
            "area_exclusive": st.session_state.ad_area_exclusive,
            "floor_info": st.session_state.ad_floor_info,
            "room_bath": st.session_state.ad_room_bath,
            "maintenance_fee": st.session_state.ad_maintenance_fee,
            "maintenance_detail": st.session_state.ad_maintenance_detail,
            "trade_type": st.session_state.ad_trade_type,
            "price_text": st.session_state.ad_price_text,
            "deposit_sub": st.session_state.ad_deposit_sub,
            "direction": st.session_state.ad_direction,
            "entrance_type": st.session_state.ad_entrance_type,
            "heating": st.session_state.ad_heating,
            "move_in_date": st.session_state.ad_move_in_date,
            "parking": st.session_state.ad_parking,
            "households": st.session_state.ad_households,
            "building_use": st.session_state.ad_building_use,
            "approval_date": st.session_state.ad_approval_date,
            "office_name": st.session_state.ad_office_name,
            "office_owner": st.session_state.ad_office_owner,
            "office_reg_no": st.session_state.ad_office_reg_no,
            "office_address": st.session_state.ad_office_address,
            "office_phone": st.session_state.ad_office_phone,
            "include_office_info": st.session_state.ad_include_office_info,
            "assistant_name": st.session_state.ad_assistant_name,
            "assistant_phone": st.session_state.ad_assistant_phone,
        }

        # 1. 1080px 고화질 표시 카드 이미지 (최우선 표시 및 100% 저장)
        with st.spinner("표시 카드 렌더링 중..."):
            spec_card_img = render_spec_table_image(current_spec_data)
        st.image(spec_card_img, caption="1080px 정방형 아파트 중개대상물 표시 카드", use_container_width=True)

        card_byte_arr = io.BytesIO()
        spec_card_img.save(card_byte_arr, format="PNG", quality=95)
        card_bytes = card_byte_arr.getvalue()

        clean_loc = re.sub(r'[^\w\s-]', '', (st.session_state.ad_location.split(" ")[-1] if st.session_state.ad_location else "매물")).strip()
        clean_trade = re.sub(r'[^\w\s-]', '', (st.session_state.ad_trade_type or "매매")).strip()
        card_filename = f"중개대상물표시_{clean_loc}_{clean_trade}.png"

        render_pc_save_button(
            file_bytes=card_bytes,
            filename=card_filename,
            label="💾 1080px 중개대상물 표시 카드 저장",
            uid_key="apt_ad_card_pc_save",
            bg_color="#2563EB",
            text_color="#FFFFFF"
        )

        st.markdown("<br/>", unsafe_allow_html=True)

        # 2. 블로그 스마트에디터 표 서식 & [신규] 이미지 ➔ HTML 변환기 (좌우 2칸 배치)
        st.markdown("<br/>", unsafe_allow_html=True)
        col_tbl_apt, col_img_apt = st.columns([1.1, 0.9])
        with col_tbl_apt:
            st.markdown("### 📝 네이버 블로그 스마트에디터 표 서식")
            st.caption("블로그 글쓰기 창에 바로 붙여넣는 세련된 다크골드 표입니다. [완성된 표 서식 복사] 또는 [완성된 표(.html) 통합 파일 다운로드]를 이용하세요.")
            blog_html = generate_blog_html_table(current_spec_data)
            st.markdown(blog_html, unsafe_allow_html=True)
            render_blog_html_action_bar(blog_html, "중개대상물정보.html", "apt_blog_html")

        with col_img_apt:
            render_image_to_html_converter(
                prop_type="apt",
                key_prefix="apt_table_side",
                item_no=st.session_state.get("item_no", "001"),
                clean_trade=clean_trade
            )

        # 번들용 HTML 캐시 저장
        apt_html_bytes = generate_standalone_blog_html_file(blog_html, title="중개대상물정보")
        st.session_state["_bundle_html_bytes_apt"] = (apt_html_bytes, "중개대상물정보.html")
        st.session_state["_bundle_card_bytes_apt"] = (card_bytes, card_filename)

        render_quick_save_bar(prop_type="apt", key_prefix="apt_ad_bottom")


# ====================================================
# [ 탭 4 ] 상가 중개대상물 표시 생성기 (임차 & 매매 전용)
# ====================================================


# ====================================================
# [ 탭 2-2 ] 주택 네이버 광고 & 중개대상물 표시 생성기
# ====================================================
def render_tab_house_ad():
    st.markdown('''
    <div style="background-color: #F8F9FB; border-left: 4px solid #38A169; padding: 12px 18px; border-radius: 6px; margin-bottom: 20px;">
        <span style="font-size: 15px; font-weight: 700; color: #1E2022;">
            🏡 주택(단독·다가구·전원주택) 인터넷 표시·광고 점검표 (16개 법정 항목)
        </span><br/>
        <span style="font-size: 13px; color: #6C757D;">
            단독주택, 다가구, 상가주택 등 주택 실무에 특화된 16개 법정 표시항목을 블로그 표 및 네이버 광고 형식으로 완벽하게 자동 생성합니다.
        </span>
    </div>
    ''', unsafe_allow_html=True)

    # 상단 썸네일 데이터 실시간 동기화 배너
    with st.expander("🌐 [1초 동시 융합] 주택 네이버 매물번호 + 건축물대장/토지이용계획원 PDF 자동완성", expanded=False):
        c_hcr1, c_hcr2 = st.columns([2.5, 1])
        with c_hcr1:
            h_art_val = st.text_input("네이버 부동산 주택 매물 번호 또는 URL", placeholder="예: 2428591234", key="house_input_naver_article_no")
        with c_hcr2:
            st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
            btn_h_crawl = st.button("🚀 주택 1초 자동완성", type="primary", use_container_width=True, key="btn_crawl_house_naver")
        up_h_docs = st.file_uploader(
            "📄 [선택] 주택 건축물대장 / 토지이용계획원 / 토지대장 PDF 함께 올리기 (동시 입력 시 대장 우선 융합 · 면적/용도는 매물번호 우선)",
            type=["pdf"], accept_multiple_files=True, key="house_crawl_with_bldg_doc_pdf"
        )
        h_has_art = bool(h_art_val.strip() and extract_article_number(h_art_val.strip()))
        h_pdf_part = "-".join([f"{f.name}_{f.size}" for f in up_h_docs]) if up_h_docs else "NO_PDF"
        h_fuse_sig = f"{h_art_val.strip()}|{h_pdf_part}" if (h_has_art or up_h_docs) else ""
        h_auto_now = bool(h_fuse_sig) and _should_auto_fuse(
            st.session_state.get("last_house_fuse_sig", ""), h_art_val.strip() if h_has_art else "", h_pdf_part
        )
        if btn_h_crawl or h_auto_now:
            c_h_data, d_h_data = {}, {}
            msg_parts = []
            if h_art_val.strip() and extract_article_number(h_art_val.strip()):
                with st.spinner("네이버 주택 매물 조회 중..."):
                    h_ok, h_msg, c_h_data = crawl_naver_article(h_art_val.strip())
                    if h_ok:
                        msg_parts.append(h_msg)
                    elif btn_h_crawl and not up_h_docs:
                        st.error(f"⚠️ {h_msg}")
            if up_h_docs:
                with st.spinner("주택 공적서류(건축물대장·토지이용계획원) 분석 중..."):
                    d_lbl, d_h_data = _parse_uploaded_official_docs(up_h_docs)
                    if d_h_data:
                        msg_parts.append(f"🏛️ [{d_lbl}] 반영")
            if h_fuse_sig:
                st.session_state["last_house_fuse_sig"] = h_fuse_sig
            if c_h_data or d_h_data:
                fused_h = merge_crawled_and_document_data(c_h_data, d_h_data) if (c_h_data and d_h_data) else (c_h_data or d_h_data)
                queue_state_update("apply_house", data=fused_h, clean_previous=True, success_msg=f"🎉 {' + '.join(msg_parts)} 완료! 주택 점검표에 자동 반영되었습니다.", target_tab="🏡 주택")
            elif btn_h_crawl:
                st.warning("매물번호 또는 건축물대장 PDF를 입력해주세요.")

    col_hs1, col_hs2 = st.columns([3, 1])
    with col_hs1:
        st.markdown('''
        <div style="font-size:13.5px; color:#22543D; background:#F0FFF4; border:1px solid #9AE6B4; padding:8px 14px; border-radius:6px;">
            🔄 <b>주택 썸네일 데이터 연동:</b> 썸네일에서 수정한 주택명, 거래형태, 가격, 층수, 방수, 입주일, 방향이 점검표에 자동 연동됩니다.
        </div>
        ''', unsafe_allow_html=True)
    with col_hs2:
        if st.button("🔄 주택 썸네일값 즉시 동기화", key="btn_sync_house_ad", use_container_width=True):
            st.session_state.house_ad_trade_type = st.session_state.house_trade_type
            st.session_state.house_ad_price_text = st.session_state.house_price_text
            st.session_state.house_ad_floor_info = st.session_state.house_spec1
            st.session_state.house_ad_room_bath = st.session_state.house_spec3
            st.session_state.house_ad_move_in_date = st.session_state.house_spec4
            st.session_state.house_ad_direction = st.session_state.house_spec5
            if st.session_state.house_main_title:
                st.session_state.house_ad_location = f"부산광역시 사상구 ({st.session_state.house_main_title})"
            st.success("주택 썸네일 데이터가 점검표에 동기화되었습니다!")
            st.rerun()

    # 좌우 분할 (입력 폼 / 실시간 미리보기)
    col_in, col_out = st.columns([1.1, 1.2])
    with col_in:
        st.markdown("### 📋 주택 16대 점검항목 입력 및 수정")
        render_ad_item_no_field("house")
        st.text_input("1. 소재지 (지번 포함)", key="house_ad_location", on_change=_sync_house_ad_to_thumb_poster)
        c_a1, c_a2 = st.columns(2)
        with c_a1:
            st.text_input("2-1. 대지면적 (㎡)", key="house_ad_area_land", on_change=_sync_house_ad_to_thumb_poster)
        with c_a2:
            st.text_input("2-2. 연면적 (㎡)", key="house_ad_area_gross", on_change=_sync_house_ad_to_thumb_poster)
        st.text_input("3. 해당층 / 총층", key="house_ad_floor_info", on_change=_sync_house_ad_to_thumb_poster)
        st.text_input("4. 방수 / 욕실수", key="house_ad_room_bath", on_change=_sync_house_ad_to_thumb_poster)
        st.text_input("5. 관리비 (세부내역)", key="house_ad_maintenance_fee")
        c_t1, c_t2 = st.columns(2)
        with c_t1:
            st.selectbox("6. 거래 형태", ["매매", "전세", "월세", "급매"], key="house_ad_trade_type", on_change=_sync_house_ad_to_thumb_poster)
        with c_t2:
            st.text_input("7. 거래 금액", key="house_ad_price_text", on_change=_sync_house_ad_to_thumb_poster)
        st.text_input("8. 주실(거실) 방향", key="house_ad_direction", on_change=_sync_house_ad_to_thumb_poster)
        st.text_input("9. 주차 대수", key="house_ad_parking")
        st.text_input("10. 난방 방식 / 연료", key="house_ad_heating")
        st.text_input("11. 입주 가능일", key="house_ad_move_in_date", on_change=_sync_house_ad_to_thumb_poster)
        st.text_input("12. 건축물 용도", key="house_ad_building_use")
        st.text_input("13. 주구조", key="house_ad_structure")
        st.text_input("14. 사용승인일", key="house_ad_approval_date")
        st.text_input("15. 주요 특징", key="house_ad_feature", on_change=_sync_house_ad_to_thumb_poster)

        st.markdown("#### 🏢 중개사무소 정보")
        st.checkbox("중개사무소 정보 포함", key="house_ad_include_office")
        c_as1, c_as2 = st.columns(2)
        with c_as1:
            st.text_input("소속공인중개사(직원) 성명", key="house_ad_as_name", placeholder="미입력 시 생략")
        with c_as2:
            st.text_input("소속공인중개사 연락처", key="house_ad_as_phone", on_change=_sync_house_ad_to_thumb_poster, placeholder="미입력 시 생략")

    with col_out:
        st.markdown("### 📊 실시간 주택 점검표 미리보기 & 복사")
        house_dict = {
            "location": st.session_state.house_ad_location,
            "area_land": st.session_state.house_ad_area_land,
            "area_gross": st.session_state.house_ad_area_gross,
            "floor_info": st.session_state.house_ad_floor_info,
            "room_bath": st.session_state.house_ad_room_bath,
            "maintenance_fee": st.session_state.house_ad_maintenance_fee,
            "trade_type": st.session_state.house_ad_trade_type,
            "price_text": st.session_state.house_ad_price_text,
            "direction": st.session_state.house_ad_direction,
            "parking": st.session_state.house_ad_parking,
            "heating": st.session_state.house_ad_heating,
            "move_in_date": st.session_state.house_ad_move_in_date,
            "building_use": st.session_state.house_ad_building_use,
            "structure": st.session_state.house_ad_structure,
            "approval_date": st.session_state.house_ad_approval_date,
            "feature": st.session_state.house_ad_feature,
            "include_office_info": st.session_state.house_ad_include_office,
            "office_name": st.session_state.get("ad_office_name", "참좋은공인중개사사무소"),
            "office_owner": st.session_state.get("ad_office_owner", "신제환"),
            "office_reg_no": st.session_state.get("ad_office_reg_no", "제 26530-2026-00009 호"),
            "office_address": st.session_state.get("ad_office_address", "부산광역시 사상구 강선로 9, 1층"),
            "office_phone": st.session_state.get("ad_office_phone", "010-9667-4201"),
            "assistant_name": st.session_state.house_ad_as_name,
            "assistant_phone": st.session_state.house_ad_as_phone
        }
        house_items = get_house_spec_table_data(house_dict)
        house_html = generate_blog_html_table(house_dict, items=house_items)
        house_txt = generate_clipboard_text(house_dict, items=house_items)
        house_guide = generate_naver_ad_guide_text(house_dict, items=house_items)

        # 1. 1080px 고화질 주택 표시 카드 이미지 (최우선 표시 및 100% 저장)
        st.markdown("### 🖼️ 1080px 주택 중개대상물 표시 카드")
        st.caption("블로그 본문 및 SNS에 바로 활용하는 1:1 정방형 1080px 고화질 명시사항 카드입니다.")
        with st.spinner("주택 점검표 카드 이미지 생성 중..."):
            h_card_img = render_spec_table_image(house_dict, items=house_items)
        st.image(h_card_img, caption="1080px 정방형 주택 중개대상물 표시 카드", use_container_width=True)
        h_card_io = io.BytesIO()
        h_card_img.save(h_card_io, format="PNG", quality=98)
        h_card_bytes = h_card_io.getvalue()
        h_card_name = f"중개대상물표시_주택_{st.session_state.house_ad_trade_type}.png"
        render_pc_save_button(
            file_bytes=h_card_bytes,
            filename=h_card_name,
            label="💾 1080px 주택 표시 카드 저장",
            uid_key="house_ad_card_pc_save",
            bg_color="#2563EB",
            text_color="#FFFFFF"
        )

        st.markdown("<br/>", unsafe_allow_html=True)

        # 2. 블로그 스마트에디터 표 서식 & [신규] 이미지 ➔ HTML 변환기 (좌우 2칸 배치)
        st.markdown("<br/>", unsafe_allow_html=True)
        col_tbl_house, col_img_house = st.columns([1.1, 0.9])
        with col_tbl_house:
            st.markdown("### 📝 네이버 블로그 스마트에디터 표 서식")
            st.caption("블로그 글쓰기 창에 바로 붙여넣는 세련된 다크골드 표입니다. [완성된 표 서식 복사] 또는 [완성된 표(.html) 통합 파일 다운로드]를 이용하세요.")
            st.markdown(house_html, unsafe_allow_html=True)
            render_blog_html_action_bar(house_html, "중개대상물정보.html", "house_blog_html")

        with col_img_house:
            render_image_to_html_converter(
                prop_type="house",
                key_prefix="house_table_side",
                item_no=st.session_state.get("house_item_no", "H01"),
                clean_trade=st.session_state.house_ad_trade_type
            )

        # 번들용 HTML 캐시 저장
        house_html_bytes = generate_standalone_blog_html_file(house_html, title="중개대상물정보")
        st.session_state["_bundle_html_bytes_house"] = (house_html_bytes, "중개대상물정보.html")
        st.session_state["_bundle_card_bytes_house"] = (h_card_bytes, h_card_name)

        render_quick_save_bar(prop_type="house", key_prefix="house_ad_bottom")


# ====================================================
# [ 탭 2-3 ] 상가 네이버 광고 & 중개대상물 표시 생성기 (임차 & 매매)
# ====================================================
def render_tab_comm_ad():

    st.markdown("""
    <div style="background-color: #181C24; border-left: 4px solid #DAA844; padding: 14px 18px; border-radius: 6px; margin-bottom: 20px; color: #FFFFFF;">
        <span style="font-size: 16px; font-weight: 700; color: #DAA844;">
            🏪 상가(근린생활시설/점포/건물) 인터넷 표시·광고 점검표 & 블로그 서식 생성기
        </span><br/>
        <span style="font-size: 13px; color: #CBD5E0;">
            주출입구 방향, 화장실 구분, 권리금, 추천업종, 전기/설비, 매매 시 연간 수익률 분석 등 상가 실무에 특화된 법정 표시사항을 완벽하게 생성합니다.
        </span>
    </div>
    """, unsafe_allow_html=True)

    # 1. 거래 형태 라디오 (임대차 vs 매매)
    comm_ad_mode_select = st.radio(
        "상가 거래 형태 선택",
        options=["🔑 상가 임대차 (월세)", "💰 상가 매매 (수익형)"],
        index=0 if "임대차" in st.session_state.comm_ad_mode or "월세" in st.session_state.comm_ad_mode else 1,
        horizontal=True,
        key="comm_ad_mode_radio_selector"
    )
    st.session_state.comm_ad_mode = comm_ad_mode_select
    is_comm_ad_sale = "매매" in comm_ad_mode_select

    # 2. 퀵 액션 버튼들
    c_btn1, c_btn2, c_btn3 = st.columns([1.2, 1, 1])
    with c_btn1:
        if st.button("🔄 상가 썸네일 입력값 동기화", use_container_width=True, help="② 상가 썸네일 탭에 입력한 타이틀과 스펙을 점검표로 가져옵니다."):
            if not is_comm_ad_sale:
                st.session_state.comm_ad_trade_type = "월세"
                st.session_state.comm_ad_recommended_use = st.session_state.comm_lease_spec2.replace("추천 :", "").strip()
                if "|" in st.session_state.comm_lease_spec1:
                    parts = st.session_state.comm_lease_spec1.split("|")
                    st.session_state.comm_ad_price_text = parts[1].strip()
            else:
                st.session_state.comm_ad_trade_type = "매매"
                st.session_state.comm_ad_yield_rate = st.session_state.comm_sale_main_hl
                st.session_state.comm_ad_deposit_rent_summary = st.session_state.comm_sale_price_spec
            st.success("상가 썸네일 입력값이 점검표에 동기화되었습니다!")
            st.rerun()
    with c_btn2:
        if st.button("📋 추천 상가 예시 복원", use_container_width=True):
            defaults = DEFAULT_COMMERCIAL_SPEC_SALE if is_comm_ad_sale else DEFAULT_COMMERCIAL_SPEC_LEASE
            for k, v in defaults.items():
                st.session_state[f"comm_ad_{k}"] = v
            st.success("기본 추천 예시로 복원되었습니다.")
            st.rerun()
    with c_btn3:
        if st.button("✨ 새 상가 빈 양식 만들기", use_container_width=True):
            empty_keys = [
                "location", "area_exclusive", "area_contract", "floor_info", "restroom",
                "maintenance_fee", "maintenance_detail", "price_text", "premium_fee",
                "deposit_rent_summary", "loan_amount", "actual_investment", "yield_rate",
                "direction", "move_in_date", "parking", "current_use", "recommended_use",
                "building_use", "zone_region", "zone_district", "structure", "approval_date", "facility_info"
            ]
            for k in empty_keys:
                st.session_state[f"comm_ad_{k}"] = ""
            _invalidate_bundle_cache("comm")
            st.info("입력칸이 초기화되었습니다.")
            st.rerun()

    # 최근 상가 자동완성 성공 알림 배너
    if st.session_state.get("last_comm_applied_msg"):
        st.success(st.session_state["last_comm_applied_msg"])

    # ----------------------------------------------------
    # 🌐 상가 네이버 부동산 매물 연동 (복사 텍스트 & 매물번호)
    # ----------------------------------------------------
    with st.expander("🌐 [원클릭 1초 자동완성] 네이버 부동산 상가 매물 연동 (클립보드 복사 & 매물번호)", expanded=True):
        st.markdown("""
        <div style="font-size:14px; color:#1A365D; background:#EBF8FF; border:1px solid #BEE3F8; padding:10px 14px; border-radius:8px; margin-bottom:12px;">
            🔗 네이버 부동산의 <b>상가 매물 화면 복사 텍스트</b>를 붙여넣거나 <b>상가 매물 번호</b>를 입력하시면, 
            실시간으로 <b>소재지, 가격, 층수, 전용/계약면적, 방향, 주차대수, 용도, 주구조, 권리금 등 상가 18대 항목</b>과 <b>상가 썸네일</b>을 1초 만에 자동 완성합니다!
        </div>
        """, unsafe_allow_html=True)

        comm_tab_crawl_num, comm_tab_crawl_txt = st.tabs([
            "🔍 네이버 상가 매물번호 / URL 크롤링",
            "📋 네이버 상가 화면 복사 텍스트 붙여넣기 (가장 확실 & 1초 완성! 추천)"
        ])

        with comm_tab_crawl_num:
            c_ccr_in, c_ccr_btn = st.columns([2.5, 1])
            with c_ccr_in:
                comm_input_article_val = st.text_input(
                    "네이버 부동산 상가 매물 번호 또는 URL",
                    placeholder="예: 2428591234 또는 https://fin.land.naver.com/articles/2428591234",
                    help="네이버 부동산 매물 번호(10자리 내외) 또는 브라우저 주소창 링크를 붙여넣으세요.",
                    key="comm_input_naver_article_no"
                )
            with c_ccr_btn:
                st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
                btn_do_comm_crawl = st.button("🚀 상가 1초 크롤링 시도", type="primary", use_container_width=True, key="btn_crawl_comm_naver")

            comm_crawl_bldg_doc = st.file_uploader(
                "📄 [선택] 상가 건축물대장(일반/표제부/전유부) · 토지이용계획원 PDF 함께 올리기 (대장 우선 융합 · 면적/용도/권리금은 매물번호 우선)",
                type=["pdf"],
                accept_multiple_files=True,
                help="상가 매물번호와 건축물대장·토지이용계획원 PDF를 함께 올리시면 주차·주구조·사용승인일·소재지는 건축물대장 우선, 용도지구는 토지이용계획원 우선, 면적·건축물용도·가격·권리금은 매물번호 기준으로 자동 완성됩니다.",
                key="comm_crawl_with_bldg_doc_pdf"
            )

            # 상가 매물번호만 입력해도(공적장부 미첨부 시) 매물번호 크롤링으로 즉시 자동 채움; PDF 첨부 시에는 동시 융합
            comm_fuse_sig = ""
            comm_pdf_part = "NO_PDF"
            if comm_input_article_val.strip() and extract_article_number(comm_input_article_val.strip()):
                comm_pdf_part = "-".join([f"{f.name}_{f.size}" for f in comm_crawl_bldg_doc]) if comm_crawl_bldg_doc else "NO_PDF"
                comm_fuse_sig = f"{comm_input_article_val.strip()}|{comm_pdf_part}"
            comm_auto_fuse_now = bool(comm_fuse_sig) and _should_auto_fuse(
                st.session_state.get("last_comm_crawl_fuse_sig", ""), comm_input_article_val.strip(), comm_pdf_part
            )

            if btn_do_comm_crawl or comm_auto_fuse_now:
                if comm_input_article_val.strip():
                    with st.spinner("네이버 부동산 상가 매물 정보 실시간 조회 중..."):
                        is_ok, msg, c_data = crawl_naver_article(comm_input_article_val.strip())
                        if is_ok:
                            applied_c_data = c_data
                            extra_c_note = ""
                            active_comm_pdfs = comm_crawl_bldg_doc or st.session_state.get("comm_doc_multi_pdf_uploader_key") or []
                            if active_comm_pdfs:
                                with st.spinner("함께 업로드된 상가 건축물대장/토지이용계획원 PDF 분석 및 스마트 융합 중..."):
                                    try:
                                        d_lbl, doc_res = _parse_uploaded_official_docs(active_comm_pdfs)
                                        if doc_res:
                                            applied_c_data = merge_crawled_and_document_data(c_data, doc_res)
                                            extra_c_note = f" 🏛️ [{d_lbl} 동시 융합 완료: 대장 우선 · 면적/용도/권리금은 매물번호 기준]"
                                    except Exception as doc_err:
                                        extra_c_note = f" (※ 공적서류 분석 알림: {doc_err})"
                            if comm_fuse_sig:
                                st.session_state["last_comm_crawl_fuse_sig"] = comm_fuse_sig
                            queue_state_update("apply_comm", data=applied_c_data, clean_previous=True, success_msg=f"🎉 {msg}{extra_c_note} 상가 18대 점검항목과 썸네일에 즉시 자동 반영되었습니다.", target_tab="🏪 ④ 상가 중개대상물 표시 (임차·매매)")
                        else:
                            if comm_fuse_sig:
                                st.session_state["last_comm_crawl_fuse_sig"] = comm_fuse_sig
                            st.error(f"⚠️ {msg}")
                else:
                    st.warning("상가 매물 번호 또는 매물 링크 URL을 입력해주세요.")

        with comm_tab_crawl_txt:
            st.markdown("""
            <div style="font-size:13px; color:#2B6CB0; background:#EBF8FF; border:1px solid #BEE3F8; padding:8px 12px; border-radius:6px; margin-bottom:8px;">
                💡 <b>1초 자동완성 방법:</b> 네이버 부동산 상가 매물 화면에서 매물 상세 영역을 마우스로 드래그 복사(Ctrl+C)하여 아래에 붙여넣으세요! 네이버 차단 없이 100% 즉시 반영됩니다.
            </div>
            """, unsafe_allow_html=True)
            comm_clip_article_text = st.text_area(
                "네이버 부동산 상가 매물 상세 복사 텍스트",
                height=120,
                placeholder="예:\n괘법동 1층 상가 월세 3,000/180\n제1종근린생활시설 계약 125㎡ / 전용 82.64㎡, 1/5층, 남서향\n무권리, 주구조 철근콘크리트구조, 일반상업지역, 방화지구...",
                key="comm_input_naver_clip_text"
            )
            if st.button("⚡ 붙여넣은 상가 텍스트 0.1초 분석 & 상가 항목 즉시 적용", type="primary", use_container_width=True, key="btn_parse_comm_clip_text"):
                if comm_clip_article_text.strip():
                    parsed_clip = parse_naver_clipboard_text(comm_clip_article_text)
                    if parsed_clip:
                        queue_state_update("apply_comm", data=parsed_clip, success_msg=f"🎉 네이버 상가 매물 [{parsed_clip.get('main_title', '상가')}] 텍스트 분석 완료! 상가 18대 점검항목과 썸네일에 즉시 자동 반영되었습니다.", target_tab="🏪 ④ 상가 중개대상물 표시 (임차·매매)")
                    else:
                        st.warning("붙여넣은 텍스트에서 상가 매물 정보를 식별하지 못했습니다. 형식을 확인해주세요.")
                else:
                    st.warning("네이버 부동산 상가 매물 상세 텍스트를 먼저 붙여넣어 주세요.")

    # ----------------------------------------------------
    # 📄 상가 건축물대장 (일반 / 표제부 / 전유부) & 공적서류 자동 분석
    # ----------------------------------------------------
    with st.expander("📄 [원클릭 1초 자동완성] 상가 건축물대장 (표제부 / 전유부 / 일반건축물) & 토지이용계획 분석", expanded=True):
        st.markdown("""
        <div style="font-size:14px; color:#2D3748; margin-bottom:10px;">
            정부24, 세움터, 일사편리에서 발급받은 <b>건축물대장(일반/표제부/전유부)</b>, <b>토지대장</b>, <b>토지이용계획원</b> PDF 파일을 올리시면 
            <b>소재지, 전용/계약면적, 층수, 용도, 용도지역, 용도지구, 주구조, 준공일, 주차대수, 승강기</b>가 상가 점검항목에 1초 만에 자동 완성됩니다!<br/>
            <span style="color:#C53030; font-weight:700;">🏬 통상가·근린생활시설 건물의 경우 일반건축물대장 또는 총괄표제부를 올리시면 건물 전체 스펙이 완벽하게 추출됩니다.</span>
        </div>
        """, unsafe_allow_html=True)

        comm_tab_doc_smart, comm_tab_doc_split, comm_tab_doc_txt = st.tabs([
            "📁 스마트 다중/통합 PDF 업로드 (일반건축물 / 표제부+전유부 자동 병합)",
            "🏢 표제부 & 🚪 전유부 2단계 분리 업로드 (구분상가 전용)",
            "📋 서류 텍스트 직접 붙여넣기 (정부24 보안문서 100% 대응)"
        ])

        with comm_tab_doc_smart:
            uploaded_comm_docs = st.file_uploader(
                "건축물대장(일반/표제부/전유부) / 토지이용계획원 PDF 서류를 드래그하여 놓으세요 (복수 선택 지원)",
                type=["pdf"],
                accept_multiple_files=True,
                help="일반건축물대장, 표제부, 전유부 PDF를 선택하거나 드래그하시면 자동으로 각각 분석하여 하나의 완벽한 상가 점검표로 병합합니다.",
                key="comm_doc_multi_pdf_uploader_key"
            )
            if uploaded_comm_docs:
                upload_sig = "-".join([f"{f.name}_{f.size}" for f in uploaded_comm_docs])
                if st.session_state.get("last_comm_smart_upload_sig") != upload_sig:
                    try:
                        with st.spinner("상가 공적서류 정밀 분석 및 상가 18대 항목 자동 반영 중..."):
                            doc_parsed_result = None
                            doc_parsed_type = ""
                            if len(uploaded_comm_docs) == 1:
                                doc_parsed_type, doc_parsed_result, _ = parse_official_document(uploaded_comm_docs[0], uploaded_comm_docs[0].name)
                            else:
                                title_data = {}
                                exclusive_data = {}
                                land_use_data = {}
                                land_reg_data = {}
                                other_bldg_data = {}
                                types_found = []

                                for u_file in uploaded_comm_docs:
                                    p_type, p_res, _ = parse_official_document(u_file, u_file.name)
                                    types_found.append(p_type)
                                    if "토지이용계획" in p_type:
                                        land_use_data.update(p_res)
                                    elif "토지대장" in p_type:
                                        land_reg_data.update(p_res)
                                    elif "전유부" in p_type:
                                        exclusive_data.update(p_res)
                                    elif "표제부" in p_type or "총괄" in p_type:
                                        title_data.update(p_res)
                                    else:
                                        other_bldg_data.update(p_res)

                                # 1단계: 건축물대장 통합 (표제부 + 전유부 또는 일반건축물대장)
                                if title_data and exclusive_data:
                                    b_merged = merge_building_registers(title_data, exclusive_data)
                                elif title_data:
                                    b_merged = title_data
                                elif exclusive_data:
                                    b_merged = exclusive_data
                                elif other_bldg_data:
                                    b_merged = other_bldg_data
                                else:
                                    b_merged = {}

                                # 2단계: 건축물대장(16번 사용승인일)과 토지이용계획(14번 용도지역·지구), 토지대장(공시지가) 융합
                                if b_merged and (land_use_data or land_reg_data):
                                    doc_parsed_result = merge_building_and_land_documents(b_merged, land_use_data=land_use_data, land_reg_data=land_reg_data)
                                    if land_use_data and land_reg_data:
                                        doc_parsed_type = "건축물대장(사용승인일) + 토지이용계획원(용도지역·지구) + 토지대장(공시지가) 융합 분석 완료"
                                    elif land_use_data:
                                        doc_parsed_type = "건축물대장(사용승인일) + 토지이용계획원(용도지역·지구) 융합 분석 완료"
                                    else:
                                        doc_parsed_type = "건축물대장 + 토지대장 융합 분석 완료"
                                elif b_merged:
                                    doc_parsed_result = b_merged
                                    doc_parsed_type = "집합건축물대장 (통합)" if (title_data and exclusive_data) else ("표제부" if title_data else "건축물대장")
                                elif land_use_data and land_reg_data:
                                    doc_parsed_result = dict(land_reg_data)
                                    if land_use_data.get("zone_region"): doc_parsed_result["zone_region"] = land_use_data["zone_region"]
                                    if land_use_data.get("zone_district"): doc_parsed_result["zone_district"] = land_use_data["zone_district"]
                                    doc_parsed_type = "토지이용계획원 + 토지대장 융합 분석 완료"
                                elif land_use_data:
                                    doc_parsed_result = land_use_data
                                    doc_parsed_type = "토지이용계획확인원"
                                elif land_reg_data:
                                    doc_parsed_result = land_reg_data
                                    doc_parsed_type = "토지대장"
                                else:
                                    doc_parsed_result = other_bldg_data
                                    doc_parsed_type = ", ".join(types_found)

                            st.session_state["last_comm_smart_upload_sig"] = upload_sig
                            if doc_parsed_result:
                                # 상단 상가 매물번호 칸에 번호가 입력되어 있거나 이미 입력된 매물이 있으면 건축물대장 우선(사용승인일/주구조/총주차대수) 스마트 융합 실행
                                pending_comm_no = str(st.session_state.get("comm_input_naver_article_no", "") or "").strip()
                                cur_comm_snap = _build_current_comm_snapshot()
                                final_comm_payload = doc_parsed_result
                                final_comm_clean = False
                                final_comm_msg = f"🎉 [{doc_parsed_type}] 분석 완료! 사용승인일·주구조·총주차대수가 건축물대장 기준으로 즉시 반영되었습니다."
                                if pending_comm_no and extract_article_number(pending_comm_no):
                                    if cur_comm_snap and st.session_state.get("_last_crawled_article_no_comm") == extract_article_number(pending_comm_no):
                                        final_comm_payload = merge_crawled_and_document_data(cur_comm_snap, doc_parsed_result)
                                        final_comm_clean = False
                                        final_comm_msg = f"🎉 🏛️ [{doc_parsed_type}] 융합 완료! (사용승인일·주구조·총주차대수는 건축물대장 우선 반영)"
                                    else:
                                        with st.spinner("입력된 상가 매물번호와 건축물대장·토지이용계획원 스마트 융합 중..."):
                                            c_ok, c_msg, c_data = crawl_naver_article(pending_comm_no)
                                            if c_ok and c_data:
                                                final_comm_payload = merge_crawled_and_document_data(c_data, doc_parsed_result)
                                                final_comm_clean = True
                                                final_comm_msg = f"🎉 {c_msg} + 🏛️ [{doc_parsed_type}] 동시 융합 완료! (사용승인일·주구조·총주차대수 대장 우선 · 면적/용도/가격/권리금은 매물번호 기준)"
                                elif cur_comm_snap:
                                    final_comm_payload = merge_crawled_and_document_data(cur_comm_snap, doc_parsed_result)
                                    final_comm_clean = False
                                queue_state_update("apply_comm", data=final_comm_payload, clean_previous=final_comm_clean, success_msg=final_comm_msg, target_tab="🏪 ④ 상가 중개대상물 표시 (임차·매매)")
                            else:
                                st.error("⚠️ 업로드하신 PDF 서류에서 텍스트를 읽어오지 못했습니다. 정부24/세움터의 위변조 방지 보안 전자문서인 경우 세 번째 [📋 서류 텍스트 직접 붙여넣기] 탭에 복사해 넣어주세요!")
                    except Exception as e:
                        st.error(f"서류 분석 중 오류가 발생했습니다: {e}")

        with comm_tab_doc_split:
            col_csp_title, col_csp_excl = st.columns(2)
            with col_csp_title:
                st.markdown("""
                <div style="background:#EBF8FF; border:1px solid #90CDF4; border-radius:8px; padding:8px 12px; margin-bottom:8px;">
                    <b>🏢 1. 표제부 (총괄표제부 / 일반건축물대장)</b><br/>
                    <span style="font-size:12px; color:#4A5568;">소재지, 주구조, 용도지역, 층수, 주차, 승강기, 준공일</span>
                </div>
                """, unsafe_allow_html=True)
                up_c_title = st.file_uploader("표제부 PDF", type=["pdf"], key="comm_doc_title_pdf_key")
            with col_csp_excl:
                st.markdown("""
                <div style="background:#FEFCBF; border:1px solid #FAF089; border-radius:8px; padding:8px 12px; margin-bottom:8px;">
                    <b>🚪 2. 전유부 (구분점포 / 개별호실)</b><br/>
                    <span style="font-size:12px; color:#744210;">호실, 전용면적, 해당층, 전유부 용도</span>
                </div>
                """, unsafe_allow_html=True)
                up_c_excl = st.file_uploader("전유부 PDF", type=["pdf"], key="comm_doc_excl_pdf_key")

            if up_c_title or up_c_excl:
                split_sig = f"{getattr(up_c_title, 'name', '')}_{getattr(up_c_excl, 'name', '')}"
                if st.session_state.get("last_comm_split_upload_sig") != split_sig:
                    try:
                        with st.spinner("표제부 및 전유부 융합 분석 중..."):
                            t_data = {}
                            e_data = {}
                            if up_c_title:
                                _, t_data, _ = parse_official_document(up_c_title, up_c_title.name)
                            if up_c_excl:
                                _, e_data, _ = parse_official_document(up_c_excl, up_c_excl.name)

                            st.session_state["last_comm_split_upload_sig"] = split_sig

                            split_doc_res = merge_building_registers(t_data, e_data) if (t_data and e_data) else (t_data or e_data)
                            if split_doc_res:
                                pending_comm_sp = str(st.session_state.get("comm_input_naver_article_no", "") or "").strip()
                                cur_comm_sp = _build_current_comm_snapshot()
                                final_sp = split_doc_res
                                clean_sp = False
                                sp_msg = "🎉 표제부/전유부 분석 완료! 사용승인일·주구조·총주차대수가 건축물대장 기준으로 반영되었습니다."
                                if pending_comm_sp and extract_article_number(pending_comm_sp):
                                    if cur_comm_sp and st.session_state.get("_last_crawled_article_no_comm") == extract_article_number(pending_comm_sp):
                                        final_sp = merge_crawled_and_document_data(cur_comm_sp, split_doc_res)
                                    else:
                                        c_ok, c_msg, c_data = crawl_naver_article(pending_comm_sp)
                                        if c_ok and c_data:
                                            final_sp = merge_crawled_and_document_data(c_data, split_doc_res)
                                            clean_sp = True
                                            sp_msg = f"🎉 {c_msg} + 표제부/전유부 동시 융합 완료! (사용승인일·주구조·총주차대수 대장 우선)"
                                elif cur_comm_sp:
                                    final_sp = merge_crawled_and_document_data(cur_comm_sp, split_doc_res)
                                queue_state_update("apply_comm", data=final_sp, clean_previous=clean_sp, success_msg=sp_msg, target_tab="🏪 ④ 상가 중개대상물 표시 (임차·매매)")
                    except Exception as e:
                        st.error(f"분리 서류 분석 오류: {e}")

        with comm_tab_doc_txt:
            st.markdown("""
            <div style="font-size:13px; color:#2D3748; background:#FFF5F5; border:1px solid #FEB2B2; padding:10px 14px; border-radius:6px; margin-bottom:10px;">
                💡 <b>정부24 보안문서 해결책:</b> 전자증명서 PDF에 위변조방지 보안이 걸려있는 경우, 
                정부24 열람 화면에서 마우스로 표 전체를 드래그 복사(Ctrl+C)하여 아래에 붙여넣으세요!
            </div>
            """, unsafe_allow_html=True)

            comm_pasted_doc_text = st.text_area(
                "건축물대장 / 토지대장 / 토지이용계획원 복사 텍스트 붙여넣기",
                height=130,
                placeholder="예:\n[표제부]\n대지위치: 부산광역시 사상구 괘법동 560-1\n주구조: 철근콘크리트구조\n지역: 일반상업지역\n지구: 방화지구, 지구단위계획구역\n주용도: 제1종근린생활시설\n사용승인일: 2018.06.15...",
                key="comm_direct_pasted_doc_text"
            )
            if st.button("🚀 붙여넣은 공적서류 텍스트 0.1초 분석 & 상가 항목 즉시 적용", type="primary", use_container_width=True, key="btn_apply_comm_pasted_doc"):
                if comm_pasted_doc_text.strip():
                    doc_type, parsed_dict = parse_raw_script_document(comm_pasted_doc_text)
                    if parsed_dict:
                        pending_comm_tx = str(st.session_state.get("comm_input_naver_article_no", "") or "").strip()
                        cur_comm_tx = _build_current_comm_snapshot()
                        final_tx = parsed_dict
                        clean_tx = False
                        tx_msg = f"🎉 [{doc_type}] 텍스트 분석 완료! 사용승인일·주구조·총주차대수가 건축물대장 기준으로 즉시 반영되었습니다."
                        if pending_comm_tx and extract_article_number(pending_comm_tx):
                            if cur_comm_tx and st.session_state.get("_last_crawled_article_no_comm") == extract_article_number(pending_comm_tx):
                                final_tx = merge_crawled_and_document_data(cur_comm_tx, parsed_dict)
                            else:
                                c_ok, c_msg, c_data = crawl_naver_article(pending_comm_tx)
                                if c_ok and c_data:
                                    final_tx = merge_crawled_and_document_data(c_data, parsed_dict)
                                    clean_tx = True
                                    tx_msg = f"🎉 {c_msg} + [{doc_type}] 동시 융합 완료! (사용승인일·주구조·총주차대수 대장 우선)"
                        elif cur_comm_tx:
                            final_tx = merge_crawled_and_document_data(cur_comm_tx, parsed_dict)
                        queue_state_update("apply_comm", data=final_tx, clean_previous=clean_tx, success_msg=tx_msg, target_tab="🏪 ④ 상가 중개대상물 표시 (임차·매매)")
                    else:
                        st.warning("붙여넣은 텍스트에서 상가 건축물대장 정보를 찾지 못했습니다.")
                else:
                    st.warning("공적서류 텍스트를 먼저 붙여넣어 주세요.")

    # 3. 좌우 분할 (입력 / 출력)
    col_cad_in, col_cad_out = st.columns([1.1, 1.2])

    with col_cad_in:
        st.markdown("### 📋 상가 필수 점검항목 입력 및 수정")
        render_ad_item_no_field("comm")

        # 01. 소재지
        st.markdown("""
        <div style="display:flex; justify-content:space-between; align-items:center;">
            <b>01. 소재지</b>
            <span class="spec-badge badge-red">법정 필수 (동까지만 표기)</span>
        </div>
        """, unsafe_allow_html=True)
        st.text_input("소재지 주소 (동까지만 자동 입력)", key="comm_ad_location", on_change=_sync_comm_ad_to_thumb_poster)

        # 02. 면적 (전용/계약)
        st.markdown("""
        <div style="display:flex; justify-content:space-between; align-items:center; margin-top: 10px;">
            <b>02. 면적 (전용 / 계약)</b>
            <span class="spec-badge badge-red">법정 필수 (전용 ㎡ 표기)</span>
        </div>
        """, unsafe_allow_html=True)
        car1, car2 = st.columns(2)
        with car1:
            st.text_input("전용면적 (㎡)", key="comm_ad_area_exclusive", on_change=_sync_comm_ad_to_thumb_poster)
        with car2:
            st.text_input("계약/연면적 (㎡)", key="comm_ad_area_contract", on_change=_sync_comm_ad_to_thumb_poster)

        area_calc_m2 = format_commercial_area_text(st.session_state.comm_ad_area_exclusive, st.session_state.comm_ad_area_contract)
        st.markdown(f"""
        <div style="background:#F1F3F5; padding:6px 12px; border-radius:6px; font-size:13px; color:#495057; margin-bottom:8px;">
            📐 <b>계산 결과:</b> {area_calc_m2}
        </div>
        """, unsafe_allow_html=True)

        # 03. 해당층 / 총층수
        st.markdown("""
        <div style="display:flex; justify-content:space-between; align-items:center;">
            <b>03. 해당층 / 총층수</b>
            <span class="spec-badge badge-red">법정 필수</span>
        </div>
        """, unsafe_allow_html=True)
        st.text_input("해당층 / 총층수", key="comm_ad_floor_info", on_change=_sync_comm_ad_to_thumb_poster, placeholder="예: 1층 / 지상 5층 (지하 1층)")

        # 04. 화장실 구분 (상가 특화: 국토부 고시상 비주거용 방수 제외)
        st.markdown("""
        <div style="display:flex; justify-content:space-between; align-items:center; margin-top: 10px;">
            <b>04. 화장실 구분</b>
            <span class="spec-badge badge-green">상가 특화 (방수 제외)</span>
        </div>
        """, unsafe_allow_html=True)
        restroom_opts = ["내부 남녀구분 화장실 완비", "내부 단독 화장실", "각 층별 남녀 분리 화장실 (외부 공용)", "외부 공용 화장실"]
        if st.session_state.comm_ad_restroom not in restroom_opts:
            restroom_opts.append(st.session_state.comm_ad_restroom)
        st.selectbox("화장실 구분", restroom_opts, key="comm_ad_restroom")

        # 05. 관리비 & 세부내역
        st.markdown("""
        <div style="display:flex; justify-content:space-between; align-items:center; margin-top: 10px;">
            <b>05. 관리비 & 세부내역</b>
            <span class="spec-badge badge-red">법정 필수 (10만↑ 세부내역)</span>
        </div>
        """, unsafe_allow_html=True)
        cmf1, cmf2 = st.columns([1, 1.4])
        with cmf1:
            st.text_input(
                "월 관리비 (숫자만 입력해도 자동 변환)",
                key="comm_ad_maintenance_fee",
                placeholder="예: 15 또는 월 15만 원 또는 자체관리",
                on_change=_on_comm_maint_fee_change
            )
        with cmf2:
            st.text_input("세부내역", key="comm_ad_maintenance_detail", placeholder="예: 공용청소, 승강기유지비 등")

        # 06. 거래 형태 & 07. 거래 가격
        st.markdown("""
        <div style="display:flex; justify-content:space-between; align-items:center; margin-top: 10px;">
            <b>06. 거래 형태 & 07. 거래 가격</b>
            <span class="spec-badge badge-red">법정 필수</span>
        </div>
        """, unsafe_allow_html=True)
        cpr1, cpr2 = st.columns([1, 1.4])
        with cpr1:
            c_trades = ["월세", "전세", "매매"] if not is_comm_ad_sale else ["매매", "월세"]
            if st.session_state.comm_ad_trade_type not in c_trades:
                c_trades.append(st.session_state.comm_ad_trade_type)
            st.selectbox("거래 형태", c_trades, key="comm_ad_trade_type", on_change=_sync_comm_ad_to_thumb_poster)
        with cpr2:
            st.text_input(
                "거래 가격 (기본단위: 만원)",
                key="comm_ad_price_text",
                placeholder="예: 3000/150 또는 보증금 3,000만원 / 월세 150만원",
                on_change=_on_comm_price_change
            )

        # 08. [임차] 권리금 / [매매] 수익률 & 투자금 분석
        if not is_comm_ad_sale:
            st.markdown("""
            <div style="display:flex; justify-content:space-between; align-items:center; margin-top: 10px;">
                <b>08. 권리금 유무</b>
                <span class="spec-badge badge-gold">상가 실무 핵심</span>
            </div>
            """, unsafe_allow_html=True)
            st.text_input("권리금 정보", key="comm_ad_premium_fee", on_change=_sync_comm_ad_to_thumb_poster, placeholder="예: 무권리 (권리금 없음) 또는 시설권리금 협의")
        else:
            st.markdown("""
            <div style="display:flex; justify-content:space-between; align-items:center; margin-top: 10px;">
                <b>08. 수익률 및 투자금 분석</b>
                <span class="spec-badge badge-gold">수익형 매매 핵심</span>
            </div>
            """, unsafe_allow_html=True)
            st.text_input("기임대차 현황 (보증금/월세)", key="comm_ad_deposit_rent_summary", placeholder="예: 보증금 8,000만 원 / 월 650만 원")
            cs_inv1, cs_inv2, cs_inv3 = st.columns(3)
            with cs_inv1:
                st.text_input("융자금(대출)", key="comm_ad_loan_amount", placeholder="예: 6억 원")
            with cs_inv2:
                st.text_input("실투자금", key="comm_ad_actual_investment", placeholder="예: 8억 2,000만 원")
            with cs_inv3:
                st.text_input("연간 수익률", key="comm_ad_yield_rate", placeholder="예: 확정 수익률 연 6.8%")

        # 09. 방향 (주출입구 기준)
        st.markdown("""
        <div style="display:flex; justify-content:space-between; align-items:center; margin-top: 10px;">
            <b>09. 방향 (주된 출입구 기준)</b>
            <span class="spec-badge badge-red">법정 필수 (출입구 기준)</span>
        </div>
        """, unsafe_allow_html=True)
        st.text_input("방향", key="comm_ad_direction", on_change=_sync_comm_ad_to_thumb_poster, placeholder="예: 남서향 (주된 출입구 기준)")

        # 10. 입점(입주)가능일 & 11. 총주차대수
        cmv1, cmv2 = st.columns(2)
        with cmv1:
            st.markdown("""
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <b>10. 입점(입주)가능일</b>
                <span class="spec-badge badge-red">법정 필수</span>
            </div>
            """, unsafe_allow_html=True)
            st.text_input("입점가능일", key="comm_ad_move_in_date", placeholder="예: 즉시입점")
        with cmv2:
            st.markdown("""
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <b>11. 총주차대수</b>
                <span class="spec-badge badge-red">법정 필수</span>
            </div>
            """, unsafe_allow_html=True)
            st.text_input("총주차대수", key="comm_ad_parking", placeholder="예: 총 20대 (점포 1대 무료)")

        # 12. 현재 업종 & 추천 업종
        st.markdown("""
        <div style="display:flex; justify-content:space-between; align-items:center; margin-top: 10px;">
            <b>12. 현재 및 추천 업종</b>
            <span class="spec-badge badge-blue">상가 실무 (인허가)</span>
        </div>
        """, unsafe_allow_html=True)
        cus1, cus2 = st.columns(2)
        with cus1:
            st.text_input("현재 상태/업종", key="comm_ad_current_use", placeholder="예: 공실 또는 카페 성업중")
        with cus2:
            st.text_input("추천 업종", key="comm_ad_recommended_use", on_change=_sync_comm_ad_to_thumb_poster, placeholder="예: 카페, 음식점, 베이커리 등")

        # 13. 건축물 용도 (법정 주용도)
        st.markdown("""
        <div style="display:flex; justify-content:space-between; align-items:center; margin-top: 10px;">
            <b>13. 건축물 용도 (법정 주용도)</b>
            <span class="spec-badge badge-red">법정 필수 (용도)</span>
        </div>
        """, unsafe_allow_html=True)
        st.text_input("건축물 용도", key="comm_ad_building_use", placeholder="예: 제1종 근린생활시설")

        # 14. 용도지역 & 용도지구 (신소장님 필수 항목)
        st.markdown("""
        <div style="display:flex; justify-content:space-between; align-items:center; margin-top: 10px;">
            <b>14. 용도지역 및 용도지구</b>
            <span class="spec-badge badge-gold">인허가 핵심 (토지이용계획)</span>
        </div>
        """, unsafe_allow_html=True)
        czn1, czn2 = st.columns(2)
        with czn1:
            st.text_input("용도지역", key="comm_ad_zone_region", placeholder="예: 일반상업지역, 준주거지역 등")
        with czn2:
            st.text_input("용도지구/구역", key="comm_ad_zone_district", placeholder="예: 방화지구, 지구단위계획구역")

        # 15. 주구조 (건축물 주구조)
        st.markdown("""
        <div style="display:flex; justify-content:space-between; align-items:center; margin-top: 10px;">
            <b>15. 주구조 (건물 구조)</b>
            <span class="spec-badge badge-green">확인설명서 (대장 표제부)</span>
        </div>
        """, unsafe_allow_html=True)
        st.text_input("주구조", key="comm_ad_structure", on_change=_sync_comm_ad_to_thumb_poster, placeholder="예: 철근콘크리트구조, 일반철골구조 등")

        # 16. 사용승인일 (준공일) & 17. 주요 설비 및 시설
        cbu1, cbu2 = st.columns(2)
        with cbu1:
            st.markdown("""
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <b>16. 사용승인일 (준공일)</b>
                <span class="spec-badge badge-red">법정 필수</span>
            </div>
            """, unsafe_allow_html=True)
            st.text_input("사용승인일", key="comm_ad_approval_date", placeholder="예: 2018년 06월 15일")
        with cbu2:
            st.markdown("""
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <b>17. 주요 설비 및 시설</b>
                <span class="spec-badge badge-blue">상가 실무 (전기kW/가스/승강기)</span>
            </div>
            """, unsafe_allow_html=True)
            st.text_input("시설 정보", key="comm_ad_facility_info", placeholder="예: 전기 15kW 승압, 도시가스, 승강기 완비")

        # 18. 중개사무소 정보
        st.markdown("""
        <div style="display:flex; justify-content:space-between; align-items:center; margin-top: 10px;">
            <b>18. 중개사무소 정보</b>
            <span class="spec-badge badge-red">법정 5대 필수 항목</span>
        </div>
        """, unsafe_allow_html=True)
        st.checkbox("✅ 중개사무소 정보 포함하기", key="comm_ad_include_office_info")
        if st.session_state.comm_ad_include_office_info:
            cof1, cof2 = st.columns(2)
            with cof1:
                st.text_input("중개사무소 상호", key="comm_ad_office_name")
                st.text_input("대표자 성명", key="comm_ad_office_owner")
                st.text_input("사무소 연락처", key="comm_ad_office_phone")
            with cof2:
                st.text_input("등록번호", key="comm_ad_office_reg_no")
                st.text_input("소재지", key="comm_ad_office_address")

            cas1, cas2 = st.columns(2)
            with cas1:
                st.text_input("소속공인중개사 성명", key="comm_ad_assistant_name", help="공인중개사법상 소속공인중개사는 광고 명시가 가능하며, 중개보조원은 명시할 수 없습니다.")
            with cas2:
                st.text_input("담당자 직통 연락처", key="comm_ad_assistant_phone", on_change=_sync_comm_ad_to_thumb_poster)

    with col_cad_out:
        st.markdown("### 📋 네이버 광고 상가 점검표 (대조용)")
        st.caption("네이버 부동산 상가 매물 등록창을 띄워두고 위에서부터 순서대로 보며 등록하세요.")

        current_comm_spec_data = {
            "comm_mode": "sale" if is_comm_ad_sale else "lease",
            "location": st.session_state.get("comm_ad_location", ""),
            "area_exclusive": st.session_state.get("comm_ad_area_exclusive", ""),
            "area_contract": st.session_state.get("comm_ad_area_contract", ""),
            "floor_info": st.session_state.get("comm_ad_floor_info", ""),
            "restroom": st.session_state.get("comm_ad_restroom", ""),
            "maintenance_fee": st.session_state.get("comm_ad_maintenance_fee", ""),
            "maintenance_detail": st.session_state.get("comm_ad_maintenance_detail", ""),
            "trade_type": st.session_state.get("comm_ad_trade_type", "월세" if not is_comm_ad_sale else "매매"),
            "price_text": st.session_state.get("comm_ad_price_text", ""),
            "premium_fee": st.session_state.get("comm_ad_premium_fee", ""),
            "deposit_rent_summary": st.session_state.get("comm_ad_deposit_rent_summary", ""),
            "loan_amount": st.session_state.get("comm_ad_loan_amount", ""),
            "actual_investment": st.session_state.get("comm_ad_actual_investment", ""),
            "yield_rate": st.session_state.get("comm_ad_yield_rate", ""),
            "direction": st.session_state.get("comm_ad_direction", ""),
            "move_in_date": st.session_state.get("comm_ad_move_in_date", ""),
            "parking": st.session_state.get("comm_ad_parking", ""),
            "current_use": st.session_state.get("comm_ad_current_use", ""),
            "recommended_use": st.session_state.get("comm_ad_recommended_use", ""),
            "building_use": st.session_state.get("comm_ad_building_use", ""),
            "zone_region": st.session_state.get("comm_ad_zone_region", "일반상업지역"),
            "zone_district": st.session_state.get("comm_ad_zone_district", ""),
            "structure": st.session_state.get("comm_ad_structure", "철근콘크리트구조"),
            "approval_date": st.session_state.get("comm_ad_approval_date", ""),
            "facility_info": st.session_state.get("comm_ad_facility_info", ""),
            "office_name": st.session_state.get("comm_ad_office_name", "참좋은공인중개사사무소"),
            "office_owner": st.session_state.get("comm_ad_office_owner", "신제환"),
            "office_reg_no": st.session_state.get("comm_ad_office_reg_no", "제 26530-2026-00009 호"),
            "office_address": st.session_state.get("comm_ad_office_address", "부산광역시 사상구 강선로 9, 1층"),
            "office_phone": st.session_state.get("comm_ad_office_phone", "010-9667-4201"),
            "include_office_info": st.session_state.get("comm_ad_include_office_info", False),
            "assistant_name": st.session_state.get("comm_ad_assistant_name", ""),
            "assistant_phone": st.session_state.get("comm_ad_assistant_phone", ""),
        }

        # 1. 1080px 고화질 상가 카드 (최우선 표시 및 100% 저장)
        st.markdown("### 🖼️ 1080px 상가 중개대상물 표시 카드")
        st.caption("블로그 본문 및 SNS에 바로 활용하는 1:1 정방형 1080px 고화질 명시사항 카드입니다.")
        with st.spinner("상가 표시 카드 렌더링 중..."):
            comm_card_img = render_commercial_spec_table_image(current_comm_spec_data)
        st.image(comm_card_img, caption="1080px 정방형 상가 중개대상물 표시 카드", use_container_width=True)
        comm_card_byte_arr = io.BytesIO()
        comm_card_img.save(comm_card_byte_arr, format="PNG", quality=95)
        comm_card_bytes = comm_card_byte_arr.getvalue()

        clean_comm_loc = re.sub(r'[^\w\s-]', '', (st.session_state.comm_ad_location.split(" ")[-1] if st.session_state.comm_ad_location else "상가매물")).strip()
        comm_card_filename = f"상가중개대상물표시_{clean_comm_loc}_{'매매' if is_comm_ad_sale else '임차'}.png"

        render_pc_save_button(
            file_bytes=comm_card_bytes,
            filename=comm_card_filename,
            label="💾 1080px 상가 중개대상물 표시 카드 저장",
            uid_key="comm_ad_card_pc_save",
            bg_color="#2563EB",
            text_color="#FFFFFF"
        )

        st.markdown("<br/>", unsafe_allow_html=True)

        # 2. 블로그 스마트에디터 표 서식 & [신규] 이미지 ➔ HTML 변환기 (좌우 2칸 배치)
        st.markdown("<br/>", unsafe_allow_html=True)
        col_tbl_comm, col_img_comm = st.columns([1.1, 0.9])
        with col_tbl_comm:
            st.markdown("### 📝 네이버 블로그 스마트에디터 다크골드 표 서식")
            st.caption("블로그 글쓰기 창에 바로 붙여넣는 세련된 다크골드 표입니다. [완성된 표 서식 복사] 또는 [완성된 표(.html) 통합 파일 다운로드]를 이용하세요.")
            comm_blog_html = generate_commercial_blog_html_table(current_comm_spec_data)
            st.markdown(comm_blog_html, unsafe_allow_html=True)
            render_blog_html_action_bar(comm_blog_html, "중개대상물정보.html", "comm_blog_html")

        with col_img_comm:
            render_image_to_html_converter(
                prop_type="comm",
                key_prefix="comm_table_side",
                item_no=st.session_state.get("comm_item_no", "HD01"),
                clean_trade=("매매" if is_comm_ad_sale else "임차")
            )

        # 번들용 HTML 캐시 저장
        comm_html_bytes = generate_standalone_blog_html_file(comm_blog_html, title="중개대상물정보")
        st.session_state["_bundle_html_bytes_comm"] = (comm_html_bytes, "중개대상물정보.html")
        st.session_state["_bundle_card_bytes_comm"] = (comm_card_bytes, comm_card_filename)

        render_quick_save_bar(prop_type="comm", key_prefix="comm_ad_bottom")


# ====================================================
# [ 탭 2-4 ] 공장 / 창고 네이버 광고 & 중개대상물 표시 생성기
# ====================================================
def render_tab_factory_ad():
    st.markdown('''
    <div style="background-color: #F8F9FB; border-left: 4px solid #3182CE; padding: 12px 18px; border-radius: 6px; margin-bottom: 20px;">
        <span style="font-size: 15px; font-weight: 700; color: #1E2022;">
            🏭 공장 / 창고 인터넷 표시·광고 점검표 (16개 법정 항목)
        </span><br/>
        <span style="font-size: 13px; color: #6C757D;">
            공장용지, 층고, 호이스트, 전력(동력 kW), 진입도로 폭 등 공장/창고 실무에 특화된 법정 항목을 완벽 지원합니다.
        </span>
    </div>
    ''', unsafe_allow_html=True)

    # 상단 썸네일 데이터 실시간 동기화 배너
    with st.expander("🌐 [1초 동시 융합] 공장/창고 네이버 매물번호 + 건축물대장/토지이용계획원 PDF 자동완성", expanded=False):
        c_fcr1, c_fcr2 = st.columns([2.5, 1])
        with c_fcr1:
            f_art_val = st.text_input("네이버 부동산 공장/창고 매물 번호 또는 URL", placeholder="예: 2428591234", key="factory_input_naver_article_no")
        with c_fcr2:
            st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
            btn_f_crawl = st.button("🚀 공장 1초 자동완성", type="primary", use_container_width=True, key="btn_crawl_factory_naver")
        up_f_docs = st.file_uploader(
            "📄 [선택] 공장 건축물대장 / 토지이용계획원 / 토지대장 PDF 함께 올리기 (동시 입력 시 대장 우선 융합 · 면적/용도는 매물번호 우선)",
            type=["pdf"], accept_multiple_files=True, key="factory_crawl_with_bldg_doc_pdf"
        )
        f_has_art = bool(f_art_val.strip() and extract_article_number(f_art_val.strip()))
        f_pdf_part = "-".join([f"{f.name}_{f.size}" for f in up_f_docs]) if up_f_docs else "NO_PDF"
        f_fuse_sig = f"{f_art_val.strip()}|{f_pdf_part}" if (f_has_art or up_f_docs) else ""
        f_auto_now = bool(f_fuse_sig) and _should_auto_fuse(
            st.session_state.get("last_factory_fuse_sig", ""), f_art_val.strip() if f_has_art else "", f_pdf_part
        )
        if btn_f_crawl or f_auto_now:
            c_f_data, d_f_data = {}, {}
            msg_parts = []
            if f_art_val.strip() and extract_article_number(f_art_val.strip()):
                with st.spinner("네이버 공장/창고 매물 조회 중..."):
                    f_ok, f_msg, c_f_data = crawl_naver_article(f_art_val.strip())
                    if f_ok:
                        msg_parts.append(f_msg)
                    elif btn_f_crawl and not up_f_docs:
                        st.error(f"⚠️ {f_msg}")
            if up_f_docs:
                with st.spinner("공장 공적서류(건축물대장·토지이용계획원) 분석 중..."):
                    d_lbl, d_f_data = _parse_uploaded_official_docs(up_f_docs)
                    if d_f_data:
                        msg_parts.append(f"🏛️ [{d_lbl}] 반영")
            if f_fuse_sig:
                st.session_state["last_factory_fuse_sig"] = f_fuse_sig
            if c_f_data or d_f_data:
                fused_f = merge_crawled_and_document_data(c_f_data, d_f_data) if (c_f_data and d_f_data) else (c_f_data or d_f_data)
                queue_state_update("apply_factory", data=fused_f, clean_previous=True, success_msg=f"🎉 {' + '.join(msg_parts)} 완료! 공장 점검표에 자동 반영되었습니다.", target_tab="🏭 공장")
            elif btn_f_crawl:
                st.warning("매물번호 또는 건축물대장 PDF를 입력해주세요.")

    col_fs1, col_fs2 = st.columns([3, 1])
    with col_fs1:
        st.markdown('''
        <div style="font-size:13.5px; color:#1A365D; background:#EBF8FF; border:1px solid #90CDF4; padding:8px 14px; border-radius:6px;">
            🔄 <b>공장 썸네일 데이터 연동:</b> 썸네일에서 수정한 공장명, 거래형태, 가격, 대지/연면적, 층고, 호이스트, 전력이 점검표에 자동 연동됩니다.
        </div>
        ''', unsafe_allow_html=True)
    with col_fs2:
        if st.button("🔄 공장 썸네일값 즉시 동기화", key="btn_sync_factory_ad", use_container_width=True):
            st.session_state.factory_ad_trade_type = st.session_state.factory_trade_type
            st.session_state.factory_ad_price_text = st.session_state.factory_price_text
            st.session_state.factory_ad_structure = st.session_state.factory_spec1
            st.session_state.factory_ad_hoist = st.session_state.factory_spec3
            st.session_state.factory_ad_move_in_date = st.session_state.factory_spec5
            if st.session_state.factory_main_title:
                st.session_state.factory_ad_location = f"부산광역시 사상구 ({st.session_state.factory_main_title})"
            st.success("공장 썸네일 데이터가 점검표에 동기화되었습니다!")
            st.rerun()

    # 좌우 분할 (입력 폼 / 실시간 미리보기)
    col_in, col_out = st.columns([1.1, 1.2])
    with col_in:
        st.markdown("### 📋 공장/창고 16대 점검항목 입력 및 수정")
        render_ad_item_no_field("factory")
        st.text_input("1. 소재지 (지번 포함)", key="factory_ad_location", on_change=_sync_factory_ad_to_thumb_poster)
        c_fa1, c_fa2 = st.columns(2)
        with c_fa1:
            st.text_input("2-1. 대지면적 (㎡)", key="factory_ad_area_land", on_change=_sync_factory_ad_to_thumb_poster)
        with c_fa2:
            st.text_input("2-2. 연면적 (㎡)", key="factory_ad_area_gross", on_change=_sync_factory_ad_to_thumb_poster)
        st.text_input("3. 용도지역 / 지목", key="factory_ad_zoning")
        st.text_input("4. 건축물 용도", key="factory_ad_building_use")
        c_fh1, c_fh2 = st.columns(2)
        with c_fh1:
            st.text_input("5. 층고 / 처마고", key="factory_ad_height", on_change=_sync_factory_ad_to_thumb_poster)
        with c_fh2:
            st.text_input("6. 호이스트 설비", key="factory_ad_hoist", on_change=_sync_factory_ad_to_thumb_poster)
        c_fp1, c_fp2 = st.columns(2)
        with c_fp1:
            st.text_input("7. 동력 (전기 kW)", key="factory_ad_power", on_change=_sync_factory_ad_to_thumb_poster)
        with c_fp2:
            st.text_input("8. 진입도로 폭 (m)", key="factory_ad_road")
        c_ft1, c_ft2 = st.columns(2)
        with c_ft1:
            st.selectbox("9. 거래 형태", ["매매", "월세", "임대", "급매"], key="factory_ad_trade_type", on_change=_sync_factory_ad_to_thumb_poster)
        with c_ft2:
            st.text_input("10. 거래 금액", key="factory_ad_price_text", on_change=_sync_factory_ad_to_thumb_poster)
        st.text_input("11. 관리비", key="factory_ad_maintenance_fee")
        st.text_input("12. 주차 대수 및 마당", key="factory_ad_parking")
        st.text_input("13. 입주 가능일", key="factory_ad_move_in_date", on_change=_sync_factory_ad_to_thumb_poster)
        st.text_input("14. 사용승인일", key="factory_ad_approval_date")
        st.text_input("15. 주출입구 방향", key="factory_ad_direction")

        st.markdown("#### 🏢 중개사무소 정보")
        st.checkbox("중개사무소 정보 포함", key="factory_ad_include_office")
        c_fas1, c_fas2 = st.columns(2)
        with c_fas1:
            st.text_input("소속공인중개사(직원) 성명", key="factory_ad_as_name", placeholder="미입력 시 생략")
        with c_fas2:
            st.text_input("소속공인중개사 연락처", key="factory_ad_as_phone", on_change=_sync_factory_ad_to_thumb_poster, placeholder="미입력 시 생략")

    with col_out:
        st.markdown("### 📊 실시간 공장 점검표 미리보기 & 복사")
        factory_dict = {
            "location": st.session_state.factory_ad_location,
            "area_land": st.session_state.factory_ad_area_land,
            "area_gross": st.session_state.factory_ad_area_gross,
            "zoning": st.session_state.factory_ad_zoning,
            "building_use": st.session_state.factory_ad_building_use,
            "height": st.session_state.factory_ad_height,
            "hoist": st.session_state.factory_ad_hoist,
            "power": st.session_state.factory_ad_power,
            "road": st.session_state.factory_ad_road,
            "trade_type": st.session_state.factory_ad_trade_type,
            "price_text": st.session_state.factory_ad_price_text,
            "maintenance_fee": st.session_state.factory_ad_maintenance_fee,
            "parking": st.session_state.factory_ad_parking,
            "move_in_date": st.session_state.factory_ad_move_in_date,
            "approval_date": st.session_state.factory_ad_approval_date,
            "direction": st.session_state.factory_ad_direction,
            "include_office_info": st.session_state.factory_ad_include_office,
            "office_name": st.session_state.get("ad_office_name", "참좋은공인중개사사무소"),
            "office_owner": st.session_state.get("ad_office_owner", "신제환"),
            "office_reg_no": st.session_state.get("ad_office_reg_no", "제 26530-2026-00009 호"),
            "office_address": st.session_state.get("ad_office_address", "부산광역시 사상구 강선로 9, 1층"),
            "office_phone": st.session_state.get("ad_office_phone", "010-9667-4201"),
            "assistant_name": st.session_state.factory_ad_as_name,
            "assistant_phone": st.session_state.factory_ad_as_phone
        }
        factory_items = get_factory_spec_table_data(factory_dict)
        factory_html = generate_blog_html_table(factory_dict, items=factory_items)
        factory_txt = generate_clipboard_text(factory_dict, items=factory_items)
        factory_guide = generate_naver_ad_guide_text(factory_dict, items=factory_items)

        # 1. 1080px 고화질 공장 표시 카드 이미지 (최우선 표시 및 100% 저장)
        st.markdown("### 🖼️ 1080px 공장 중개대상물 표시 카드")
        st.caption("블로그 본문 및 SNS에 바로 활용하는 1:1 정방형 1080px 고화질 명시사항 카드입니다.")
        with st.spinner("공장 점검표 카드 이미지 생성 중..."):
            f_card_img = render_spec_table_image(factory_dict, items=factory_items)
        st.image(f_card_img, caption="1080px 정방형 공장 중개대상물 표시 카드", use_container_width=True)
        f_card_io = io.BytesIO()
        f_card_img.save(f_card_io, format="PNG", quality=98)
        f_card_bytes = f_card_io.getvalue()
        f_card_name = f"중개대상물표시_공장_{st.session_state.factory_ad_trade_type}.png"
        render_pc_save_button(
            file_bytes=f_card_bytes,
            filename=f_card_name,
            label="💾 1080px 공장 표시 카드 저장",
            uid_key="factory_ad_card_pc_save",
            bg_color="#2563EB",
            text_color="#FFFFFF"
        )

        st.markdown("<br/>", unsafe_allow_html=True)

        # 2. 블로그 스마트에디터 표 서식 & [신규] 이미지 ➔ HTML 변환기 (좌우 2칸 배치)
        st.markdown("<br/>", unsafe_allow_html=True)
        col_tbl_factory, col_img_factory = st.columns([1.1, 0.9])
        with col_tbl_factory:
            st.markdown("### 📝 네이버 블로그 스마트에디터 표 서식")
            st.caption("블로그 글쓰기 창에 바로 붙여넣는 세련된 다크골드 표입니다. [완성된 표 서식 복사] 또는 [완성된 표(.html) 통합 파일 다운로드]를 이용하세요.")
            st.markdown(factory_html, unsafe_allow_html=True)
            render_blog_html_action_bar(factory_html, "중개대상물정보.html", "factory_blog_html")

        with col_img_factory:
            render_image_to_html_converter(
                prop_type="factory",
                key_prefix="factory_table_side",
                item_no=st.session_state.get("factory_item_no", "F01"),
                clean_trade=st.session_state.factory_ad_trade_type
            )

        # 번들용 HTML 캐시 저장
        factory_html_bytes = generate_standalone_blog_html_file(factory_html, title="중개대상물정보")
        st.session_state["_bundle_html_bytes_factory"] = (factory_html_bytes, "중개대상물정보.html")
        st.session_state["_bundle_card_bytes_factory"] = (f_card_bytes, f_card_name)

        render_quick_save_bar(prop_type="factory", key_prefix="factory_ad_bottom")


# ====================================================
# [ 탭 4 ] 이미지 ➔ HTML 블로그 서식 변환기 전용 메인 탭
# ====================================================
def render_tab_image_to_html():
    """
    [메인 대메뉴 탭] 🖼️ 이미지 ➔ HTML 블로그 서식 변환기 전용 화면:
    1) 매물 사진, 평면도, 안내 포스터 등 임의의 이미지를 올리면 Base64 내장형 반응형 HTML 코드로 1초 완성
    2) [📋 HTML 코드 복사] 및 [💾 이미지 HTML (.html) 단독 다운로드] 제공
    3) 매물 번호/종류 연동을 통한 4종 일괄 다운로드(ZIP) 번들 세션 자동 연동
    """
    import base64
    import io
    from PIL import Image

    st.markdown("""
    <div style="background: linear-gradient(135deg, #1E293B 0%, #0F172A 100%); border-left: 5px solid #3B82F6; padding: 18px 24px; border-radius: 12px; margin-bottom: 22px; color: #FFFFFF; box-shadow: 0 4px 16px rgba(15, 23, 42, 0.15);">
        <div style="display:flex; justify-content:space-between; align-items:center;">
            <div>
                <span style="font-size: 20px; font-weight: 800; color: #60A5FA;">
                    🖼️ 이미지 ➔ HTML 블로그 서식 변환기
                </span><br/>
                <span style="font-size: 13.5px; color: #CBD5E1; margin-top: 5px; display:inline-block; line-height: 1.5;">
                    매물 현장 사진, 내부 인테리어, 평면도, 단지 배치도, 홍보 포스터 등 임의의 이미지 파일을 올리시면 네이버 블로그에 최적화된 <b>반응형 HTML 코드</b>로 즉시 변환해 드립니다.
                </span>
            </div>
            <span style="background: #2563EB; color: #FFFFFF; font-size: 13px; font-weight: 800; padding: 6px 14px; border-radius: 20px; letter-spacing: -0.3px;">
                블로그 전용 원클릭 변환
            </span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    c_opt1, c_opt2, c_opt3 = st.columns([1.1, 1, 1])
    with c_opt1:
        selected_prop_type = st.selectbox(
            "연동할 매물 종류 선택 (4종 일괄 다운로드 연동)",
            options=["apt", "comm", "house", "factory"],
            format_func=lambda x: {"apt": "🏢 아파트", "comm": "🏬 상가", "house": "🏡 주택", "factory": "🏭 공장"}.get(x, x),
            key="img_conv_main_prop_type"
        )
    with c_opt2:
        default_no = str(st.session_state.get("item_no") or st.session_state.get(f"{selected_prop_type}_item_no") or "2664012103")
        target_item_no = st.text_input("매물번호 (선택)", value=default_no, key="img_conv_main_item_no", placeholder="매물번호")
    with c_opt3:
        target_save_name = st.text_input("저장 파일명 (기본: 브리핑)", value="브리핑", key="img_conv_main_save_name", placeholder="브리핑")

    st.markdown("<br/>", unsafe_allow_html=True)

    uploaded_img = st.file_uploader(
        "변환할 이미지 파일을 끌어다 놓거나 선택하세요 (PNG, JPG, JPEG, WEBP, GIF)",
        type=["png", "jpg", "jpeg", "webp", "gif"],
        key="img_conv_main_uploader",
        help="외부 이미지 호스팅 없이 네이버 블로그 본문 어디서든 100% 안전하게 열리는 Base64 데이터 URI 내장 HTML 코드로 변환됩니다."
    )

    if uploaded_img is not None:
        try:
            raw_bytes = uploaded_img.getvalue()
            # 네이버 블로그 클립보드(image/png) 100% 호환 표준 PNG로 자동 정규화 (EXIF 회전 보정 포함)
            data_uri, norm_png_bytes, img_w, img_h = _normalize_image_to_png_data_uri(raw_bytes)

            # 스타일 옵션 바
            st.markdown("<div style='font-size:13px; font-weight:700; color:#334155; margin:12px 0 6px 0;'>🎨 HTML 서식 스타일 옵션</div>", unsafe_allow_html=True)
            col_s1, col_s2, col_s3 = st.columns(3)
            with col_s1:
                align_opt = st.selectbox("이미지 정렬", ["가운데 정렬 (권장)", "왼쪽 정렬", "오른쪽 정렬"], key="img_conv_align")
            with col_s2:
                max_w_opt = st.selectbox("최대 너비", ["100% (화면 맞춤 반응형)", "1080px (고화질 원본)", "800px (블로그 본문 표준)", "600px (컴팩트)"], key="img_conv_maxw")
            with col_s3:
                radius_opt = st.selectbox("모서리 효과", ["둥근 모서리 (8px, 세련됨)", "원형 라운드 (16px)", "각진 모서리 (0px)"], key="img_conv_radius")

            align_val = "center" if "가운데" in align_opt else ("left" if "왼쪽" in align_opt else "right")
            max_w_val = "100%" if "100%" in max_w_opt else ("1080px" if "1080px" in max_w_opt else ("800px" if "800px" in max_w_opt else "600px"))
            radius_val = "8px" if "8px" in radius_opt else ("16px" if "16px" in radius_opt else "0px")

            # 블로그 본문 삽입용 HTML 스니펫
            html_snippet = f'''<div style="text-align: {align_val}; margin: 20px 0; padding: 10px 0;">
    <img src="{data_uri}" alt="매물 이미지 No.{target_item_no}" style="max-width: {max_w_val}; width: auto; height: auto; border-radius: {radius_val}; box-shadow: 0 4px 16px rgba(0, 0, 0, 0.12); display: inline-block;" />
</div>'''

            # 독립 실행형 완성본 .html 파일 (상단 '이 표(이미지) 전체 복사하기' 파란 버튼 포함)
            prop_kr = {"apt": "아파트", "comm": "상가", "house": "주택", "factory": "공장"}.get(selected_prop_type, "매물")
            safe_save_base = re.sub(r'[\\/*?:"<>|\'\"]', '', str(target_save_name or "브리핑")).strip() or "브리핑"
            if safe_save_base.lower().endswith(".html"):
                safe_save_base = safe_save_base[:-5]
            standalone_bytes = build_standalone_image_html_bytes(
                data_uri=data_uri,
                title=safe_save_base,
                align_val=align_val,
                max_w_val=max_w_val,
                radius_val=radius_val,
                alt_text=safe_save_base
            )
            clean_fn = f"{safe_save_base}.html"

            # 4종 일괄 다운로드 캐시 자동 동기화
            st.session_state[f"_bundle_image_html_bytes_{selected_prop_type}"] = (standalone_bytes, clean_fn)
            st.session_state[f"_bundle_image_html_code_{selected_prop_type}"] = html_snippet

            st.markdown("<br/>", unsafe_allow_html=True)

            # 상단 원클릭 [이 표(이미지) 전체 복사하기] 파란색 안내 박스 (중개대상물표와 동일 UI)
            render_image_copy_guide_box(
                data_uri=data_uri,
                align_val=align_val,
                max_w_val=max_w_val,
                radius_val=radius_val,
                alt_text=f"매물 이미지 No.{target_item_no}",
                compact=False
            )

            # 좌우 2분할 (좌: 이미지 미리보기 / 우: HTML 코드 & 액션)
            col_view1, col_view2 = st.columns([1, 1])
            with col_view1:
                st.markdown("#### 🖼️ 변환된 이미지 미리보기")
                st.image(raw_bytes, caption=f"{uploaded_img.name} ({img_w}×{img_h}px · {len(raw_bytes)//1024:,} KB)", use_container_width=True)

            with col_view2:
                st.markdown("#### 📄 생성된 네이버 블로그 HTML 코드")
                st.caption("아래 코드를 복사하여 블로그 스마트에디터 HTML 모드나 서식에 넣으시면 이미지가 깨짐 없이 바로 출력됩니다.")
                st.code(html_snippet[:400] + "\n... [중략: 고화질 Base64 이미지 데이터 내장] ...\n" + html_snippet[-80:], language="html")

                c_ac1, c_ac2 = st.columns(2)
                with c_ac1:
                    b64_for_copy = base64.b64encode(html_snippet.encode("utf-8")).decode("ascii")
                    copy_script = f"""
                    <!DOCTYPE html>
                    <html>
                    <head><meta charset="utf-8">
                    <style>
                        body {{ margin:0; padding:0; overflow:hidden; }}
                        .btn {{
                            width: 100%;
                            height: 44px;
                            background-color: #2563EB;
                            color: white;
                            border: none;
                            border-radius: 8px;
                            font-family: -apple-system, BlinkMacSystemFont, 'Malgun Gothic', sans-serif;
                            font-size: 14px;
                            font-weight: 800;
                            display: flex;
                            justify-content: center;
                            align-items: center;
                            gap: 8px;
                            cursor: pointer;
                            box-shadow: 0 4px 12px rgba(37,99,235,0.28);
                            transition: all 0.2s;
                        }}
                        .btn:hover {{ background-color: #1D4ED8; }}
                    </style>
                    </head>
                    <body>
                    <button id="copyBtn" class="btn" onclick="doCopy()">
                        <span>📋</span><span id="txt">HTML 코드 복사</span>
                    </button>
                    <script>
                    function doCopy() {{
                        var t = decodeURIComponent(escape(window.atob('{b64_for_copy}')));
                        if (navigator.clipboard) {{
                            navigator.clipboard.writeText(t).then(function() {{
                                var b = document.getElementById('copyBtn');
                                var txt = document.getElementById('txt');
                                b.style.backgroundColor = '#10B981';
                                txt.innerText = '✅ 복사 완료! (블로그에 Ctrl+V)';
                                setTimeout(function() {{
                                    b.style.backgroundColor = '#2563EB';
                                    txt.innerText = 'HTML 코드 복사';
                                }}, 3000);
                            }});
                        }}
                    }}
                    </script>
                    </body>
                    </html>
                    """
                    components.html(copy_script, height=48)

                with c_ac2:
                    st.download_button(
                        label="💾 이미지 HTML (.html) 단독 다운로드",
                        data=standalone_bytes,
                        file_name=clean_fn,
                        mime="text/html",
                        key="main_tab_img_html_dl",
                        use_container_width=True,
                        help="이미지 데이터가 내장된 독립 실행형 .html 파일을 다운로드합니다."
                    )

                st.success(f"🎉 **[{prop_kr} No.{target_item_no}]** 매물과 연동되었습니다! 해당 매물 탭 하단의 올인원 바에서 **[📦 4종 일괄 다운로드 (ZIP)]**도 즉시 받으실 수 있습니다.")

        except Exception as e:
            st.error(f"이미지 변환 중 오류가 발생했습니다: {e}")
    else:
        st.info("💡 위 업로드 칸에 사진이나 이미지 파일을 끌어다 놓으시면 즉시 블로그용 HTML 코드가 완성됩니다!")


# ====================================================
# [ 탭 6 ] 🏷️ 판매완료 썸네일 스탬프 전용 메인 탭
# ====================================================
def render_tab_sold_complete():
    """
    [메인 대메뉴 탭] 🏷️ 판매완료 스탬프 생성기:
    - 기존 썸네일/매물 이미지를 업로드하면 선명한 빨간색 라운드 박스 '판매완료' 문구를 즉시 합성
    - 기본 스타일: 빨강(#E60000) 배경 + 흰색 굵은 테두리 + 굵은 흰색 '판매완료' (중앙 배치)
    - 크기(%), 투명도(%), 배경/글자/테두리 색깔, 위치(상하/좌우), 회전 각도 실시간 자유 조절
    - 완성 이미지 PNG 즉시 다운로드 & 원클릭 블로그 붙여넣기(순수 image/png 클립보드 복사)
    """
    st.markdown("""
    <div style="background: linear-gradient(135deg, #7F1D1D 0%, #B91C1C 55%, #DC2626 100%); border-left: 6px solid #FDE047; padding: 18px 24px; border-radius: 12px; margin-bottom: 20px; color: #FFFFFF; box-shadow: 0 4px 16px rgba(185, 28, 28, 0.22);">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
            <div>
                <span style="font-size: 21px; font-weight: 900; color: #FFFFFF;">
                    🏷️ 판매완료 썸네일 스탬프 생성기
                </span><br/>
                <span style="font-size: 13.5px; color: #FEE2E2; margin-top: 5px; display:inline-block; line-height: 1.5;">
                    기존에 만들어 두신 <b>썸네일 이미지</b>를 올리시면 깔끔한 <b>[판매완료]</b> 배지를 1초 만에 합성해 드립니다. 크기 · 투명도 · 색깔 · 위치를 실시간으로 조절하세요!
                </span>
            </div>
            <span style="background: rgba(255,255,255,0.18); border: 1.5px solid rgba(255,255,255,0.5); color: #FFFFFF; font-size: 13px; font-weight: 800; padding: 6px 14px; border-radius: 20px;">
                거래완료 1초 변환
            </span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # 세션 기본값 초기화 (대표님 첨부 이미지와 동일한 기본 스타일)
    sold_defaults = {
        "sold_text": "판매완료",
        "sold_bg_color": "#E60000",
        "sold_text_color": "#FFFFFF",
        "sold_border_color": "#FFFFFF",
        "sold_scale_pct": 100,
        "sold_opacity_pct": 100,
        "sold_pos_y_pct": 49,
        "sold_pos_x_pct": 50,
        "sold_border_w": 8,
        "sold_angle_deg": 0,
    }
    for k, v in sold_defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

    uploaded_sold_img = st.file_uploader(
        "판매완료 표시를 넣을 썸네일 이미지를 끌어다 놓거나 선택하세요 (PNG, JPG, JPEG, WEBP)",
        type=["png", "jpg", "jpeg", "webp"],
        key="sold_tab_uploader",
        help="썸네일 PNG/JPG 파일을 올리시면 우측 미리보기에 즉시 판매완료 배지가 합성됩니다."
    )

    col_ctrl, col_prev = st.columns([1.0, 1.15])

    with col_ctrl:
        st.markdown("### 🎨 판매완료 배지 스타일 설정")

        # 1. 표시 문구 & 빠른 문구 프리셋
        st.text_input("표시 문구", key="sold_text", placeholder="예: 판매완료, 계약완료, 거래완료")
        st.caption("빠른 문구 선택:")
        qc1, qc2, qc3, qc4 = st.columns(4)
        for col_q, q_txt in [(qc1, "판매완료"), (qc2, "계약완료"), (qc3, "거래완료"), (qc4, "임대완료")]:
            with col_q:
                if st.button(q_txt, key=f"sold_qtxt_{q_txt}", use_container_width=True):
                    st.session_state["sold_text"] = q_txt
                    st.rerun()

        st.markdown("<hr style='margin:14px 0; border:none; border-top:1px solid #E2E8F0;'/>", unsafe_allow_html=True)

        # 2. 크기 & 투명도 슬라이더
        st.slider(
            "📏 배지 크기 (%)",
            min_value=40,
            max_value=150,
            step=2,
            key="sold_scale_pct",
            help="기본값 100%가 대표님 예시와 동일한 크기입니다."
        )
        st.slider(
            "💧 투명도 (%)",
            min_value=15,
            max_value=100,
            step=5,
            key="sold_opacity_pct",
            help="100%는 선명한 불투명(기본), 숫자를 낮추면 뒤 배경 사진이 은은하게 비쳐 보입니다."
        )

        st.markdown("<hr style='margin:14px 0; border:none; border-top:1px solid #E2E8F0;'/>", unsafe_allow_html=True)

        # 3. 색깔 설정 (배경색 + 글자색 + 테두리색) & 빠른 색상 프리셋
        st.markdown("**🎨 배지 색깔 설정**")
        cc1, cc2, cc3 = st.columns(3)
        with cc1:
            st.color_picker("배경 색깔", key="sold_bg_color")
        with cc2:
            st.color_picker("글자 색깔", key="sold_text_color")
        with cc3:
            st.color_picker("테두리 색깔", key="sold_border_color")

        st.caption("빠른 배경색 선택:")
        pc1, pc2, pc3, pc4, pc5 = st.columns(5)
        color_presets = [
            (pc1, "🔴 빨강", "#E60000"),
            (pc2, "🟠 주황", "#EA580C"),
            (pc3, "🔵 네이비", "#1E3A8A"),
            (pc4, "⚫ 블랙", "#111827"),
            (pc5, "🟢 그린", "#059669"),
        ]
        for col_p, p_lbl, p_hex in color_presets:
            with col_p:
                if st.button(p_lbl, key=f"sold_cp_{p_hex}", use_container_width=True):
                    st.session_state["sold_bg_color"] = p_hex
                    st.rerun()

        st.markdown("<hr style='margin:14px 0; border:none; border-top:1px solid #E2E8F0;'/>", unsafe_allow_html=True)

        # 4. 위치 · 테두리 굵기 · 각도 미세 조정
        with st.expander("📐 위치 · 테두리 굵기 · 각도 미세 조정 (선택)", expanded=False):
            st.slider("세로 위치 (위 10% ↕ 아래 90%)", min_value=10, max_value=90, step=1, key="sold_pos_y_pct")
            st.slider("가로 위치 (좌 10% ↔ 우 90%)", min_value=10, max_value=90, step=1, key="sold_pos_x_pct")
            st.slider("테두리 굵기 (px)", min_value=0, max_value=16, step=1, key="sold_border_w")
            st.slider("회전 각도 (°)", min_value=-30, max_value=30, step=1, key="sold_angle_deg")

        st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
        if st.button("🔄 기본 '판매완료' 스타일로 복원", use_container_width=True, key="sold_reset_defaults_btn"):
            for k, v in sold_defaults.items():
                st.session_state[k] = v
            st.rerun()

    with col_prev:
        st.markdown("### 🖼️ 완성 이미지 실시간 미리보기")
        if uploaded_sold_img is not None:
            try:
                src_bytes = uploaded_sold_img.getvalue()
                result_img = render_sold_overlay_image(
                    source_image=src_bytes,
                    stamp_text=st.session_state["sold_text"],
                    bg_color=st.session_state["sold_bg_color"],
                    text_color=st.session_state["sold_text_color"],
                    border_color=st.session_state["sold_border_color"],
                    scale_pct=st.session_state["sold_scale_pct"],
                    opacity_pct=st.session_state["sold_opacity_pct"],
                    pos_y_pct=st.session_state["sold_pos_y_pct"],
                    pos_x_pct=st.session_state["sold_pos_x_pct"],
                    border_width_px=st.session_state["sold_border_w"],
                    angle_deg=st.session_state["sold_angle_deg"],
                )
                out_buf = io.BytesIO()
                result_img.save(out_buf, format="PNG")
                out_png_bytes = out_buf.getvalue()

                orig_stem = os.path.splitext(uploaded_sold_img.name)[0]
                safe_stamp = re.sub(r'[\\/*?:"<>|\s]+', '_', str(st.session_state["sold_text"] or "판매완료")).strip("_") or "판매완료"
                out_filename = f"{safe_stamp}_{orig_stem}.png"

                st.image(
                    out_png_bytes,
                    caption=f"완성 미리보기: {out_filename} ({result_img.width}×{result_img.height}px)",
                    use_container_width=True
                )

                # 1. PNG 파일 다운로드
                st.download_button(
                    label=f"💾 {st.session_state['sold_text'] or '판매완료'} 이미지 저장 (.png)",
                    data=out_png_bytes,
                    file_name=out_filename,
                    mime="image/png",
                    type="primary",
                    use_container_width=True,
                    key="sold_dl_png_btn"
                )

                # 2. 네이버 블로그 바로 붙여넣기용 순수 image/png 원클릭 복사 박스
                b64_sold = base64.b64encode(out_png_bytes).decode("ascii")
                sold_data_uri = f"data:image/png;base64,{b64_sold}"
                render_image_copy_guide_box(
                    data_uri=sold_data_uri,
                    align_val="center",
                    max_w_val="100%",
                    radius_val="0px",
                    alt_text=out_filename,
                    compact=True
                )
            except Exception as e:
                st.error(f"판매완료 이미지 합성 중 오류가 발생했습니다: {e}")
        else:
            st.markdown("""
            <div style="background:#F8FAFC; border:2px dashed #CBD5E1; border-radius:14px; padding:48px 24px; text-align:center; color:#475569;">
                <div style="display:inline-block; background:#E60000; color:#FFFFFF; font-size:28px; font-weight:900; padding:14px 44px; border-radius:16px; border:4px solid #FFFFFF; box-shadow:0 6px 18px rgba(230,0,0,0.28); margin-bottom:18px;">
                    판매완료
                </div>
                <div style="font-size:15px; font-weight:700; color:#1E293B; margin-bottom:6px;">
                    상단 업로드 칸에 썸네일 이미지를 올려주세요!
                </div>
                <div style="font-size:13px; color:#64748B; line-height:1.6;">
                    이미지를 올리시면 위와 같은 <b>판매완료 배지</b>가 즉시 합성되며,<br/>
                    좌측 슬라이더와 컬러피커로 <b>크기 · 투명도 · 색깔 · 위치</b>를 실시간으로 조정할 수 있습니다.
                </div>
            </div>
            """, unsafe_allow_html=True)


# ====================================================
# 🌟 최상위 메인 메뉴 탭: 썸네일 / 창문부착용A4 / 중개대상물표시 / 이미지➔HTML / 매물보관함 / 판매완료
# ====================================================
st.markdown("""
<style>
    /* ==================================================== */
    /* 🌟 최상위 메인 3대 메뉴 탭: 크기 3배 (38px), 간격 3배 (50px) */
    /* ==================================================== */
    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > div[role="tablist"],
    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > [data-baseweb="tab-list"] {
        gap: 14px !important;
        background-color: #F8FAFC !important;
        padding: 12px 16px !important;
        border-radius: 18px !important;
        margin-bottom: 26px !important;
        display: flex !important;
        align-items: center !important;
        border: 1.5px solid #E2E8F0 !important;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.04) !important;
        overflow-x: auto !important;
    }

    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > div[role="tablist"] > div[role="tab"],
    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > [data-baseweb="tab-list"] > [data-baseweb="tab"] {
        height: 66px !important;
        min-height: 66px !important;
        padding: 0 18px !important;
        border-radius: 14px !important;
        background-color: transparent !important;
        transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1) !important;
        border: 2px solid transparent !important;
        cursor: pointer !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        white-space: nowrap !important;
    }

    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > div[role="tablist"] > div[role="tab"] *,
    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > div[role="tablist"] > div[role="tab"] p,
    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > [data-baseweb="tab-list"] > [data-baseweb="tab"] * {
        font-size: 25px !important;
        font-weight: 800 !important;
        line-height: 1.3 !important;
        color: #475569 !important;
        letter-spacing: -0.5px !important;
    }

    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > div[role="tablist"] > div[role="tab"][aria-selected="true"],
    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > [data-baseweb="tab-list"] > [data-baseweb="tab"][aria-selected="true"] {
        background-color: #FFFFFF !important;
        border: 2.5px solid #F48A26 !important;
        box-shadow: 0 6px 20px rgba(244, 138, 38, 0.18) !important;
    }

    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > div[role="tablist"] > div[role="tab"][aria-selected="true"] *,
    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > div[role="tablist"] > div[role="tab"][aria-selected="true"] p,
    .block-container > div[data-testid="stVerticalBlock"] > div[data-testid="stTabs"] > div > [data-baseweb="tab-list"] > [data-baseweb="tab"][aria-selected="true"] * {
        color: #F48A26 !important;
        font-weight: 900 !important;
    }

    /* 📌 하위 서브 탭 (tab-panel 내부: 아파트/주택/상가/공장 등은 단정하고 깔끔한 17px) */
    div[data-testid="stTabPanel"] div[data-testid="stTabs"] div[role="tablist"],
    div[role="tabpanel"] div[data-testid="stTabs"] div[role="tablist"],
    [data-baseweb="tab-panel"] [data-baseweb="tab-list"] {
        gap: 12px !important;
        background-color: #EDF2F7 !important;
        padding: 8px 14px !important;
        border-radius: 12px !important;
        margin-bottom: 20px !important;
        border: 1px solid #E2E8F0 !important;
        box-shadow: none !important;
    }

    div[data-testid="stTabPanel"] div[data-testid="stTabs"] div[role="tablist"] div[role="tab"],
    div[role="tabpanel"] div[data-testid="stTabs"] div[role="tablist"] div[role="tab"],
    [data-baseweb="tab-panel"] [data-baseweb="tab"] {
        height: 48px !important;
        min-height: 48px !important;
        padding: 0 22px !important;
        border-radius: 9px !important;
        background-color: transparent !important;
        border: 1.5px solid transparent !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
    }

    div[data-testid="stTabPanel"] div[data-testid="stTabs"] div[role="tablist"] div[role="tab"] *,
    div[data-testid="stTabPanel"] div[data-testid="stTabs"] div[role="tablist"] div[role="tab"] p,
    [data-baseweb="tab-panel"] [data-baseweb="tab"] * {
        font-size: 17px !important;
        font-weight: 700 !important;
        line-height: 1.2 !important;
        color: #4A5568 !important;
        letter-spacing: normal !important;
    }

    div[data-testid="stTabPanel"] div[data-testid="stTabs"] div[role="tablist"] div[role="tab"][aria-selected="true"],
    [data-baseweb="tab-panel"] [data-baseweb="tab"][aria-selected="true"] {
        background-color: #FFFFFF !important;
        border: 1.5px solid #F48A26 !important;
        box-shadow: 0 2px 8px rgba(244, 138, 38, 0.15) !important;
    }

    div[data-testid="stTabPanel"] div[data-testid="stTabs"] div[role="tablist"] div[role="tab"][aria-selected="true"] *,
    div[data-testid="stTabPanel"] div[data-testid="stTabs"] div[role="tablist"] div[role="tab"][aria-selected="true"] p,
    [data-baseweb="tab-panel"] [data-baseweb="tab"][aria-selected="true"] * {
        color: #F48A26 !important;
        font-weight: 800 !important;
    }

    /* ⚡ 초고속 지연 렌더링 메인 탭바 & 서브 탭바 스타일 (활성 탭 1개만 실행하여 로그인·전환 속도 10배 가속) */
    div.st-key-active_main_tab div[role="radiogroup"] {
        display: flex !important;
        flex-direction: row !important;
        flex-wrap: wrap !important;
        gap: 12px !important;
        background-color: #F8FAFC !important;
        padding: 12px 16px !important;
        border-radius: 18px !important;
        margin-bottom: 18px !important;
        border: 1.5px solid #E2E8F0 !important;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.04) !important;
    }
    div.st-key-active_main_tab div[role="radiogroup"] > label {
        background: transparent !important;
        border: 2px solid transparent !important;
        border-radius: 14px !important;
        padding: 12px 20px !important;
        margin: 0 !important;
        cursor: pointer !important;
        transition: all 0.18s ease !important;
    }
    div.st-key-active_main_tab div[role="radiogroup"] > label > div:first-child {
        display: none !important;
    }
    div.st-key-active_main_tab div[role="radiogroup"] > label p {
        font-size: 22px !important;
        font-weight: 800 !important;
        color: #475569 !important;
        margin: 0 !important;
        white-space: nowrap !important;
    }
    div.st-key-active_main_tab div[role="radiogroup"] > label:has(input:checked) {
        background: #FFFFFF !important;
        border: 2.5px solid #F48A26 !important;
        box-shadow: 0 6px 18px rgba(244, 138, 38, 0.18) !important;
    }
    div.st-key-active_main_tab div[role="radiogroup"] > label:has(input:checked) p {
        color: #F48A26 !important;
        font-weight: 900 !important;
    }

    div.st-key-active_ad_sub div[role="radiogroup"],
    div.st-key-active_thumb_sub div[role="radiogroup"],
    div.st-key-active_poster_sub div[role="radiogroup"] {
        display: flex !important;
        flex-direction: row !important;
        flex-wrap: wrap !important;
        gap: 10px !important;
        background-color: #EDF2F7 !important;
        padding: 8px 14px !important;
        border-radius: 12px !important;
        margin-bottom: 18px !important;
        border: 1px solid #E2E8F0 !important;
    }
    div.st-key-active_ad_sub div[role="radiogroup"] > label,
    div.st-key-active_thumb_sub div[role="radiogroup"] > label,
    div.st-key-active_poster_sub div[role="radiogroup"] > label {
        background: transparent !important;
        border: 1.5px solid transparent !important;
        border-radius: 9px !important;
        padding: 8px 20px !important;
        margin: 0 !important;
        cursor: pointer !important;
    }
    div.st-key-active_ad_sub div[role="radiogroup"] > label > div:first-child,
    div.st-key-active_thumb_sub div[role="radiogroup"] > label > div:first-child,
    div.st-key-active_poster_sub div[role="radiogroup"] > label > div:first-child {
        display: none !important;
    }
    div.st-key-active_ad_sub div[role="radiogroup"] > label p,
    div.st-key-active_thumb_sub div[role="radiogroup"] > label p,
    div.st-key-active_poster_sub div[role="radiogroup"] > label p {
        font-size: 16.5px !important;
        font-weight: 700 !important;
        color: #4A5568 !important;
        margin: 0 !important;
    }
    div.st-key-active_ad_sub div[role="radiogroup"] > label:has(input:checked),
    div.st-key-active_thumb_sub div[role="radiogroup"] > label:has(input:checked),
    div.st-key-active_poster_sub div[role="radiogroup"] > label:has(input:checked) {
        background: #FFFFFF !important;
        border: 1.5px solid #F48A26 !important;
        box-shadow: 0 2px 8px rgba(244, 138, 38, 0.15) !important;
    }
    div.st-key-active_ad_sub div[role="radiogroup"] > label:has(input:checked) p,
    div.st-key-active_thumb_sub div[role="radiogroup"] > label:has(input:checked) p,
    div.st-key-active_poster_sub div[role="radiogroup"] > label:has(input:checked) p {
        color: #F48A26 !important;
        font-weight: 800 !important;
    }
</style>
""", unsafe_allow_html=True)

MAIN_TAB_OPTIONS = ["📋 중개대상물표시", "🖼️ 썸네일", "🖨️ 창문부착용A4", "🖼️ 이미지➔HTML 변환", "📁 매물보관함", "🏷️ 판매완료"]
SUB_TAB_OPTIONS = ["🏢 아파트", "🏡 주택", "🏬 상가", "🏭 공장"]
_SUB_TO_PROP_CODE = {"🏢 아파트": "apt", "🏡 주택": "house", "🏬 상가": "comm", "🏭 공장": "factory"}
_SUB_TO_PROP_LABEL = {"🏢 아파트": "아파트", "🏡 주택": "주택", "🏬 상가": "상가", "🏭 공장": "공장"}


def _sync_selected_prop_from_ad(sub_val: str = None):
    """중개대상물표시에서 선택한 매물 종류(아파트/주택/상가/공장)를 썸네일·창문부착용A4·이미지변환·보관함에 즉시 연동합니다."""
    chosen = sub_val or st.session_state.get("active_ad_sub") or st.session_state.get("_chosen_prop_sub") or SUB_TAB_OPTIONS[0]
    if chosen not in SUB_TAB_OPTIONS:
        return
    st.session_state["_chosen_prop_sub"] = chosen
    st.session_state["active_ad_sub"] = chosen
    st.session_state["active_thumb_sub"] = chosen
    st.session_state["active_poster_sub"] = chosen
    st.session_state["img_conv_main_prop_type"] = _SUB_TO_PROP_CODE.get(chosen, "apt")
    st.session_state["storage_input_prop_type"] = _SUB_TO_PROP_LABEL.get(chosen, "아파트")
    for _sk in ("active_ad_sub", "active_thumb_sub", "active_poster_sub", "img_conv_main_prop_type", "storage_input_prop_type"):
        _backup_set(_sk, st.session_state[_sk])


# 프로그램 내 탭 이동 요청(_override_*) 즉시 반영 (JS setInterval 해킹 없이 100% 네이티브 초고속 전환)
st.session_state.pop("_restore_tab_target", None)
main_def = st.session_state.pop("_override_main_tab", None)
if main_def and main_def in MAIN_TAB_OPTIONS:
    st.session_state["active_main_tab"] = main_def
elif "active_main_tab" not in st.session_state or st.session_state["active_main_tab"] not in MAIN_TAB_OPTIONS:
    st.session_state["active_main_tab"] = MAIN_TAB_OPTIONS[0]

_ov_ad_v = st.session_state.pop("_override_ad_sub", None)
if _ov_ad_v and _ov_ad_v in SUB_TAB_OPTIONS:
    _sync_selected_prop_from_ad(_ov_ad_v)
else:
    _saved_sub = st.session_state.get("_chosen_prop_sub")
    _cur_ad_sub = st.session_state.get("active_ad_sub")
    if _saved_sub in SUB_TAB_OPTIONS and st.session_state.get("active_main_tab") != "📋 중개대상물표시":
        # 다른 탭에 머무는 동안 좀비 active_ad_sub가 _chosen_prop_sub를 덮어쓰지 못하도록 보호
        st.session_state["active_ad_sub"] = _saved_sub
    elif _cur_ad_sub in SUB_TAB_OPTIONS:
        st.session_state["_chosen_prop_sub"] = _cur_ad_sub
    elif _saved_sub in SUB_TAB_OPTIONS:
        st.session_state["active_ad_sub"] = _saved_sub
    else:
        st.session_state["active_ad_sub"] = SUB_TAB_OPTIONS[0]
        st.session_state["_chosen_prop_sub"] = SUB_TAB_OPTIONS[0]

for _ov_k, _st_k in [
    ("_override_thumb_sub", "active_thumb_sub"),
    ("_override_poster_sub", "active_poster_sub"),
]:
    _ov_v = st.session_state.pop(_ov_k, None)
    if _ov_v and _ov_v in SUB_TAB_OPTIONS:
        st.session_state[_st_k] = _ov_v
    elif _st_k not in st.session_state or st.session_state[_st_k] not in SUB_TAB_OPTIONS:
        st.session_state[_st_k] = st.session_state.get("_chosen_prop_sub", st.session_state.get("active_ad_sub", SUB_TAB_OPTIONS[0]))

selected_main_tab = st.radio(
    "메인 메뉴 선택",
    MAIN_TAB_OPTIONS,
    horizontal=True,
    key="active_main_tab",
    label_visibility="collapsed",
)

# 중개대상물표시에서 다른 메인 메뉴(썸네일/창문부착용A4/이미지변환/보관함)로 이동하는 순간
# 중개대상물표시에서 선택했던 매물 종류(_chosen_prop_sub)를 무조건 동기화 (기존 세션 잔여 '아파트' 덮어쓰기)
_prev_main_tab = st.session_state.get("_prev_active_main_tab")
if _prev_main_tab == "📋 중개대상물표시" and selected_main_tab != "📋 중개대상물표시":
    _sync_selected_prop_from_ad(st.session_state.get("_chosen_prop_sub"))
st.session_state["_prev_active_main_tab"] = selected_main_tab

if selected_main_tab == "📋 중개대상물표시":
    selected_ad_sub = st.radio(
        "매물 종류 선택",
        SUB_TAB_OPTIONS,
        horizontal=True,
        key="active_ad_sub",
        label_visibility="collapsed",
        on_change=_sync_selected_prop_from_ad,
    )
    if selected_ad_sub == "🏢 아파트":
        render_tab_apt_ad()
    elif selected_ad_sub == "🏡 주택":
        render_tab_house_ad()
    elif selected_ad_sub == "🏬 상가":
        render_tab_comm_ad()
    elif selected_ad_sub == "🏭 공장":
        render_tab_factory_ad()

elif selected_main_tab == "🖼️ 썸네일":
    selected_thumb_sub = st.radio(
        "썸네일 매물 종류 선택",
        SUB_TAB_OPTIONS,
        horizontal=True,
        key="active_thumb_sub",
        label_visibility="collapsed",
    )
    if selected_thumb_sub == "🏢 아파트":
        render_tab_apt_thumb()
    elif selected_thumb_sub == "🏡 주택":
        render_tab_house_thumb()
    elif selected_thumb_sub == "🏬 상가":
        render_tab_comm_thumb()
    elif selected_thumb_sub == "🏭 공장":
        render_tab_factory_thumb()

elif selected_main_tab == "🖨️ 창문부착용A4":
    selected_poster_sub = st.radio(
        "창문부착용A4 매물 종류 선택",
        SUB_TAB_OPTIONS,
        horizontal=True,
        key="active_poster_sub",
        label_visibility="collapsed",
    )
    if selected_poster_sub == "🏢 아파트":
        render_tab_apt_poster()
    elif selected_poster_sub == "🏡 주택":
        render_tab_house_poster()
    elif selected_poster_sub == "🏬 상가":
        render_tab_comm_poster()
    elif selected_poster_sub == "🏭 공장":
        render_tab_factory_poster()

elif selected_main_tab == "🖼️ 이미지➔HTML 변환":
    render_tab_image_to_html()

elif selected_main_tab == "📁 매물보관함":
    render_tab_storage(safe_set_session_state, queue_state_update)

elif selected_main_tab == "🏷️ 판매완료":
    render_tab_sold_complete()

# 현재 렌더링된 탭 시그니처 기록 + 해당 탭의 모든 최신 입력값을 비위젯 백업 딕셔너리에 확정 저장
_cur_rendered_sub = None
if selected_main_tab == "📋 중개대상물표시":
    _cur_rendered_sub = st.session_state.get("active_ad_sub", SUB_TAB_OPTIONS[0])
elif selected_main_tab == "🖼️ 썸네일":
    _cur_rendered_sub = st.session_state.get("active_thumb_sub", SUB_TAB_OPTIONS[0])
elif selected_main_tab == "🖨️ 창문부착용A4":
    _cur_rendered_sub = st.session_state.get("active_poster_sub", SUB_TAB_OPTIONS[0])

_cur_tab_sig = (selected_main_tab, _cur_rendered_sub)
st.session_state["_last_rendered_tab_sig"] = _cur_tab_sig
for _ck in list(st.session_state.keys()):
    if _is_persistable_key(_ck) and _key_owned_by_tab(_ck, _cur_tab_sig):
        try:
            _cv = st.session_state[_ck]
        except Exception:
            continue
        if isinstance(_cv, (str, bool, int, float)):
            _form_backup[_ck] = _cv
