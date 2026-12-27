"""
공적서류(건축물대장 표제부/전유부, 일반건축물대장, 토지대장, 토지이용계획확인원) 정밀 분석 모듈
- 집합건축물대장 표제부 (총괄표제부 / 표제부) 정밀 파싱
- 집합건축물대장 전유부 (전유부분 / 공용부분) 정밀 파싱
- 표제부 + 전유부 지능형 자동 병합 (Merge) 시스템
- 일반건축물대장 / 토지대장 / 토지이용계획확인서 파싱
"""

import re
import io
import os
import sys
import tempfile
import subprocess
from typing import Dict, Any, Tuple, Optional, List

_BLDG_REGISTER_PRIORITY_V2 = True

# 무거운 PDF/OCR 라이브러리는 앱 초기 구동(로그인) 속도를 10배 이상 높이기 위해 실제 PDF 분석 시 지연 로딩(Lazy Import)합니다.
pdfplumber = None
pypdfium2 = None
pytesseract = None
HAS_PDFPLUMBER = None
HAS_PYPDFIUM2 = None
HAS_PYTESSERACT = None


def _ensure_pdf_libs():
    global pdfplumber, pypdfium2, pytesseract, HAS_PDFPLUMBER, HAS_PYPDFIUM2, HAS_PYTESSERACT
    if HAS_PDFPLUMBER is None:
        try:
            import pdfplumber as _pdfplumber
            pdfplumber = _pdfplumber
            HAS_PDFPLUMBER = True
        except ImportError:
            HAS_PDFPLUMBER = False
    if HAS_PYPDFIUM2 is None:
        try:
            import pypdfium2 as _pypdfium2
            pypdfium2 = _pypdfium2
            HAS_PYPDFIUM2 = True
        except ImportError:
            HAS_PYPDFIUM2 = False
    if HAS_PYTESSERACT is None:
        try:
            import pytesseract as _pytesseract
            pytesseract = _pytesseract
            HAS_PYTESSERACT = True
        except ImportError:
            HAS_PYTESSERACT = False


def _ocr_images_windows_native(image_paths: List[str]) -> List[str]:
    """Windows 10/11 내장 한국어 OCR 엔진(Windows.Media.Ocr)을 사용하여 이미지 리스트에서 고속으로 텍스트를 추출합니다."""
    if sys.platform != "win32" or not image_paths:
        return []
    ps_paths = ", ".join([f"'{p.replace(chr(39), chr(39)*2)}'" for p in image_paths])
    ps_script = f"""
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null = [Windows.Foundation.IAsyncOperation`1,Windows.Foundation,ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder,Windows.Foundation,ContentType=WindowsRuntime]
$null = [Windows.Globalization.Language,Windows.Foundation,ContentType=WindowsRuntime]

$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {{ $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' }})[0]
Function Await($WinRtTask, $ResultType) {{
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    $netTask.Result
}}

$lang = New-Object Windows.Globalization.Language('ko')
$ocrEngine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang)
if (-not $ocrEngine) {{ exit 1 }}

foreach ($imgPath in @({ps_paths})) {{
    Write-Output "===PAGE_SEP==="
    $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($imgPath)) ([Windows.Storage.StorageFile])
    $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $result = Await ($ocrEngine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
    $words = @()
    foreach ($line in $result.Lines) {{
        foreach ($w in $line.Words) {{
            $words += [PSCustomObject]@{{ Text = $w.Text; X = $w.BoundingRect.X; Y = $w.BoundingRect.Y }}
        }}
    }}
    $sorted = $words | Sort-Object {{ [Math]::Round($_.Y / 18.0) }}, X
    $curRow = -999
    $rowWords = @()
    foreach ($w in $sorted) {{
        $r = [Math]::Round($w.Y / 18.0)
        if ($r -ne $curRow) {{
            if ($rowWords.Count -gt 0) {{ Write-Output ($rowWords -join ' ') }}
            $curRow = $r
            $rowWords = @($w.Text)
        }} else {{
            $rowWords += $w.Text
        }}
    }}
    if ($rowWords.Count -gt 0) {{ Write-Output ($rowWords -join ' ') }}
    $stream.Dispose()
}}
"""
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            timeout=25
        )
        if proc.returncode == 0 and "===PAGE_SEP===" in proc.stdout:
            chunks = proc.stdout.split("===PAGE_SEP===")[1:]
            return [c.strip() for c in chunks if c.strip()]
    except Exception:
        pass
    return []


def _extract_pages_via_ocr(pdf_bytes: bytes) -> List[str]:
    """정부24/세움터 보안 인쇄(벡터 아웃라인/이미지) PDF를 고해상도 이미지로 렌더링한 뒤 OCR로 텍스트를 추출합니다."""
    _ensure_pdf_libs()
    if not HAS_PYPDFIUM2 or not pdf_bytes:
        return []
    pages_ocr = []
    temp_files = []
    try:
        doc = pypdfium2.PdfDocument(pdf_bytes)
        num_pages = min(len(doc), 5)
        pil_images = []
        for idx in range(num_pages):
            pil_img = doc[idx].render(scale=2.5).to_pil()
            pil_images.append(pil_img)

        # 1순위: Windows 내장 한국어 OCR (초고속·무설치)
        if sys.platform == "win32":
            for idx, p_img in enumerate(pil_images):
                tf = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
                tf.close()
                p_img.save(tf.name, format="PNG")
                temp_files.append(tf.name)
            win_res = _ocr_images_windows_native(temp_files)
            if win_res and sum(len(x) for x in win_res) > 30:
                return win_res

        # 2순위: pytesseract (Streamlit Cloud / Linux 환경 지원 - 표 행 정렬 보존을 위한 흑백 대비 보정 + PSM 6)
        if HAS_PYTESSERACT:
            try:
                from PIL import ImageOps
            except Exception:
                ImageOps = None
            for p_img in pil_images:
                try:
                    proc_img = p_img.convert("L")
                    if ImageOps is not None:
                        proc_img = ImageOps.autocontrast(proc_img, cutoff=1)
                    txt = pytesseract.image_to_string(proc_img, lang="kor+eng", config="--psm 6")
                    if not txt or len(txt.strip()) < 20:
                        txt = pytesseract.image_to_string(proc_img, lang="kor+eng")
                    if txt and txt.strip():
                        pages_ocr.append(txt.strip())
                except Exception:
                    pass
    except Exception:
        pass
    finally:
        for tf_path in temp_files:
            try:
                if os.path.exists(tf_path):
                    os.remove(tf_path)
            except Exception:
                pass
    return pages_ocr


def extract_pages_text_from_pdf(pdf_file) -> List[str]:
    """PDF 파일에서 페이지별 텍스트 및 표 내용을 추출하며, 보안/이미지 PDF인 경우 자동으로 OCR 분석을 수행합니다."""
    _ensure_pdf_libs()
    pdf_bytes = None
    if isinstance(pdf_file, (str, bytes)):
        if isinstance(pdf_file, str) and os.path.exists(pdf_file):
            with open(pdf_file, "rb") as f:
                pdf_bytes = f.read()
        elif isinstance(pdf_file, bytes):
            pdf_bytes = pdf_file
    elif hasattr(pdf_file, "getvalue"):
        try:
            pdf_bytes = pdf_file.getvalue()
        except Exception:
            pass
    elif hasattr(pdf_file, "read"):
        try:
            if hasattr(pdf_file, "seek"):
                pdf_file.seek(0)
            pdf_bytes = pdf_file.read()
            if hasattr(pdf_file, "seek"):
                pdf_file.seek(0)
        except Exception:
            pass

    # 1단계: pypdfium2로 초고속 텍스트 유무 사전 점검 (벡터 곡선만 있는 보안 PDF에서 pdfplumber가 15초간 멈추는 현상 원천 차단)
    fast_texts = []
    if HAS_PYPDFIUM2 and pdf_bytes:
        try:
            doc = pypdfium2.PdfDocument(pdf_bytes)
            for i in range(len(doc)):
                t_fast = (doc[i].get_textpage().get_text_range() or "").strip()
                if t_fast:
                    fast_texts.append(t_fast)
        except Exception:
            pass

    total_fast_chars = sum(len(t) for t in fast_texts)
    # 페이지 번호('1 / 4 100%')만 있거나 텍스트가 아예 없는 정부24 보안/이미지 PDF인 경우 즉시 OCR 엔진 가동!
    if pdf_bytes and total_fast_chars < 45:
        ocr_pages = _extract_pages_via_ocr(pdf_bytes)
        if ocr_pages:
            return ocr_pages

    # 2단계: 일반 텍스트 PDF인 경우 pdfplumber로 정밀 추출
    pages_text = []
    if HAS_PDFPLUMBER:
        try:
            target_obj = io.BytesIO(pdf_bytes) if pdf_bytes else pdf_file
            with pdfplumber.open(target_obj) as pdf:
                for page in pdf.pages:
                    if len(page.chars) < 15:
                        continue
                    t = page.extract_text() or ""
                    table_lines = []
                    try:
                        tables = page.extract_tables()
                        for table in tables:
                            for row in table:
                                clean_row = [str(c).strip().replace("\n", " ") for c in row if c is not None and str(c).strip()]
                                if clean_row:
                                    table_lines.append(" | ".join(clean_row))
                    except Exception:
                        pass
                    combined_page = (t + "\n" + "\n".join(table_lines)).strip()
                    if combined_page:
                        pages_text.append(combined_page)
        except Exception:
            pass

    if not pages_text and fast_texts:
        return fast_texts

    if not pages_text and pdf_bytes:
        return _extract_pages_via_ocr(pdf_bytes)

    return pages_text


def extract_text_from_pdf(pdf_file) -> str:
    """PDF 파일(BytesIO 또는 파일경로)에서 전체 텍스트를 추출합니다."""
    pages = extract_pages_text_from_pdf(pdf_file)
    return "\n--- PAGE BREAK ---\n".join(pages)


def identify_document_type(text: str) -> str:
    """텍스트 내용을 분석하여 서류 유형을 정밀 감지합니다."""
    text_condensed = text.replace(" ", "")
    
    is_land_use = any(k in text_condensed for k in [
        "토지이용계획", "토지이용계획확인서", "토지이용계획확인원", "토지이용계획열람",
        "국토의계획및이용", "토지e음", "일사편리", "지역·지구등지정여부", "지역지구등지정여부"
    ])
    is_land_reg = any(k in text_condensed for k in ["토지대장", "임야대장"])
    
    is_bldg_explicit = any(k in text_condensed for k in [
        "건축물대장", "일반건축물대장", "집합건축물대장", "총괄표제부", "표제부", "전유부", "전유부분"
    ])
    
    # 1. 건축물대장과 토지이용계획이 복합된 경우 (단일 문서 내 동시 표기 또는 복수 페이지)
    if is_bldg_explicit and is_land_use:
        return "건축물대장 + 토지이용계획확인원 융합"
        
    # 2. 토지이용계획원 우선 판정 (소재지/대지위치/도로명주소 키워드로 인한 일반건축물대장 오인식 원천 차단)
    if is_land_use and not is_bldg_explicit:
        return "토지이용계획확인원"
        
    # 3. 토지대장 우선 판정
    if is_land_reg and not is_bldg_explicit:
        return "토지대장"
        
    # 4. 집합건축물대장 판정
    is_jeon = any(k in text_condensed for k in ["전유부", "전유부분", "호명칭", "전유면적", "공용부분"])
    is_pyo = any(k in text_condensed for k in ["총괄표제부", "표제부", "총주차대수", "세대수", "가구수"])
    
    if (is_jeon and is_pyo) or ("건축물대장" in text_condensed and is_jeon and is_pyo):
        return "집합건축물대장 (표제부+전유부 복합)"
    elif is_jeon:
        return "집합건축물대장 (전유부)"
    elif is_pyo:
        if "총괄표제부" in text_condensed:
            return "집합건축물대장 (총괄표제부)"
        return "집합건축물대장 (표제부)"
        
    # 5. 일반건축물대장 판정 (소재지나 도로명주소 등 공통 주소 단독으로는 판정하지 않음)
    is_bldg_features = any(k in text_condensed for k in [
        "건축물대장", "건축물명칭", "허가일", "사용승인일", "주구조", "주용도", "건폐율", "용적률", "연면적"
    ])
    if is_bldg_explicit or is_bldg_features:
        return "일반건축물대장"
        
    # 6. 추가 fallback
    if is_land_use:
        return "토지이용계획확인원"
    if is_land_reg or "개별공시지가" in text_condensed:
        return "토지대장"
        
    return "기타 공적서류"


# 다음 필드 키워드 패턴 (필드 끝 경계 인식 - 줄바꿈 또는 다음 키워드/구분자 경계까지 안전하게 매칭)
NEXT_KW = r"(?=\s*(?:[\r\n]|대지위치|도로명주소|지번\s*[:|]|건축물명칭|명칭\s*[:|]|동명칭|호명칭|주용도|용도\s*[:|]|층수\s*[:|]|사용승인일|허가일|착공일|준공일|주차장\s*[:|]|총주차대수|주차대수|세대수\s*[:|]|가구수\s*[:|]|주구조\s*[:|]|구조\s*[:|]|지역\s*[:|]|지구\s*[:|]|구역\s*[:|]|소재지|지목\s*[:|]|면적\s*[:|]|개별공시지가|소유자|국토의|승강기|엘리베이터|오수|건폐율|용적률|대지면적|연면적|건축면적|$))"


def clean_val(s: str) -> str:
    """추출된 값에서 불필요한 기호, 콜론, 공백, 파이프 등을 정리합니다."""
    if not s:
        return ""
    s = s.strip()
    s = re.sub(r"^[:|\-=>\s]+", "", s)
    s = re.sub(r"[:|\-=>\s]+$", "", s)
    return s.strip()


def _extract_korean_addresses_fallback(text: str) -> Tuple[str, str]:
    """정부24 표 OCR 텍스트에서 지번주소와 도로명주소를 정밀 추출합니다."""
    jibun_addr = ""
    road_addr = ""
    sido_pat = r"(?:서울특별시|부산광역시|대구광역시|인천광역시|광주광역시|대전광역시|울산광역시|세종특별자치시|경기도|강원특별자치도|강원도|충청북도|충청남도|전북특별자치도|전라북도|전라남도|경상북도|경상남도|제주특별자치도|서울|부산|대구|인천|광주|대전|울산|세종|경기|강원|충북|충남|전북|전남|경북|경남|제주)"
    # 1. 지번주소 패턴 (지번 숫자 포함 우선: 예: 부산광역시 사상구 덕포동 795, 중앙동4가 15-2)
    j_m = re.search(
        sido_pat + r"\s+[가-힣]+[시군구]\s+(?:[가-힣]+[구읍면]\s+)?[가-힣0-9\s]{1,12}?(?:동\d*가|동|리|가)\s+(?:산\s*)?\d+(?:-\d+)?",
        text
    )
    if j_m:
        cand = re.sub(r"\s+", " ", clean_val(j_m.group(0)))
        cand = re.sub(r"([가-힣])\s+([가-힣]+(?:동\d*가|동|리|가)\s+(?:산\s*)?\d+)", r"\1\2", cand)
        jibun_addr = cand
    else:
        # 2. 대지위치 칸과 지번 칸이 표에서 분리되어 지번 숫자가 바로 뒤에 붙지 않은 경우 (예: '부산광역시 사상구 괘법동 | 271-21')
        j_dong = re.search(
            sido_pat + r"\s+[가-힣]+[시군구]\s+(?:[가-힣]+[구읍면]\s+)?[가-힣0-9]{1,8}(?:동\d*가|동|읍|면|리)(?=\s|\||$|,)",
            text
        )
        if j_dong:
            jibun_addr = re.sub(r"\s+", " ", clean_val(j_dong.group(0)))

    # 3. 도로명주소 패턴 (예: 부산광역시 사상구 사상로 300 (덕포동))
    r_m = re.search(
        sido_pat + r"\s+[가-힣]+[시군구]\s+(?:[가-힣]+[구읍면]\s+)?[가-힣0-9\-]+(?:로|길)\s*\d+(?:-\d+)?(?:\s*\([^)]+\))?",
        text
    )
    if r_m:
        road_addr = clean_val(r_m.group(0))
        # 도로명주소 괄호 안에 한국 법정동(예: '(괘법동)')이 있고 지번주소가 아직 없다면 지번주소 동까지만 복원
        if not jibun_addr:
            pm = re.search(r"\(([^()]+)\)", road_addr)
            if pm:
                dm = re.search(r"([가-힣0-9]{1,8}(?:동\d*가|동|읍|면|리))", pm.group(1))
                sg = re.match(sido_pat + r"\s+[가-힣]+[시군구](?:\s+[가-힣]+[구읍면])?", road_addr)
                if dm and sg:
                    jibun_addr = f"{sg.group(0).strip()} {dm.group(1)}"
    return jibun_addr, road_addr


