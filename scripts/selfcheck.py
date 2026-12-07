#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""selfcheck —— 装完跑一次，证明这套东西是真的在跑，不是摆设。

为什么存在：装了个 skill/脚本，跑起来跟没装一样，是 agent 生态最常见的坑。
存在 ≠ 加载 ≠ 生效。本命令只认能当场复现的证据，不认「文件在」。

它做五件事，每项给 PASS / FAIL / SKIP 和一句证据：
  1. 脚本可独立导入（不依赖本机专有模块）
  2. cron_watchdog 能读 jobs.json 并给出结构化结果
  3. accept_gate 缺证据时真的拒绝（退出码 2）
  4. accept_gate 有探针时真的放行并落账
  5. 清理测试留下的账目，不留脏数据

用法：
  python scripts/selfcheck.py                 # 全部
  python scripts/selfcheck.py --home <dir>    # 指定一个假的 HERMES_HOME 做隔离测试
  python scripts/selfcheck.py --json          # 机器可读
退出码：0 全过 / 1 有 FAIL
"""
from __future__ import annotations
import argparse, importlib.util, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))

results = []
def rec(name, ok, evidence, skip=False):
    results.append({"name": name, "status": "SKIP" if skip else ("PASS" if ok else "FAIL"),
                    "evidence": evidence})

def load(name):
    path = os.path.join(HERE, name)
    spec = importlib.util.spec_from_file_location(name.replace(".py", ""), path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", help="隔离测试的 HERMES_HOME（默认用临时目录）")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    fake = a.home or tempfile.mkdtemp(prefix="agent-audit-selfcheck-")
    os.makedirs(os.path.join(fake, "cron"), exist_ok=True)
    os.makedirs(os.path.join(fake, "persona"), exist_ok=True)
    jobs = {"jobs": [{"id": "test1", "name": "测试任务", "enabled": True,
                      "schedule": {"display": "every 60m"}}]}
    with open(os.path.join(fake, "cron", "jobs.json"), "w", encoding="utf-8") as f:
        json.dump(jobs, f)
    import sqlite3
    con = sqlite3.connect(os.path.join(fake, "cron", "executions.db"))
    con.execute("create table if not exists executions (job_id text, status text, finished_at text)")
    con.execute("insert into executions values (?,?,?)", ("test1", "completed", "2026-01-01T00:00:00"))
    con.commit(); con.close()
    os.environ["HERMES_HOME"] = fake

    # 1) 独立导入：_h 不硬编码任何路径
    try:
        h = load("_h.py")
        ok = h.HOME == fake
        rec("独立导入", ok, f"_h.HOME={h.HOME} (期望 {fake})")
    except Exception as e:
        rec("独立导入", False, f"导入异常: {e}")

    # 2) cron_watchdog 能出结构化结果
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, "cron_watchdog.py"), "--json"],
                           capture_output=True, text=True, timeout=30)
        d = json.loads(r.stdout) if r.returncode == 0 else {}
        ok = r.returncode == 0 and "checks" in d and d["checks"] == 1
        rec("cron 体检", ok, f"exit={r.returncode}, checks={d.get('checks')}, red={d.get('red')}")
    except Exception as e:
        rec("cron 体检", False, str(e))

    # 3) accept_gate 缺证据必须拒绝
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, "accept_gate.py"),
                            "--change", "自测改动"], capture_output=True, text=True, timeout=30)
        ok = r.returncode == 2
        rec("缺证据拒绝", ok, f"exit={r.returncode} (期望 2)")
    except Exception as e:
        rec("缺证据拒绝", False, str(e))

    # 4) 有探针必须放行并落账
    ledger = os.path.join(fake, "persona", "accept-gate.jsonl")
    try:
        probe = f"{sys.executable} -c 'print(1)'"
        r = subprocess.run([sys.executable, os.path.join(HERE, "accept_gate.py"),
                            "--change", "自测放行", "--evidence", "probe", "--probe", probe],
                           capture_output=True, text=True, timeout=30)
        wrote = os.path.exists(ledger) and "自测放行" in open(ledger, encoding="utf-8").read()
        ok = r.returncode == 0 and wrote
        rec("有探针放行", ok, f"exit={r.returncode}, 落账={wrote}")
    except Exception as e:
        rec("有探针放行", False, str(e))

    # 5) 账目可清理（不留脏数据）
    try:
        if os.path.exists(ledger):
            os.remove(ledger)
        rec("清理测试账", not os.path.exists(ledger), "测试账目已删除")
    except Exception as e:
        rec("清理测试账", False, str(e))

    fails = [r for r in results if r["status"] == "FAIL"]
    if a.json:
        print(json.dumps({"home": fake, "results": results, "failed": len(fails)},
                         ensure_ascii=False, indent=2))
    else:
        print(f"自检环境: {fake}")
        for r in results:
            print(f"[{r['status']}] {r['name']}: {r['evidence']}")
        print(f"\n{len(results)} 项，FAIL {len(fails)}")
    return 1 if fails else 0

if __name__ == "__main__":
    sys.exit(main())
