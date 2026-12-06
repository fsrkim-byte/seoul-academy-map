"""supabase/003~007 SQL 을 한 파일(supabase/all_003_to_007.sql)로 합친다.
사용법: python3 scripts/concat_sql.py   (원본 SQL 을 고친 뒤 다시 돌리면 된다)
"""
import glob, os

root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "supabase")
files = sorted(f for f in glob.glob(os.path.join(root, "0*.sql")) if "003" <= os.path.basename(f)[:3] <= "007")
out = ["-- 003~007 을 순서대로 합친 파일입니다(scripts/concat_sql.py 로 생성, 직접 고치지 마세요).",
       "-- schema.sql 과 002_review_edit.sql 을 먼저 실행한 뒤, Supabase 대시보드 → SQL Editor → New query 에",
       "-- 이 파일 전체를 붙여넣고 Run 하세요. 여러 번 실행해도 됩니다. 끝나면 check.sql 로 확인하세요.", ""]
for f in files:
    out += [f"-- ===================== {os.path.basename(f)} =====================",
            open(f, encoding="utf-8").read().rstrip(), ""]
open(os.path.join(root, "all_003_to_007.sql"), "w", encoding="utf-8").write("\n".join(out) + "\n")
print("합침:", ", ".join(os.path.basename(f) for f in files))
