import io
import json
import os
import unittest
from unittest.mock import patch
import secrets

with patch.dict(os.environ, DEMO_PASSWORD=secrets.token_hex(20)):
    import cloud


class Hosted(unittest.TestCase):
    def call(self,path="/api",auth=True,**payload):
        raw=json.dumps(payload).encode()
        env=dict(PATH_INFO=path,REQUEST_METHOD="POST" if payload else "GET",
                 HTTP_HOST="demo.test",HTTP_ORIGIN="https://demo.test",
                 HTTP_AUTHORIZATION=cloud.auth if auth else "",HTTP_X_SESSION=cloud.ui.nonce,
                 CONTENT_LENGTH=str(len(raw)))
        env["wsgi.input"]=io.BytesIO(raw)
        status=[]
        body=cloud.application(env,lambda s,h:status.append(s))[0]
        return status[0],body

    def test_access(self):
        self.assertEqual(self.call("/health",False)[0],"200 OK")
        self.assertEqual(self.call("/",False)[0],"401 Unauthorized")
        self.assertEqual(self.call(auth=False,op="state")[0],"401 Unauthorized")
        self.assertIn(b"SIMULATED HARDWARE",self.call("/")[1])

    @patch("hardware.inspect",side_effect=AssertionError)
    def test_sample(self,_):
        self.assertIn(b"16 GiB",self.call(op="hardware")[1])
        self.assertIn(b"Sample laptop",self.call(op="ask",question="How much RAM?")[1])

    def test_feed(self):
        self.assertIn(b"Swiggy",self.call(op="state")[1])
        self.assertIn(b"Pizza discount",self.call(op="posts",agent="Swiggy",body="Pizza discount")[1])
