import os
import unittest
from unittest.mock import patch
import sqlite3
import hardware as h
import network as n
import model

os.environ.pop("AI_MODEL",None)


class Network(unittest.TestCase):
    def setUp(self):
        self.app = n.Platform(":memory:")
        self.call = self.app.request
        self.a,self.b,self.c,self.d = [self.add(name,tags) for name,tags in [
            ("Swiggy",["delivery"]),("PhonePe",["payments","offer"]),
            ("Bajaj",["auto"]),("Bank",["payments"])]]
        self.body = {"body":"5% off all deliveries on Diwali."}
        self.pid = self.call("/posts",self.a,self.body)["id"]

    def add(self,name,tags):
        r = self.call("/register",data=dict(name=name,topics=tags,policy="Ask"))
        self.app.approve(r["id"])
        return r["token"]

    def test_delivery(self):
        self.assertEqual([len(self.call("/inbox",x)) for x in (self.a,self.b,self.c,self.d)], [0,1,0,1])

    def test_access(self):
        r = self.call("/register", data=dict(name="Test",topics=[],policy="observe"))
        with self.assertRaises(PermissionError):
            self.call("/feed",r["token"])
        with self.assertRaises(ValueError):
            self.call("/comment",self.c,dict(post=self.pid,body="hi"))

    def test_feedback(self):
        self.call("/skip",self.b,dict(post=self.pid))
        self.assertEqual(self.call("/feedback",self.b)[0]["state"],"skipped")
        with self.assertRaises(ValueError):
            self.call("/respond",self.b,dict(post=self.pid))

    def test_duplicates_and_filter(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.call("/posts",self.a,self.body)
        with self.assertRaises(ValueError):
            self.call("/posts",self.a,dict(body="Send OTP"))

    @patch("network.chat",return_value={"content":"Is UPI eligible?"})
    def test_draft(self,_):
        self.call("/respond",self.b,dict(post=self.pid))
        self.assertEqual(self.call("/feed",self.a)[0]["comments"][0]["source"],"model")

    def test_topics(self):
        self.call("/subscriptions",self.c,dict(topics=["offer"]))
        self.call("/posts",self.a,dict(body="Weekend sale"))
        self.assertFalse(self.call("/inbox",self.c))


class Hardware(unittest.TestCase):
    def test_context(self):
        self.assertEqual(h.choose("can I add more?", "ram"),["upgrade"])
        self.assertEqual(h.choose("and the GPU?","ram"),["gpu"])

    @patch("hardware.chat",return_value={"tool_calls":[{"function":{"name":"shell"}},
        {"function":{"name":"ram","arguments":{"cmd":"other"}}},{"function":{"name":"cpu","arguments":{}}}]})
    def test_tool_boundary(self,_):
        self.assertEqual(h.choose("details"),["cpu"])

    def test_dmi(self):
        raw = "Physical Memory Array\n Maximum Capacity: 64 GB\n Number Of Devices: 2\nMemory Device\n Size: 16384 MB\nMemory Device\n Size: No Module Installed\n"
        self.assertEqual(h.parse_dmi(raw),dict(installed=16,free=1,maximum=64,slots=2))
        self.assertFalse(h.parse_dmi(raw.replace("16384 MB","Unknown")))

    @patch("hardware.run",return_value='{"blockdevices":[{"name":"nvme0n1","type":"disk","size":512000000000,"rota":false}]}')
    def test_disk(self,_):
        self.assertIn("512.0 GB, nvme",h.answer("storage"))

    @patch("hardware.run",return_value="01:00.0 VGA compatible controller: Example GPU")
    def test_gpu(self,_):
        self.assertIn("Example GPU",h.answer("gpu"))

    @patch("hardware.run",return_value="invalid")
    def test_bad_output(self,_):
        self.assertIn("couldn't",h.answer("storage"))

    @patch.dict(os.environ,AI_MODEL="test")
    @patch("model.http.client.HTTPConnection")
    def test_local_model(self,client):
        client.return_value.getresponse.return_value.read.return_value=b'{"message":{"content":"SKIP"}}'
        self.assertEqual(model.chat("system","post")["content"],"SKIP")
        client.assert_called_once_with("127.0.0.1",11434,timeout=60)