def _is_road_address(addr: str) -> bool:
    """주소 문자열이 도로명주소(OO로 12, OO길 13 등)인지 판별합니다."""
    if not addr:
        return False
    base = re.sub(r"\([^)]*\)", "", str(addr)).strip()
    return bool(re.search(r"[가-힣0-9]+(?:대로|번길|로|길)\s*\d+", base))


def _has_jibun_dong(addr: str) -> bool:
    """주소 문자열이 지번주소의 읍·면·동·가·리 형태를 포함하는지 판별합니다 (도로명주소 제외)."""
    if not addr or _is_road_address(addr):
        return False
    base = re.sub(r"\([^)]*\)", "", str(addr)).strip()
    return bool(re.search(r"[가-힣0-9]+(?:동\d*가|동|읍|면|리)(?=\s|$|\d|산\d|,)", base))


def _is_header_noise(val: str) -> bool:
    """추출된 문자열이 실제 값이 아니라 표 헤더 라벨인지 판별합니다."""
    if not val:
        return True
    v_clean = val.replace(" ", "")
    noise_tokens = ["지번", "도로명주소", "호수가구수", "세대수", "고유번호", "건물ID", "호명칭", "호명침", "관련주소"]
    return any(nt in v_clean for nt in noise_tokens)


def _is_clean_jibun(val: str) -> bool:
    """지번 값이 순수 지번(예: 795, 191-2, 산 12-3)인지 엄격 검증합니다."""
    if not val:
        return False
    v = val.strip()
    return bool(re.match(r"^(?:산\s*)?\d{1,5}(?:-\d{1,5})?(?:\s*번지)?$", v))


def _sanitize_location_str(raw: str) -> str:
    """
    정부24/세움터 OCR 표에서 대지위치(소재지) 옆 칸의 명칭·호수·가구수·세대수·특수문자 노이즈가
    함께 딸려 들어오는 현상(예: '부산광역시 사상구 덕포동        BE 사상중흥에스-클래     5        * 08/0가구/192세대')을
    완벽하게 정제하여 순수 한국 주소 문자열만 남깁니다.
    """
    if not raw:
        return ""
    s = str(raw).strip()

    # 1. OCR 가로 표 열 구분(2칸 이상 연속 공백) 또는 특수문자/호수·가구·세대 노이즈가 시작되는 지점에서 즉시 절단
    s = re.split(r"\s{2,}", s)[0].strip()
    s = re.split(r"(?:\*|ㆍ|•|\d+\s*호\s*/|\d+\s*가구|\d+\s*세대|호수|가구수|세대수|명칭|대지면적|연면적|건축면적)", s)[0].strip()
    # 괄호 밖의 OCR 영문 2글자 이상 잡음(예: 'BE 사상중흥...') 제거
    s = re.sub(r"\s+[A-Z]{2,}\b.*$", "", s).strip()
    s = re.sub(r"\s+", " ", s).strip()

    if not s or _is_header_noise(s):
        return ""

    # 2. 순수 한국 주소(시도 + 시군구 + 읍면동리가 [+ 지번] 또는 도로명)로 정밀 추출 검증
    sido_pat = r"(?:서울특별시|부산광역시|대구광역시|인천광역시|광주광역시|대전광역시|울산광역시|세종특별자치시|경기도|강원특별자치도|강원도|충청북도|충청남도|전북특별자치도|전라북도|전라남도|경상북도|경상남도|제주특별자치도|서울|부산|대구|인천|광주|대전|울산|세종|경기|강원|충북|충남|전북|전남|경북|경남|제주)"
    # 괄호 부가정보 보존 (예: '(사상 중흥S-클래스 105동)') — 한글이 없는 OCR 영문 깨짐(예: '(Sartre ane oxice)')은 원천 폐기!
    paren_suffix = ""
    pm = re.search(r"(\([^()]{2,50}\))\s*$", s)
    if pm:
        cand_p = pm.group(1)
        has_kr = bool(re.search(r"[가-힣]", cand_p))
        if has_kr and not any(bad in cand_p for bad in ["가구", "세대", "*", "호/"]):
            paren_suffix = cand_p
        s = s[:pm.start()].strip()

    # 지번주소 패턴 최우선 (동/동N가/읍/면/리 + 선택적 산/지번 숫자)
    m_jibun = re.search(
        sido_pat + r"\s+[가-힣]+[시군구]\s+(?:[가-힣]+[구읍면]\s+)?[가-힣0-9]+(?:동\d*가|동|읍|면|리|가)(?:\s+(?:산\s*)?\d{1,5}(?:-\d{1,5})?)?",
        s
    )
    if m_jibun:
        res_addr = m_jibun.group(0).strip()
        return f"{res_addr} {paren_suffix}".strip() if paren_suffix else res_addr

    # 도로명주소 패턴 (지번주소가 전혀 없을 때만 보조)
    m_road = re.search(
        sido_pat + r"\s+[가-힣]+[시군구]\s+(?:[가-힣]+[구읍면]\s+)?[가-힣0-9\-]+(?:로|길)\s*\d+(?:-\d+)?",
        s
    )
    if m_road:
        res_addr = m_road.group(0).strip()
        return f"{res_addr} {paren_suffix}".strip() if paren_suffix else res_addr

    # 시/도 없이 구/동/지번 형태
    m_short = re.search(r"[가-힣]+[시군구]\s+[가-힣0-9]+(?:동\d*가|동|읍|면|리|가)(?:\s+(?:산\s*)?\d{1,5}(?:-\d{1,5})?)?", s)
    if m_short:
        res_addr = m_short.group(0).strip()
        return f"{res_addr} {paren_suffix}".strip() if paren_suffix else res_addr

    return ""


def _sanitize_building_name(raw: str) -> str:
    """건축물명칭에서 OCR 열 넘침·특수문자·가구/세대 노이즈를 제거합니다."""
    if not raw:
        return ""
    s = re.split(r"\s{2,}", str(raw).strip())[0].strip()
    s = re.sub(r"(?:\*|호수|가구수|세대수|호명칭|호명\s*침|\d+\s*가구|\d+\s*세대).*$", "", s).strip()
    s = re.sub(r"^[A-Z]{2,3}\s+", "", s).strip()
    if len(s) < 2 or _is_header_noise(s):
        return ""
    return s


def _addr_has_lot_or_road_number(addr: str) -> bool:
    """주소 문자열에 실제 지번(예: 덕포동 795, 191-2) 또는 도로명 건물번호(예: 사상로 300)가 포함되어 있는지 확인합니다."""
    if not addr:
        return False
    # 괄호 안의 동호수(105동 등)는 제외하고 본주소 부분만 검사
    base = re.sub(r"\([^)]*\)", "", addr).strip()
    return bool(re.search(r"(?:동|리|가|로|길)\s+(?:산\s*)?\d+(?:-\d+)?\b", base))


VALID_BUILDING_USE_KEYWORDS = [
    "공동주택", "단독주택", "다가구", "다세대", "연립", "아파트", "주택",
    "근린생활", "근린", "업무시설", "오피스텔", "판매시설", "상가", "점포",
    "공장", "창고", "제조", "숙박", "교육", "의료", "노유자", "문화",
    "종교", "운동", "위락", "자동차", "위험물", "운수", "방송", "발전",
    "관광", "복합", "음식점", "소매점", "사무소", "시설", "도시형", "기숙사"
]

BUILDING_USE_NOISE_KEYWORDS = [
    "면적", "구조", "층별", "구분", "호수", "가구", "세대", "연면적",
    "바닥", "지역", "지구", "구역", "지붕", "높이", "비고", "변경",
    "일련번호", "대지", "소유자", "변동", "㎡", "m2"
]


def _sanitize_building_use(raw: str) -> str:
    """
    건축물 용도(종류) 추출값에서 OCR 표 헤더('면적(079', '면적(㎡)', '구조', '층별' 등) 오인식을 원천 차단합니다.
    유효한 법정 건축물 용도 키워드가 포함된 정상 문자열만 통과시킵니다.
    """
    if not raw:
        return ""
    s = re.split(r"\s{2,}", str(raw).strip())[0].strip()
    s = re.sub(r"\s+", " ", s).strip()
    if not s or len(s) < 2:
        return ""
    # 짝이 맞지 않는 열린 괄호(예: '면적(079') 제거
    if s.count("(") > s.count(")"):
        s = s.split("(")[0].strip()
    if not s or len(s) < 2:
        return ""
    # 표 헤더/노이즈 키워드 포함 시 즉시 폐기
    if any(nk in s for nk in BUILDING_USE_NOISE_KEYWORDS):
        return ""
    # 실제 법정 건축물 용도 키워드가 최소 1개 이상 포함되어야 유효
    if not any(vk in s for vk in VALID_BUILDING_USE_KEYWORDS):
        return ""
    return s


def _sanitize_structure(raw: str) -> str:
    """주구조 추출값에서 선행 날짜/슬래시 및 OCR 표 헤더('용도', '면적', '지붕' 등) 오인식을 원천 차단합니다."""
    if not raw:
        return ""
    s = re.split(r"\s{2,}", str(raw).strip())[0].strip()
    s = re.sub(r"^[\d.\-/\s]+", "", s).strip()
    s = re.sub(r"\s+", " ", s).strip()
    if not s or any(nk in s for nk in ["용도", "면적", "층별", "구분", "지붕", "높이", "대지", "현관"]):
        return ""
    s_cond = s.replace(" ", "")
    valid_struct = [
        "콘크리트", "철골", "철근", "조적", "벽돌", "연와", "블록",
        "목구조", "목조", "강구조", "스틸", "프리캐스트", "PC", "경량",
        "라멘", "강파이프", "석구조", "석조"
    ]
    if not any(vs in s_cond for vs in valid_struct):
        return ""
    # '철근 콘크리트 구조' -> '철근콘크리트구조' 같이 OCR 띄어쓰기 정돈
    if re.search(r"(?:구조|조)$", s_cond):
        return s_cond
    return s


# 대한민국 건축물대장 법정 주구조 표준 목록 (구체적·긴 명칭 우선)
COMMON_BUILDING_STRUCTURES = [
    "철골철근콘크리트구조", "철골철근콘크리트조",
    "철근콘크리트벽식구조", "철근콘크리트벽식조", "철근콘크리트라멘조",
    "철근콘크리트구조", "철근콘크리트조",
    "철골콘크리트구조", "철골콘크리트조",
    "프리캐스트콘크리트구조", "프리캐스트콘크리트조",
    "기타철골철근콘크리트구조", "기타콘크리트구조",
    "일반철골구조", "일반철골조",
    "경량철골구조", "경량철골조",
    "강파이프구조", "강파이프조",
    "기타강구조", "스틸하우스조",
    "철골구조", "철골조",
    "시멘트벽돌구조", "시멘트벽돌조",
    "시멘트블록구조", "시멘트블록조",
    "기타조적구조",
    "벽돌구조", "벽돌조",
    "연와구조", "연와조",
    "조적구조", "조적조",
    "블록구조", "블록조",
    "일반목구조", "일반목조", "목구조", "목조",
    "석구조", "석조",
    "철근콘크리트",
]


def _find_earliest_structure(condensed_text: str) -> str:
    """공백 제거 텍스트에서 가장 먼저 등장하는(동일 시작 위치면 가장 구체적인 긴 명칭) 표준 주구조를 반환합니다."""
    if not condensed_text:
        return ""
    best_match = ""
    best_pos = len(condensed_text) + 1
    for cs in COMMON_BUILDING_STRUCTURES:
        pos = condensed_text.find(cs)
        if pos != -1:
            if pos < best_pos or (pos == best_pos and len(cs) > len(best_match)):
                best_pos = pos
                best_match = cs
    return best_match


def _extract_structure_from_text(text: str) -> str:
    """건축물대장(표제부/일반건축물대장/전유부)에서 주구조를 정밀 추출합니다. (세로 표·OCR 띄어쓰기 완벽 대응)"""
    if not text:
        return ""
    # 1. 같은 줄 직접 매칭 (예: 주구조: 철근콘크리트구조, 주 구 조 | 철근콘크리트조; 현관구조 등은 배제)
    for struct_m in re.finditer(r"(?<![현관내부지붕방화])(?:주\s*구\s*조|(?<![가-힣])구\s*조)\s*[:|]?\s*([^|\n\r]+?)" + NEXT_KW, text):
        cand = _sanitize_structure(clean_val(struct_m.group(1)))
        if cand:
            return cand

    # 2. 표 헤더(주구조 / 전유부분 구조) 바로 아래 1~4줄에서 가장 먼저 등장하는 구조 탐색
    lines = text.split("\n")
    for idx, line in enumerate(lines):
        if re.search(r"주\s*구\s*조", line) or (re.search(r"구\s*조", line) and re.search(r"용\s*도", line)):
            block = " ".join(lines[idx:min(len(lines), idx + 5)])
            block_cond = re.sub(r"\s+", "", block)
            earliest = _find_earliest_structure(block_cond)
            if earliest:
                return earliest

    # 3. 전체 텍스트 공백 제거 후 표준 주구조 탐색
    text_cond = re.sub(r"\s+", "", text)
    return _find_earliest_structure(text_cond)


def _extract_building_use_from_text(text: str) -> str:
    """건축물대장 텍스트에서 주용도를 정밀 추출합니다. (세로 표·OCR 띄어쓰기 대응)"""
    if not text:
        return ""
    # 1. 같은 줄 직접 매칭
    use_match = re.search(r"(?:주용도|주\s*용도)\s*[:|]?\s*([^|\n\r]+?)" + NEXT_KW, text)
    if use_match:
        cand = _sanitize_building_use(clean_val(use_match.group(1)))
        if cand:
            return cand

    # 2. 표 헤더(주용도) 바로 아래 1~4줄 우선 탐색
    ordered_uses = [
        ("제1종및제2종근린생활시설", "제1종 및 제2종 근린생활시설"),
        ("제2종근린생활시설", "제2종근린생활시설"),
        ("제1종근린생활시설", "제1종근린생활시설"),
        ("근린생활시설", "근린생활시설"),
        ("판매시설", "판매시설"),
        ("업무시설", "업무시설"),
        ("오피스텔", "업무시설 (오피스텔)"),
        ("숙박시설", "숙박시설"),
        ("위락시설", "위락시설"),
        ("교육연구시설", "교육연구시설"),
        ("의료시설", "의료시설"),
        ("운동시설", "운동시설"),
        ("문화및집회시설", "문화 및 집회시설"),
        ("창고시설", "창고시설"),
        ("공장", "공장"),
        ("다가구주택", "단독주택 (다가구주택)"),
        ("단독주택", "단독주택"),
        ("다세대주택", "공동주택 (다세대주택)"),
        ("연립주택", "공동주택 (연립주택)"),
        ("공동주택", "공동주택"),
        ("아파트", "공동주택 (아파트)"),
    ]
    lines = text.split("\n")
    for idx, line in enumerate(lines):
        if re.search(r"주\s*용\s*도", line):
            block_cond = re.sub(r"\s+", "", " ".join(lines[idx:min(len(lines), idx + 5)]))
            for key_c, disp in ordered_uses:
                if key_c in block_cond:
                    return disp

    # 3. 본문 공백 정규화 탐색 (상가·근린생활시설이 공동주택보다 혼재 시 건물표제부 기재 우선)
    text_cond = re.sub(r"\s+", "", text)
    for key_c, disp in ordered_uses:
        if key_c in text_cond:
            return disp
    return ""


# 대한민국 국토계획법상 법정 용도지역 표준 목록 (세부/구체적 명칭 우선 정렬)
LEGAL_ZONING_REGIONS = [
    "제1종전용주거지역", "제2종전용주거지역", "전용주거지역",
    "제1종일반주거지역", "제2종일반주거지역", "제3종일반주거지역", "일반주거지역",
    "준주거지역", "주거지역",
    "중심상업지역", "일반상업지역", "근린상업지역", "유통상업지역", "상업지역",
    "전용공업지역", "일반공업지역", "준공업지역", "공업지역",
    "보전녹지지역", "생산녹지지역", "자연녹지지역", "녹지지역",
    "보전관리지역", "생산관리지역", "계획관리지역", "관리지역",
    "농림지역", "자연환경보전지역", "도시지역"
]

