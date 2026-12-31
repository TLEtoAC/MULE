"""Exercise Flask upload, worker subprocess, saved review artifacts and graph routes."""
import io
import json
from pathlib import Path
import tempfile
import time

import pandas as pd
import pytest

from backend import server


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(server, "jobs", {})
    for name in ("MANTA_MODEL","MANTA_THRESHOLD","MANTA_GNN"):
        monkeypatch.delenv(name,raising=False)
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as root:
        monkeypatch.setattr(server, "UPLOAD_DIR", root)
        with server.app.test_client() as api:
            yield api


def upload(client, content):
    response = client.post("/upload", data={"file":(io.BytesIO(content.encode()),"statement.csv")})
    assert response.status_code == 202
    job = response.json["jobId"]
    end = time.monotonic()+120
    while time.monotonic()<end:
        result = client.get("/status/"+job).json
        if result["status"] in ("complete","error"):
            return job, result
        time.sleep(.1)
    pytest.fail("Timed out waiting for worker")


def test_upload_to_graph(client,monkeypatch):
    assert client.get("/health").json["pipeline"]=="MANTA"
    monkeypatch.setenv("MANTA_THRESHOLD","0.1")
    rows = ["sender,receiver,direction,amount,timestamp,label"]
    for i in range(8):
        rows.extend([f"001,x{i},in,100,{i*20+1},mule",
                     f"001,NA,out,95,{i*20+2},mule", f"NA,001,in,95,{i*20+2},normal"])
    job,status = upload(client,"\n".join(rows))
    assert status["status"]=="complete",status
    assert all(s["progress"]==100 for s in status["stages"].values())
    url = "/workspace/"+job
    view = client.get(url).json
    assert view["payments"]==16 and view["volume"]==1560
    assert view["report"]["selected"]=="MANTA"
    assert view["report"]["evaluation"]["MANTA"]["uploaded"]["accounts"]==2
    owners = {a["account_id"]:a for a in view["accounts"]}
    assert set(owners)=={"001","NA"}
    assert owners["001"]["inflow"]==800 and owners["001"]["outflow"]==760
    assert owners["001"]["partners"]==9 and owners["001"]["entries"]==16
    flows = client.get(url+"/flows?account=001").json
    assert flows["payments"][0][1:]==["x0","001",100.]
    assert flows["paths"] and len(flows["payments"])==16
    assert client.get(url+"/flows?account=x0").status_code==200
    assert client.get(url+"/flows?account=absent").status_code==404
    graph = client.post("/process?jobId="+job).json
    assert graph["metadata"]["totalAccounts"]==2
    assert graph["edges"] and graph["chains"]
    assert {n["id"] for n in graph["nodes"]} >= {"001","NA"}
    json.dumps(graph,allow_nan=False)
    report = pd.read_csv(Path(server.UPLOAD_DIR)/job/"results"/"confirmed_mule_chains.csv")
    assert report.dominant_flow.str.contains("001").any()


def test_no_path_and_invalid_upload(client,monkeypatch):
    monkeypatch.setenv("MANTA_GNN","0")
    job,status = upload(client,"src,dst,amount,time\n001,002,3,1\n")
    assert status["status"]=="complete",status
    view = client.get("/workspace/"+job).json
    assert view["report"]["evaluation"]["MANTA"]["uploaded"] is None
    assert view["report"]["gnn"] is False
    graph = client.post("/process?jobId="+job).json
    assert graph["edges"]==[] and graph["chains"]==[]
    json.dumps(graph,allow_nan=False)
    job,status = upload(client,"sender,receiver,direction,amount,timestamp\na,b,unknown,2,1\n")
    assert status["status"]=="error" and "direction" in status["error"]
    assert client.get("/workspace/"+job).status_code==404
