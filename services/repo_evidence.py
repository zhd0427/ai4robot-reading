"""Inspect public repository documentation without checking out code."""
import base64
import json
import re
import urllib.request

from services.reproduction_evidence import hardware_clues

MARKERS = {
    "安装": r"\b(pip install|conda env|uv sync|installation|getting started)\b",
    "数据": r"\b(dataset|datasets|training data)\b",
    "权重": r"\b(weights|pretrained|checkpoint|checkpoints)\b",
    "评测": r"\b(evaluation|benchmark|evaluate)\b",
}

def inspect(repo, timeout=10):
    name = repo["name"]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",name) or any(p in (".","..") for p in name.split("/")):
        raise ValueError("无效的 GitHub 仓库标识")
    req = urllib.request.Request("https://api.github.com/repos/"+name+"/readme",
                                 headers={"User-Agent":"AI4Robot","Accept":"application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req,timeout=timeout) as response:
            doc = json.loads(response.read(500_000))
        decoded = base64.b64decode(doc["content"]).decode("utf-8",errors="replace")[:100000]
    except (ValueError,OSError,KeyError,TypeError):
        raise RuntimeError("无法核查 README，文档证据保持未知") from None
    evidence = {}
    for label, pattern in MARKERS.items():
        hit = re.search(pattern, decoded, flags=re.IGNORECASE)
        if hit:
            evidence[label] = " ".join(decoded[max(0,hit.start()-32):hit.end()+70].split())
    return dict(repo,readme=repo["url"]+"#readme", evidence=evidence,
                hardware=hardware_clues(decoded,"仓库 README"),
                paper_urls=sorted({url.rstrip(".,;:") for url in re.findall(
                    r"https://(?:arxiv\.org/(?:abs|pdf|html)/[\w./-]+|doi\.org/10\.\d{4,9}/[^\s<>()\]]+)",
                    decoded,re.IGNORECASE)})[:20])

def score(repo):
    license_declared = repo.get("license") not in (None,"","未知","NOASSERTION")
    evidence = repo.get("evidence",{})
    return len(evidence) + int(license_declared), license_declared
