import csv, sys
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.chart import PieChart, Reference
from openpyxl.comments import Comment

"""產生 Google 試算表範本。

用法：python make_sheet_template.py data/latest.csv 輸出.xlsx [holdings.csv]
holdings.csv（選用，欄位 code,shares,cost）會預先填入股數與平均成本。
含個人持股的輸出檔請勿放進 repo。
"""
latest_csv, out = sys.argv[1], sys.argv[2]
rows = list(csv.reader(open(latest_csv, encoding="utf-8")))
holdings = {}
if len(sys.argv) > 3:
    for h in csv.DictReader(open(sys.argv[3], encoding="utf-8")):
        holdings[h["code"].strip()] = (float(h["shares"]), float(h["cost"]))

PX = "'收盤價'"
F = "Arial"
font = Font(name=F, size=11)
bold = Font(name=F, size=11, bold=True)
blue = Font(name=F, size=11, color="0000FF")
hdr_fill = PatternFill("solid", fgColor="1F3864")
hdr_font = Font(name=F, size=11, bold=True, color="FFFFFF")
yellow = PatternFill("solid", fgColor="FFFF00")
thin = Border(bottom=Side(style="thin", color="BFBFBF"))

wb = Workbook()
ws = wb.active
ws.title = "資產"
px = wb.create_sheet("收盤價")

# ---- 收盤價：GitHub latest.csv 的快照，Google 試算表中改為 IMPORTDATA ----
for r in rows:
    px.append([float(v) if i >= 4 and v not in ("",) and r is not rows[0] else v
               for i, v in enumerate(r)])
for c in px[1]:
    c.font = hdr_font; c.fill = hdr_fill
for row in px.iter_rows(min_row=2):
    for c in row:
        c.font = font
px["A1"].comment = Comment("這頁是範例快照。在 Google 試算表中把整頁清空，"
                           "在 A1 輸入 =IMPORTDATA(\"你的 latest.csv 網址\") 就會每天自動更新。", "說明")
for col, w in zip("ABCDEFGH", [12, 13, 9, 14, 10, 10, 9, 10]):
    px.column_dimensions[col].width = w

# ---- 資產：摘要 ----
FIRST, LAST = 9, 48   # 資料列範圍（40 列）
rng = lambda col: f"{col}{FIRST}:{col}{LAST}"
ws["A1"] = "我的資產"; ws["A1"].font = Font(name=F, size=16, bold=True)
ws["A2"] = "收盤日"; ws["B2"] = "=TEXT('收盤價'!A2,\"yyyy-mm-dd\")"
summary = [
    ("總市值", f"=SUM({rng('G')})", "#,##0"),
    ("總成本", f"=SUM({rng('H')})", "#,##0"),
    ("未實現損益", "=B3-B4", "#,##0;[Red]-#,##0;-"),
    ("總報酬率", "=IF(B4=0,\"\",B5/B4)", "0.00%;[Red]-0.00%;-"),
]
for i, (k, f, nf) in enumerate(summary, start=3):
    ws[f"A{i}"] = k; ws[f"B{i}"] = f; ws[f"B{i}"].number_format = nf
ws["D3"] = "今日損益"; ws["E3"] = f"=SUM({rng('I')})"; ws["E3"].number_format = "#,##0;[Red]-#,##0;-"
ws["D4"] = "今日漲跌%"; ws["E4"] = "=IF(B3-E3=0,\"\",E3/(B3-E3))"; ws["E4"].number_format = "0.00%;[Red]-0.00%;-"
for r in range(2, 7):
    for c in "ABDE":
        ws[f"{c}{r}"].font = bold if c in "AD" else font

ws["G2"] = "使用說明"; ws["G2"].font = bold
notes = ["黃底欄位（股數、平均成本）自己填，其他欄位自動計算",
         "例：2330 台積電，股數 1000（1 張），平均成本 600",
         "新增股票：在代號欄填代號，並把代號加進 GitHub 的 watchlist.yml",
         "股數 1 張 = 1000 股；零股直接填實際股數"]
