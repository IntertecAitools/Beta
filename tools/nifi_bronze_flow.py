"""PRISM step 1 (ingest): a NiFi flow that lands Beta's source files in the Ozone bronze zone.

    process group "Beta bronze ingest"
      GetFile      /opt/nifi/nifi-current/beta_inbox   (*.csv, the file is taken out of the inbox)
        | success
      PutS3Object  s3://warehouse/bronze/<table>/<table>.csv on the Ozone S3 gateway (ozone-s3g:9878)
        | failure  -> funnel "bronze failures" (kept in the queue, visible in the NiFi canvas)

build()  makes the group again from scratch (an earlier one of the same name is stopped and removed) and starts it.
ingest() puts files in the inbox and waits until every one is in bronze.

Ozone runs with security off: the S3 access key is a fixed label, not a secret. The NiFi password is read from the
container's environment by nifi_api and is never printed.

Usage: python -I tools/nifi_bronze_flow.py   (builds and starts the flow)
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nifi_api import Nifi  # noqa: E402
import ozone_s3  # noqa: E402

GROUP = "Beta bronze ingest"
CONTAINER = __import__("os").environ.get("BETA_STACK_PREFIX", "beta") + "-nifi"
INBOX = "/opt/nifi/nifi-current/beta_inbox"
UPLOAD = "/opt/nifi/nifi-current/beta_upload"
BUCKET = "warehouse"
AWS = dict(group="org.apache.nifi", artifact="nifi-aws-nar", version="2.4.0")
STD = dict(group="org.apache.nifi", artifact="nifi-standard-nar", version="2.4.0")
REV = {"version": 0}


def _docker(*args: str) -> str:
    return subprocess.run(["docker", *args], check=True, capture_output=True, text=True,
                          env={**__import__("os").environ, "MSYS_NO_PATHCONV": "1"}).stdout


def _remove_group(n: Nifi, root: str) -> None:
    for pg in n.call("GET", f"/process-groups/{root}/process-groups")["processGroups"]:
        if pg["component"]["name"] != GROUP:
            continue
        gid = pg["id"]
        n.call("PUT", f"/flow/process-groups/{gid}", {"id": gid, "state": "STOPPED"})
        n.call("PUT", f"/flow/process-groups/{gid}/controller-services", {"id": gid, "state": "DISABLED"})
        for _ in range(30):
            svcs = n.call("GET", f"/flow/process-groups/{gid}/controller-services?includeAncestorGroups=false")
            if all(s["component"]["state"] == "DISABLED" for s in svcs["controllerServices"]):
                break
            time.sleep(1)
        # queued flow files block the delete
        for c in n.call("GET", f"/process-groups/{gid}/connections")["connections"]:
            n.call("POST", f"/flowfile-queues/{c['id']}/drop-requests")
        time.sleep(2)
        pg = n.call("GET", f"/process-groups/{gid}")
        n.call("DELETE", f"/process-groups/{gid}?version={pg['revision']['version']}&disconnectedNodeAcknowledged=false")


def build() -> dict:
    n = Nifi()
    n.login()
    root = n.call("GET", "/flow/process-groups/root")["processGroupFlow"]["id"]
    _remove_group(n, root)
    _docker("exec", CONTAINER, "mkdir", "-p", INBOX, UPLOAD)
    gid = n.call("POST", f"/process-groups/{root}/process-groups",
                 {"revision": REV, "component": {"name": GROUP, "position": {"x": 0, "y": 0},
                  "comments": "PRISM step 1: Beta source files to the Ozone bronze zone"}})["id"]
    cred = n.call("POST", f"/process-groups/{gid}/controller-services", {"revision": REV, "component": {
        "name": "Ozone S3 access", "bundle": AWS,
        "type": "org.apache.nifi.processors.aws.credentials.provider.service.AWSCredentialsProviderControllerService",
        "properties": {"Access Key": "beta-nifi", "Secret Key": "ozone-security-off"}}})
    n.call("PUT", f"/controller-services/{cred['id']}/run-status", {"revision": cred["revision"], "state": "ENABLED"})

    def processor(name: str, typ: str, bundle: dict, x: int, y: int, props: dict, auto: list[str], every: str) -> str:
        p = n.call("POST", f"/process-groups/{gid}/processors", {"revision": REV, "component": {
            "name": name, "type": typ, "bundle": bundle, "position": {"x": x, "y": y}}})
        p = n.call("PUT", f"/processors/{p['id']}", {"revision": p["revision"], "component": {
            "id": p["id"], "config": {"properties": props, "autoTerminatedRelationships": auto,
                                      "schedulingPeriod": every}}})
        return p["id"]

    get = processor("Beta inbox", "org.apache.nifi.processors.standard.GetFile", STD, 0, 0, {
        "Input Directory": INBOX, "File Filter": r"[^\.].*\.csv", "Keep Source File": "false",
        "Recurse Subdirectories": "false", "Batch Size": "50"}, [], "5 sec")
    put = processor("Ozone bronze", "org.apache.nifi.processors.aws.s3.PutS3Object", AWS, 0, 250, {
        "Bucket": BUCKET, "Object Key": "bronze/${filename:substringBeforeLast('.')}/${filename}",
        "Region": "us-east-1", "AWS Credentials Provider service": cred["id"],
        "Endpoint Override URL": "http://ozone-s3g:9878", "use-path-style-access": "true",
        # Ozone maps STANDARD to three replicas; this stack has one datanode (REDUCED_REDUNDANCY = RATIS/ONE)
        "Storage Class": "ReducedRedundancy"}, ["success"], "0 sec")
    funnel = n.call("POST", f"/process-groups/{gid}/funnels",
                    {"revision": REV, "component": {"position": {"x": 600, "y": 300}}})["id"]

    def connect(src: str, src_type: str, dst: str, dst_type: str, rels: list[str], name: str) -> None:
        n.call("POST", f"/process-groups/{gid}/connections", {"revision": REV, "component": {
            "name": name, "source": {"id": src, "groupId": gid, "type": src_type},
            "destination": {"id": dst, "groupId": gid, "type": dst_type}, "selectedRelationships": rels}})

    connect(get, "PROCESSOR", put, "PROCESSOR", ["success"], "to bronze")
    connect(put, "PROCESSOR", funnel, "FUNNEL", ["failure"], "bronze failures")
    n.call("PUT", f"/flow/process-groups/{gid}", {"id": gid, "state": "RUNNING"})
    return {"group": gid, "processors": [get, put]}


def ingest(files: dict[str, Path], timeout: int = 600) -> dict:
    """Puts {table: csv path} in the NiFi inbox as <table>.csv and waits until each is in bronze."""
    for key in ozone_s3.list_keys(BUCKET, "bronze/"):
        if key.endswith(".csv") and key.split("/")[1] in files:
            ozone_s3.delete(BUCKET, key)
    with tempfile.TemporaryDirectory() as tmp:
        for name, p in files.items():
            shutil.copyfile(p, Path(tmp) / f"{name}.csv")
        _docker("cp", f"{tmp}/.", f"{CONTAINER}:{UPLOAD}")
    # moved in one step inside the container, so GetFile never sees a half-copied file
    _docker("exec", CONTAINER, "sh", "-c", f"mv {UPLOAD}/*.csv {INBOX}/")
    want = {f"bronze/{name}/{name}.csv" for name in files}
    t0 = time.time()
    while time.time() - t0 < timeout:
        have = set(ozone_s3.list_keys(BUCKET, "bronze/")) & want
        if have == want:
            return {"files": len(want), "seconds": round(time.time() - t0, 1), "via": "NiFi"}
        time.sleep(3)
    raise RuntimeError(f"NiFi landed {len(have)} of {len(want)} files in bronze within {timeout} s")


if __name__ == "__main__":
    print(build())
