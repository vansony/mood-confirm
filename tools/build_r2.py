"""무드컷 컨펌 페이지 2차 빌드 (맥에서 실행).

사용: python3 -I build_r2.py <-최종검토 폴더> <mood-confirm 저장소 폴더> <template_r2.html>
- -최종검토 폴더는 읽기만 함(파일 복사만, 이동·삭제·이름변경 없음).
- 어제 페이지(index.html의 CUTS, img/)를 기준으로 컷별 1차/2차를 나눔:
  * 폴더 파일 sha256 == 어제 페이지 이미지 → 1차(그대로)
  * 어제 페이지에 없던 파일 → 2차 피드백 수정 (img/NN_mood_K.jpg 로 복사, 이름 겹치면 _r2)
  * 어제 1차 이미지가 폴더에 없음: 같은 번호 파일이 있으면 '최종검토에서 수정됨', 없으면 '최종검토에서 뺀 컷'(흐리게)
- index.html 을 새로 쓰고, 분류 결과를 build_report.tsv 로 남김. git 은 건드리지 않음.
"""
import hashlib, json, os, re, shutil, sys, unicodedata
from datetime import datetime, timezone

folder, repo, tpl = sys.argv[1], sys.argv[2], sys.argv[3]
img = os.path.join(repo, "img")
TODAY = "2026-12-21T15:00:00Z"  # 12-22 00:00 한국시간. 이 전에 저장된 파일은 2차로 안 봄(바이트만 다른 같은 그림 포함)
PASSED = {"04", "05", "18", "30", "32", "33", "34", "37", "38", "40", "46", "47"}
P0 = "마스걸 아플리케 후드집업 · 네이비"
nfc = lambda s: unicodedata.normalize("NFC", s)
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()

# 1) 어제 페이지 CUTS 읽기
html = open(os.path.join(repo, "index.html"), encoding="utf-8").read()
a = html.index("const CUTS = ["); b = html.index("];", a)
cuts = []
for line in html[a:b].split("\n"):
    m = re.search(r'"?n"?\s*:\s*"(\d{2})"', line)
    if not m:
        continue
    g = lambda key: (re.search(r'"?%s"?\s*:\s*"([^"]+)"' % key, line) or [None, None])[1]
    gens = re.findall(r'\["(\d{2}_mood_\d+\.jpg)",\s*"(최종무드컷_\d+)"\]', line)
    cuts.append({"n": m.group(1), "p": g("p") or P0, "ex": g("ex"), "fit": g("fit"), "y": gens})
iv = re.search(r"const IMGV = (\{[^}]*\});", html)
IMGV = json.loads(iv.group(1)) if iv else {}
yhash = {}
for c in cuts:
    for f, l in c["y"]:
        yhash[sha(os.path.join(img, f))] = f

# 2) -최종검토 무드컷 읽기
fol = {}
for name in os.listdir(folder):
    n = nfc(name)
    m = re.match(r"(\d{2})[_\-].*최종무드컷[_\-](\d+)\.(jpe?g|png)$", n, re.I)
    p = os.path.join(folder, name)
    if not m or not os.path.isfile(p):
        continue
    st = os.stat(p)
    fol.setdefault(m.group(1), []).append({"name": n, "path": p, "k": int(m.group(2)), "ext": m.group(3).lower(),
        "h": sha(p), "mt": datetime.fromtimestamp(st.st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})

report, out = [], []
for c in cuts:
    n = c["n"]; files = sorted(fol.get(n, []), key=lambda x: x["k"])
    new = [x for x in files if x["h"] not in yhash and x["mt"] >= TODAY]
    present = {x["h"] for x in files}
    oldk = {x["k"] for x in files if x not in new}
    ks = {x["k"] for x in new}
    r1, r2 = [], []
    for f, l in c["y"]:
        h = sha(os.path.join(img, f)); k = int(re.search(r"_(\d+)\.", f).group(1))
        e = {"f": f, "l": l}
        if h in present or k in oldk:
            report.append([n, "1차", l, f, "폴더에 그대로 있음" if h in present else "폴더에 있음(바이트만 다름, 12-21 이전 파일)"])
        elif k in ks:
            e["edited"] = 1; report.append([n, "1차", l, f, "같은 번호 파일이 바뀜 → 새 파일은 2차"])
        else:
            e["gone"] = 1; report.append([n, "1차", l, f, "폴더에서 빠짐(흐리게 표시)"])
        r1.append(e)
    for x in files:
        if x["h"] in yhash:
            continue
        if x not in new:
            report.append([n, "참고", x["name"], "", f"어제 페이지와 바이트만 다르고 12-21 이전 파일 → 1차로 봄 ({x['mt']})"]); continue
        base = f"{n}_mood_{x['k']}"
        dst = base + ".jpg"
        while os.path.exists(os.path.join(img, dst)) and sha(os.path.join(img, dst)) != x["h"]:
            base += "_r2"; dst = base + ".jpg"
        if x["ext"] != "jpg" and x["ext"] != "jpeg":
            report.append([n, "확인", x["name"], "", "jpg 아님, 건너뜀"]); continue
        if not os.path.exists(os.path.join(img, dst)):
            shutil.copyfile(x["path"], os.path.join(img, dst))
        r2.append({"f": dst, "l": f"최종무드컷_{x['k']}", "r2": 1})
        report.append([n, "2차", f"최종무드컷_{x['k']}", dst, f"{x['name']} (수정시각 {x['mt']})"])
    out.append({"n": n, "p": c["p"], "ex": c["ex"], "fit": c["fit"], "passed": n in PASSED, "r1": r1, "r2": r2})

t = open(tpl, encoding="utf-8").read()
t = t.replace("/*CUTS*/[]", json.dumps(out, ensure_ascii=False, indent=0))
t = t.replace("/*IMGV*/{}", json.dumps(IMGV))
open(os.path.join(repo, "index.html"), "w", encoding="utf-8").write(t)
with open(os.path.join(repo, "..", "build_report.tsv"), "w", encoding="utf-8") as fp:
    fp.write("컷\t구분\t라벨\t페이지 파일\t비고\n")
    for r in report:
        fp.write("\t".join(r) + "\n")
miss = [f for c in out for f in [c["ex"], c["fit"]] + [g["f"] for g in c["r1"] + c["r2"]] if f and not os.path.exists(os.path.join(img, f))]
print(f"컷 {len(out)}, 1차 {sum(len(c['r1']) for c in out)}장, 2차 {sum(len(c['r2']) for c in out)}장, 통과컷 {sum(c['passed'] for c in out)}")
print("없는 이미지:", miss or "없음")
print("분류표:", os.path.abspath(os.path.join(repo, "..", "build_report.tsv")))
