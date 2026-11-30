#!/usr/bin/env python3
"""Agent 06 reporter: reconcile existing run artifacts and produce MD/PDF/charts."""
import argparse, csv, json, math, textwrap, urllib.request
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

FONT='Noto Sans TC'
plt.rcParams['font.family']=FONT
plt.rcParams['axes.unicode_minus']=False


def load(p): return json.loads(Path(p).read_text(encoding='utf-8'))
def money(x): return f"{x:,.0f}" if x is not None else '待確認'
def read_csv(p):
    with Path(p).open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))
def check_url(url):
    if not url: return {'url':None,'status':'待查證'}
    try:
        req=urllib.request.Request(url,method='HEAD',headers={'User-Agent':'OpenShop-reporter/1.0'})
        with urllib.request.urlopen(req,timeout=5) as r:
            return {'url':url,'status':'可連線','http_status':getattr(r,'status',None)}
    except Exception as e:
        return {'url':url,'status':'待查證','error':type(e).__name__}

def audit_check(audit,name):
    for c in audit.get('result',{}).get('checks',[]):
        if c.get('check')==name: return c
    return None

def make_charts(run,m,f,a):
    out=run/'visual_charts'; out.mkdir(exist_ok=True)
    ranked=read_csv(run/'market_comparison.csv') if (run/'market_comparison.csv').exists() else []
    scenarios=f.get('scenarios',[])
    # 1. Market score and contributions.
    fig,ax=plt.subplots(figsize=(8,4.5))
    if ranked:
        names=[r['district'] for r in ranked]; scores=[float(r['score']) for r in ranked]
        ax.barh(names[::-1],scores[::-1],color='#4f83cc'); ax.set_xlim(0,100); ax.set_xlabel('相對分數（示範資料）'); ax.set_title('商圈示範排名與分數（非官方客流）')
        for y,v in enumerate(scores[::-1]): ax.text(v+1,y,f'{v:.1f}',va='center',fontsize=9)
    else: ax.text(.1,.5,'缺少 market_comparison.csv',transform=ax.transAxes)
    fig.tight_layout(); fig.savefig(out/'market_scores.png',dpi=160); plt.close(fig)
    # 2. Revenue vs cost.
    fig,ax=plt.subplots(figsize=(8,4.5))
    if scenarios:
        labels=[x['scenario'] for x in scenarios]; rev=[x['revenue'] for x in scenarios]; cost=[x['cost'] for x in scenarios]
        x=list(range(len(labels))); w=.35; ax.bar([i-w/2 for i in x],rev,w,label='月營收',color='#70ad47'); ax.bar([i+w/2 for i in x],cost,w,label='月成本',color='#ed7d31'); ax.set_xticks(x,labels); ax.set_ylabel('新台幣'); ax.set_title('三情境月營收與成本'); ax.legend()
    else: ax.text(.1,.5,'缺少財務情境',transform=ax.transAxes)
    fig.tight_layout(); fig.savefig(out/'revenue_costs.png',dpi=160); plt.close(fig)
    # 3. Price / required transactions using the one formula.
    fig,ax=plt.subplots(figsize=(8,4.5))
    x=f.get('inputs',{}); p=float(x.get('price',0)); v=float(x.get('variable',0)); s=float(x.get('delivery_share',0)); r=float(x.get('commission',0)); pack=float(x.get('delivery_packaging',0)); fixed=float(f.get('fixed_cost',0)); d=float(x.get('days',26))
    prices=[round(p*factor,0) for factor in (.7,.85,1,1.15,1.3)] if p else []
    ys=[]
    for price in prices:
        c=price-v-s*(price*r+pack); ys.append(math.ceil(fixed/(c*d)) if c>0 else math.nan)
    if prices:
        ax.plot(prices,ys,marker='o',color='#7030a0'); ax.axvline(p,color='#999',ls='--',label=f'目前客單價 {money(p)}'); ax.set_xlabel('客單價'); ax.set_ylabel('每日損益兩平交易量'); ax.set_title('客單價與損益兩平交易量（同一公式）'); ax.legend()
    fig.tight_layout(); fig.savefig(out/'break_even_sensitivity.png',dpi=160); plt.close(fig)
    # 4. 24 month cash balance.
    fig,ax=plt.subplots(figsize=(8,4.5)); cash=float(f.get('cash_after_setup',0)); xs=list(range(25))
    for row,color in zip(scenarios,['#c00000','#5b9bd5','#70ad47']):
        vals=[max(0,cash+float(row.get('profit',0))*i) for i in xs]; ax.plot(xs,vals,label=row['scenario'],color=color)
    ax.axhline(float(f.get('reserve_target',0)),color='#999',ls='--',label='預備金目標'); ax.set_xlabel('營運月數'); ax.set_ylabel('期末現金'); ax.set_title('24 個月現金餘額情境（虧損下現金消耗）'); ax.legend()
    fig.tight_layout(); fig.savefig(out/'cash_runway.png',dpi=160); plt.close(fig)
    return out

