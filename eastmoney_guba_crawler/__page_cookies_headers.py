import requests, re
html = requests.get('https://guba.eastmoney.com/list,002049,f.html', headers={'User-Agent':'Mozilla/5.0','Accept-Language':'zh-CN,zh;q=0.9'}, timeout=20)
print('set-cookie', html.headers.get('set-cookie','')[:1200])
print('headers keys', list(html.headers.keys()))
