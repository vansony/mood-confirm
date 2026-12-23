"""무드컷 컨펌 페이지 3차 빌드 (맥에서 실행).

사용: python3 -I build_r3.py <-최종검토 폴더> <mood-confirm 저장소 폴더> <template_r3.html> <r2_status.json>
- -최종검토 폴더와 그 안 [최종픽스] 폴더는 읽기만 함(이동·삭제·이름변경 없음, 저장소 img/ 로 복사만).
- 기준: 저장소 index.html (2차 페이지)의 CUTS 와 img/.
  * [최종픽스] 안 무드컷 = 통과. 2차 시트에서 '통과'인 장(처음부터 통과 컷은 전부)을 맨 위 통과 칸에 보여줌.
  * -최종검토 바로 아래 무드컷 중 2차 페이지에 없던 새 파일(2차 게시 이후 저장) = 3차 수정본.
  * 2차 페이지 이미지가 폴더 어디에도 없으면: 시트 메모가 있으면 흐리게('최종검토에서 뺀 컷'), 없으면 안 보임.
- index.html 을 새로 쓰고 분류표를 저장소 옆 build_report_r3.tsv 로 남김. git 은 건드리지 않음.
"""
import hashlib, json, os, re, shutil, sys, unicodedata
from datetime import datetime, timezone

folder, repo, tpl, stf = sys.argv[1:5]
img = os.path.join(repo, "img")
R2_PUBLISHED = "2026-12-22T09:20:00Z"  # 2차 페이지 게시 무렵. 이후 저장 + 2차 페이지에 없는 그림 = 3차
PASSED0 = {"04", "05", "18", "30", "32", "33", "34", "37", "38", "40", "46", "47"}
nfc = lambda s: unicodedata.normalize("NFC", s)
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
ST = json.load(open(stf, encoding="utf-8"))  # {"NN_r2_mood_K": {"status":..,"note":..}, "NN_mood_K": {...}}
stem = lambda f: re.sub(r"\.[^.]+$", "", f)
k2 = lambda f: stem(f)[:2] + "_r2_" + stem(f)[3:]

html = open(os.path.join(repo, "index.html"), encoding="utf-8").read()
a = html.index("const CUTS = [") + len("const CUTS = "); b = html.index("];", a) + 1
CUTS = json.loads(html[a:b])
iv = re.search(r"const IMGV = (\{[^}]*\});", html)
IMGV = json.loads(iv.group(1)) if iv else {}
pagehash = {}
for c in CUTS:
    for g in c["r1"] + c["r2"]:
        p = os.path.join(img, g["f"])
        if os.path.exists(p):
            pagehash[sha(p)] = g["f"]

