#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""install_check —— 验「装了之后模型会不会真的想起来用」。selfcheck 只验脚本能跑，
本脚本验另外两件：skill 元数据契约、行为契约是否写进了 agent 的启动指令文件。

三态，缺一不可：
  1. 脚本能跑        -> selfcheck.py
  2. skill 可被发现  -> 本脚本检查 frontmatter + 触发词
  3. 行为契约在场    -> 本脚本扫描常见 agent 指令文件是否含 AGENTS.snippet 的标记段

用法：
  python scripts/install_check.py                       # 扫当前目录下的常见指令文件
  python scripts/install_check.py --agents-file <path>  # 指定一个指令文件
  python scripts/install_check.py --json
退出码：0 全过 / 1 有 FAIL
"""
from __future__ import annotations
import argparse, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SKILL = os.path.join(ROOT, "skill", "SKILL.md")
CONTRACT_MARK = "## Self-audit"
CONTRACT_HINT = "accept_gate.py"
AGENT_FILES = ["AGENTS.md", "CLAUDE.md", ".cursorrules", "SOUL.md"]

results = []
def rec(name, ok, evidence):
    results.append({"name": name, "status": "PASS" if ok else "FAIL", "evidence": evidence})

def check_skill():
    if not os.path.isfile(SKILL):
        rec("skill 存在", False, "skill/SKILL.md 不存在")
        return
    s = open(SKILL, encoding="utf-8").read()
    fm = re.match(r"^---\n(.*?)\n---", s, re.S)
    ok_fm = bool(fm)
    rec("frontmatter 契约", ok_fm, "有 YAML frontmatter" if ok_fm else "缺 --- 包裹的 frontmatter")
    if not fm:
        return
    block = fm.group(1)
    has_name = bool(re.search(r"^name:\s*\S+", block, re.M))
    has_desc = bool(re.search(r"^description:\s*\S+", block, re.M))
    rec("name+description", has_name and has_desc,
        f"name={has_name}, description={has_desc}")
    # 触发词：描述里要含模型能认出的场景词，不是自造 marketing 词
    triggers = ["add", "rule", "skill", "change", "scheduled", "silent"]
    missing = [t for t in triggers if t not in block.lower()]
    rec("触发词覆盖", not missing, f"缺={missing}" if missing else "六个场景词全在")

def check_contract(paths):
    found = []
    for p in paths:
        if os.path.isfile(p):
            try:
                s = open(p, encoding="utf-8", errors="replace").read()
                if CONTRACT_MARK in s and CONTRACT_HINT in s:
                    found.append(os.path.basename(p))
            except Exception:
                pass
    ok = bool(found)
    rec("行为契约在场", ok,
        "已装进: " + ", ".join(found) if ok
        else "未在任何启动指令文件找到「## Self-audit」+ accept_gate.py；skill 不会被想起来")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agents-file", action="append", default=[])
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    check_skill()
    candidates = a.agents_file or [os.path.join(ROOT, f) for f in AGENT_FILES]
    check_contract(candidates)
    if a.json:
        print(json.dumps({"results": results, "failed": sum(1 for r in results if r["status"] == "FAIL")},
                         ensure_ascii=False, indent=2))
    else:
        for r in results:
            print(f"[{r['status']}] {r['name']}: {r['evidence']}")
        print(f"\n{len(results)} 项，FAIL {sum(1 for r in results if r['status']=='FAIL')}")
    return 1 if any(r["status"] == "FAIL" for r in results) else 0

if __name__ == "__main__":
    sys.exit(main())