for i, t in enumerate(notes, start=3):
    ws[f"G{i}"] = t; ws[f"G{i}"].font = Font(name=F, size=10, color="595959")

# ---- 資產：明細表 ----
headers = ["代號", "名稱", "股數", "平均成本", "收盤價", "漲跌%", "市值",
           "成本", "今日損益", "未實現損益", "報酬率", "佔比"]
H = FIRST - 1
for i, h in enumerate(headers, start=1):
    c = ws.cell(row=H, column=i, value=h)
    c.font = hdr_font; c.fill = hdr_fill; c.alignment = Alignment(horizontal="center")

data = [(r[2], r[3]) for r in rows[1:]]
for n in range(FIRST, LAST + 1):
    idx = n - FIRST
    if idx < len(data):
        ws[f"A{n}"] = data[idx][0]; ws[f"B{n}"] = data[idx][1]
        if data[idx][0] in holdings:
            ws[f"C{n}"], ws[f"D{n}"] = holdings[data[idx][0]]
    ws[f"A{n}"].number_format = "@"
    ws[f"A{n}"].font = blue; ws[f"B{n}"].font = blue
    for c in "CD":
        ws[f"{c}{n}"].fill = yellow; ws[f"{c}{n}"].font = blue
    # 以 symbol 欄（如 0050.TW）比對，避免 IMPORTDATA 把 0050 轉成 50
    m = f'IFERROR(MATCH($A{n}&".*",{PX}!$B:$B,0),MATCH($A{n},{PX}!$B:$B,0))'
    blank = f'$A{n}=""'
    f = {
        "E": f'=IF({blank},"",IFERROR(INDEX({PX}!$E:$E,{m}),"查無"))',
        "F": f'=IF({blank},"",IFERROR(INDEX({PX}!$H:$H,{m})/100,""))',
        "G": f'=IF(OR({blank},NOT(ISNUMBER(E{n}))),0,N(C{n})*E{n})',
        "H": f'=IF({blank},0,N(C{n})*N(D{n}))',
        "I": f'=IF(OR({blank},NOT(ISNUMBER(E{n}))),0,N(C{n})*IFERROR(INDEX({PX}!$G:$G,{m}),0))',
        "J": f'=IF(OR({blank},N(D{n})=0),"",G{n}-H{n})',
        "K": f'=IF(OR({blank},H{n}=0),"",J{n}/H{n})',
        "L": f'=IF(OR({blank},$B$3=0),"",G{n}/$B$3)',
    }
    fmts = {"C": "#,##0", "D": "#,##0.00", "E": "#,##0.00", "F": "0.00%;[Red]-0.00%;-",
            "G": "#,##0;-#,##0;-", "H": "#,##0;-#,##0;-", "I": "#,##0;[Red]-#,##0;-",
            "J": "#,##0;[Red]-#,##0;-", "K": "0.00%;[Red]-0.00%;-", "L": "0.0%;-0.0%;-"}
    for c, v in f.items():
        ws[f"{c}{n}"] = v; ws[f"{c}{n}"].font = font
    for c, nf in fmts.items():
        ws[f"{c}{n}"].number_format = nf
    for c in "ABCDEFGHIJKL":
        ws[f"{c}{n}"].border = thin

for col, w in zip("ABCDEFGHIJKL", [10, 14, 10, 11, 10, 9, 13, 13, 11, 12, 9, 8]):
    ws.column_dimensions[col].width = w
ws.freeze_panes = f"C{FIRST}"

pie = PieChart()
pie.title = "資產配置（市值）"
pie.add_data(Reference(ws, min_col=7, min_row=H, max_row=FIRST + len(data) - 1), titles_from_data=True)
pie.set_categories(Reference(ws, min_col=2, min_row=FIRST, max_row=FIRST + len(data) - 1))
pie.roundedCorners = False
pie.legend.overlay = False
pie.title.overlay = False
pie.height, pie.width = 10, 14
ws.add_chart(pie, "N8")

wb.save(out)
print("saved", out)
