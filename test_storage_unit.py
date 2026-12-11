import unittest
import os
import json
import storage_manager as sm

class TestStorageManager(unittest.TestCase):
    def setUp(self):
        sm.ensure_storage_dir()
        self.test_files = []

    def tearDown(self):
        for fn in self.test_files:
            fp = os.path.join(sm.STORAGE_DIR, fn)
            if os.path.exists(fp):
                try:
                    os.remove(fp)
                except Exception:
                    pass

    def test_save_and_load_record(self):
        item_no = "2664012103"
        prop_type = "apt"
        date_str = "20261126"
        thumb_data = {"main_title": "사상 중흥S-클래스 106동", "thumb_price_text": "6억 7천"}
        poster_data = {"poster_apt_title": "창문포스터 사상중흥", "poster_apt_price": "6억 7,000만 원"}
        ad_data = {"ad_location": "부산시 사상구 괘법동", "ad_area_exclusive": "84.96"}

        ok, msg, filename = sm.save_listing_record(
            item_no=item_no,
            prop_type=prop_type,
            thumbnail_data=thumb_data,
            poster_data=poster_data,
            ad_spec_data=ad_data,
            status="진행중",
            memo="테스트 매물 메모",
            custom_date_str=date_str
        )
        self.assertTrue(ok)
        self.assertEqual(filename, "아파트_2664012103_20261126.json")
        self.test_files.append(filename)

        # Check loaded
        rec = sm.load_listing_record(filename)
        self.assertIsNotNone(rec)
        self.assertEqual(rec["filename"], filename)
        self.assertEqual(rec["item_no"], item_no)
        self.assertEqual(rec["prop_type"], "apt")
        self.assertEqual(rec["prop_type_label"], "아파트")
        self.assertEqual(rec["status"], "진행중")
        self.assertEqual(rec["memo"], "테스트 매물 메모")
        self.assertEqual(rec["thumbnail_data"]["main_title"], "사상 중흥S-클래스 106동")
        self.assertEqual(rec["poster_data"]["poster_apt_price"], "6억 7,000만 원")
        self.assertEqual(rec["ad_spec_data"]["ad_location"], "부산시 사상구 괘법동")

    def test_update_status_and_delete(self):
        ok, msg, fn = sm.save_listing_record(
            item_no="HD76",
            prop_type="comm",
            thumbnail_data={"comm_lease_main_title": "사상로 상가 임차"},
            poster_data={"poster_comm_l_price": "보증금 1억 / 월 550만"},
            ad_spec_data={"comm_ad_location": "부산시 사상구 괘법동 대로변"},
            custom_date_str="20261126"
        )
        self.assertTrue(ok)
        self.assertEqual(fn, "상가_HD76_20261126.json")
        self.test_files.append(fn)

        # Update status
        self.assertTrue(sm.update_listing_status(fn, "거래완료"))
        loaded = sm.load_listing_record(fn)
        self.assertEqual(loaded["status"], "거래완료")

        # Delete
        d_ok, d_msg = sm.delete_listing_record(fn)
        self.assertTrue(d_ok)
        self.assertIsNone(sm.load_listing_record(fn))

    def test_zip_backup_and_restore(self):
        ok, msg, fn = sm.save_listing_record(
            item_no="ZIP01",
            prop_type="house",
            thumbnail_data={"house_main_title": "단독주택 매매"},
            poster_data={"poster_house_price": "3억 8천"},
            ad_spec_data={"house_ad_location": "부산시 사상구 덕포동"},
            custom_date_str="20261126"
        )
        self.test_files.append(fn)

        zip_bytes = sm.create_backup_zip_bytes()
        self.assertGreater(len(zip_bytes), 0)

        # Delete and restore
        sm.delete_listing_record(fn)
        self.assertIsNone(sm.load_listing_record(fn))

        cnt, r_msg = sm.restore_from_zip_or_json(zip_bytes, "backup.zip")
        self.assertGreaterEqual(cnt, 1)
        self.assertIsNotNone(sm.load_listing_record(fn))

    def test_build_3in1_bundle_zip(self):
        import io, zipfile
        from PIL import Image
        png_buf = io.BytesIO()
        Image.new("RGBA", (32, 32), (255, 128, 0, 255)).save(png_buf, format="PNG")
        fake_session = {
            "item_no": "2664012103",
            "main_title": "사상 중흥S-클래스",
            "thumb_trade_type": "매매",
            "thumb_price_text": "6억 7천",
            "_bundle_thumb_bytes_apt": (png_buf.getvalue(), "1_thumb.png"),
            "_bundle_poster_bytes_apt": (b"FAKE_POSTER_PNG", "2_poster.png"),
            "_bundle_html_bytes_apt": (b"<html>FAKE_TABLE</html>", "3_table.html"),
        }
        zip_bytes, zip_fn, file_list = sm.build_3in1_bundle_zip("apt", fake_session, "2664012103")
        self.assertIn("아파트_2664012103_결과물3종", zip_fn)
        self.assertEqual(len(file_list), 3)

        # verify zip content & real JPEG encoding (SOI marker FF D8 FF)
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
        namelist = zf.namelist()
        self.assertEqual(namelist, ["썸네일.jpg", "창문부착용.png", "중개대상물정보.html"])
        thumb_out = zf.read("썸네일.jpg")
        self.assertTrue(thumb_out.startswith(b"\xff\xd8\xff"))

        # 캐시가 비어 있어도 dict 스냅샷의 최신 comm_ad_* 입력값이 중개대상물정보.html에 정확히 반영되어야 함
        comm_snapshot = {
            "comm_item_no": "HB114",
            "comm_ad_mode": "🔑 상가 임대차 (월세)",
            "comm_ad_location": "부산광역시 사상구 덕포동",
            "comm_ad_floor_info": "1층 / 4층",
            "comm_ad_price_text": "보증금 2,000만원 / 월세 120만원",
            "_bundle_thumb_bytes_comm": (png_buf.getvalue(), "thumb.png"),
            "_bundle_poster_bytes_comm": (b"NEW_POSTER_BYTES", "poster.png"),
        }
        c_zip, c_fn, _ = sm.build_3in1_bundle_zip("comm", comm_snapshot, "HB114")
        c_zf = zipfile.ZipFile(io.BytesIO(c_zip))
        c_html = c_zf.read("중개대상물정보.html").decode("utf-8").replace("\u2060", "")
        self.assertIn("부산광역시 사상구 덕포동", c_html)
        self.assertIn("1층 / 4층", c_html)
        self.assertIn("2,000만원", c_html)
        self.assertEqual(c_zf.read("창문부착용.png"), b"NEW_POSTER_BYTES")

    def test_ivy_proxy_storage_end_to_end(self):
        import shutil
        import threading
        import tempfile
        import requests
        from http.server import ThreadingHTTPServer
        import ivy_proxy

        orig_dir = ivy_proxy.PROXY_STORAGE_DIR
        orig_key = ivy_proxy.ProxyRequestHandler.auth_key
        tmp_dir = tempfile.mkdtemp(prefix="ivy_storage_test_")
        ivy_proxy.PROXY_STORAGE_DIR = tmp_dir
        ivy_proxy.ProxyRequestHandler.auth_key = "testkey123"

        httpd = ThreadingHTTPServer(("127.0.0.1", 0), ivy_proxy.ProxyRequestHandler)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        base = f"http://127.0.0.1:{port}"
        sess = requests.Session()
        sess.trust_env = False
        try:
            # 1. Health check
            r_h = sess.get(f"{base}/health", timeout=3)
            self.assertEqual(r_h.status_code, 200)
            self.assertTrue(r_h.json().get("storage_enabled"))

            # 2. Auth rejection
            r_403 = sess.get(f"{base}/storage/list", params={"key": "wrong"}, timeout=3)
            self.assertEqual(r_403.status_code, 403)

            # 3. Save
            rec = {
                "filename": "아파트_2664012103_20261203.json",
                "item_no": "2664012103",
                "prop_type": "apt",
                "prop_type_label": "아파트",
                "status": "진행중",
                "memo": "급매",
                "saved_at": "2026-12-03 11:55:00",
                "summary": {"main_title": "사상 중흥S-클래스", "price_text": "5억 8천", "location": "덕포동 795", "trade_type": "매매"},
                "thumbnail_data": {"main_title": "사상 중흥S-클래스"},
                "poster_data": {},
                "ad_spec_data": {"ad_price_text": "5억 8,000만 원"},
            }
            r_s = sess.post(
                f"{base}/storage/save",
                params={"key": "testkey123"},
                json={"filename": rec["filename"], "record": rec},
                timeout=3
            )
            self.assertEqual(r_s.status_code, 200)
            self.assertTrue(r_s.json().get("success"))

            # 4. List & Get
            r_l = sess.get(f"{base}/storage/list", params={"key": "testkey123"}, timeout=3)
            self.assertEqual(r_l.status_code, 200)
            self.assertEqual(r_l.json().get("count"), 1)

            r_g = sess.get(f"{base}/storage/get", params={"key": "testkey123", "filename": rec["filename"]}, timeout=3)
            self.assertEqual(r_g.status_code, 200)
            self.assertEqual(r_g.json()["record"]["item_no"], "2664012103")

            # 5. Status update
            r_st = sess.post(
                f"{base}/storage/status",
                params={"key": "testkey123"},
                json={"filename": rec["filename"], "status": "거래완료"},
                timeout=3
            )
            self.assertEqual(r_st.status_code, 200)
            r_g2 = sess.get(f"{base}/storage/get", params={"key": "testkey123", "filename": rec["filename"]}, timeout=3)
            self.assertEqual(r_g2.json()["record"]["status"], "거래완료")

            # 6. Delete
            r_d = sess.post(
                f"{base}/storage/delete",
                params={"key": "testkey123"},
                json={"filename": rec["filename"]},
                timeout=3
            )
            self.assertEqual(r_d.status_code, 200)
            r_l2 = sess.get(f"{base}/storage/list", params={"key": "testkey123"}, timeout=3)
            self.assertEqual(r_l2.json().get("count"), 0)
        finally:
            sess.close()
            httpd.shutdown()
            httpd.server_close()
            ivy_proxy.PROXY_STORAGE_DIR = orig_dir
            ivy_proxy.ProxyRequestHandler.auth_key = orig_key
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def test_gsheet_storage_helpers_and_crud(self):
        from unittest.mock import patch
        import gsheet_storage as gs

        # 1. URL & raw ID extraction
        self.assertEqual(
            gs._extract_sheet_id("https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789/edit#gid=0"),
            "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789"
        )
        self.assertEqual(
            gs._extract_sheet_id("1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789"),
            "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789"
        )
        self.assertEqual(gs._extract_sheet_id("not-a-valid-id"), "")

        # 2. Service account JSON normalization (including escaped \n in private_key)
        sa_raw = json.dumps({
            "type": "service_account",
            "client_email": "property-bot@chamgood-personal.iam.gserviceaccount.com",
            "private_key": "-----BEGIN PRIVATE KEY-----\\nABC\\n-----END PRIVATE KEY-----\\n",
        })
        sa_norm = gs._normalize_sa_dict(sa_raw)
        self.assertIsNotNone(sa_norm)
        self.assertEqual(sa_norm["client_email"], "property-bot@chamgood-personal.iam.gserviceaccount.com")
        self.assertIn("\nABC\n", sa_norm["private_key"])
        self.assertIsNone(gs._normalize_sa_dict("{invalid json"))

        # 2b. Recovery when TOML """ unescaped \n to literal newline & stray prefix text with ({ ... }) exists
        sa_raw_relaxed = '여기에 파일 전체 내용({ ... })을 붙여넣기\n{\n  "type": "service_account",\n  "client_email": "bot@test.iam.gserviceaccount.com",\n  "private_key": "-----BEGIN PRIVATE KEY-----\nLINE1\n-----END PRIVATE KEY-----\n"\n}\n'
        sa_norm2 = gs._normalize_sa_dict(sa_raw_relaxed)
        self.assertIsNotNone(sa_norm2)
        self.assertEqual(sa_norm2["client_email"], "bot@test.iam.gserviceaccount.com")
        self.assertIn("\nLINE1\n", sa_norm2["private_key"])

        # 3. Mock in-memory gspread Worksheet (matching gspread v6 keyword signature)
        class FakeWorksheet:
            def __init__(self):
                self.rows = [list(gs.SHEET_HEADERS)]

            def col_values(self, col_idx):
                return [r[col_idx - 1] if len(r) >= col_idx else "" for r in self.rows]

            def row_values(self, row_idx):
                return list(self.rows[row_idx - 1])

            def get_all_values(self):
                return [list(r) for r in self.rows]

            def append_row(self, values, value_input_option="RAW"):
                self.rows.append(list(values))

            def update(self, values, range_name=None, **kwargs):
                # Expects gspread v6 signature: values first or keyword args (values=..., range_name=...)
                assert isinstance(values, list) and isinstance(values[0], list)
                assert range_name and range_name.startswith("A")
                row_num = int(range_name.split(":")[0][1:])
                while len(self.rows) < row_num:
                    self.rows.append([])
                self.rows[row_num - 1] = list(values[0])

            def delete_rows(self, row_idx):
                del self.rows[row_idx - 1]

        fake_ws = FakeWorksheet()
        rec_payload = {
            "version": "1.0",
            "file_id": "아파트_2664012103_20261203",
            "filename": "아파트_2664012103_20261203.json",
            "saved_at": "2026-12-03 12:30:00",
            "item_no": "2664012103",
            "prop_type": "apt",
            "prop_type_label": "아파트",
            "status": "진행중",
            "memo": "구글시트 테스트",
            "summary": {
                "main_title": "사상 중흥S-클래스",
                "price_text": "5억 8천",
                "location": "덕포동 795",
                "trade_type": "매매",
            },
            "thumbnail_data": {"main_title": "사상 중흥S-클래스"},
            "poster_data": {},
            "ad_spec_data": {"ad_price_text": "5억 8,000만 원"},
        }

        with patch.object(gs, "_get_worksheet", return_value=fake_ws):
            # Insert
            ok, msg = gs.gsheet_save_record(rec_payload["filename"], rec_payload)
            self.assertTrue(ok)
            self.assertEqual(len(fake_ws.rows), 2)

            # Update existing filename (should overwrite row 2, not append)
            rec_payload_v2 = dict(rec_payload, memo="수정된 메모")
            ok2, _ = gs.gsheet_save_record(rec_payload["filename"], rec_payload_v2)
            self.assertTrue(ok2)
            self.assertEqual(len(fake_ws.rows), 2)

            # List records (must include _raw_record to avoid N+1 API calls)
            l_ok, recs = gs.gsheet_list_records()
            self.assertTrue(l_ok)
            self.assertEqual(len(recs), 1)
            self.assertEqual(recs[0]["memo"], "수정된 메모")
            self.assertIn("_raw_record", recs[0])
            self.assertEqual(recs[0]["_raw_record"]["item_no"], "2664012103")

            # Load single record
            g_ok, loaded = gs.gsheet_load_record(rec_payload["filename"])
            self.assertTrue(g_ok)
            self.assertEqual(loaded["memo"], "수정된 메모")

            # Update status
            s_ok, _ = gs.gsheet_update_status(rec_payload["filename"], "거래완료")
            self.assertTrue(s_ok)
            _, loaded_after = gs.gsheet_load_record(rec_payload["filename"])
            self.assertEqual(loaded_after["status"], "거래완료")
            self.assertEqual(fake_ws.rows[1][4], "거래완료")

            # Export all
            e_ok, exported = gs.gsheet_export_all_records()
            self.assertTrue(e_ok)
            self.assertEqual(len(exported), 1)
            self.assertEqual(exported[0][0], rec_payload["filename"])

            # Delete
            d_ok, _ = gs.gsheet_delete_record(rec_payload["filename"])
            self.assertTrue(d_ok)
            self.assertEqual(len(fake_ws.rows), 1)

if __name__ == "__main__":
    unittest.main()
