import unittest
from ods_external import execute

class AdapterTests(unittest.TestCase):
    def test_model_list(self):
        self.assertEqual(execute("ollama","health",call=lambda *a,**k:{"models":[]})["status"],"completed")
    def test_no_cloud(self):
        calls=[]
        def handler(*a,**k):
            calls.append(a)
            return {"models":[{"name":"example:cloud","digest":"a","size":1}]}
        self.assertEqual(execute("ollama","generate","example:cloud","x",call=handler)["status"],"failed")
        self.assertEqual(len(calls),1)
    def test_no_uninstalled(self):
        self.assertEqual(execute("ollama","generate","local","x",call=lambda *a,**k:{"models":[]})["status"],"failed")
    def test_local(self):
        def handler(port,path,*a,**k):
            if path=="/api/tags":
                return {"models":[{"name":"local","digest":"a","size":10}]}
            return {"done":True,"response":"OK","eval_count":1}
        self.assertEqual(execute("ollama","generate","local","x",call=handler)["result"]["response"],"OK")
    def test_incomplete(self):
        def handler(port,path,*a,**k):
            return {"models":[{"name":"local","digest":"a","size":10}]} if path=="/api/tags" else {"done":False}
        self.assertEqual(execute("ollama","generate","local","x",call=handler)["status"],"failed")
    def test_n8n_health(self):
        self.assertEqual(execute("n8n","health",call=lambda *a,**k:{"status":"ok"})["status"],"completed")
    def test_n8n_bad_health(self):
        self.assertEqual(execute("n8n","health",call=lambda *a,**k:{"status":"error"})["status"],"failed")
    def test_n8n_smoke(self):
        def handler(port,path,payload,**kwargs):
            return {"status":"ok","job_id":payload["job_id"]}
        self.assertEqual(execute("n8n","smoke",call=handler)["status"],"completed")
    def test_mismatch(self):
        self.assertEqual(execute("n8n","smoke",call=lambda *a,**k:{"status":"ok","job_id":"wrong"})["status"],"failed")
    def test_no_retry(self):
        calls=[]
        def handler(*a,**k):
            calls.append(a)
            raise TimeoutError()
        self.assertEqual(execute("n8n","smoke",call=handler)["status"],"failed")
        self.assertEqual(len(calls),1)
    def test_wrong_operation(self):
        self.assertEqual(execute("n8n","generate")["status"],"failed")
    def test_remote_model_metadata(self):
        self.assertEqual(execute("ollama","generate","local","x",call=lambda *a,**k:{"models":[{"name":"local","digest":"a","size":1,"remote_host":"cloud"}]})["status"],"failed")
    def test_n8n_separate_synthetic_requests(self):
        seen=[]
        def handler(port,path,payload,**kwargs):
            seen.append(payload["job_id"])
            return {"status":"ok","job_id":payload["job_id"]}
        first=execute("n8n","smoke",call=handler)
        second=execute("n8n","smoke",call=handler)
        self.assertEqual(first["status"],"completed")
        self.assertEqual(second["status"],"completed")
        self.assertEqual(len(seen),2)
        self.assertNotEqual(seen[0],seen[1])
if __name__=="__main__":
    unittest.main()