# 대한민국 국토계획법상 법정 용도지구·용도구역 표준 목록
# (타법령 규제인 가로구역별 최고높이 제한지역·상대보호구역·비행안전구역·가축사육제한구역·과밀억제권역 등은 제외)
LEGAL_ZONING_DISTRICTS = [
    # 국토계획법 용도지구
    "방화지구", "방재지구", "시가지방재지구", "자연방재지구",
    "자연경관지구", "시가지경관지구", "특화경관지구", "경관지구",
    "역사문화미관지구", "일반미관지구", "미관지구",
    "최고고도지구", "최저고도지구", "고도지구",
    "역사문화환경보호지구", "중요시설물보호지구", "생태계보호지구", "보호지구",
    "자연취락지구", "집단취락지구", "취락지구",
    "주거개발진흥지구", "산업유통개발진흥지구", "관광휴양개발진흥지구", "복합개발진흥지구", "특정개발진흥지구", "개발진흥지구",
    "특정용도제한지구", "복합용도지구",
    # 국토계획법 용도구역
    "지구단위계획구역", "도시지역외지구단위계획구역",
    "개발제한구역", "도시자연공원구역", "시가화조정구역", "수산자원보호구역", "입지규제최소구역",
]
_STRICT_MOLIT_ZONING_V2 = True


def _extract_land_use_designation_section(text: str) -> str:
    """
    토지이용계획확인원(토지e음·정부24·일사편리)에서 '다른 법령 등에 따른 지역·지구등',
    '확인도면 범례' 및 2페이지 이후 '행위제한 내용' / '참고사항' / '유의사항'을 완벽히 배제하고,
    「국토의 계획 및 이용에 관한 법률」에 따른 지정여부 본문 영역만 정밀 절단하여 반환합니다.
    """
    if not text:
        return ""

    # 1. 시작 경계 탐색 ('지역·지구 등 지정여부' 또는 '국토의 계획 및 이용에 관한 법률')
    start_patterns = [
        r"지\s*역\s*[·ㆍ.\s]*지\s*구\s*등\s*지\s*정\s*여\s*부",
        r"「?\s*국\s*토\s*의\s*계\s*획\s*및\s*이\s*용",
        r"용\s*도\s*지\s*역\s*[:|]",
    ]
    start_idx = 0
    for sp in start_patterns:
        m = re.search(sp, text)
        if m:
            start_idx = m.start()
            break

    section = text[start_idx:]

    # 2. 종료 경계(다른 법령·범례·도면·행위제한·유의사항·페이지 구분선) 즉시 절단
    #    (단, 표 열 순서 뒤바뀜으로 '다른 법령' 이전에 용도지역이 전혀 안 잡힌 경우 '확인도면/유의사항'까지 허용)
    def _cut_at(patterns, src_txt):
        c_pos = len(src_txt)
        for stp in patterns:
            m = re.search(stp, src_txt)
            if m and m.start() > 15:
                c_pos = min(c_pos, m.start())
        return src_txt[:c_pos].strip()

    strict_stop = [
        r"다\s*른\s*법\s*령",
        r"확\s*인\s*도\s*면",
        r"범\s*례",
        r"행\s*위\s*제\s*한",
        r"지\s*역\s*[·ㆍ.\s]*지\s*구\s*별",
        r"유\s*의\s*사\s*항",
        r"참\s*고\s*사\s*항",
        r"---\s*PAGE\s*BREAK\s*---",
        r"발\s*급\s*기\s*관",
        r"열\s*람\s*일\s*시",
    ]
    cut_strict = _cut_at(strict_stop, section)
    cut_cond = re.sub(r"\s+", "", cut_strict)
    if any(r.replace(" ", "") in cut_cond for r in LEGAL_ZONING_REGIONS):
        return cut_strict

    fallback_stop = [p for p in strict_stop if "른" not in p]
    return _cut_at(fallback_stop, section)


def separate_region_and_district(region_raw: str, district_raw: str = "") -> Tuple[str, str]:
    """
    토지이용계획 및 건축물대장 텍스트에서 14번 점검항목인
    - 용도지역 (zone_region: 일반상업지역, 준주거지역 등 핵심 용도지역만 추출 · '도시지역' 중복 제거)
    - 용도지구/구역 (zone_district: 국토계획법상 방화지구, 지구단위계획구역 등만 추출 · 타법령 규제 배제)
    을 법적 정의에 맞춰 엄격히 상호 분리합니다. 띄어쓰기 오차(예: '일반 상업지역', '방화 지구')도 완벽히 보정합니다.
    """
    combined = f"{region_raw} {district_raw}".strip()
    if not combined:
        return "", ""
    # 다른 법령 / 범례 / 도면 / 행위제한 영역이 섞여 들어왔다면 안전 차단
    for stop_pat in [r"다\s*른\s*법\s*령", r"확\s*인\s*도\s*면", r"범\s*례", r"행\s*위\s*제\s*한", r"유\s*의\s*사\s*항"]:
        ms = re.search(stop_pat, combined)
        if ms and ms.start() > 10:
            combined = combined[:ms.start()].strip()

    combined_condensed = re.sub(r"\s+", "", combined)

    # 1. 용도지역 추출 (긴 명칭 우선)
    found_regions = []
    for r in LEGAL_ZONING_REGIONS:
        r_cond = r.replace(" ", "")
        if r_cond in combined_condensed:
            if not any(r_cond in longer.replace(" ", "") for longer in found_regions):
                found_regions.append(r)

    # [범례 오염 방어] 실제 1개 필지에 서로 배타적인 용도지역이 5개 이상 동시에 지정되는 경우는 없으므로 범례 오염으로 간주
    specific_regions = [r for r in found_regions if r != "도시지역"]
    if len(specific_regions) >= 5:
        found_regions = []
    elif specific_regions and "도시지역" in found_regions:
        # 구체적 용도지역(예: 일반상업지역)이 있으면 상위 포괄명 '도시지역'은 제거하여 깔끔하게 1개만 표기
        found_regions = specific_regions

    # 2. 국토계획법 용도지구/용도구역만 정확히 추출 (타법령 가로구역/상대보호/비행안전/가축사육 등 원천 배제)
    found_districts = []
    for d in LEGAL_ZONING_DISTRICTS:
        d_cond = d.replace(" ", "")
        if d_cond in combined_condensed:
            if not any(d_cond in longer.replace(" ", "") for longer in found_districts):
                found_districts.append(d)

    # [범례 오염 방어] 용도지구가 10개 이상 무더기로 잡혔다면 도면 범례 전체가 섞인 것이므로 비움
    if len(found_districts) >= 10:
        found_districts = []

    return ", ".join(found_regions), ", ".join(found_districts)


def _normalize_date_str(raw_date: str) -> str:
    """날짜 문자열을 'YYYY년 MM월 DD일' 표준 형식으로 변환합니다."""
    if not raw_date:
        return ""
    date_nums = re.findall(r"\d+", raw_date)
    if len(date_nums) >= 3:
        return f"{date_nums[0]}년 {int(date_nums[1]):02d}월 {int(date_nums[2]):02d}일"
    elif len(date_nums) == 1 and len(date_nums[0]) == 8:
        d_str = date_nums[0]
        return f"{d_str[:4]}년 {int(d_str[4:6]):02d}월 {int(d_str[6:]):02d}일"
    return raw_date.strip()


def _is_valid_approval_date(raw_date: str) -> bool:
    """추출된 날짜가 실제 건축물 사용승인일 범위(1945~2035년, 유효 월/일)인지 검증합니다."""
    nums = re.findall(r"\d+", raw_date or "")
    if len(nums) >= 3:
        y, m, d = int(nums[0]), int(nums[1]), int(nums[2])
    elif len(nums) == 1 and len(nums[0]) == 8:
        y, m, d = int(nums[0][:4]), int(nums[0][4:6]), int(nums[0][6:])
    else:
        return False
    return (1945 <= y <= 2035) and (1 <= m <= 12) and (1 <= d <= 31)


def extract_approval_date(text: str) -> Optional[str]:
    """
    건축물대장 텍스트에서 사용승인일(준공일)을 정밀 추출합니다.
    - 정부24 / 세움터 헤더행(허가일 | 착공일 | 사용승인일) 아래 데이터행 구조에서
      허가일/착공일/발급일/변동일을 사용승인일로 잘못 가져오는 치명적 오류를 원천 차단합니다.
    """
    if not text:
        return None

    date_pat = r"(\d{4}\s*[.,/\-년]\s*\d{1,2}\s*[.,/\-월]\s*\d{1,2}\s*[일.]?|\b(?:19|20)\d{2}\s+\d{1,2}\s+\d{1,2}\b|\b(?:19|20)\d{6}\b)"
    skip_line_kw = ["발급일", "출력일", "열람일", "발행일", "변동일", "작성일", "기준일"]
    stop_section_kw = ["소유자현황", "변동사항", "전유부분"]
    lines = text.split("\n")

    # 1. 같은 라인에 직접 키와 날짜가 매칭되는 경우 (예: 사용승인일자: 2018-06-15, 사 용 승 인 일 | 2018. 06. 15.)
    for line in lines:
        line_nospace = line.replace(" ", "")
        if any(sk in line_nospace for sk in skip_line_kw) and not any(k in line_nospace for k in ["사용승인", "준공일", "준공인가", "사용검사"]):
            continue
        if any(hist in line_nospace for hist in ["사용승인되어", "용도변경", "건축과-", "표시변경", "변동원인"]):
            continue
        if re.search(r"(?:사\s*용\s*승\s*인|준\s*공\s*일|준공인가|사용검사)", line):
            # 헤더행만 있는 라인(예: 허 가 일 | 착 공 일 | 사 용 승 인 일)은 스킵
            if any(h in line_nospace for h in ["허가일", "착공일"]) and not re.search(r"\d{4}", line):
                continue
            m = re.search(
                r"(?:사\s*용\s*승\s*인(?:\s*일(?:\s*자)?)?|준\s*공\s*일(?:\s*자)?|준공인가일|사용검사일)\s*[:|]?\s*" + date_pat,
                line
            )
            if m and _is_valid_approval_date(m.group(1)):
                return _normalize_date_str(m.group(1))

    # 2. 표 형태 (헤더행에 '사용승인(일)'이 있고, 바로 아래 1~6줄 데이터행에 날짜들이 있는 경우)
    for idx, line in enumerate(lines):
        if re.search(r"(?:사\s*용\s*승\s*인|준\s*공\s*일|사\s*용\s*검\s*사)", line):
            for offset in range(1, 7):
                if idx + offset >= len(lines):
                    break
                next_line = lines[idx + offset].strip()
                if not next_line:
                    continue
                next_nospace = next_line.replace(" ", "")
                if any(st in next_nospace for st in stop_section_kw):
                    break
                if any(sk in next_nospace for sk in skip_line_kw):
                    continue
                found = [d for d in re.findall(date_pat, next_line) if _is_valid_approval_date(d)]
                if not found:
                    continue
                if len(found) >= 3:
                    # 허가일 | 착공일 | 사용승인일 순서의 3번째
                    return _normalize_date_str(found[2])
                elif len(found) == 2:
                    # 허가일/착공일 중 하나가 비어 있고 우측 끝이 사용승인일인 경우 ('허 가 일' 띄어쓰기 헤더 포함)
                    return _normalize_date_str(found[-1])
                elif len(found) == 1:
                    if idx + offset + 1 < len(lines):
                        nxt2 = lines[idx + offset + 1].strip()
                        if nxt2 and not any(st in nxt2.replace(" ", "") for st in stop_section_kw) and not any(sk in nxt2.replace(" ", "") for sk in skip_line_kw):
                            found2 = [d for d in re.findall(date_pat, nxt2) if _is_valid_approval_date(d)]
                            if found2:
                                return _normalize_date_str(found2[-1])
                    return _normalize_date_str(found[0])

    # 3. 준공인가 괄호 패턴 (예: (2018.06.15.) 준공인가)
    app_jg = re.search(r"\((\d{4}[./\-]\d{1,2}[./\-]\d{1,2})\.?\)[^\n\r]*?준공인가", text)
    if app_jg and _is_valid_approval_date(app_jg.group(1)):
        return _normalize_date_str(app_jg.group(1))

    # 4. 동일 라인/인접 문자 검색 (다른 날짜 라벨이 끼어들지 않은 30자 이내)
    app_near = re.search(
        r"(?:사\s*용\s*승\s*인(?:\s*일(?:자)?)?|준\s*공\s*일(?:자)?|준공인가일|사용검사일)\s*[:|]?\s*([^\n\r|]{0,30}?)\s*" + date_pat,
        text
    )
    if app_near and _is_valid_approval_date(app_near.group(2)):
        return _normalize_date_str(app_near.group(2))

    # 주의: 문서 전체에서 무작정 3번째 날짜(all_dates[2])를 뽑으면 발급일/변동일/착공일을 오인식하므로 사용하지 않습니다.
    return None


def _strip_non_parking_right_cols(line: str) -> str:
    """정부24 표에서 '주차장' 우측 칸에 나란히 배치되는 '승강기(승용/비상용)' 열을 절단하여 승강기 대수 혼입을 원천 차단합니다."""
    m = re.search(r"(?:승\s*강\s*기|엘리베이터|승\s*용\s*\d|비\s*상\s*용)", line)
    if m:
        return line[:m.start()].strip()
    return line


def _extract_parking_from_building_register(text: str) -> Tuple[str, bool]:
    """
    건축물대장(일반건축물대장 / 집합건축물대장 표제부·총괄표제부)에서 총주차대수를 정밀 추출합니다.
    - 정부24/세움터 다중 행 구조('옥내기계식 / 옥내자주식' + 다음 줄 '옥외기계식 / 옥외자주식')의 대수를 정확히 합산합니다.
    - 우측 '승강기(승용 1대 / 비상용 0대)' 열의 대수가 주차대수에 합산되는 오류를 원천 차단합니다.
    - 공부상 주차장 항목이 명시적으로 '0대'인 경우 ('총 0대', True)를 반환하여 크롤링 추정치를 덮어쓸 수 있게 합니다.
    """
    if not text:
        return "", False

    # 1. 명시적 '옥내/옥외/인근 기계식/자주식 N대' 항목 전수 합산 (가장 정확, 다중 줄 완벽 대응)
    slot_pattern = re.compile(
        r"(옥\s*내\s*기\s*계\s*식|옥\s*내\s*자\s*주\s*식|옥\s*외\s*기\s*계\s*식|옥\s*외\s*자\s*주\s*식|인\s*근\s*기\s*계\s*식|인\s*근\s*자\s*주\s*식)"
        r"\s*[:|]?\s*(\d[\d,]*)\s*대"
    )
    slot_matches = list(slot_pattern.finditer(text))
    if slot_matches:
        auto_cnt = 0
        mech_cnt = 0
        for sm in slot_matches:
            kind = re.sub(r"\s+", "", sm.group(1))
            cnt = int(sm.group(2).replace(",", ""))
            if "자주식" in kind:
                auto_cnt += cnt
            else:
                mech_cnt += cnt
        total_cnt = auto_cnt + mech_cnt
        # 별도 '총 N대'가 더 크게 명시되어 있으면 그 값을 존중
        chong_m = re.search(r"(?:총\s*주\s*차\s*대\s*수|주\s*차\s*대\s*수)\s*[:|]?\s*(?:총\s*)?(\d[\d,]*)\s*대", text)
        if chong_m:
            total_cnt = max(total_cnt, int(chong_m.group(1).replace(",", "")))
        if total_cnt == 0:
            return "총 0대", True
        suffix = ""
        if auto_cnt > 0 and mech_cnt > 0:
            suffix = f" (자주식 {auto_cnt:,}대, 기계식 {mech_cnt:,}대)"
        elif auto_cnt > 0:
            suffix = " (자주식)"
        elif mech_cnt > 0:
            suffix = " (기계식)"
        return f"총 {total_cnt:,}대{suffix}", True

    # 2. '주차장 / 총주차대수 / 주차대수' 섹션 블록 탐색 (헤더 아래 줄에 숫자가 오거나 단일 줄인 경우, '지하주차장' 바닥면적 행은 배제)
    lines = text.split("\n")
    stop_kw = ["허가일", "착공일", "사용승인", "건축물현황", "층별", "변동사항", "소유자", "전유부분", "특이사항", "비고"]
    for idx, line in enumerate(lines):
        if re.search(r"(?<![지하부설공영])(?:주\s*차\s*장|총\s*주\s*차\s*대\s*수|주\s*차\s*대\s*수)(?![가-힣])", line):
            # '건축물현황' 층별 용도의 '주차장 120.5㎡' 오인식 방지: 면적 소수점만 있고 '대'/'옥내'/'옥외'가 없으면 스킵
            block_lines = []
            for off in range(0, 6):
                if idx + off >= len(lines):
                    break
                raw_ln = lines[idx + off].strip()
                if not raw_ln:
                    continue
                ln_nospace = raw_ln.replace(" ", "")
                if off > 0 and any(sk in ln_nospace for sk in stop_kw) and not any(pk in ln_nospace for pk in ["옥내", "옥외", "자주식", "기계식", "주차"]):
                    break
                if off > 0 and re.match(r"^(?:승\s*강\s*기|엘리베이터)", raw_ln) and not any(pk in ln_nospace for pk in ["옥내", "옥외", "자주식", "기계식"]):
                    break
                stripped_ln = _strip_non_parking_right_cols(raw_ln)
                if stripped_ln:
                    block_lines.append(stripped_ln)

            block_txt = " ".join(block_lines)
            # 정수 + '대' (소수점 면적 뒤 오타 제외)
            cnt_matches = [int(n.replace(",", "")) for n in re.findall(r"(?<![.\d])(\d[\d,]*)\s*대", block_txt)]
            if cnt_matches:
                chong_in_blk = re.search(r"(?:총|합계)\s*[:|]?\s*(\d[\d,]*)\s*대", block_txt)
                if chong_in_blk:
                    tot = int(chong_in_blk.group(1).replace(",", ""))
                else:
                    tot = sum(cnt_matches)
                if tot == 0:
                    return "총 0대", True
                blk_nospace = block_txt.replace(" ", "")
                sfx = ""
                if "자주식" in blk_nospace and "기계식" not in blk_nospace:
                    sfx = " (자주식)"
                elif "기계식" in blk_nospace and "자주식" not in blk_nospace:
                    sfx = " (기계식)"
                return f"총 {tot:,}대{sfx}", True

    # 3. 문서 내 '총 N대' 단독 패턴 폴백 (승강기 줄 제외)
    for line in lines:
        if any(ek in line.replace(" ", "") for ek in ["승강기", "엘리베이터", "승용", "비상용"]):
            continue
        p_alt = re.search(r"총\s*(\d[\d,]*)\s*대", line)
        if p_alt:
            alt_cnt = int(p_alt.group(1).replace(",", ""))
            return f"총 {alt_cnt:,}대", True

    return "", False