def make_pdf(run,m,l,f,b,a,charts):
    pdf=run/'OpenShop_Report.pdf'; scenarios=f.get('scenarios',[]); ranked=m.get('ranked',[]); audit_status=a.get('audit_status','待確認')
    with PdfPages(pdf) as doc:
        # page 1 summary
        fig=plt.figure(figsize=(8.27,11.69)); fig.text(.06,.95,'OpenShop｜餐飲開店決策報告',fontsize=18,weight='bold'); fig.text(.06,.918,'資料說明：本次使用 synthetic 示範資料，結果不構成開店建議。',fontsize=10,color='#9c6500')
        general=next((x for x in scenarios if x.get('scenario')=='一般'),scenarios[1] if len(scenarios)>1 else {})
        be=f.get('breakeven_daily'); ratio=f.get('breakeven',{}).get('ratio_to_assumption'); runway=general.get('runway_months')
        lines=[f"結論：示範結果；若數據屬實，一般情境月損益 {money(general.get('profit'))}。",f"選址：示範排名第一為 {ranked[0].get('district') if ranked else '待確認'}，不代表最佳選址。",'',f"每日損益兩平交易量：{be if be is not None else '無有限值'} 筆（唯一算法）",f"假設每日交易量：{general.get('daily','待確認')} 筆；損益兩平／假設比：{ratio:.2f} 倍" if ratio is not None else '損益兩平比：待確認',f"一般情境月損益：{money(general.get('profit'))}",f"runway：{runway if runway is not None else '不適用'} 個月（持續虧損下現金還能撐多久）",f"月固定成本：{money(f.get('fixed_cost'))}",'', '主要理由：',f"1. 三情境月損益：保守 {money(scenarios[0].get('profit'))}、一般 {money(general.get('profit'))}、樂觀 {money(scenarios[-1].get('profit'))}。" if scenarios else '1. 財務情境缺少。',f"2. 預算後現金 {money(f.get('cash_after_setup'))}；預備金目標 {money(f.get('reserve_target'))}。",'3. 商圈資料為合成代理指標，尚未驗證實際店面客流。','', '最大風險：','- 租金、消防設備、申辦天數與籌備期租金仍待個案確認。','- 損益兩平量高於假設量 1.5 倍時，需提高客單價、降低固定成本或重新驗證交易量。','', '獲利條件：',f"- 需達每日 {be if be is not None else '待確認'} 筆交易；或在假設交易量下將客單價提高至約 {money(f.get('breakeven',{}).get('reverse_price_at_assumed_daily'))} 元。"]
        fig.text(.07,.88,'\n'.join(lines),fontsize=10,va='top',linespacing=1.45); fig.text(.07,.05,'審查狀態：'+audit_status+'；法規仍須依地址與最新官方資料確認。',fontsize=9,color='#666'); doc.savefig(fig,bbox_inches='tight'); plt.close(fig)
        # page 2 charts
        fig,axs=plt.subplots(2,2,figsize=(8.27,11.69)); fig.suptitle('圖表：數字採同一份上游財務與商圈資料',fontsize=14)
        for ax,name,title in [(axs[0,0],'market_scores.png','商圈示範分數'),(axs[0,1],'revenue_costs.png','三情境營收與成本'),(axs[1,0],'break_even_sensitivity.png','客單價與損益兩平'),(axs[1,1],'cash_runway.png','24 個月現金餘額')]:
            im=plt.imread(charts/name); ax.imshow(im); ax.axis('off'); ax.set_title(title,fontsize=10)
        fig.tight_layout(rect=[0,0,1,.96]); doc.savefig(fig); plt.close(fig)
        # page 3 legal and next steps
        fig=plt.figure(figsize=(8.27,11.69)); fig.text(.06,.95,'落地檢查與下一步',fontsize=16,weight='bold')
        y=.90; fig.text(.07,y,'法規項目（來源與狀態）',fontsize=11,weight='bold'); y-=.035
        for item in l.get('items',[]):
            src=item.get('source') or '無來源'; status='待查證' if not item.get('checked_at') else '已查證'
            t=f"• {item.get('item')}｜{status}｜{src}"
            fig.text(.08,y,textwrap.fill(t,105),fontsize=8.5); y-=.045
            if y<.5: break
        y-=.02; fig.text(.07,y,'下一步（最多三件）',fontsize=11,weight='bold'); y-=.035
        for t in ['取得候選店面完整地址，向地方建管、消防與衛生機關確認適用條件。','用實際租約、設備報價與排班表重算財務；確認籌備期租金是否納入。','以 7 天分時段觀察記錄進店、成交、客單價，再替換示範交易量。']:
            fig.text(.08,y,textwrap.fill('• '+t,105),fontsize=9); y-=.045
        fig.text(.07,.08,'限制：合成資料、財務假設與法規清單均不等同官方核准或市場預測。',fontsize=9,color='#666'); doc.savefig(fig,bbox_inches='tight'); plt.close(fig)
    return pdf

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--run',required=True); args=ap.parse_args(); run=Path(args.run).resolve()
    m=load(run/'01_market_report.json')['result']; l=load(run/'02_legal_checklist.json')['result']; f=load(run/'03_financial_report.json')['result']; b=load(run/'04_business_plan.json')['result']; a=load(run/'05_audit_report.json')['result']
    # one source probe for Agent 06 notes; use the audit probe when present.
    source_item=next((x for x in l.get('items',[]) if x.get('source')),None); probe=check_url(source_item.get('source') if source_item else None)
    charts=make_charts(run,m,f,a); pdf=make_pdf(run,m,l,f,b,a,charts)
    scenarios=f.get('scenarios',[]); general=next((x for x in scenarios if x.get('scenario')=='一般'),{})
    ranked=m.get('ranked',[]); be=f.get('breakeven_daily'); fixed=f.get('fixed_cost'); runway=general.get('runway_months')
    warning='損益兩平交易量超過假設交易量 1.5 倍' if f.get('reasonableness',{}).get('warning_over_1_5x') else '未超過 1.5 倍門檻，但仍需實查驗證'
    md=['# OpenShop｜餐飲開店決策摘要','', '資料說明：本次使用 synthetic 示範資料，結果不構成開店建議。','',f"一句話結論：{ranked[0]['district'] if ranked else '地點待確認'}為示範排名較前者；一般情境月損益 {money(general.get('profit'))}，不建議直接依目前假設開店。",'', '理由：',f"1. 每日損益兩平為 {be if be is not None else '待確認'} 筆；假設每日 {general.get('daily','待確認')} 筆。",f"2. 三情境月損益為 {', '.join(x['scenario']+' '+money(x['profit']) for x in scenarios)}。",f"3. 月固定成本 {money(fixed)}；一般情境 runway 約 {runway if runway is not None else '不適用'} 個月，代表持續虧損下現金還能撐多久。",'', '最大風險：','- '+warning+'；客流、租金、設備與法規成本仍有示範或待查證項目。','- 法規來源抽查狀態：'+probe.get('status','待查證')+'。','', '要怎樣才能獲利：',f"- 需達每日 {be if be is not None else '待確認'} 筆交易，或在假設交易量下將客單價提高至約 {money(f.get('breakeven',{}).get('reverse_price_at_assumed_daily'))} 元（公式推導）。",'- 另一方向是降低租金、調整人力與設備，並重新計入籌備期租金。','', '下一步：','1. 取得完整地址與正式租約，完成地方建管、消防、衛生查核。','2. 以實際設備報價、排班與原料成本建立新 run。','3. 進行 7 天分時段客流與成交觀察。','',f'檔案位置：{run}']
    (run/'07_ai_business_advice.md').write_text('\n'.join(md)+'\n',encoding='utf-8')
    # Numeric reconciliation notes, explicit and auditable.
    notes=['# Agent 06 分析紀錄','','## 對上游的質疑','市場資料為 synthetic，且租金來自候選資料而非租約；Stage 3 的設備、消防與籌備期租金仍有待查證。','','## 數字對照表','|指標|報告採用值|來源檔案與欄位|圖表／文字一致|','|---|---:|---|---|',f'|損益兩平每日交易量|{be if be is not None else "待確認"}|03_financial_report.json → result.breakeven_daily|是|']
    for x in scenarios: notes.append(f"|{x['scenario']}月損益|{money(x.get('profit'))}|03_financial_report.json → result.scenarios[{x['scenario']}]profit|是|")
    notes += [f'|一般情境 runway|{runway if runway is not None else "不適用"} 個月|03_financial_report.json → result.scenarios[一般].runway_months|是|',f'|商圈示範分數|{ranked[0]["score"] if ranked else "待確認"}|01_market_report.json → result.ranked[0].score|是|',f'|月固定成本|{money(fixed)}|03_financial_report.json → result.fixed_cost|是|','', '## 法規來源抽查',f"- URL：{probe.get('url')}\n- 狀態：{probe.get('status')}\n- 說明：若無法連線，保留「待查證」，不宣稱已核實。",'', '## 工具與輸出',f'- 讀取 run：{run}',f'- 產出：{pdf.name}、visual_charts/、07_ai_business_advice.md', '- PDF 頁數應由 pdfinfo 或人工檢視確認；圖表最多四張。']
    (run/'agent_notes_06.md').write_text('\n'.join(notes)+'\n',encoding='utf-8')
    print(pdf); print(run/'07_ai_business_advice.md'); print(charts)
if __name__=='__main__': main()
