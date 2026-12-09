"""Optional on-node ROS 2 graph snapshot. Importing the module does not connect."""
import argparse
from datetime import datetime, timezone
import json
import re
import time

def parse_snapshot(raw):
    if len(raw) > 500_000:
        raise ValueError("快照过大")
    doc = json.loads(raw)
    if not isinstance(doc,dict) or doc.get("schema") != 1 or not isinstance(doc.get("topics"), list):
        raise ValueError("不支持的 ROS2 快照")
    topics = []
    for row in doc["topics"][:1000]:
        if not isinstance(row,dict):
            raise ValueError("无效 topic 行")
        name, types = row.get("name"), row.get("types")
        if not isinstance(name,str) or not re.fullmatch(r"/[A-Za-z0-9_/]+",name) or not isinstance(types,list):
            raise ValueError("无效 topic 元信息")
        topics.append({"name":name,"types":", ".join(str(t)[:200] for t in types[:8])})
    return {"captured":str(doc.get("captured",""))[:60],"topics":topics}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorized-read-only", action="store_true")
    args = parser.parse_args()
    if not args.authorized_read_only:
        parser.error("请取得现场授权，并在目标节点明确启用只读图查询")
    import rclpy
    rclpy.init(args=[])
    node = None
    try:
        node = rclpy.create_node("ai4robot_graph_snapshot", enable_rosout=False, start_parameter_services=False)
        until = time.monotonic() + 2
        while time.monotonic() < until:
            rclpy.spin_once(node, timeout_sec=0.2)
        print(json.dumps({"schema":1,"captured":datetime.now(timezone.utc).isoformat(),
                          "topics":[{"name":n,"types":t} for n,t in node.get_topic_names_and_types()]}))
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.shutdown()

if __name__ == "__main__":
    main()
