"""Authorized LIVE sandbox smoke check: creates a fresh test NDR and books once."""
import argparse
from datetime import datetime
from getpass import getpass
import uuid
import httpx

from dialogue import IST, dates
from engine import TMS


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url",default="http://127.0.0.1:8501",
                        help="Running app origin, without operator token")
    options=parser.parse_args()
    key=getpass("Authorized sandbox API key (hidden): ").strip()
    if not key: raise SystemExit("No key supplied.")
    tms=TMS(key)
    try:
        with httpx.Client(base_url=options.url.rstrip("/"),timeout=120,trust_env=False) as client:
            health=client.get("/health").raise_for_status().json()
            if not health.get("evaluation_enabled"):
                raise SystemExit("Start the app with ENABLE_EVAL=1 first.")
            event=tms.request("/v1/sandbox/ndr",
                {"reason_code":"FUTURE_DELIVERY_REQUESTED","customer_name":"Smoke Test","language":"en"},
                str(uuid.uuid4()))
            awb=event["awb"]
            start=client.post("/api/eval/conversations",json={"awb":awb,"tms_api_key":key}).raise_for_status().json()
            if not start["messages"]:
                raise SystemExit("No greeting: use an authorized fresh synthetic tenant; preserve STOP suppressions.")
            path="/api/eval/conversations/"+start["conversation_id"]+"/messages"
            day=dates(datetime.now(IST).date())[0]
            replies=client.post(path,json={"text":day+" morning"}).raise_for_status().json()["messages"]
            if not replies: raise SystemExit("No proposal returned.")
            before=tms.request("/v1/shipments/"+awb)
            count=lambda r:sum(x.get("event")=="REATTEMPT_SCHEDULED" for x in r.get("timeline",[]) if isinstance(x,dict))
            if count(before): raise SystemExit("Unexpected existing booking before confirmation.")
            result=client.post(path,json={"text":"yes"}).raise_for_status().json()
            first=tms.request("/v1/shipments/"+awb)
            client.post(path,json={"text":"yes"}).raise_for_status()
            after=tms.request("/v1/shipments/"+awb)
            if count(first)!=1 or count(after)!=1 or not result.get("messages"):
                raise SystemExit("Write-back verification failed. Review TMS; do not replay a booking.")
            print("Evaluator start: PASS")
            print("Confirmation and synchronous write-back: PASS")
            print("Duplicate confirmation: PASS (one REATTEMPT_SCHEDULED event)")
    except httpx.HTTPStatusError as error:
        raise SystemExit(f"HTTP failure: {error.response.status_code}. Review before retrying.") from None
    except (httpx.HTTPError,KeyError,ValueError,TypeError) as error:
        raise SystemExit(f"Smoke test inconclusive: {type(error).__name__}. Review before retrying.") from None
    finally:
        tms.client.close()


if __name__=="__main__": main()