def scan(d, where):
    out = {}
    if not os.path.isdir(d):
        return out
    for name in os.listdir(d):
        n = nfc(name); p = os.path.join(d, name)
        m = re.match(r"(\d{2})[_\-].*최종무드컷[_\-](\d+)\.(jpe?g|png)$", n, re.I)
        if not m or not os.path.isfile(p):
            continue
        st = os.stat(p)
        out.setdefault(m.group(1), []).append({"name": n, "path": p, "k": int(m.group(2)), "ext": m.group(3).lower(), "where": where,
            "h": sha(p), "mt": datetime.fromtimestamp(st.st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    return out

fixd = next((os.path.join(folder, x) for x in os.listdir(folder) if nfc(x) == "[최종픽스]"), None)
top = scan(folder, "top"); okf = scan(fixd, "fix") if fixd else {}

def copy_new(n, x, tag):
    base = f"{n}_mood_{x['k']}"; dst = base + ".jpg"
    while os.path.exists(os.path.join(img, dst)) and sha(os.path.join(img, dst)) != x["h"]:
        base += "_" + tag; dst = base + ".jpg"
    if not os.path.exists(os.path.join(img, dst)):
        shutil.copyfile(x["path"], os.path.join(img, dst))
    return dst

report, out = [], []
for c in CUTS:
    n = c["n"]; T = top.get(n, []); F = okf.get(n, [])
    th = {x["h"] for x in T}; fh = {x["h"] for x in F}
    tk = {x["k"] for x in T if x["mt"] < R2_PUBLISHED}; fk = {x["k"] for x in F if x["mt"] < R2_PUBLISHED}
    ok, r1, r2, r3 = [], [], [], []
    for rd, lst in (("1차", c["r1"]), ("2차", c["r2"])):
        for g in lst:
            if g.get("gone"):
                continue
            f = g["f"]; p = os.path.join(img, f); h = sha(p) if os.path.exists(p) else None
            k = int(re.search(r"_mood_(\d+)", f).group(1))
            st = (ST.get(k2(f)) or {}).get("status", "")
            if h in fh or (h not in th and k in fk):
                if n in PASSED0 or st == "통과":
                    ok.append({"f": f, "l": g["l"], "rd": "처음부터" if n in PASSED0 else rd})
                    report.append([n, "통과칸", g["l"], f, f"{rd} · [최종픽스]"])
                else:
                    report.append([n, "안보임", g["l"], f, f"[최종픽스]에 있지만 시트 통과 표시 없음 ({rd})"])
                continue
            e = {"f": f, "l": g["l"]}
            if h in th or k in tk:
                report.append([n, rd, g["l"], f, "-최종검토에 있음"])
            else:
                note = (ST.get(k2(f)) or {}).get("note", "") or (ST.get(stem(f)) or {}).get("note", "")
                if not note and not st:
                    report.append([n, "안보임", g["l"], f, f"폴더에서 빠짐, 메모 없음 ({rd})"]); continue
                e["gone"] = 1; report.append([n, rd, g["l"], f, "폴더에서 빠짐(메모 있어서 흐리게)"])
            (r1 if rd == "1차" else r2).append(e)
    for x in sorted(T, key=lambda x: x["k"]):
        if x["h"] in pagehash:
            continue
        if x["mt"] < R2_PUBLISHED:
            report.append([n, "참고", x["name"], "", f"2차 게시 전 파일, 2차 페이지와 바이트만 다름 ({x['mt']})"]); continue
        if x["ext"] not in ("jpg", "jpeg"):
            report.append([n, "확인", x["name"], "", "jpg 아님, 건너뜀"]); continue
        dst = copy_new(n, x, "r3")
        r3.append({"f": dst, "l": f"최종무드컷_{x['k']}"})
        report.append([n, "3차", f"최종무드컷_{x['k']}", dst, f"{x['name']} ({x['mt']})"])
    for x in F:
        if x["h"] in pagehash or x["mt"] < R2_PUBLISHED:
            continue
        report.append([n, "확인", x["name"], "", "[최종픽스]에 2차 게시 후 새로 들어온 파일, 페이지엔 안 넣음"])
    has_fix = bool(T) or bool(r3)
    if not ok and not has_fix:
        has_fix = bool(r1 or r2)
    out.append({"n": n, "p": c["p"], "ex": c["ex"], "fit": c["fit"], "p0": n in PASSED0,
                "ok": ok, "fix": has_fix, "r1": r1 if has_fix else [], "r2": r2 if has_fix else [], "r3": r3})

t = open(tpl, encoding="utf-8").read()
t = t.replace("/*CUTS*/[]", json.dumps(out, ensure_ascii=False, indent=0)).replace("/*IMGV*/{}", json.dumps(IMGV))
open(os.path.join(repo, "index.html"), "w", encoding="utf-8").write(t)
rp = os.path.join(repo, "..", "build_report_r3.tsv")
with open(rp, "w", encoding="utf-8") as fp:
    fp.write("컷\t구분\t라벨\t페이지 파일\t비고\n")
    for r in report:
        fp.write("\t".join(r) + "\n")
miss = [f for c in out for f in [c["ex"], c["fit"]] + [g["f"] for g in c["ok"] + c["r1"] + c["r2"] + c["r3"]] if f and not os.path.exists(os.path.join(img, f))]
okc = [c["n"] for c in out if c["ok"] and not c["fix"]]; mix = [c["n"] for c in out if c["ok"] and c["fix"]]
print(f"컷 {len(out)} | 통과칸 {len(okc)+len(mix)}컷 {sum(len(c['ok']) for c in out)}장 (섞인 컷 {','.join(mix) or '없음'}) | 수정칸 {sum(c['fix'] for c in out)}컷, 3차 {sum(len(c['r3']) for c in out)}장")
print("수정칸 컷:", ",".join(c["n"] for c in out if c["fix"]))
print("없는 이미지:", miss or "없음")
print("새로 복사한 이미지:", sorted({g['f'] for c in out for g in c['r3']}))
print("분류표:", os.path.abspath(rp))
