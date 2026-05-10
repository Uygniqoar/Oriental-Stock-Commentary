import requests, json
s = requests.Session()
s.trust_env = False
s.headers.update({'User-Agent':'Mozilla/5.0','Accept-Language':'zh-CN,zh;q=0.9','Referer':'https://guba.eastmoney.com/list,002049,f.html','Connection':'close'})
base = 'https://gbapi.eastmoney.com/webarticlelist/api/Article/Articlelist'
for t in ['0','1','2','3','11','20','21','99']:
    for sort in ['0','1','2']:
        for ps in ['20','40','80']:
            url = f'{base}?code=002049&type={t}&p=1&ps={ps}&sorttype={sort}'
            try:
                r = s.get(url, timeout=20)
                data = r.json()
                count = data.get('count')
                ln = len(data.get('re') or [])
                rc = data.get('rc')
                me = str(data.get('me','')).encode('unicode_escape').decode()
                if ln or count:
                    print('HIT', 'type', t, 'sort', sort, 'ps', ps, 'rc', rc, 'count', count, 'len', ln, 'me', me)
                    if data.get('re'):
                        first = data['re'][0]
                        print(json.dumps({k:first.get(k) for k in ['post_id','post_title','post_publish_time','post_last_time','post_type']}, ensure_ascii=True))
            except Exception as e:
                print('ERR', 'type', t, 'sort', sort, 'ps', ps, repr(e))
