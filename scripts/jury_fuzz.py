import openpyxl, copy, io, json, sys, datetime, urllib.request, uuid
BASE='http://localhost:8000'
import os
SRC=os.environ.get('SRC','data/demo/Вахта_демо.xlsx')
def req(method,path,token=None,data=None,ctype='application/json'):
    h={}
    if token: h['Authorization']='Bearer '+token
    if data is not None and ctype: h['Content-Type']=ctype
    r=urllib.request.Request(BASE+path,data=data,method=method,headers=h)
    try:
        with urllib.request.urlopen(r,timeout=60) as resp: return resp.status, resp.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
def login(t,p): return json.loads(req('POST','/auth/login',data=json.dumps({'tabno':t,'pin':p}).encode())[1])['access_token']
def upload(tok,blob,name='w.xlsx'):
    b=uuid.uuid4().hex
    body=(f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\nContent-Type: application/octet-stream\r\n\r\n').encode()+blob+f'\r\n--{b}--\r\n'.encode()
    return req('POST','/api/shifts/upload',tok,body,'multipart/form-data; boundary='+b)
def wb(): return openpyxl.load_workbook(SRC)
def save(w):
    f=io.BytesIO(); w.save(f); return f.getvalue()
def rows(ws): return list(ws.iter_rows(min_row=5))
V={}
V['00 оригинал']=lambda: save(wb())
def shuffle_cols():
    w=wb()
    for ws in w.worksheets:
        data=[[c.value for c in r] for r in ws.iter_rows()]
        order=[0,2,1,3,4,5,7,6,8,9,10]
        for i,r in enumerate(data):
            for j,k in enumerate(order):
                if k<len(r): ws.cell(i+1,j+1).value=r[k]
    return save(w)
V['01 колонки в другом порядке']=shuffle_cols
def header_top():
    w=wb()
    for ws in w.worksheets: ws.delete_rows(1,3)
    return save(w)
V['02 шапка в 1-й строке']=header_top
def empty_rows():
    w=wb(); ws=w['Заезд']; ws.insert_rows(8,3); ws.cell(ws.max_row+3,1).value=None
    for i in range(ws.max_row+1,ws.max_row+5): ws.cell(i,2).value='  '
    return save(w)
V['03 пустые строки внутри и пробелы в конце']=empty_rows
def tab_numbers():
    w=wb()
    for ws in w.worksheets:
        for r in rows(ws):
            v=r[1].value
            if v and str(v).strip().isdigit(): r[1].value=int(str(v).strip())
    return save(w)
V['04 таб. № числом']=tab_numbers
def tab_spaces():
    w=wb()
    for ws in w.worksheets:
        for r in rows(ws):
            if r[1].value: r[1].value=' '+str(r[1].value)+' '
    return save(w)
V['05 таб. № с пробелами']=tab_spaces
def dates_dt():
    w=wb()
    for ws in w.worksheets:
        for r in rows(ws):
            for c in (r[8],r[9]):
                if isinstance(c.value,str) and c.value.count('.')==2:
                    d,m,y=c.value.split('.'); c.value=datetime.datetime(int(y),int(m),int(d))
    return save(w)
V['06 даты как даты Excel']=dates_dt
def dates_iso():
    w=wb()
    for ws in w.worksheets:
        for r in rows(ws):
            for c in (r[8],r[9]):
                if isinstance(c.value,str) and c.value.count('.')==2:
                    d,m,y=c.value.split('.'); c.value=f'{y}-{m}-{d}'
    return save(w)
V['07 даты ГГГГ-ММ-ДД']=dates_iso
def dates_slash():
    w=wb()
    for ws in w.worksheets:
        for r in rows(ws):
            for c in (r[8],r[9]):
                if isinstance(c.value,str) and c.value.count('.')==2:
                    c.value=c.value.replace('.','/')
    return save(w)
V['08 даты ДД/ММ/ГГГГ']=dates_slash
def case_space():
    w=wb()
    for ws in w.worksheets:
        for r in rows(ws):
            if r[7].value: r[7].value=' '+str(r[7].value).lower()+' '
            if r[6].value: r[6].value=str(r[6].value).lower()
            if r[3].value: r[3].value=str(r[3].value).lower()
    return save(w)
V['09 лагерь/смена/пол строчными и с пробелами']=case_space
def unknown_camp():
    w=wb(); r=rows(w['Заезд'])[0]; r[7].value='Лагерь 3000'; return save(w)
V['10 неизвестный лагерь в одной строке']=unknown_camp
def bad_shift():
    w=wb(); r=rows(w['Заезд'])[0]; r[6].value='Вечерняя'; return save(w)
V['11 неизвестная смена']=bad_shift
def no_dep():
    w=wb(); del w['Выезд']; return save(w)
V['12 нет листа «Выезд»']=no_dep
def sheet_case():
    w=wb(); w['Заезд'].title='заезд'; w['Выезд'].title='ВЫЕЗД '; return save(w)
V['13 листы «заезд»/«ВЫЕЗД » другим регистром']=sheet_case
def empty_arr():
    w=wb(); ws=w['Заезд']; ws.delete_rows(5,ws.max_row); return save(w)
V['14 пустой лист «Заезд»']=empty_arr
def dup():
    w=wb(); ws=w['Заезд']; r=[c.value for c in rows(ws)[0]]; ws.append(r); return save(w)
V['15 дубль таб. №']=dup
def dep_unknown():
    w=wb(); ws=w['Выезд']; r=[c.value for c in rows(ws)[0]]; r[1]='999999'; r[2]='Неизвестный Человек'; ws.append(r); return save(w)
V['16 выезд человека, которого нет в базе']=dep_unknown
def bad_gender():
    w=wb(); r=rows(w['Заезд'])[1]; r[3].value=None; return save(w)
V['17 пустой пол']=bad_gender
def reversed_dates():
    w=wb(); r=rows(w['Заезд'])[0]; r[8].value,r[9].value=r[9].value,r[8].value; return save(w)
V['18 дата выезда раньше заезда']=reversed_dates
def garbage_date():
    w=wb(); r=rows(w['Заезд'])[0]; r[8].value='завтра'; return save(w)
V['19 дата текстом «завтра»']=garbage_date
def new_no_dept():
    w=wb(); ws=w['Заезд']; r=[c.value for c in rows(ws)[0]]; r[1]='777001'; r[2]='Новый Без Отдела'; r[4]=None; r[5]=None; ws.append(r); return save(w)
V['20 новый сотрудник без подразделения']=new_no_dept
def big():
    w=wb(); ws=w['Заезд']; base=[[c.value for c in r] for r in rows(ws)]
    for i in range(1500):
        r=list(base[i%len(base)]); r[1]=str(800000+i); r[2]=f'Тест {i}'; ws.append(r)
    return save(w)
V['21 большой файл +1500 строк']=big
V['22 не Excel (текст)']=lambda: 'это не excel'.encode()
V['23 пустой файл']=lambda: b''
def csv_file(): return 'Таб. №;ФИО\n1003;Тест\n'.encode()
V['24 CSV вместо xlsx']=csv_file
def extra_cols():
    w=wb()
    for ws in w.worksheets: ws.cell(4,13).value='Комментарий HR'; ws.cell(5,13).value='что-то'
    return save(w)
V['25 лишние колонки справа']=extra_cols
def merged_title():
    w=wb()
    for ws in w.worksheets: ws.merge_cells('A1:K1')
    return save(w)
V['26 объединённые ячейки в заголовке']=merged_title

mgr=login('9004','5678'); com=login('9001','2345')
out=[]
for name,fn in V.items():
    s,_=req('POST','/api/admin/reset',mgr,b'',None)
    try: blob=fn()
    except Exception as e: out.append((name,'GEN-ERR',str(e)[:80],'')); continue
    fname='w.csv' if 'CSV' in name else ('w.txt' if 'текст' in name else 'w.xlsx')
    st,body=upload(com,blob,fname)
    try: j=json.loads(body)
    except Exception: j={}
    info=''
    if st==200 or st==201:
        k=j.get('kpi') or j.get('summary') or {}
        info=json.dumps(k,ensure_ascii=False)[:110] if k else body[:110]
    else:
        info=(json.dumps(j.get('errors') or j.get('detail') or j.get('message'),ensure_ascii=False) if j else body)[:140]
    cs,cb=req('GET','/api/checks',mgr)
    try: v=len(json.loads(cb).get('violations',[]))
    except Exception: v='?'
    out.append((name,st,info,v))
# twice same file
req('POST','/api/admin/reset',mgr,b'',None)
b0=save(wb()); s1,_=upload(com,b0); s2,b2=upload(com,b0)
out.append(('27 тот же файл дважды',f'{s1}->{s2}',b2[:120],''))
for o in out: print(' | '.join(str(x) for x in o))