def parse_building_register_title(text: str) -> Dict[str, Any]:
    """
    [표제부 전문 파서] 집합건축물대장 표제부/총괄표제부에서 건물 전체 핵심 스펙 추출
    """
    res = {}
    # OCR 오인식 보정 (예: '1 10동' -> '110동', '36증' -> '36층')
    text = re.sub(r"(\d)\s+(\d{1,2}동)", r"\1\2", text)
    text = re.sub(r"(\d+)\s*증\b", r"\1층", text)

    # 1. 소재지 / 도로명주소 / 대지위치 (OCR 열 넘침 및 노이즈 완벽 정제)
    loc_match = re.search(r"(?:대지위치|대지\s*위치|소재지)\s*[:|]?\s*([^|\n\r]+?)" + NEXT_KW, text)
    road_match = re.search(r"(?:도로명주소|도로명\s*주소)\s*[:|]?\s*([^|\n\r]+?)" + NEXT_KW, text)
    jibun_match = re.search(r"(?:지번|지\s*번)\s*[:|]?\s*([^|\n\r]+?)" + NEXT_KW, text)

    loc_val = _sanitize_location_str(clean_val(loc_match.group(1))) if loc_match else ""
    road_val = _sanitize_location_str(clean_val(road_match.group(1))) if road_match else ""
    jibun_raw = clean_val(jibun_match.group(1)) if jibun_match else ""
    jibun_raw = re.split(r"\s{2,}", jibun_raw)[0].strip()
    jibun_val = jibun_raw if _is_clean_jibun(jibun_raw) else ""

    fb_jibun, fb_road = _extract_korean_addresses_fallback(text)
    fb_jibun = _sanitize_location_str(fb_jibun)
    fb_road = _sanitize_location_str(fb_road)

    # OCR로 뽑은 loc_val에 지번이 빠져있고(예: '부산광역시 사상구 덕포동') fallback에 지번 포함 완전 주소가 있으면 업그레이드
    if (not loc_val or not _addr_has_lot_or_road_number(loc_val)) and fb_jibun and _addr_has_lot_or_road_number(fb_jibun):
        loc_val = fb_jibun
    elif not loc_val and fb_jibun:
        loc_val = fb_jibun
    if not road_val and fb_road:
        road_val = fb_road

    building_name = ""
    b_match = re.search(r"(?:건축물명칭|건축물\s*명칭|명칭)\s*[:|]?\s*([^|\n\r]+?)" + NEXT_KW, text)
    if b_match:
        building_name = _sanitize_building_name(clean_val(b_match.group(1)))

    dong_name = ""
    d_match = re.search(r"(?:동명칭및호명칭|동명칭|동\s*명칭)\s*[:|]?\s*([^|\n\r]+?)" + NEXT_KW, text)
    if d_match:
        cand_d = re.split(r"\s{2,}", clean_val(d_match.group(1)))[0].strip()
        if not _is_header_noise(cand_d) and not any(bad in cand_d for bad in ["가구", "세대", "*"]):
            dong_name = cand_d
    if not dong_name:
        d_found = re.search(r"\b(\d{3,4}동|제\s*\d{3,4}동)\b", text)
        if d_found:
            dong_name = d_found.group(1).replace(" ", "")

    base_addr = loc_val or road_val
    if jibun_val and loc_val and jibun_val not in loc_val and not _addr_has_lot_or_road_number(loc_val):
        base_addr = f"{loc_val} {jibun_val}".strip()

    title_addons = []
    if building_name:
        title_addons.append(building_name)
    if dong_name and (not building_name or dong_name not in building_name):
        title_addons.append(dong_name)

    if title_addons:
        res["location"] = f"{base_addr} ({' '.join(title_addons)})" if base_addr else " ".join(title_addons)
    elif base_addr:
        res["location"] = base_addr

    if road_val:
        res["road_address"] = road_val
    if loc_val:
        res["jibun_address"] = loc_val
    if building_name:
        res["building_name"] = building_name
        res["main_title"] = building_name
    if dong_name:
        res["dong_name"] = dong_name
        res["sub_title"] = dong_name

    # 2. 층수
    high_fl = ""
    under_fl = ""
    high_m = re.search(r"(?:지상\s*[:.]?\s*|지상층수\s*[:|]?\s*)(\d+)\s*층?", text)
    under_m = re.search(r"(?:지하\s*[:.]?\s*|지하층수\s*[:|]?\s*)(\d+)\s*층?", text)
    if high_m:
        high_fl = high_m.group(1)
    if under_m:
        under_fl = under_m.group(1)

    if not high_fl:
        fl_match = re.search(r"(\d+)\s*층\s*[/|]\s*지하\s*(\d+)\s*층", text)
        if fl_match:
            high_fl = fl_match.group(1)
            under_fl = fl_match.group(2)
        else:
            fl_single = re.search(r"(?:층수|총층수)\s*[:|]?\s*(\d+)\s*층?", text)
            if fl_single:
                high_fl = fl_single.group(1)

    if high_fl:
        res["max_floor"] = f"{high_fl}층"
        if under_fl and under_fl != "0":
            res["floor_info"] = f"총 {high_fl}층 (지하 {under_fl}층)"
        else:
            res["floor_info"] = f"총 {high_fl}층"

    # 3. 주차대수 (정부24/세움터 다중 줄 '주차장: 옥내기계식/옥내자주식 + 다음줄 옥외기계식/옥외자주식' 합산 및 공부상 '0대' 정밀 추출)
    pk_str, pk_from_reg = _extract_parking_from_building_register(text)
    if pk_str:
        res["parking"] = pk_str
        if pk_from_reg:
            res["parking_from_register"] = True

    # 4. 세대수 / 가구수 (정부24 '0호/0가구/192세대' 및 OCR 오인식 '08/0가구/192세대' 형식 포함)
    res["is_summary_title"] = ("총괄표제부" in text.replace(" ", ""))
    hh_slash = re.search(r"\d+\s*[호80]?\s*/\s*\d+\s*가구\s*/\s*([\d,]+)\s*세", text)
    if not hh_slash:
        hh_slash = re.search(r"\d+\s*호\s*/\s*\d+\s*[가-힣]*\s*/?\s*([\d,]+)\s*세", text)
    hh_match = re.search(r"(?:세대수|세대\s*수)\s*[:|]?\s*([\d,]+)\s*세대", text)
    if hh_slash and hh_slash.group(1) != "0":
        res["households"] = f"총 {hh_slash.group(1)}세대"
    elif hh_match and hh_match.group(1) != "0":
        res["households"] = f"총 {hh_match.group(1)}세대"
    else:
        hh_any = re.search(r"([\d,]+)\s*세대", text)
        if hh_any and hh_any.group(1) != "0":
            res["households"] = f"총 {hh_any.group(1)}세대"
        else:
            ga_match = re.search(r"(?:가구수|가구\s*수)\s*[:|]?\s*([\d,]+)\s*가구", text)
            if ga_match and ga_match.group(1) != "0":
                res["households"] = f"총 {ga_match.group(1)}가구"

    if res.get("parking") and res.get("households"):
        try:
            pk_cnt = int(re.sub(r"[^\d]", "", res["parking"]))
            hh_cnt = int(re.sub(r"[^\d]", "", res["households"]))
            if pk_cnt > 0 and hh_cnt > 0:
                per_hh = round(pk_cnt / hh_cnt, 2)
                res["parking"] = f"총 {pk_cnt:,}대 (세대당 {per_hh}대)"
        except Exception:
            pass

    # 5. 사용승인일 (정부24 표 헤더-데이터 행 3번째 일자, 단락 직접 매칭, 준공인가 모두 정밀 감지)
    app_date = extract_approval_date(text)
    if app_date:
        res["approval_date"] = app_date

    # 6. 주구조 (철근콘크리트구조/조, 벽돌조, 연와조 등 - 세로 표 및 OCR 띄어쓰기 완벽 대응)
    cand_struct = _extract_structure_from_text(text)
    if cand_struct:
        res["structure"] = cand_struct

    # 7. 용도지역 및 용도지구/구역 (상가 14번 점검항목: 표의 지역/지구/구역 구간만 제한 추출, 전체 텍스트 범례 오염 원천 차단!)
    region_match = re.search(r"(?:용도지역|지\s*역\s*[:|]|지역명)\s*[:|]?\s*([^|\n\r]+?)" + NEXT_KW, text)
    district_match = re.search(r"(?:용도지구|지\s*구\s*[:|]|구\s*역\s*[:|])\s*[:|]?\s*([^|\n\r]+?)" + NEXT_KW, text)
    raw_reg = clean_val(region_match.group(1)) if region_match else ""
    raw_dist = clean_val(district_match.group(1)) if district_match else ""

    if not raw_reg and not raw_dist:
        # 건축물대장 표 헤더(지역 | 지구 | 구역) 바로 아래 1~2줄만 제한적으로 탐색 (문서 전체 스캔 금지!)
        lines_b = text.split("\n")
        for idx_b, ln_b in enumerate(lines_b):
            if re.search(r"(?:용도지역|지\s*역.*지\s*구)", ln_b):
                raw_reg = " ".join(lines_b[idx_b:min(len(lines_b), idx_b + 3)])
                break

    reg_val, dist_val = separate_region_and_district(raw_reg, raw_dist)
    if reg_val:
        res["zone_region"] = reg_val
    if dist_val:
        res["zone_district"] = dist_val

    # 8. 승강기 (엘리베이터)
    elev_match = re.search(r"(?:승강기|엘리베이터|승용|비상용)\s*[:|]?\s*([^\n\r]+?)" + NEXT_KW, text)
    if elev_match:
        res["elevator"] = clean_val(elev_match.group(1))
    else:
        elev_num = re.search(r"승용\s*(\d+)\s*대", text)
        if elev_num:
            res["elevator"] = f"승강기 {elev_num.group(1)}대 완비"

    # 9. 주용도 (OCR 표 헤더 '면적(079' 등 노이즈 차단 + 세로 표 다음 줄 및 띄어쓰기 정밀 추출)
    cand_use = _extract_building_use_from_text(text)
    if cand_use:
        res["building_use"] = cand_use

    # 10. 연면적
    yeon_match = re.search(r"(?:연면적|연\s*면적)\s*[:|]?\s*([\d,.]+)", text)
    if yeon_match:
        res["area_total"] = yeon_match.group(1).replace(",", "").strip()

    return res


