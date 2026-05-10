import requests
text = requests.get('https://gbfek.dfcfw.com/deploy/fd_guba_web2022/work/list.js', timeout=30).text
for key in ['gbcdn-test.dfcfw.com', 'gbapi', 'webarticlelist_api_HighQuality_Articlelist', 'api/Article/Articlelist', 'api/Hot/WebArticlelist']:
    idx = text.find(key)
    print('KEY', key, idx)
    if idx != -1:
        print(text[max(0, idx-500):idx+1200].encode('unicode_escape').decode())
        print('='*120)
