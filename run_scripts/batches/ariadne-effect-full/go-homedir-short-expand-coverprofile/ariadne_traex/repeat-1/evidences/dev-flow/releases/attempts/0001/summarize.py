import sys, json

d = json.load(sys.stdin)
nm = d.get("normal_metrics") or {}
em = d.get("error_metrics") or {}
print("status=%s stage=%s prog=%s elapsed=%s err=%s failed_stages=%s incident=%s observed=%s" % (
    d.get("status"),
    d.get("current_stage"),
    nm.get("progress_percent"),
    nm.get("elapsed_seconds"),
    em.get("error_count"),
    em.get("failed_stage_count"),
    em.get("incident"),
    d.get("observed_at"),
))
