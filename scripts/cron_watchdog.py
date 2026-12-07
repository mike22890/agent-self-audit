#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cron_watchdog —— 定时任务的静默失败体检。只读，不改任何 cron 配置。

为什么存在：本机 16 个启用 job 全没 monitor_script，148 次执行里 17 败 2 错过，
「改进闭环」只有失败没有成功。定时 agent 最怕的不是报错，是「没跑」和
「green succeeded 但跳过了主任务」——退出码 0 说明不了什么。

判据（全部能从现有文件算出来，不联网不烧 token）：
  1. 从未成功：有 failed 无 completed
  2. 失败率过高：failed / (completed+failed+missed) > 阈值
  3. 过期未跑：next_run_at 早于当前时间超过宽限期（interval 类尤其会卡）
  4. 排期但零记录：enabled 但在 executions 表查无此人
  5. 无心跳核验：monitor_script/monitor_url 皆空，静默失败无信号

异常一律抛出，不吞。时间解析是唯一容错点，解析失败会打印计数暴露。

用法：
  python scripts/cron_watchdog.py              # 全部
  python scripts/cron_watchdog.py --strict     # 有 RED 返回 1
  python scripts/cron_watchdog.py --json       # 机器可读
"""
from __future__ import annotations
import argparse, datetime, json, os, sqlite3, sys
from collections import defaultdict
from _h import HOME

JOBS = os.path.join(HOME, "cron", "jobs.json")
DB = os.path.join(HOME, "cron", "executions.db")
FAIL_RATE_RED = 0.30
FAIL_RATE_YEL = 0.15
STALE_HOURS = 48

results = []
def rec(job, level, why, detail=""):
    results.append({"job": job, "level": level, "why": why, "detail": detail})

def parse_dt(s):
    if not s:
        return None
    try:
        return datetime.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except Exception:
        return None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    jobs = json.load(open(JOBS, encoding="utf-8"))
    if isinstance(jobs, dict):
        jobs = jobs.get("jobs", [])
    con = sqlite3.connect(DB)
    hist = defaultdict(lambda: defaultdict(int))
    for jid, st, n in con.execute("select job_id,status,count(*) from executions group by job_id,status"):
        hist[jid][st] = n
    # 失败率只看最近 10 次：全局历史会把 10-11 月余额墙的旧失败一直算到今天，
    # 早已恢复的任务就被误报成 RED。近窗才能反映「现在还在不在失败」。
    recent = defaultdict(list)
    for jid, st in con.execute("select job_id,status from executions order by finished_at desc"):
        if len(recent[jid]) < 10:
            recent[jid].append(st)

    now = datetime.datetime.now(datetime.timezone.utc)
    enabled = [j for j in jobs if j.get("enabled", True)]
    stale_checked = 0
    for j in enabled:
        name = j.get("name") or j.get("id", "?")[:12]
        jid = j.get("id", "")
        h = hist.get(jid, {})
        done, fail, miss = h.get("completed", 0), h.get("failed", 0), h.get("missed", 0)
        total = done + fail + miss

        if total == 0:
            # interval 类首跑 = created_at + interval，没到就是正常的（jobs.json 的注释也这么说）
            created = parse_dt(j.get("created_at"))
            nxt0 = parse_dt(j.get("next_run_at"))
            if nxt0 and nxt0.tzinfo is None:
                nxt0 = nxt0.replace(tzinfo=datetime.timezone.utc)
            if created and nxt0 and nxt0 > now:
                rec(name, "OK", "首跑未到，非故障", f"next_run_at={j.get('next_run_at')[:19]}")
            else:
                rec(name, "RED", "排期但零执行记录", "job 已启用，executions 表查无此人，且首跑时间已过")
            continue
        # 从未成功看全历史（真修不好的），失败率看最近 10 次（旧余额墙不算现在的病）
        # 从未成功：单次失败不算（脚本可能已修好），连续 2 次以上才算真修不好
        if done == 0 and fail > 0:
            if fail >= 2:
                rec(name, "RED", "从未成功且多次失败", f"failed={fail}, completed=0")
            else:
                rec(name, "YEL", "唯一一次执行失败", f"failed={fail}, completed=0（脚本可能已修，下次跑验证）")
                continue
        win = [s for s in recent.get(jid, []) if s in ("completed", "failed", "missed")]
        recent_fail = sum(1 for s in win if s == "failed")
        rate = recent_fail / len(win) if win else 0
        # 低频任务（月/双周）3 次里 1 败是噪声，不是病。小样本改用绝对次数。
        # 只有「连续失败多次」或「高频任务比率过高」才是 RED。
        if len(win) < 5:
            consec = 0
            for s in recent.get(jid, []):
                if s == "failed":
                    consec += 1
                elif s == "completed":
                    break
            if consec >= 2:
                rec(name, "RED", "连续失败", f"最近连败 {consec} 次")
            elif recent_fail:
                rec(name, "YEL", "小样本有失败", f"最近 {len(win)} 次里 {recent_fail} 败（次数少，不定性）")
        elif rate > FAIL_RATE_RED:
            rec(name, "RED", "近期失败率过高", f"最近 {len(win)} 次里 {recent_fail} 败={rate:.0%}")
        elif rate > FAIL_RATE_YEL:
            rec(name, "YEL", "近期失败率偏高", f"最近 {len(win)} 次里 {recent_fail} 败={rate:.0%}")
        elif miss and fail == 0:
            rec(name, "YEL", "历史有错过记录", f"missed={miss}")

        nxt = parse_dt(j.get("next_run_at"))
        if nxt:
            stale_checked += 1
            if nxt.tzinfo is None:
                nxt = nxt.replace(tzinfo=datetime.timezone.utc)
            if (now - nxt).total_seconds() > STALE_HOURS * 3600:
                rec(name, "YEL", "排期时间已过期", f"next_run_at={j.get('next_run_at')}")

        if not j.get("monitor_script") and not j.get("monitor_url"):
            rec(name, "YEL", "无心跳核验", "monitor_script/monitor_url 皆空；静默失败无信号")

    con.close()
    red = [r for r in results if r["level"] == "RED"]
    yel = [r for r in results if r["level"] == "YEL"]
    if a.json:
        print(json.dumps({"checks": len(enabled), "stale_checked": stale_checked,
                          "red": len(red), "yel": len(yel), "items": results},
                         ensure_ascii=False, indent=2))
    else:
        print(f"检查 {len(enabled)} 个启用 job；过期判据实际生效 {stale_checked} 个（0 说明时间字段解析全废）。")
        for r in red + yel:
            print(f"[{r['level']}] {r['job']}: {r['why']}" + (f" :: {r['detail']}" if r["detail"] else ""))
        print(f"\nRED {len(red)} / YEL {len(yel)}")
    if a.strict and red:
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