def parse_building_register_exclusive(text: str) -> Dict[str, Any]:
    """
    [전유부 전문 파서] 집합건축물대장 전유부에서 개별 호실 핵심 스펙 정밀 추출
    """
    res = {}
    # OCR 오인식 보정 (예: '1 10동' -> '110동', '36증' -> '36층')
    text = re.sub(r"(\d)\s+(\d{1,2}동)", r"\1\2", text)
    text = re.sub(r"(\d+)\s*증\b", r"\1층", text)

    # 1. 소재지 / 대지위치 / 도로명 (OCR 열 넘침 및 노이즈 완벽 정제)
    loc_match = re.search(r"(?:대지위치|대지\s*위치|소재지)\s*[:|]?\s*([^|\n\r]+?)" + NEXT_KW, text)
    road_match = re.search(r"(?:도로명주소|도로명\s*주소)\s*[:|]?\s*([^|\n\r]+?)" + NEXT_KW, text)
    jibun_match = re.search(r"(?:지번|지\s*번)\s*[:|]?\s*([^|\n\r]+?)" + NEXT_KW, text)

    loc_val = _sanitize_location_str(clean_val(loc_match.group(1))) if loc_match else ""
    road_val = _sanitize_location_str(clean_val(road_match.group(1))) if road_match else ""
    jibun_raw = clean_val(jibun_match.group(1)) if jibun_match else ""
    jibun_raw = re.split(r"\s{2,}", jibun_raw)[0].strip()
    jibun_val = jibun_raw if _is_clean_jibun(jibun_raw) else ""

    fb_jibun, fb_road = _extract_korean_addresses_fallback(text)
    fb_jibun = _sanitize_location_str(fb_jibun)
    fb_road = _sanitize_location_str(fb_road)
    if (not loc_val or not _addr_has_lot_or_road_number(loc_val)) and fb_jibun and _addr_has_lot_or_road_number(fb_jibun):
        loc_val = fb_jibun
    elif not loc_val and fb_jibun:
        loc_val = fb_jibun
    if not road_val and fb_road:
        road_val = fb_road

    building_name = ""
    b_match = re.search(r"(?:건축물명칭|건축물\s*명칭|명칭)\s*[:|]?\s*([^|\n\r]+?)" + NEXT_KW, text)
    if b_match:
        building_name = _sanitize_building_name(clean_val(b_match.group(1)))

    dong_name = ""
    ho_name = ""

    d_match = re.search(r"(?:동명칭및호명칭|동명칭|동\s*명칭)\s*[:|]?\s*([^|\n\r]+?)" + NEXT_KW, text)
    if d_match:
        d_raw = re.split(r"\s{2,}", clean_val(d_match.group(1)))[0].strip()
        if not _is_header_noise(d_raw) and not any(bad in d_raw for bad in ["가구", "세대", "*"]):
            dong_part = re.search(r"(\d+동|제\s*\d+동)", d_raw)
            ho_part = re.search(r"(\d+호|제\s*\d+호)", d_raw)
            if dong_part:
                dong_name = dong_part.group(1).replace(" ", "")
            if ho_part:
                ho_name = ho_part.group(1).replace(" ", "")
            if not dong_name and not ho_name:
                dong_name = d_raw

    h_match = re.search(r"(?:호명칭|호\s*명칭)\s*[:|]?\s*([^|\n\r]+?)" + NEXT_KW, text)
    if h_match:
        cand_h = clean_val(h_match.group(1))
        if not _is_header_noise(cand_h):
            ho_name = cand_h if "호" in cand_h else f"{cand_h}호"

    if not dong_name:
        d_found = re.search(r"(\d{3,4}동|제\s*\d{3,4}동)", text)
        if d_found:
            dong_name = d_found.group(1).replace(" ", "")
    if not ho_name:
        h_found = re.search(r"(?<![-\w])(\d{3,4}호|제\s*\d{3,4}호)", text)
        if h_found:
            ho_name = h_found.group(1).replace(" ", "")
        else:
            # '110동 405' 처럼 동 뒤에 3~4자리 호수 숫자가 오는 경우
            dh_found = re.search(r"\d{3,4}동\s+(\d{3,4})\b", text)
            if dh_found:
                ho_name = f"{dh_found.group(1)}호"

    base_addr = loc_val or road_val
    if jibun_val and loc_val and jibun_val not in loc_val:
        base_addr = f"{loc_val} {jibun_val}".strip()

    # 중복 토큰 방지
    sub_parts = []
    if building_name:
        sub_parts.append(building_name)
    if dong_name and (not building_name or dong_name not in building_name):
        sub_parts.append(dong_name)
    if ho_name and (not building_name or ho_name not in building_name):
        sub_parts.append(ho_name)

    if sub_parts:
        res["location"] = f"{base_addr} ({' '.join(sub_parts)})" if base_addr else " ".join(sub_parts)
    elif base_addr:
        res["location"] = base_addr

    if road_val:
        res["road_address"] = road_val
    if loc_val:
        res["jibun_address"] = loc_val
    if building_name:
        res["building_name"] = building_name
        res["main_title"] = building_name
    if dong_name or ho_name:
        res["dong_name"] = dong_name
        res["ho_name"] = ho_name
        res["sub_title"] = f"{dong_name} {ho_name}".strip()

    # 2. 면적 정밀 파싱 (라인 단위 전유부분 vs 공용부분 분석 + OCR 폴백)
    exclusive_area = 0.0
    common_area = 0.0

    lines = text.split("\n")
    current_section = None  # "exclusive" or "common"

    for line in lines:
        line_clean = line.replace(" ", "")
        if ("전유부분" in line_clean or "전유부면적" in line_clean) and "경계벽" not in line_clean:
            current_section = "exclusive"
        elif "공용부분" in line_clean:
            current_section = "common"
        elif "소유자현황" in line_clean or "변동사항" in line_clean:
            current_section = None

        if current_section == "exclusive":
            num_matches = re.findall(r"([\d,]+\.\d{2,4})", line)
            if num_matches and exclusive_area == 0.0:
                try:
                    exclusive_area = float(num_matches[0].replace(",", ""))
                except Exception:
                    pass

        elif current_section == "common":
            is_res_comm = any(k in line for k in ["계단", "복도", "승강기", "엘리베이터", "홀", "주거공용", "현관", "벽체"]) and "외부계단" not in line_clean
            if is_res_comm:
                num_matches = re.findall(r"([\d,]+\.\d{2,4})", line)
                if num_matches:
                    try:
                        common_area += float(num_matches[0].replace(",", ""))
                    except Exception:
                        pass

    # OCR에서 '전유부분'/'공용부분' 섹션 헤더가 생략된 경우 라인 패턴 폴백
    if exclusive_area == 0.0:
        for line in lines:
            if any(u in line for u in ["공동주택", "아파트", "오피스텔", "근린생활", "다가구", "다세대"]):
                num_matches = re.findall(r"([\d,]+\.\d{2,4})", line)
                if num_matches:
                    try:
                        exclusive_area = float(num_matches[0].replace(",", ""))
                        break
                    except Exception:
                        pass

    if common_area == 0.0:
        for line in lines:
            line_clean = line.replace(" ", "")
            if any(k in line for k in ["계단실", "승강기", "복도", "벽체", "주거공용"]) and "외부계단" not in line_clean:
                num_matches = re.findall(r"([\d,]+\.\d{2,4})", line)
                if num_matches:
                    try:
                        common_area += float(num_matches[0].replace(",", ""))
                    except Exception:
                        pass

    # 정규식 최종 Fallback
    if exclusive_area == 0.0:
        ex_match = re.search(r"전유부분[^\n\r]*\n?[^\n\r]*?([\d,]+\.\d{2,4})", text)
        if not ex_match:
            ex_match = re.search(r"(?:전유면적|전유부분\s*면적|전유\s*면적)\s*[:|]?\s*([\d,.]+)", text)
        if not ex_match:
            ex_match = re.search(r"전유(?:부분)?\s*\|\s*([\d,.]+)", text)
        if ex_match:
            try:
                exclusive_area = float(ex_match.group(1).replace(",", "").strip())
            except Exception:
                pass

    if exclusive_area > 0:
        res["area_exclusive"] = f"{exclusive_area:.2f}"
        if common_area > 0:
            supp_area = exclusive_area + common_area
            res["area_supply"] = f"{round(supp_area, 2):.2f}"
            res["area_common"] = f"{round(common_area, 2):.2f}"
        else:
            res["area_supply"] = f"{exclusive_area:.2f}"

    # 3. 전유부 내 사용승인일 / 준공인가일 및 구조 추출
    app_date = extract_approval_date(text)
    if app_date:
        res["approval_date"] = app_date
    excl_struct = _extract_structure_from_text(text)
    if excl_struct:
        res["structure"] = excl_struct

    # 4. 해당 층수 파싱
    current_fl = ""
    fl_match = re.search(r"(?:제\s*)?(\d+)\s*층\s*(?:제\s*)?\d+\s*호", text)
    if fl_match:
        current_fl = f"{fl_match.group(1)}층"
    elif ho_name:
        num_only = re.sub(r"[^\d]", "", ho_name)
        if len(num_only) >= 3:
            current_fl = f"{num_only[:-2]}층"

    if not current_fl:
        fl_direct = re.search(r"층별\s*[:|]?\s*(?:지상\s*)?(\d+)\s*층", text)
        if fl_direct:
            current_fl = f"{fl_direct.group(1)}층"

    if current_fl:
        res["current_floor"] = current_fl
        res["floor_info"] = current_fl

    # 5. 전유부 주용도 (OCR 표 헤더 '면적(079' 등 노이즈 완벽 차단)
    use_match = re.search(r"(?:주용도|주\s*용도|용도)\s*[:|]?\s*([^|\n\r]+?)" + NEXT_KW, text)
    if use_match:
        clean_u = _sanitize_building_use(clean_val(use_match.group(1)))
        if clean_u:
            res["building_use"] = clean_u
    
    if not res.get("building_use"):
        if "아파트" in text:
            res["building_use"] = "공동주택 (아파트)"
        elif "공동주택" in text:
            res["building_use"] = "공동주택"
        elif "오피스텔" in text:
            res["building_use"] = "업무시설 (오피스텔)"
        elif "다세대" in text:
            res["building_use"] = "공동주택 (다세대)"
        elif "근린생활시설" in text or "상가" in text:
            res["building_use"] = "제2종근린생활시설"

    # 6. 방수 / 욕실수 추정 (상가/비주거용은 방수 제외, 화장실로 대체)
    if exclusive_area > 0:
        b_use_chk = res.get("building_use", "")
        if any(k in b_use_chk for k in ["근린생활", "상가", "점포", "판매", "업무", "사무실"]):
            res["room_bath"] = "해당사항 없음 (상가)"
            res["restroom"] = "내부 남녀구분 화장실 완비"
        elif any(k in b_use_chk for k in ["공장", "창고"]):
            res["room_bath"] = "해당사항 없음 (공장/창고)"
        else:
            if exclusive_area >= 80:
                res["room_bath"] = "방 3 / 욕실 2개"
            elif exclusive_area >= 50:
                res["room_bath"] = "방 3 / 욕실 1개"
            elif exclusive_area >= 30:
                res["room_bath"] = "방 2 / 욕실 1개"
            else:
                res["room_bath"] = "방 1 / 욕실 1개 (원룸)"

    return res


