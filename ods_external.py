"""Optional loopback-only adapters. Never auto-run a service or retry POST."""
import argparse
import json
import sys
import time
import urllib.request
import urllib.error
from uuid import uuid4

MAX_RESPONSE = 2_000_000

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def request(port, path, payload=None, timeout=30):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    url = f"http://127.0.0.1:{port}{path}"
    encoded = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(url, data=encoded, headers={"Content-Type":"application/json"},
                                method="GET" if payload is None else "POST")
    with opener.open(req, timeout=timeout) as res:
        raw = res.read(MAX_RESPONSE + 1)
    if len(raw) > MAX_RESPONSE:
        raise ValueError("response_too_large")
    result = json.loads(raw)
    if not isinstance(result, dict):
        raise ValueError("invalid_response")
    return result

def execute(service, operation, model=None, prompt=None, *, call=request):
    job = uuid4().hex
    start = time.monotonic()
    result = {"job_id": job, "service":service, "operation":operation}
    try:
        if service == "ollama" and operation in ("health", "generate"):
            models = call(11434, "/api/tags").get("models")
            if not isinstance(models,list) or any(not isinstance(m,dict) for m in models):
                raise ValueError("invalid_model_list")
            if operation == "health":
                output = {"installed_models":len(models)}
            else:
                if not model or not prompt or len(prompt)>20000:
                    raise ValueError("invalid_input")
                if "cloud" in model.lower() or not any(
                    m.get("name")==model and m.get("digest") and m.get("size",0)>0
                    and not m.get("remote_host") and not m.get("remote_model") for m in models
                ):
                    raise ValueError("local_model_not_verified")
                response = call(11434, "/api/generate",
                    {"model":model,"prompt":prompt,"stream":False},timeout=120)
                if response.get("done") is not True or not isinstance(response.get("response"),str):
                    raise ValueError("generation_incomplete")
                output = {"response":response["response"],"model":model,
                          "eval_count":response.get("eval_count")}
        elif service == "n8n" and operation == "health":
            response = call(5678, "/healthz", timeout=10)
            if response.get("status") != "ok":
                raise ValueError("unhealthy")
            output = {"health":"ok"}
        elif service == "n8n" and operation == "smoke":
            response = call(5678, "/webhook/ods-smoke-v1",
                            {"job_id":job,"operation":"smoke"},timeout=20)
            if response.get("job_id") != job or response.get("status")!="ok":
                raise ValueError("correlation_failed")
            output = {"correlation":"matched"}
        else:
            raise ValueError("unsupported_operation")
        result.update(status="completed",result=output)
    except (OSError, ValueError, TypeError, urllib.error.URLError) as exc:
        result.update(status="failed",reason=type(exc).__name__)
    result["elapsed_ms"] = round((time.monotonic()-start)*1000)
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("service",choices=["ollama","n8n"])
    p.add_argument("operation",choices=["health","generate","smoke"])
    p.add_argument("--model")
    a=p.parse_args()
    prompt=sys.stdin.read(20001) if a.operation=="generate" else None
    result=execute(a.service,a.operation,a.model,prompt)
    print(json.dumps(result,ensure_ascii=False))
    return 0 if result["status"]=="completed" else 2

if __name__=="__main__":
    sys.exit(main())
