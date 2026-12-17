import json, sys
d = json.load(open(sys.argv[1]))
nm = d.get("normal_metrics") or {}
em = d.get("error_metrics") or {}
inc = em.get("incident") or {}
print(f"{d.get('observed_at')} status={d.get('status')} stage={d.get('current_stage')} "
      f"prog={nm.get('progress_percent')} err={em.get('error_count')} "
      f"stop={inc.get('requires_stop')}")