def merge_building_registers(title_data: Dict[str, Any], exclusive_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    [핵심 스마트 병합 함수]
    표제부 데이터와 전유부 데이터를 완벽하게 융합하여 16대 점검항목 완성형 데이터 생성
    - 소재지: 도로명 + 지번 + 건물명 + 전유부 동·호수 결합
    - 면적: 전유부 전용면적 + 주거공용면적 합산(공급면적)
    - 층수: 전유부 해당층 / 표제부 총층수 (예: 25 / 36층)
    - 사용승인일: 표제부의 공인 준공일자
    - 주차대수: 표제부의 총 주차대수 및 세대당 주차대수
    - 세대수: 표제부의 총 세대수
    - 주용도: 전유부 용도 우선
    - 구조: 표제부 주구조
    """
    merged = {}

    # 1. 소재지 융합
    road = exclusive_data.get("road_address") or title_data.get("road_address") or ""
    jibun = exclusive_data.get("jibun_address") or title_data.get("jibun_address") or ""
    b_name = exclusive_data.get("building_name") or title_data.get("building_name") or ""
    d_name = exclusive_data.get("dong_name") or title_data.get("dong_name") or ""
    h_name = exclusive_data.get("ho_name") or title_data.get("ho_name") or ""

    base_loc = jibun or road or title_data.get("location") or exclusive_data.get("location") or ""
    # 불필요한 기존 괄호 제거 후 재구성
    base_loc_clean = re.sub(r"\s*\(.*?\)", "", base_loc).strip()

    details = []
    if b_name:
        details.append(b_name)
    if d_name and (not b_name or d_name not in b_name):
        details.append(d_name)
    if h_name and (not b_name or h_name not in b_name):
        details.append(h_name)

    if details:
        merged["location"] = f"{base_loc_clean} ({' '.join(details)})"
    else:
        merged["location"] = base_loc_clean

    # 썸네일 제목 연동
    if b_name:
        merged["main_title"] = b_name
    elif title_data.get("main_title"):
        merged["main_title"] = title_data["main_title"]

    sub_t = f"{d_name} {h_name}".strip()
    if sub_t:
        merged["sub_title"] = sub_t
    elif exclusive_data.get("sub_title"):
        merged["sub_title"] = exclusive_data["sub_title"]

    # 2. 면적 (전유부 우선)
    if exclusive_data.get("area_exclusive"):
        merged["area_exclusive"] = exclusive_data["area_exclusive"]
        if exclusive_data.get("area_supply"):
            merged["area_supply"] = exclusive_data["area_supply"]
        else:
            merged["area_supply"] = exclusive_data["area_exclusive"]
    elif title_data.get("area_total"):
        merged["area_exclusive"] = title_data["area_total"]
        merged["area_supply"] = title_data["area_total"]

    # 3. 층수 융합 (해당층 / 총층)
    cur_fl = exclusive_data.get("current_floor") or ""
    max_fl = title_data.get("max_floor") or ""

    if cur_fl and max_fl:
        merged["floor_info"] = f"{cur_fl} / {max_fl}"
    elif cur_fl:
        merged["floor_info"] = cur_fl
    elif max_fl:
        merged["floor_info"] = f"총 {max_fl}"
    elif title_data.get("floor_info"):
        merged["floor_info"] = title_data["floor_info"]

    # 4. 방수 / 욕실수
    if exclusive_data.get("room_bath"):
        merged["room_bath"] = exclusive_data["room_bath"]

    # 5. 주용도 (전유부 우선 -> 표제부, OCR 표 헤더 노이즈 정제; 미기재 시 '공동주택' 강제 주입 금지)
    resolved_use = (
        _sanitize_building_use(exclusive_data.get("building_use", ""))
        or _sanitize_building_use(title_data.get("building_use", ""))
    )
    if resolved_use:
        merged["building_use"] = resolved_use

    # 6. 사용승인일 (표제부 우선)
    if title_data.get("approval_date"):
        merged["approval_date"] = title_data["approval_date"]
    elif exclusive_data.get("approval_date"):
        merged["approval_date"] = exclusive_data["approval_date"]

    # 7. 주차대수 (표제부 우선, 공부상 주차장 파싱 플래그 보존)
    if title_data.get("parking"):
        merged["parking"] = title_data["parking"]
        if title_data.get("parking_from_register"):
            merged["parking_from_register"] = True
    elif exclusive_data.get("parking"):
        merged["parking"] = exclusive_data["parking"]
        if exclusive_data.get("parking_from_register"):
            merged["parking_from_register"] = True

    # 8. 총 세대수 (표제부 우선)
    if title_data.get("households"):
        merged["households"] = title_data["households"]
    elif exclusive_data.get("households"):
        merged["households"] = exclusive_data["households"]
    if "is_summary_title" in title_data:
        merged["is_summary_title"] = title_data["is_summary_title"]

    # 9. 주구조
    if title_data.get("structure"):
        merged["structure"] = title_data["structure"]
    elif exclusive_data.get("structure"):
        merged["structure"] = exclusive_data["structure"]

    # 10. 용도지역 및 용도지구
    if title_data.get("zone_region"):
        merged["zone_region"] = title_data["zone_region"]
    elif exclusive_data.get("zone_region"):
        merged["zone_region"] = exclusive_data["zone_region"]

    if title_data.get("zone_district"):
        merged["zone_district"] = title_data["zone_district"]
    elif exclusive_data.get("zone_district"):
        merged["zone_district"] = exclusive_data["zone_district"]

    # 11. 승강기 설비
    if title_data.get("elevator"):
        merged["elevator"] = title_data["elevator"]
    elif exclusive_data.get("elevator"):
        merged["elevator"] = exclusive_data["elevator"]

    # 12. 썸네일 특징 문구 자동 생성
    feature_parts = []
    if merged.get("households"):
        feature_parts.append(merged["households"])
    if b_name:
        feature_parts.append(b_name)
    if feature_parts:
        merged["feature_text"] = " · ".join(feature_parts) + " 추천 매물"

    return merged


def format_location_dong_only(raw_loc: str) -> str:
    """
    소재지 주소를 도로명주소 없이 순수 '지번주소 동(또는 읍·면·가·리)'까지만 깔끔하게 정제합니다.
    예:
      '부산광역시 사상구 괘법동 560-1, 1층' -> '부산광역시 사상구 괘법동'
      '부산시 사상구 덕포동 795 (사상중흥S-클래스 105동)' -> '부산시 사상구 덕포동'
      '부산광역시 중구 중앙동4가 15-2' -> '부산광역시 중구 중앙동4가'
      '부산광역시 사상구 사상로224번길 13 (괘법동)' -> '부산광역시 사상구 괘법동'
      '부산광역시 사상구 사상로224번길 13 (Sartre ane oxice)' -> '' (도로명·OCR 영문 깨짐 차단)
      '일반상가' / '부산 사상구 사상로 212,보배공인중개사사무소' -> '' (오추출 차단)
    """
    if not raw_loc:
        return ""
    s = str(raw_loc).strip()
    if not s or s in ["상가", "일반상가", "근린상가", "상가건물", "점포", "사무실", "-", "미상"]:
        return ""
    if any(bw in s for bw in ["공인중개사", "중개사무소", "부동산사무소"]):
        return ""

    # 괄호 안의 한국 법정동(예: 도로명주소 뒤 '(괘법동)')을 별도 추출해 둔 뒤 괄호/콤마 제거
    paren_dong = ""
    for pm in re.finditer(r"\(([^()]+)\)", s):
        inner = pm.group(1)
        dm_p = re.search(r"([가-힣0-9]{1,8}(?:동\d*가|동|읍|면|리))(?=\s|,|$)", inner)
        if dm_p and not re.fullmatch(r"\d+동", dm_p.group(1)):
            paren_dong = dm_p.group(1)
            break

    s_clean = re.sub(r"\([^)]*\)", " ", s)
    s_clean = s_clean.split(",")[0].strip()
    s_clean = re.sub(r"\s+", " ", s_clean).strip()

    # 1. 도로명주소('OO로 13', 'OO번길 13')인 경우 도로명은 절대 출력하지 않음!
    #    단 괄호 안에 법정동('(괘법동)')이 있었다면 '시/도 구/군 + 법정동'으로 복원
    if _is_road_address(s_clean):
        if paren_dong:
            m_sg = re.match(
                r"^((?:[가-힣]+(?:특별시|광역시|특별자치시|특별자치도|시|도)\s+)?[가-힣]+(?:시|군|구)(?:\s+[가-힣]+[구읍면])?)(?=\s)",
                s_clean
            )
            if m_sg:
                return re.sub(r"\s+", " ", f"{m_sg.group(1)} {paren_dong}").strip()
        return ""

    # 2. 지번주소: 시/도 + 구/군 + 동(또는 동N가/읍/면/리) 까지만 추출 (단, '105동' 같은 아파트 동번호 제외)
    m_dong = re.search(
        r"^(.*?(?:[가-힣]+[가-힣0-9]*(?:동\d*가|동|읍|면))(?:\s+[가-힣0-9]+리)?)(?=\s|$|\d|산\d)",
        s_clean
    )
    if m_dong:
        cand = re.sub(r"\s+", " ", m_dong.group(1)).strip()
        # 끝에 도로명('OO로'/'OO길')이 섞였으면 배제
        if not re.search(r"(?:대로|번길|로|길)\s*\d*$", cand):
            return cand

    # 3. 'OO구 OO가' 형태 (예: 부산광역시 중구 중앙동4가, 종로1가)
    m_ga = re.search(r"^(.*?(?:[가-힣]+[0-9]*가))(?=\s|$|\d|산\d)", s_clean)
    if m_ga:
        return re.sub(r"\s+", " ", m_ga.group(1)).strip()

    return ""


def format_commercial_location_dong_only(raw_loc: str) -> str:
    """상가 소재지를 지번주소 '동(또는 읍·면·가·리)'까지만 정제하는 표준 호환 별칭 함수입니다."""
    return format_location_dong_only(raw_loc)


def merge_crawled_and_document_data(crawled_data: Dict[str, Any], doc_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    [핵심 스마트 융합 함수: 네이버 크롤링 + 건축물대장/토지이용계획원 융합 모드]
    - 건축물대장/토지이용계획원이 없으면 매물번호(네이버 크롤링) 기준 적용
    - 동시 입력 시 항목별 우선순위:
      1) 면적(전용/공급/계약): 매물번호(네이버) 최우선 (없을 때만 대장)
      2) 건축물 용도: 매물번호(네이버) 최우선 (없을 때만 대장)
      3) 권리금 유무: 매물번호(네이버) 기준 (없으면 공란 '')
      4) 소재지 · 총주차대수 · 주구조 · 사용승인일 · 층수: 건축물대장 최우선 (없으면 매물번호)
      5) 용도지역 · 용도지구: 토지이용계획원(공적서류) 최우선 (없으면 매물번호)
    """
    merged = dict(crawled_data or {})
    if not doc_data:
        # 건축물대장이 없다면 매물번호(크롤링) 기준 그대로 유지 (주차/준공일이 아예 비어있을 때만 안전 표기)
        if not merged.get("parking") or str(merged.get("parking")).strip() in ["-", "0대", "총 0대", "없음"]:
            merged["parking"] = "공부상 미기재 (주차불가)"
        if not merged.get("approval_date") or str(merged.get("approval_date")).strip() in ["-", "미상"]:
            merged["approval_date"] = "공부상 미기재"
        if "premium_fee" not in merged:
            merged["premium_fee"] = ""
        return merged

    # 1. 소재지: 건축물대장·토지이용계획원의 지번주소 최우선! (도로명주소는 지번주소를 절대 덮어쓰지 못함)
    raw_doc_jibun = str(doc_data.get("jibun_address") or "").strip()
    raw_doc_loc = raw_doc_jibun or str(doc_data.get("location") or "").strip()
    clean_doc_loc = _sanitize_location_str(raw_doc_loc)
    crawl_loc = str(merged.get("location") or "").strip()

    doc_dong_only = format_location_dong_only(clean_doc_loc)
    crawl_dong_only = format_location_dong_only(crawl_loc)

    if doc_dong_only:
        # 대장/토지이용계획원에 정상 지번주소가 있는 경우 우선 반영
        doc_has_num = _addr_has_lot_or_road_number(clean_doc_loc)
        crawl_has_num = _addr_has_lot_or_road_number(crawl_loc) and _has_jibun_dong(crawl_loc)
        if doc_has_num and _has_jibun_dong(clean_doc_loc):
            if "(" not in clean_doc_loc and "(" in crawl_loc:
                m_paren = re.search(r"(\([^()]{2,50}\))\s*$", crawl_loc)
                if m_paren and re.search(r"[가-힣]", m_paren.group(1)):
                    clean_doc_loc = f"{clean_doc_loc} {m_paren.group(1)}"
            merged["location"] = clean_doc_loc
        elif not crawl_has_num:
            merged["location"] = doc_dong_only
        else:
            doc_dong = re.search(r"([가-힣0-9]+(?:동\d*가|동|리|가))", doc_dong_only)
            if doc_dong and doc_dong.group(1) in crawl_loc:
                merged["location"] = crawl_loc
            else:
                merged["location"] = doc_dong_only
    elif crawl_dong_only:
        # 대장 OCR이 도로명주소만 잡았거나 깨졌을 때는 네이버 지번주소를 절대 덮어쓰지 않고 보존!
        merged["location"] = crawl_loc

    # 2. 면적(전용/공급/계약): 매물번호(네이버) 최우선! 매물번호에 없을 때만 건축물대장 보완
    if not str(merged.get("area_exclusive") or "").strip() and doc_data.get("area_exclusive"):
        merged["area_exclusive"] = doc_data["area_exclusive"]
    if not str(merged.get("area_supply") or "").strip():
        if doc_data.get("area_supply"):
            merged["area_supply"] = doc_data["area_supply"]
        elif merged.get("area_exclusive"):
            merged["area_supply"] = merged["area_exclusive"]
    if not str(merged.get("area_contract") or "").strip():
        if doc_data.get("area_contract"):
            merged["area_contract"] = doc_data["area_contract"]
        elif merged.get("area_supply"):
            merged["area_contract"] = merged["area_supply"]
    if doc_data.get("area_land") and not str(merged.get("area_land") or "").strip():
        merged["area_land"] = doc_data["area_land"]
    if doc_data.get("area_total") and not str(merged.get("area_total") or "").strip():
        merged["area_total"] = doc_data["area_total"]

    # 3. 층수: 표제부 총층('총 36층')이 네이버 해당층('25층 / 36층')을 망가뜨리지 않도록 정밀 결합
    # (토지대장 등의 '- / -', '-' 플레이스홀더는 크롤링 층수를 절대 덮어쓰지 않음)
    if doc_data.get("floor_info"):
        d_fl = str(doc_data["floor_info"]).strip()
        if d_fl and d_fl not in ["-", "- / -", "-/-", "미상", "확인불가"]:
            c_fl = str(merged.get("floor_info") or "").strip()
            if "/" in d_fl:
                merged["floor_info"] = d_fl
            elif d_fl.startswith("총 ") and c_fl and "/" in c_fl:
                curr_fl = c_fl.split("/")[0].strip()
                max_fl_m = re.search(r"(\d+층)", d_fl)
                tot_fl = max_fl_m.group(1) if max_fl_m else c_fl.split("/")[-1].strip()
                merged["floor_info"] = f"{curr_fl} / {tot_fl}"
            elif c_fl and "/" in c_fl:
                tot_fl = c_fl.split("/")[-1].strip()
                merged["floor_info"] = f"{d_fl} / {tot_fl}"
            else:
                merged["floor_info"] = d_fl

    # 4. 건축물 용도: 매물번호(네이버) 최우선, 없을 때만 건축물대장 보완
    crawl_use = str(merged.get("building_use") or "").strip()
    clean_doc_use = _sanitize_building_use(doc_data.get("building_use", ""))
    if not crawl_use or crawl_use in ["-", "미상", "공부상 미기재", "일반상가", "상가"]:
        if clean_doc_use:
            merged["building_use"] = clean_doc_use

    # 5. 용도지역 / 용도지구: 첨부하는 토지이용계획원(공적서류) 최우선, 없으면 매물번호 기준 유지
    doc_z_reg = str(doc_data.get("zone_region") or "").strip()
    doc_z_dist = str(doc_data.get("zone_district") or "").strip()
    if doc_z_reg and doc_z_reg not in ["-", "미상", "해당사항 없음"]:
        merged["zone_region"] = doc_z_reg
    if doc_z_dist and doc_z_dist not in ["-", "미상"]:
        merged["zone_district"] = doc_z_dist

    # 6. 주구조: 건축물대장 최우선, 없으면 매물번호 기준 유지
    clean_doc_struct = _sanitize_structure(doc_data.get("structure", ""))
    if clean_doc_struct:
        merged["structure"] = clean_doc_struct

    # 7. 사용승인일: 건축물대장 최우선, 없으면 매물번호 기준 유지
    doc_app = str(doc_data.get("approval_date") or "").strip()
    if doc_app and doc_app not in ["-", "미상", "확인불가", "공부상 미기재"] and _is_valid_approval_date(doc_app):
        merged["approval_date"] = doc_app

    # 8. 해당면적 세대수: 매물번호(네이버) 최우선, 없을 때만 대장 보완
    crawl_hh = str(merged.get("households") or "").strip()
    if not crawl_hh or crawl_hh in ["-", "미상", "확인불가", "공부상 미기재"]:
        if doc_data.get("households"):
            merged["households"] = str(doc_data["households"]).strip()

    # 9. 총주차대수: 건축물대장 최우선! (공부상 0대인 경우에도 건축물대장 기준으로 '총 0대' 반영, 토지대장 '-' 노이즈만 차단)
    p_val = str(doc_data.get("parking") or "").strip()
    p_from_reg = bool(doc_data.get("parking_from_register"))
    p_num_m = re.search(r"(\d[\d,]*)\s*대", p_val)
    p_cnt = int(p_num_m.group(1).replace(",", "")) if p_num_m else -1
    has_valid_doc_pk = bool(
        p_val
        and "대" in p_val
        and (p_cnt > 0 or (p_cnt == 0 and p_from_reg))
        and not re.match(r"^\d+\.\d+$", p_val)
    )
    if has_valid_doc_pk:
        merged["parking"] = p_val
        if p_from_reg:
            merged["parking_from_register"] = True
    else:
        crawl_pk = str(merged.get("parking") or "").strip()
        crawl_pk_m = re.search(r"(\d[\d,]*)\s*대", crawl_pk)
        crawl_pk_cnt = int(crawl_pk_m.group(1).replace(",", "")) if crawl_pk_m else -1
        has_valid_crawl_pk = bool(
            crawl_pk
            and crawl_pk not in ["-", "0대", "총 0대", "없음", "공부상 미기재", "공부상 미기재 (주차불가)"]
            and crawl_pk_cnt != 0
            and not re.match(r"^\d+\.\d+$", crawl_pk)
        )
        if not has_valid_crawl_pk:
            merged["parking"] = "공부상 미기재 (주차불가)"

    # 승강기 정보 (대장 기준 보완)
    if doc_data.get("elevator") and not merged.get("elevator"):
        merged["elevator"] = doc_data["elevator"]

    # 사용승인일 미기재 안전 보정
    if not merged.get("approval_date") or str(merged.get("approval_date")).strip() in ["-", "미상"]:
        merged["approval_date"] = "공부상 미기재"

    # 거래가격·거래형태·현관구조·관리비·권리금은 매물번호(네이버) 원본 보존 (권리금은 없으면 공란 '')
    if crawled_data:
        if crawled_data.get("price_text"):
            merged["price_text"] = crawled_data["price_text"]
        if crawled_data.get("thumb_price_text"):
            merged["thumb_price_text"] = crawled_data["thumb_price_text"]
        if crawled_data.get("trade_type"):
            merged["trade_type"] = crawled_data["trade_type"]
        if crawled_data.get("entrance_type"):
            merged["entrance_type"] = crawled_data["entrance_type"]
        if crawled_data.get("maintenance_fee"):
            merged["maintenance_fee"] = crawled_data["maintenance_fee"]
        if crawled_data.get("maintenance_detail"):
            merged["maintenance_detail"] = crawled_data["maintenance_detail"]
        merged["premium_fee"] = str(crawled_data.get("premium_fee") or "").strip()
    elif "premium_fee" not in merged:
        merged["premium_fee"] = ""

    # 동/호수 및 메인 타이틀 정밀 보정
    if doc_data.get("dong_name"):
        merged["dong_name"] = doc_data["dong_name"]
    if doc_data.get("ho_name"):
        merged["ho_name"] = doc_data["ho_name"]
        if doc_data.get("dong_name"):
            merged["sub_title"] = f"{doc_data['dong_name']} {doc_data['ho_name']}"
    if doc_data.get("main_title") and not merged.get("main_title"):
        merged["main_title"] = doc_data["main_title"]

    # 썸네일 spec lines 갱신
    if merged.get("floor_info"):
        merged["spec_line1"] = merged["floor_info"]
    if merged.get("area_exclusive"):
        s_area = merged.get("area_supply", merged["area_exclusive"])
        merged["spec_line2"] = f"공급 {s_area}㎡ / 전용 {merged['area_exclusive']}㎡"
    if merged.get("room_bath"):
        merged["spec_line3"] = merged["room_bath"]
    if merged.get("move_in_date"):
        merged["spec_line4"] = merged["move_in_date"]
    if merged.get("direction"):
        merged["spec_line5"] = merged["direction"]

    return merged


def parse_general_building_register(text: str) -> Dict[str, Any]:
    """
    일반건축물대장 (단독주택 / 상가주택 / 꼬마빌딩 등) 파서
    """
    title_res = parse_building_register_title(text)
    # 일반건축물은 연면적이 공급/전용면적이 됨
    if "area_total" in title_res:
        title_res["area_exclusive"] = title_res["area_total"]
        title_res["area_supply"] = title_res["area_total"]
    else:
        area_m = re.search(r"(?:전용면적|전용\s*면적|바닥면적|건축면적|면적)\s*[:|]?\s*([\d,.]+)", text)
        if area_m:
            m_val = area_m.group(1).replace(",", "").strip()
            title_res["area_exclusive"] = m_val
            title_res["area_supply"] = m_val
    return title_res


def parse_land_register(text: str) -> Dict[str, Any]:
    """
    토지대장 / 임야대장 텍스트에서 데이터 추출
    """
    res = {}
    
    loc_match = re.search(r"(?:소재지|소\s*재\s*지|대지위치|신청지)\s*[:|]?\s*([^|\n\r]+?)" + NEXT_KW, text)
    jibun_match = re.search(r"(?:지번|지\s*번)\s*[:|]?\s*([^|\n\r]+?)" + NEXT_KW, text)
    
    loc_val = clean_val(loc_match.group(1)) if loc_match else ""
    jibun_val = clean_val(jibun_match.group(1)) if jibun_match else ""
    
    if loc_val and jibun_val and jibun_val not in loc_val:
        res["location"] = f"{loc_val} {jibun_val}".strip()
    elif loc_val:
        res["location"] = loc_val

    jimok_match = re.search(r"(?:지목|지\s*목)\s*[:|]?\s*([가-힣]+)", text)
    jimok = jimok_match.group(1).strip() if jimok_match else "대"
    res["jimok"] = jimok
    res["land_use"] = f"지목: {jimok}"
    res["building_use"] = f"토지 (지목: {jimok})"
    res["feature_text"] = f"지목 '{jimok}' 특급 추천 토지"

    area_match = re.search(r"(?:면적|면\s*적)\s*\(?㎡?\)?\s*[:|]?\s*([\d,.]+)", text)
    if area_match:
        m2_str = area_match.group(1).replace(",", "").strip()
        res["land_area"] = m2_str
        res["area_supply"] = m2_str
        res["area_exclusive"] = m2_str
        res["sub_title"] = f"토지 면적 {m2_str}㎡"

    jiga_match = re.search(r"(?:개별공시지가|공시지가)\s*[:|]?\s*([\d,]+)\s*원?", text)
    if jiga_match:
        res["official_price"] = f"{jiga_match.group(1)}원/㎡"

    res["floor_info"] = "- / -"
    res["room_bath"] = "- / -"
    res["entrance_type"] = "-"
    res["heating"] = "-"
    res["parking"] = "-"
    res["households"] = "-"
    # 토지대장은 건축물 사용승인일(16번)이 없으므로 approval_date는 설정하지 않음 (건축물대장 값 덮어쓰기 방지)

    return res


def parse_land_use_plan(text: str) -> Dict[str, Any]:
    """
    토지이용계획확인원(토지e음, 일사편리, 정부24) 텍스트에서 14번 점검항목인
    - 용도지역 (zone_region: 일반상업지역, 준주거지역 등)
    - 용도지구/구역 (zone_district: 방화지구, 지구단위계획구역, 가로구역최고높이제한지역 등)
    을 확인도면 범례·2페이지 이후 행위제한 안내와 완벽히 격리하여 정확히 추출합니다.
    """
    res = {}

    loc_match = re.search(r"(?:소재지|소\s*재\s*지|신청지|대지위치)\s*[:|]?\s*([^|\n\r]+?)" + NEXT_KW, text)
    loc_val = _sanitize_location_str(clean_val(loc_match.group(1))) if loc_match else ""
    if not loc_val or _is_road_address(loc_val):
        fb_jibun, _ = _extract_korean_addresses_fallback(text)
        fb_jibun = _sanitize_location_str(fb_jibun)
        if fb_jibun and _has_jibun_dong(fb_jibun):
            loc_val = fb_jibun
    if loc_val:
        res["location"] = loc_val
        if _has_jibun_dong(loc_val):
            res["jibun_address"] = loc_val

    jimok_match = re.search(r"(?:지목)\s*[:|]?\s*([가-힣]+)", text)
    if jimok_match:
        res["jimok"] = jimok_match.group(1).strip()
        res["building_use"] = f"토지 (지목: {res['jimok']})"

    area_match = re.search(r"(?:면적)\s*[:|]?\s*([\d,.]+)\s*㎡?", text)
    if area_match:
        m2_str = area_match.group(1).replace(",", "").strip()
        res["land_area"] = m2_str
        res["area_supply"] = m2_str
        res["area_exclusive"] = m2_str

    # 핵심 수정: '지역·지구 등 지정여부' 구간만 정밀 절단 (확인도면 범례 / 행위제한 / 2페이지 이후 원천 차단!)
    designation_section = _extract_land_use_designation_section(text)

    # 절대로 전체 문서(text)를 2번째 인자로 넘기지 않음! 지정여부 구간만 분석!
    reg_val, dist_val = separate_region_and_district(designation_section, "")
    if reg_val:
        res["zone_region"] = reg_val
        res["feature_text"] = f"{reg_val} 추천 매물"
    if dist_val:
        res["zone_district"] = dist_val

    # 토지이용계획확인원에는 건축물 사용승인일(16번)이 없으므로 approval_date는 절대 생성하지 않음!
    return res


def merge_building_and_land_documents(
    building_data: Optional[Dict[str, Any]] = None,
    land_use_data: Optional[Dict[str, Any]] = None,
    land_reg_data: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    건축물대장(표제부/전유부/일반건축물대장)과 토지이용계획확인원, 토지대장을 공적장부 원칙에 맞춰 지능형 병합합니다.

    [핵심 공적장부 원칙]
    1. 사용승인일 (준공일: 16번 항목): 건축물대장 데이터 100% 최우선 보존 (토지 서류는 절대 침범 불가)
    2. 용도지역 및 용도지구 (14번 항목): 토지이용계획확인원 데이터 최우선 반영 (건축물대장은 2순위 보조)
    3. 건축물 주용도 (13번): 건축물대장 주용도 100% 최우선 (토지대장의 '토지'는 침범 불가)
    4. 전용면적/계약면적 (02번): 건축물대장 100% 최우선 (토지대장의 필지면적은 land_area로만 보관)
    5. 주구조(15번), 층수(03번), 주차(11번), 승강기: 건축물대장 100% 최우선
    6. 공시지가, 지목, 토지면적: 토지대장 / 토지이용계획원 반영
    """
    merged = dict(building_data or {})

    # 1. 토지이용계획원 데이터 반영 (14번 용도지역 및 용도지구 최우선 권한)
    if land_use_data:
        if land_use_data.get("zone_region"):
            merged["zone_region"] = land_use_data["zone_region"]
        if land_use_data.get("zone_district"):
            merged["zone_district"] = land_use_data["zone_district"]
        if land_use_data.get("jimok") and not merged.get("jimok"):
            merged["jimok"] = land_use_data["jimok"]
        if land_use_data.get("land_area") and not merged.get("land_area"):
            merged["land_area"] = land_use_data["land_area"]

        # 소재지가 건축물대장에 없거나 도로명주소만 잡힌 경우 토지이용계획원의 지번주소로 우선 보강
        lu_loc = land_use_data.get("jibun_address") or land_use_data.get("location") or ""
        if lu_loc and (not merged.get("location") or (_is_road_address(merged.get("location", "")) and _has_jibun_dong(lu_loc))):
            merged["location"] = lu_loc
            if _has_jibun_dong(lu_loc):
                merged["jibun_address"] = lu_loc

        # 건축물 면적이 둘 다 전혀 없는 순수 토지인 경우만 토지면적을 보조로 사용
        if not merged.get("area_supply") and not merged.get("area_exclusive"):
            if land_use_data.get("land_area"):
                merged["area_supply"] = land_use_data["land_area"]
                merged["area_exclusive"] = land_use_data["land_area"]
            elif land_use_data.get("area_supply"):
                merged["area_supply"] = land_use_data["area_supply"]
                merged["area_exclusive"] = land_use_data["area_supply"]

    # 2. 토지대장 데이터 보강 (공시지가, 지목, 토지면적)
    if land_reg_data:
        if land_reg_data.get("official_price"):
            merged["official_price"] = land_reg_data["official_price"]
        if land_reg_data.get("jimok"):
            merged["jimok"] = land_reg_data["jimok"]
        if land_reg_data.get("land_area"):
            merged["land_area"] = land_reg_data["land_area"]
        if not merged.get("location") and land_reg_data.get("location"):
            merged["location"] = land_reg_data["location"]

        # 건축물 면적이 둘 다 전혀 없는 순수 토지인 경우만 토지면적 사용
        if not merged.get("area_supply") and not merged.get("area_exclusive"):
            if land_reg_data.get("land_area"):
                merged["area_supply"] = land_reg_data["land_area"]
                merged["area_exclusive"] = land_reg_data["land_area"]
            elif land_reg_data.get("area_supply"):
                merged["area_supply"] = land_reg_data["area_supply"]
                merged["area_exclusive"] = land_reg_data["area_exclusive"]

    # 3. 건축물대장 데이터 절대 보존 및 복원
    if building_data:
        # 사용승인일 (16번 항목) 절대 보존: 건축물대장에 유효한 날짜가 있으면 100% 유지
        if building_data.get("approval_date") and str(building_data["approval_date"]).strip() != "-":
            merged["approval_date"] = building_data["approval_date"]

        # 건축물 주용도 (13번 항목) 보호: 토지 서류의 '토지 (지목: 대)'가 절대 덮어쓰지 못하도록 차단
        if building_data.get("building_use") and not str(building_data["building_use"]).startswith("토지"):
            merged["building_use"] = building_data["building_use"]

        # 전용면적 / 공급면적 보호: 토지면적이 덮어쓰지 못하도록 보존
        if building_data.get("area_exclusive"):
            merged["area_exclusive"] = building_data["area_exclusive"]
            # 만약 area_supply가 토지면적으로 오염되었거나 없으면 building_data 것으로 복원
            l_area = (land_reg_data or {}).get("land_area") or (land_use_data or {}).get("land_area")
            if not merged.get("area_supply") or (l_area and merged.get("area_supply") == l_area):
                merged["area_supply"] = building_data.get("area_supply", building_data["area_exclusive"])
        elif building_data.get("area_supply"):
            merged["area_supply"] = building_data["area_supply"]
            if not merged.get("area_exclusive"):
                merged["area_exclusive"] = building_data["area_supply"]

        # 층수, 주차, 주구조, 승강기 절대 보존
        if building_data.get("floor_info") and building_data["floor_info"] != "- / -":
            merged["floor_info"] = building_data["floor_info"]
        if building_data.get("parking") and building_data["parking"] != "-":
            merged["parking"] = building_data["parking"]
            if building_data.get("parking_from_register"):
                merged["parking_from_register"] = True
        if building_data.get("structure"):
            merged["structure"] = building_data["structure"]
        if building_data.get("elevator"):
            merged["elevator"] = building_data["elevator"]

    # 상가/비주거용 건물인 경우 '방' 정보 정제
    b_use_str = str(merged.get("building_use", ""))
    if any(k in b_use_str for k in ["근린생활", "상가", "점포", "판매", "업무", "사무실"]):
        if merged.get("room_bath") and "방" in merged["room_bath"]:
            merged["room_bath"] = "해당사항 없음 (상가)"
        if not merged.get("restroom"):
            merged["restroom"] = "내부 남녀구분 화장실 완비"

    return merged


def parse_single_or_multi_document(pages_text: List[str]) -> Tuple[str, Dict[str, Any], str]:
    """
    다중 페이지 또는 복합 서류를 분석하여 표제부, 전유부, 일반건축물, 토지이용계획원, 토지대장이 혼합된 경우 자동 병합합니다.
    """
    full_text = "\n".join(pages_text).strip()
    if not full_text:
        return "보안/DRM 문서 (텍스트 미감지)", {}, ""
    doc_type = identify_document_type(full_text)
    text_condensed = full_text.replace(" ", "")

    # 복합 감지: 건축물대장과 (토지이용계획 또는 토지대장)이 단일 서류 또는 복수 페이지에 함께 있는 경우
    has_building = any(k in text_condensed for k in ["건축물대장", "표제부", "총괄표제부", "전유부", "전유부분", "사용승인일", "준공일", "주구조", "허가일"])
    has_land_use = any(k in text_condensed for k in ["토지이용계획", "국토의계획및이용", "토지이용계획확인서", "토지이용계획열람"])
    has_land_reg = any(k in text_condensed for k in ["토지대장", "임야대장"]) or ("개별공시지가" in text_condensed and not has_building)

    if has_building and (has_land_use or has_land_reg):
        # 다중 페이지가 있으면 페이지별로 서류를 안전하게 분리 파싱
        bldg_pages = []
        land_use_pages = []
        land_reg_pages = []
        for p in pages_text:
            p_cond = p.replace(" ", "")
            is_lu = any(k in p_cond for k in ["토지이용계획", "국토의계획및이용", "토지이용계획확인서", "토지이용계획열람"])
            is_lr = any(k in p_cond for k in ["토지대장", "임야대장"]) or ("개별공시지가" in p_cond and not any(k in p_cond for k in ["건축물대장", "표제부", "전유부"]))
            if is_lu:
                land_use_pages.append(p)
            elif is_lr:
                land_reg_pages.append(p)
            else:
                bldg_pages.append(p)

        b_text = "\n".join(bldg_pages) if bldg_pages else full_text
        b_cond = b_text.replace(" ", "")

        # 건물 데이터 파싱
        if "전유" in b_cond and ("표제부" in b_cond or "총괄" in b_cond):
            t_data = parse_building_register_title(b_text)
            e_data = parse_building_register_exclusive(b_text)
            b_data = merge_building_registers(t_data, e_data)
        elif "전유" in b_cond:
            b_data = parse_building_register_exclusive(b_text)
        elif "표제부" in b_cond:
            b_data = parse_building_register_title(b_text)
        else:
            b_data = parse_general_building_register(b_text)

        l_data = parse_land_use_plan("\n".join(land_use_pages)) if (has_land_use and land_use_pages) else (parse_land_use_plan(full_text) if has_land_use else None)
        lr_data = parse_land_register("\n".join(land_reg_pages)) if (has_land_reg and land_reg_pages) else (parse_land_register(full_text) if has_land_reg else None)
        merged = merge_building_and_land_documents(b_data, land_use_data=l_data, land_reg_data=lr_data)

        if has_land_use and has_land_reg:
            lbl = "건축물대장 + 토지이용계획원 + 토지대장 융합 분석 완료"
        elif has_land_use:
            lbl = "건축물대장 + 토지이용계획확인원 융합 분석 완료"
        else:
            lbl = "건축물대장 + 토지대장 융합 분석 완료"
        return lbl, merged, full_text

    # 1. 표제부 + 전유부 복합 서류인 경우
    if "표제부+전유부" in doc_type or ("표제부" in full_text and "전유부분" in full_text):
        title_texts = []
        exclusive_texts = []
        for p in pages_text:
            p_cond = p.replace(" ", "")
            if "전유부" in p_cond or "전유부분" in p_cond:
                exclusive_texts.append(p)
            elif "표제부" in p_cond or "총괄표제부" in p_cond:
                title_texts.append(p)
            else:
                title_texts.append(p)

        t_data = parse_building_register_title("\n".join(title_texts) if title_texts else full_text)
        e_data = parse_building_register_exclusive("\n".join(exclusive_texts) if exclusive_texts else full_text)
        merged = merge_building_registers(t_data, e_data)
        return "집합건축물대장 (표제부 + 전유부 통합완료)", merged, full_text

    # 2. 표제부 단독
    elif "표제부" in doc_type:
        t_data = parse_building_register_title(full_text)
        e_data = parse_building_register_exclusive(full_text)
        if e_data.get("area_exclusive"):
            parsed = merge_building_registers(t_data, e_data)
        else:
            parsed = t_data
        return doc_type, parsed, full_text

    # 3. 전유부 단독
    elif "전유부" in doc_type:
        t_data = parse_building_register_title(full_text)
        e_data = parse_building_register_exclusive(full_text)
        parsed = merge_building_registers(t_data, e_data)
        return doc_type, parsed, full_text

    # 4. 토지대장
    elif "토지대장" in doc_type:
        parsed = parse_land_register(full_text)
        return doc_type, parsed, full_text

    # 5. 토지이용계획원
    elif "토지이용계획" in doc_type:
        parsed = parse_land_use_plan(full_text)
        return doc_type, parsed, full_text

    # 6. 일반건축물대장 / 기타
    else:
        parsed = parse_general_building_register(full_text)
        return doc_type, parsed, full_text


def parse_official_document(file_or_bytes, filename: str = "") -> Tuple[str, Dict[str, Any], str]:
    """
    공적 서류를 종합 분석하여 (서류유형, 추출된 딕셔너리, 원본텍스트요약)을 반환합니다.
    """
    pages_text = extract_pages_text_from_pdf(file_or_bytes)
    doc_type, parsed, full_text = parse_single_or_multi_document(pages_text)
    
    # 본문 텍스트에서 식별이 모호했지만 파일명에 단서가 있는 경우 지능형 보강
    if filename:
        fn_clean = filename.replace(" ", "")
        if "표제부" in fn_clean and "전유" in fn_clean:
            doc_type = "집합건축물대장 (표제부+전유부 복합)"
        elif ("표제부" in fn_clean or "총괄" in fn_clean) and "전유부" not in doc_type:
            doc_type = "집합건축물대장 (표제부)"
            if full_text and not parsed:
                parsed = parse_building_register_title(full_text)
        elif ("전유부" in fn_clean or "전유" in fn_clean) and "표제부" not in doc_type:
            doc_type = "집합건축물대장 (전유부)"
            if full_text and not parsed:
                parsed = parse_building_register_exclusive(full_text)
        elif "토지이용계획" in fn_clean and "토지이용계획" not in doc_type:
            doc_type = "토지이용계획확인원"
            if full_text:
                parsed = parse_land_use_plan(full_text)
        elif ("토지대장" in fn_clean or "임야대장" in fn_clean) and "토지대장" not in doc_type:
            doc_type = "토지대장"
            if full_text:
                parsed = parse_land_register(full_text)

    return doc_type, parsed, full_text


def parse_raw_script_document(raw_text: str) -> Tuple[str, Dict[str, Any]]:
    """
    [핵심 스크립트 대장 파서]
    정부24, 세움터, 일사편리 등에서 마우스로 복사한 대장 텍스트(스크립트)를 단일 입력받아
    표제부/전유부/일반건축물/토지이용계획/토지대장 여부를 지능형으로 자동 감지하여 100% 통합 분석합니다.
    """
    if not raw_text or not raw_text.strip():
        return "빈 텍스트", {}

    text = raw_text.strip()
    text_condensed = text.replace(" ", "")

    has_building = any(k in text_condensed for k in ["건축물대장", "표제부", "총괄표제부", "전유부", "전유부분", "사용승인일", "준공일", "주구조", "허가일"])
    has_land_use = any(k in text_condensed for k in ["토지이용계획", "국토의계획및이용", "토지이용계획확인서", "토지이용계획열람"])
    has_land_reg = any(k in text_condensed for k in ["토지대장", "임야대장"]) or ("개별공시지가" in text_condensed and "공시지가" in text_condensed)

    # 0. 건축물대장 + (토지이용계획 or 토지대장) 스크립트 복합 붙여넣기 (융합 분석)
    if has_building and (has_land_use or has_land_reg):
        has_title_kw = any(k in text_condensed for k in ["표제부", "총괄표제부", "주차장", "대지위치", "허가일", "사용승인일"])
        has_excl_kw = any(k in text_condensed for k in ["전유부", "전유부분", "공용부분", "호명칭", "전유면적"])
        
        if has_title_kw and has_excl_kw:
            t_data = parse_building_register_title(text)
            e_data = parse_building_register_exclusive(text)
            b_data = merge_building_registers(t_data, e_data)
        elif has_excl_kw:
            b_data = parse_building_register_exclusive(text)
        elif has_title_kw:
            b_data = parse_building_register_title(text)
        else:
            b_data = parse_general_building_register(text)

        l_data = parse_land_use_plan(text) if has_land_use else None
        lr_data = parse_land_register(text) if has_land_reg else None
        merged = merge_building_and_land_documents(b_data, land_use_data=l_data, land_reg_data=lr_data)

        if has_land_use and has_land_reg:
            lbl = "건축물대장 + 토지이용계획원 + 토지대장 스크립트 융합 분석 완료"
        elif has_land_use:
            lbl = "건축물대장 + 토지이용계획원 스크립트 융합 분석 완료"
        else:
            lbl = "건축물대장 + 토지대장 스크립트 융합 분석 완료"
        return lbl, merged

    # 1. 토지이용계획과 토지대장 동시 복합 (건물 없음)
    if has_land_use and has_land_reg and not has_building:
        l_data = parse_land_use_plan(text)
        lr_data = parse_land_register(text)
        merged = dict(lr_data)
        if l_data.get("zone_region"): merged["zone_region"] = l_data["zone_region"]
        if l_data.get("zone_district"): merged["zone_district"] = l_data["zone_district"]
        return "토지이용계획원 + 토지대장 스크립트 융합 분석 완료", merged

    # 2. 토지이용계획 단독 스크립트 우선 판정 (주소 키워드로 인한 집합건축물 오인식 원천 방지)
    if has_land_use and not has_building:
        p_data = parse_land_use_plan(text)
        return "토지이용계획확인원 스크립트", p_data

    # 3. 토지대장 단독 스크립트 우선 판정
    if ("토지대장" in text_condensed or "임야대장" in text_condensed) and not has_building:
        l_data = parse_land_register(text)
        return "토지대장 스크립트", l_data

    # 4. 집합건축물대장 (표제부와 전유부 동시 포함 또는 둘 다의 특성이 있는 경우)
    has_title_kw = any(k in text_condensed for k in ["표제부", "총괄표제부", "주차장", "세대수", "총세대수", "대지위치", "허가일", "사용승인일"])
    has_excl_kw = any(k in text_condensed for k in ["전유부", "전유부분", "공용부분", "호명칭", "전유면적", "호실", "제2501호", "호수"])

    # 만약 전유부 면적 패턴(숫자.숫자 ㎡)이나 호명칭이 있으면서 사용승인일/주차도 있으면 복합 서류
    if (has_title_kw and has_excl_kw) or ("표제부" in text_condensed and "전유" in text_condensed):
        t_data = parse_building_register_title(text)
        e_data = parse_building_register_exclusive(text)
        merged = merge_building_registers(t_data, e_data)
        return "집합건축물대장 (표제부+전유부 스크립트 통합 분석)", merged

    # 5. 전유부 단독 스크립트
    elif "전유" in text_condensed or "전유부분" in text_condensed or "공용부분" in text_condensed:
        e_data = parse_building_register_exclusive(text)
        t_data = parse_building_register_title(text)
        merged = merge_building_registers(t_data, e_data)
        return "집합건축물대장 (전유부 스크립트)", merged

    # 6. 토지대장 (단독 fallback)
    elif "토지대장" in text_condensed or "임야대장" in text_condensed or "개별공시지가" in text_condensed:
        l_data = parse_land_register(text)
        return "토지대장 스크립트", l_data

    # 7. 토지이용계획 (단독 fallback)
    elif any(k in text_condensed for k in ["토지이용계획", "국토의계획및이용", "토지이용계획확인서", "토지이용계획열람"]):
        p_data = parse_land_use_plan(text)
        return "토지이용계획확인원 스크립트", p_data

    # 8. 일반건축물대장 또는 표제부
    else:
        t_data = parse_building_register_title(text)
        e_data = parse_building_register_exclusive(text)
        
        # 전유면적이 잡혔다면 병합
        if e_data.get("area_exclusive") or e_data.get("current_floor"):
            merged = merge_building_registers(t_data, e_data)
            return "건축물대장 스크립트 (통합)", merged
        elif t_data.get("area_total") or t_data.get("location"):
            g_data = parse_general_building_register(text)
            return "일반건축물대장 스크립트", g_data
        else:
            merged = merge_building_registers(t_data, e_data)
            return "건축물대장 스크립트", merged


def _shorten_recommended_biz(raw: str) -> str:
    """추천 업종 긴 설명을 썸네일 1줄에 깔끔하게 들어가는 짧은 업종명으로 정제합니다."""
    s = re.sub(r"\([^)]*\)", "", str(raw or "")).strip()
    s = re.split(r"(?:또는|및|/|—|-|\||:)", s)[0].strip()
    s = re.sub(r"\s*(?:전문점|매장|창업|적합|추천)$", "", s).strip()
    if len(s) > 12:
        words = s.split()
        if len(words) >= 2:
            s = " ".join(words[:2])
        if len(s) > 12:
            s = s[:12].strip()
    return s


def parse_commercial_proposal_text(raw_text: str) -> Dict[str, Any]:
    """
    '상가 입지·상권 통합 브리핑' 등 고객제안서 PDF 텍스트를 분석하여
    상가 썸네일(임차/매매) 문구 및 보조 스펙을 자동 생성합니다. (사진은 제외)
    """
    if not raw_text or not raw_text.strip():
        return {}

    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.split("\n") if ln.strip()]
    joined = "\n".join(lines)
    out: Dict[str, Any] = {}

    # 1. 소재지 & 동명 추출 (지번주소 우선)
    loc_m = re.search(
        r"((?:서울특별시|부산광역시|대구광역시|인천광역시|광주광역시|대전광역시|울산광역시|세종특별자치시|"
        r"경기도|강원특별자치도|강원도|충청북도|충청남도|전북특별자치도|전라북도|전라남도|경상북도|경상남도|제주특별자치도)\s+"
        r"[가-힣]+(?:구|군|시)\s+[가-힣0-9]+(?:동\d*가|동|읍|면|가|리)(?:\s+\d+(?:-\d+)?)?)",
        joined,
    )
    dong_name = ""
    if loc_m:
        full_loc = loc_m.group(1).strip()
        out["location"] = format_location_dong_only(full_loc) or full_loc
        dm = re.search(r"([가-힣0-9]+(?:동\d*가|동|읍|면|가|리))", out["location"])
        if dm:
            dong_name = dm.group(1)

    # 2. 거래유형 및 금액 (임대 조건 보증금/월세 vs 매매 조건)
    is_sale = False
    price_compact = ""
    price_full = ""
    rent_m = re.search(
        r"(?:임대\s*조건[^\n]*?[\n:\s]+)?([\d,]+억(?:\s*[\d,]+만)?원?|[\d,]+만원?)\s*/\s*([\d,]+만원?)",
        joined,
    )
    sale_m = re.search(r"매매\s*(?:조건|가격|가)[^\n]*?[\n:\s]+([\d,]+억(?:\s*[\d,]+만)?원?|[\d,]+만원?)", joined)
    if sale_m and not re.search(r"임대\s*조건|보증금\s*/\s*월세", joined):
        is_sale = True
        p_raw = sale_m.group(1).strip()
        price_full = p_raw
        price_compact = f"매매 {p_raw.replace('만원', '만').replace('원', '')}"
    elif rent_m:
        dep_raw = rent_m.group(1).strip()
        mon_raw = rent_m.group(2).strip()
        dep_s = dep_raw.replace("만원", "만").replace("원", "").strip()
        mon_s = mon_raw.replace("만원", "만").replace("원", "").strip()
        price_compact = f"보증금 {dep_s} / 월세 {mon_s}"
        dep_f = dep_raw if "원" in dep_raw else (f"{dep_raw}원" if "만" in dep_raw else f"{dep_raw}만원")
        mon_f = mon_raw if "원" in mon_raw else (f"{mon_raw}원" if "만" in mon_raw else f"{mon_raw}만원")
        price_full = f"보증금 {dep_f} / 월세 {mon_f}"

    out["is_sale"] = is_sale
    if price_full:
        out["price_text"] = price_full
        out["trade_type"] = "매매" if is_sale else "월세"

    # 3. 전용/계약면적 & 층수
    exc_m2 = ""
    con_m2 = ""
    area_pair = re.search(r"전용\s*([\d,.]+)\s*㎡\s*[/·]\s*계약\s*([\d,.]+)\s*㎡", joined)
    if area_pair:
        exc_m2 = area_pair.group(1).replace(",", "")
        con_m2 = area_pair.group(2).replace(",", "")
    else:
        exc_only = re.search(r"전용면적[^\d]*([\d,.]+)\s*㎡", joined) or re.search(r"전용\s*([\d,.]+)\s*㎡", joined)
        if exc_only:
            exc_m2 = exc_only.group(1).replace(",", "")
        con_only = re.search(r"계약\s*([\d,.]+)\s*㎡", joined)
        if con_only:
            con_m2 = con_only.group(1).replace(",", "")

    py_str = ""
    if exc_m2:
        out["area_exclusive"] = exc_m2
        out["area_contract"] = con_m2 or exc_m2
        try:
            exc_f = float(exc_m2)
            exc_disp = f"{int(exc_f)}" if exc_f.is_integer() else f"{exc_f:.2f}".rstrip("0").rstrip(".")
            py_str = f"전용 {exc_disp}㎡"
        except Exception:
            py_str = f"전용 {exc_m2}㎡"

    cur_fl = ""
    tot_fl = ""
    fl_m = re.search(r"(지하\s*\d+층|\d+층)\s*/\s*(?:지상\s*)?(\d+층)", joined)
    if fl_m:
        cur_fl = re.sub(r"\s+", "", fl_m.group(1))
        tot_fl = fl_m.group(2)
        out["floor_info"] = f"{cur_fl} / {tot_fl}"

    # 4. 실제 건축물 용도 / 주차대수 / 사용승인일 / 주구조 / 용도지역·지구 / 권리금
    buse_m = re.search(r"실제\s*건축물\s*용도\s*[:|]?\s*([^\n]+)", joined)
    buse_short = ""
    if buse_m:
        raw_bu = buse_m.group(1).strip()
        buse_short = re.sub(r"^(?:지하\s*\d+층|\d+층)\s*", "", raw_bu).strip()
        if buse_short:
            out["building_use"] = buse_short

    pk_m = re.search(r"주차\s*총\s*([\d,]+)\s*대|총주차대수\s*[:|]?\s*([\d,]+)\s*대", joined)
    if pk_m:
        pk_n = pk_m.group(1) or pk_m.group(2)
        out["parking"] = f"총 {pk_n}대"

    app_m = re.search(r"사용승인일[^\n]*?(\d{4}[-.]\d{1,2}[-.]\d{1,2})", joined)
    if app_m:
        out["approval_date"] = _normalize_date_str(app_m.group(1))

    st_val = _extract_structure_from_text(joined)
    if st_val:
        st_val = re.sub(r"^[\d.\-/\s]+", "", st_val).strip()
        if st_val:
            out["structure"] = st_val

    zn_m = re.search(r"용도지역\s*/\s*지구단위\s*[:|]?\s*([^\n]+)", joined)
    if zn_m:
        zr, zd = separate_region_and_district(zn_m.group(1), "")
        if zr:
            out["zone_region"] = zr
        if zd:
            out["zone_district"] = zd

    prem_text = ""
    if re.search(r"무권리", joined):
        prem_text = "무권리"
    else:
        pm = re.search(r"권리금\s*[:|]?\s*([^\n]+)", joined)
        if pm:
            pv = pm.group(1).strip()
            if pv and pv not in ["-", "없음", "미기재"]:
                prem_text = pv[:20]
    if prem_text:
        out["premium_fee"] = prem_text

    # 5. 배후 주거 세대 / 오피스텔 / 교통·입지 / 배후·수요 / 동선 시너지 / 추천 전략
    hh_m = re.search(r"배후\s*주거[^\d]*([\d,]+)\s*세대", joined)
    hh_cnt = hh_m.group(1) if hh_m else ""

    offi_m = re.search(r"오피스텔\s*([\d,]+)\s*호", joined)
    offi_cnt = offi_m.group(1) if offi_m else ""

    traffic_line = ""
    tr_m = re.search(r"교통[·ㆍ.\s]*입지\s*[:|]?\s*([^\n]+)", joined)
    if tr_m:
        traffic_line = tr_m.group(1).strip()
    else:
        tr_fb = re.search(r"지하철\s+([가-힣0-9]+역[^\n·]*)", joined)
        if tr_fb:
            traffic_line = tr_fb.group(1).strip()

    demand_line = ""
    dm_m = re.search(r"배후[·ㆍ.\s]*수요\s*[:|]?\s*([^\n]+)", joined)
    if dm_m:
        demand_line = dm_m.group(1).strip()

    synergy_line = ""
    syn_m = re.search(r"동선\s*시너지\s*[:|]?\s*([^\n]+)", joined)
    if syn_m:
        synergy_line = syn_m.group(1).strip()

    # 6. 데이터 기반 추천 업종 TOP 1~3
    top_biz_list: List[str] = []
    for t_idx in (1, 2, 3):
        tm = re.search(rf"TOP\s*{t_idx}\s+([^\n]+)", joined)
        if tm:
            raw_row = tm.group(1).strip()
            # '업종명  사유(괄호...)' 형태에서 앞쪽 추천 업종명만 분리
            biz_part = re.split(r"\s{2,}|\t|\(", raw_row)[0].strip()
            short_b = _shorten_recommended_biz(biz_part)
            if short_b and short_b not in top_biz_list:
                top_biz_list.append(short_b)
    if not top_biz_list:
        strat_m = re.search(r"추천\s*전략[^\n]*?(?:—|-)\s*([^\n]+?)\s*적합", joined)
        if strat_m:
            for item in re.split(r"[·,/]", strat_m.group(1)):
                item_c = item.strip()
                if item_c and item_c not in top_biz_list:
                    top_biz_list.append(item_c)
    rec_summary = " · ".join(top_biz_list[:3])
    if rec_summary:
        out["recommended_use"] = rec_summary

    # 7. 썸네일 문구 조합 (1080x1080 가독성 최적화)
    # 7-1. 상단 배지 (교통/역세권 + 배후세대)
    station_hits = re.findall(r"([가-힣0-9]+(?:역|터미널))", traffic_line or joined)
    uniq_stations = []
    for st_n in station_hits:
        if st_n not in uniq_stations and len(st_n) <= 8:
            uniq_stations.append(st_n)
    loc_tag = "·".join(uniq_stations[:2]) if uniq_stations else (dong_name or "핵심상권")
    if "초역세권" in joined:
        loc_badge_left = f"{loc_tag} 초역세권"
    elif "역세권" in joined:
        loc_badge_left = f"{loc_tag} 역세권"
    else:
        loc_badge_left = f"{loc_tag} 핵심상권"

    if hh_cnt:
        top_badge = f"{loc_badge_left} · 배후 {hh_cnt}세대"
    elif prem_text == "무권리":
        top_badge = f"{loc_badge_left} · 무권리 추천"
    else:
        top_badge = f"{loc_badge_left} · 추천 매물"

    # 7-2. 상단 강조 카피
    cp_top_parts = []
    if cur_fl and buse_short:
        cp_top_parts.append(f"{cur_fl} {buse_short}")
    elif cur_fl:
        cp_top_parts.append(f"가시성 좋은 {cur_fl}")
    elif buse_short:
        cp_top_parts.append(buse_short)
    if offi_cnt:
        cp_top_parts.append(f"오피스텔 {offi_cnt}호 밀집")
    elif hh_cnt:
        cp_top_parts.append(f"배후 {hh_cnt}세대 상권")
    elif prem_text == "무권리":
        cp_top_parts.append("무권리 즉시입점")
    cp_top = " · ".join(cp_top_parts) if cp_top_parts else f"{loc_tag} 유동인구 풍부!"

    # 7-3. 메인 타이틀
    fl_prefix = f"{cur_fl} " if cur_fl else ""
    if is_sale:
        main_title = f"{dong_name} {fl_prefix}알짜 상가 매매".strip()
    else:
        main_title = f"{dong_name} {fl_prefix}상가 임차".strip() if dong_name else f"{fl_prefix}추천 상가 임차".strip()

    # 7-4. 하단 강조 카피
    if synergy_line:
        cp_bot = re.sub(r"\([^)]*\)", "", synergy_line).strip()
        cp_bot = re.sub(r"\s+", " ", cp_bot)
        if len(cp_bot) > 26:
            cp_bot = cp_bot[:25].strip()
    elif demand_line:
        cp_bot = re.sub(r"\([^)]*\)", "", demand_line).strip()
        if len(cp_bot) > 26:
            cp_bot = cp_bot[:25].strip()
    elif prem_text == "무권리":
        cp_bot = "무권리 바로 영업 가능한 특급 자리!"
    else:
        cp_bot = "즉시 영업 가능 · 입지 최상 추천 매물"

    # 7-5. 핀 말풍선
    if hh_cnt:
        pin_bubble = f"배후 {hh_cnt}세대!"
    elif prem_text == "무권리":
        pin_bubble = "무권리 추천!"
    elif "초역세권" in joined:
        pin_bubble = "초역세권 자리!"
    else:
        pin_bubble = "목 좋은 자리!"

    # 7-6. 스펙 1행 / 2행
    if py_str and price_compact:
        spec1 = f"{py_str} | {price_compact}"
    else:
        spec1 = py_str or price_compact or ""

    spec2 = f"추천 : {rec_summary}" if rec_summary else ""

    out["comm_lease_top_badge"] = top_badge
    out["comm_lease_cp_top"] = cp_top
    out["comm_lease_main_title"] = main_title
    out["comm_lease_cp_bot"] = cp_bot
    out["comm_lease_pin_bubble"] = pin_bubble
    if spec1:
        out["comm_lease_spec1"] = spec1
    if spec2:
        out["comm_lease_spec2"] = spec2

    # 매매 모드 대응 필드도 함께 생성
    out["comm_sale_top_left"] = f"{dong_name} {loc_badge_left}".strip() if dong_name and dong_name not in loc_badge_left else loc_badge_left
    out["comm_sale_top_right"] = f"배후 {hh_cnt}세대 상권" if hh_cnt else (buse_short or "핵심상권 수익형")
    yield_m = re.search(r"수익률\s*[:|]?\s*([\d.]+%)", joined)
    out["comm_sale_main_hl"] = f"확정 수익률 {yield_m.group(1)}" if yield_m else (price_compact or "핵심상권 상가 매매")
    out["comm_sale_main_sub"] = main_title
    sale_spec_parts = [p for p in [price_compact, py_str, out.get("floor_info", ""), f"추천: {rec_summary}" if rec_summary else ""] if p]
    if sale_spec_parts:
        out["comm_sale_price_spec"] = " | ".join(sale_spec_parts[:3])

    return out


def parse_commercial_proposal_pdf(pdf_file) -> Dict[str, Any]:
    """고객제안서(상가 입지·상권 통합 브리핑) PDF에서 텍스트만 추출해 썸네일용 데이터를 생성합니다. (사진 제외)"""
    raw_text = extract_text_from_pdf(pdf_file)
    if not raw_text or not raw_text.strip():
        return {}
    return parse_commercial_proposal_text(raw_text)

