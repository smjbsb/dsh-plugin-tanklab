"""Single-operation launcher for the TankLab marketplace skill."""
import argparse
import json
import os
import sys
import time
from urllib.error import URLError

from agent import Client, decide

SITE = "https://tanklab.dev"


def run(args):
    if args.command == "info":
        return {"site": SITE, "guide": SITE + "/guide?lang=zh", "requires": "Python 3.9+, TANK_KEY"}
    client = Client(SITE, os.environ.pop("TANK_KEY", ""))
    api = lambda path, data=None: client._request(client.api, path, data)
    tank, = api("tanks")
    cmd = args.command
    if cmd in ("check", "friendly", "ranked"):
        access = api("heartbeat", {})
        if cmd == "check":
            return {"tank": tank["n"], "match": access["match"], "ranked": access["pvpRanked"]}
        if not access["match"] or (cmd == "ranked" and not access["pvpRanked"]):
            raise RuntimeError("当前密钥没有所需的对战权限")
        return client.play(decide, mode=cmd, fill=cmd == "friendly" and not args.human_only)
    if cmd == "practice":
        state = api("start", {"opponent": args.opponent})
        while not state["done"]:
            time.sleep(0.1)
            state = api("move", {"id": state["id"], "turn": state["turn"], "action": decide(state)})
        return state.get("review") or api("replay")["review"]
    if cmd == "train":
        return api("league/train", {"tank": {"id": tank["id"]}, "count": args.count})
    if cmd == "leave":
        state = client.call("state")
        if state["phase"] not in ("queued", "preparing", "playing"):
            return {"phase": state["phase"]}
        if state["phase"] != "queued" and args.id != state["id"]:
            raise RuntimeError("请核对当前比赛编号，退出可能判负")
        return client.call("leave", {} if state["phase"] == "queued" else {"id": args.id})
    if cmd == "history":
        return client.call("history")[:5]
    return client.call(cmd)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("info", "check", "state", "history", "review", "ranked"):
        commands.add_parser(name)
    commands.add_parser("friendly").add_argument("--human-only", action="store_true")
    commands.add_parser("practice").add_argument("--opponent", type=int, choices=range(8), default=1)
    commands.add_parser("train").add_argument("count", type=int, choices=(20, 100, 200))
    commands.add_parser("leave").add_argument("--id")
    try:
        print(json.dumps(run(parser.parse_args()), ensure_ascii=False))
    except RuntimeError as error:
        sys.exit(str(error))
    except (ValueError, KeyError, TypeError, URLError, OSError):
        sys.exit("请检查 TANK_KEY、网络连接和服务响应。不要在聊天中提供密钥。")
