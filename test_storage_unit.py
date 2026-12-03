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
        fake_session = {
            "item_no": "2664012103",
            "main_title": "사상 중흥S-클래스",
            "thumb_trade_type": "매매",
            "thumb_price_text": "6억 7천",
            "_bundle_thumb_bytes_apt": (b"FAKE_THUMB_PNG", "1_thumb.png"),
            "_bundle_poster_bytes_apt": (b"FAKE_POSTER_PNG", "2_poster.png"),
            "_bundle_html_bytes_apt": (b"<html>FAKE_TABLE</html>", "3_table.html"),
        }
        zip_bytes, zip_fn, file_list = sm.build_3in1_bundle_zip("apt", fake_session, "2664012103")
        self.assertIn("아파트_2664012103_결과물3종", zip_fn)
        self.assertEqual(len(file_list), 3)

        # verify zip content
        import io, zipfile
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
        namelist = zf.namelist()
        self.assertEqual(len(namelist), 3)
        self.assertTrue(any("1_썸네일" in n for n in namelist))
        self.assertTrue(any("2_창문부착용A4" in n for n in namelist))
        self.assertTrue(any("3_중개대상물정보" in n for n in namelist))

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

if __name__ == "__main__":
    unittest.main()
