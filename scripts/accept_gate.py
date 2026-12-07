#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""accept_gate —— 自我改动的事前验收闸（PACE 的 acceptor）。

为什么存在：自演化系统都盯着「怎么提出改动」，没人管「谁批准落盘」。
「分数涨了就保留」在噪声估计上反复用 = 无控制的多重比较（PACE 2606.08106）；
自演化还会非单调地侵蚀旧能力（2605.09315），局部有用的更新会延续成
后续任务里的坏行为（SEABench 2609.35596）。

本闸不判断改动好不好，只判断「你有没有拿出能判断的证据」。
两种证据二选一：
  A. A/B 对照：同情境有它/无它成对比较，换位置盲评 + 对照组，评委异模型。
  B. 可复跑探针：一条命令，能在改动前后各跑一次，输出可比对的数字或 PASS/FAIL。

没有证据就拒绝，退出码 2。这是事前闸——事后还有 evolve_ledger 的 7 天裁决。

用法：
  python scripts/accept_gate.py --change "SOUL 加可以说不" \
      --evidence ab --probe "python scripts/stop_eval.py --corpus 0" \
      --why "零拒绝比谄媚更假"
  python scripts/accept_gate.py --change "..." --evidence ab --ab-file <path>
  python scripts/accept_gate.py --check   # 检查本闸是否被任何 cron/hook 接上
"""
from __future__ import annotations
import argparse, datetime, json, os, re, sys
from _h import HOME

LEDGER = os.path.join(HOME, "persona", "accept-gate.jsonl")
CRON = os.path.join(HOME, "cron", "jobs.json")
HOOK = os.path.join(HOME, "scripts", "ammo-hook.py")

def load():
    if not os.path.exists(LEDGER):
        return []
    out = []
    for line in open(LEDGER, encoding="utf-8"):
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except Exception as e:
                print(f"[warn] 台账坏行跳过：{e}", file=sys.stderr)
    return out

def check_wiring():
    """回答『谁在调用本闸』。没接上就明说，别假装它在自动跑。"""
    wired = []
    if os.path.exists(CRON):
        raw = open(CRON, encoding="utf-8").read()
        if "accept_gate" in raw:
            wired.append("cron/jobs.json")
    if os.path.exists(HOOK):
        raw = open(HOOK, encoding="utf-8").read()
        if "accept_gate" in raw:
            wired.append("scripts/ammo-hook.py")
    print("调用方：" + ("、".join(wired) if wired else "无——本闸目前只能手动调用，不自动拦截"))
    print("落盘路径：" + LEDGER)
    return 0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--change", help="改动的简短描述")
    ap.add_argument("--evidence", choices=["ab", "probe"], help="证据类型")
    ap.add_argument("--ab-file", help="A/B 对照产物路径（evidence=ab 时必须）")
    ap.add_argument("--probe", help="可复跑探针命令（evidence=probe 时必须）")
    ap.add_argument("--why", default="", help="为什么改")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        return check_wiring()

    if not a.change:
        print("拒绝：没有 --change，不知道要验什么。", file=sys.stderr)
        return 2
    if a.evidence == "ab":
        if not a.ab_file or not os.path.exists(a.ab_file):
            print(f"拒绝：evidence=ab 但对照产物不存在：{a.ab_file}", file=sys.stderr)
            return 2
        size = os.path.getsize(a.ab_file)
        if size < 40:
            print(f"拒绝：对照产物只有 {size} 字节，不像真做了成对比较。", file=sys.stderr)
            return 2
        detail = f"ab:{a.ab_file} ({size}B)"
    elif a.evidence == "probe":
        if not a.probe or "python" not in a.probe and "node" not in a.probe:
            print("拒绝：evidence=probe 但没给可复跑命令（python/node）。", file=sys.stderr)
            return 2
        detail = f"probe:{a.probe}"
    else:
        print("拒绝：必须声明 --evidence ab 或 --evidence probe。", file=sys.stderr)
        print("『我觉得更好』不是证据——自评有 self-preference bias。", file=sys.stderr)
        return 2

    rec = {
        "ts": datetime.datetime.now().isoformat(timespec="seconds"),
        "change": a.change,
        "why": a.why,
        "evidence": a.evidence,
        "detail": detail,
        "gate": "PASS",
    }
    with open(LEDGER, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"放行：{a.change}")
    print(f"  证据：{detail}")
    print("  事后仍要走 evolve_ledger verify，7 天后再裁决一次。")
    return 0

if __name__ == "__main__":
    sys.exit(main())
