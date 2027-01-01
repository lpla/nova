#!/usr/bin/env python3
"""Exercise the local HTTP bridge with a real C process and a fresh card."""
import base64
from contextlib import closing
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.request import build_opener, ProxyHandler, Request
from urllib.error import HTTPError
import zipfile

from desk import Desktop, HTTPServer, Handler
import pack

class Desk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(prefix="nova desk ")
        cls.root=Path(cls.tmp.name)
        cls.server=HTTPServer(("127.0.0.1",0),Handler)
        cls.app=cls.server.app=Desktop(cls.root,arm=bool(os.getenv("NOVA_TEST_ARM")))
        cls.url="http://127.0.0.1:%s"%cls.server.server_port
        cls.worker=threading.Thread(target=cls.server.serve_forever,args=(.05,),daemon=True)
        cls.worker.start()
        cls.client=build_opener(ProxyHandler({}))

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.worker.join()
        cls.server.server_close()
        cls.app.close()
        cls.tmp.cleanup()

    def get(self,a=None,**args):
        data=json.dumps(dict(action=a,**args)).encode() if a else None
        req=Request(self.url+("/event" if a else "/state"),data,{"Content-Type":"application/json"})
        with self.client.open(req,timeout=10) as r:
            s=json.load(r)
            self.assertTrue(base64.b64decode(s["image"]).startswith(b"\x89PNG"))
            return s
    def test_control_workflow(self):
        with self.client.open(self.url) as r:
            self.assertIn(b"Laboratorio GX80",r.read())
        s=self.get()
        self.assertEqual(s["film"],"Classic Chrome")
        self.assertEqual(self.get("lens2")["look"],4)
        self.assertTrue(self.get("low")["low"])
        pid=self.app.proc.pid
        s=self.get("restart")
        self.assertNotEqual(pid,self.app.proc.pid)
        self.assertEqual(s["restored"],["Portra 400","Classic Chrome"])
        self.assertTrue(s["low"])
        self.get("lens1")
        s=self.get("zoom25")
        self.assertEqual((s["mm"],s["look"]),(25,34))
        self.get("right")
        self.assertEqual(self.get("set")["status"],"Manual")
        self.assertEqual(self.get("link")["bound"],"Portra 400")
        self.get("save")
        self.assertEqual(self.get("restart")["look"],4)
        self.get("unlink")
        self.get("save")
        self.assertEqual(self.get("restart")["bound"],"-")
        self.get("home")
        t=self.get("touch",x=95,y=384)
        self.assertEqual(t["screen"]&255,1)
        self.get("normal")

    def test_recall_restores_saved_tuning_without_changing_lenses(self):
        with (tempfile.TemporaryDirectory(prefix="nova recall ") as tmp,
              closing(Desktop(Path(tmp), arm=bool(os.getenv("NOVA_TEST_ARM")))) as app):

            def act(action):
                app.event({"action": action})
                return app.state

            act("lens2")
            act("powerdown")
            act("amberup")
            saved = act("recipe")
            self.assertEqual((saved["strength"], saved["warm"], saved["pending"]), (70, 1, 0))
            act("powerdown")
            act("amberdown")
            act("busy")
            self.assertEqual(act("recall")["strength"], 60)
            act("free")
            recalled = act("recall")
            for key in ("lens", "film", "strength", "warm", "table_sum", "bound", "slots"):
                self.assertEqual(recalled[key], saved[key], key)
            self.assertEqual((recalled["status"], recalled["differs"]), ("Applied", 0))
            self.assertEqual(act("restart")["strength"], 70)

    def test_faults_and_pending(self):
        # Independent virtual card, unrelated to the other HTTP workflow.
        with tempfile.TemporaryDirectory(prefix="nova cut ") as tmp:
            app=Desktop(Path(tmp),arm=bool(os.getenv("NOVA_TEST_ARM")))
            try:
                def act(action):
                    app.event({"action":action})
                    return app.state
                self.assertFalse(app.state["pending"])
                act("right")
                self.assertTrue(act("busy")["busy"])
                self.assertEqual(act("set")["film"],"Classic Chrome")
                self.assertEqual(act("restart")["busy"],1)
                self.assertEqual(app.boots,1)
                act("free")
                self.assertEqual(act("set")["film"],"Portra 400")
                self.assertTrue(act("link")["pending"])
                saved=(app.card/"NOVA.CFG").read_bytes()
                self.assertEqual(act("cut")["bound"],"Classic Chrome")
                self.assertEqual(app.boots,2)
                self.assertEqual(saved,(app.card/"NOVA.CFG").read_bytes())
                act("right"); act("set"); act("link"); act("busy")
                before = app.state["writes"], app.state["errors"]
                self.assertTrue(act("save")["pending"])
                # A closed file gate defers the write without spending a retry.
                self.assertEqual((app.state["writes"], app.state["errors"]), before)
                act("free")
                self.assertFalse(act("save")["pending"])
                self.assertEqual(act("restart")["bound"],"Portra 400")
            finally:
                app.close()
    def test_compare_is_scoped_to_disp(self):
        with tempfile.TemporaryDirectory() as td, closing(Desktop(td, arm=bool(os.getenv("NOVA_TEST_ARM")))) as app:
            def act(action):
                app.event({"action": action})
                return app.state
            start = act("shelf")
            self.assertEqual(act("compare")["screen"], start["screen"])
            act("right")
            trial = act("disp")
            a, b = act("compare"), act("compare")
            self.assertEqual((a["original"], b["original"]), (1, 0))
            self.assertEqual((a["table_sum"], b["table_sum"]), (start["table_sum"], trial["table_sum"]))
            self.assertEqual(act("back")["recent"], start["recent"])
            act("luts")
            self.assertFalse(act("compare")["groups"])

    def test_group_shortcut_only_moves_the_lut_cursor(self):
        shelf = self.get("shelf")
        self.assertEqual(self.get("groups")["screen"], shelf["screen"])
        start = self.get("luts")
        opened = self.get("groups")
        self.assertGreater(opened["groups"], 1)
        self.assertEqual(self.get("right")["group_pos"], 1)
        moved = self.get("set")
        self.assertEqual((moved["groups"], moved["focus"]), (0, "False colour"))
        for key in ("table_sum", "live", "lut_recent", "writes"):
            self.assertEqual(start[key], moved[key], key)
        self.get("disp")
        self.assertEqual(self.get("groups")["groups"], 0)
        self.get("back")
        self.get("shelf")

    def test_http_boundaries(self):
        for action,args in [("drag",dict(x=100,y=100,x1=300,y1=290,ms=95000)),
                            ("drag",dict(x=100,y=100,x1=False,y1=80,ms=90)),
                            ("drag",dict(x=100,y=100,x1=300,y1=-1,ms=100)),
                            ("browse",dict(list=True,index=0)),("browse",dict(list=-1,index=0)),
                            ("browse",dict(list=2,index=-1)),("browse",dict(list=2,index=8)),
                            ("browse",dict(list=4,index=0)),("browse",dict(list=1,index="1")),
                            ("touch",dict(x=-1,y=5)),("touch",dict(x=0,y=480)),
                            ("touch",dict(x="3",y="7")),("!file",{}),(":manual4",{})]:
            with self.assertRaises(HTTPError) as err: self.get(action,**args)
            self.assertEqual(err.exception.code,400)
        for headers in ({"Origin":"https://example.invalid"},{"Host":"example.invalid"}):
            with self.assertRaises(HTTPError) as err:
                self.client.open(Request(self.url+"/state",headers=headers))
            self.assertEqual(err.exception.code,403)

    def test_pack_import_checks_before_use(self):
        data=pack.simulator_luts().read_bytes()
        archive=self.root/"pack.zip"
        with zipfile.ZipFile(archive,"w") as z:
            z.writestr("data/NOVALUTS.BIN",data)
            z.writestr("ignore.bin",b"ignored")
        self.assertEqual(pack.read(archive),data)
        for bad in (b"",data[:-1],data.replace(b"Kodak Portra 400",b"Kodak Portra XXX")):
            with self.assertRaises(ValueError): pack.check(bad)

if __name__=="__main__":
    unittest.main(verbosity=2)
