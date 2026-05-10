import requests,re
text = requests.get('https://gbfek.dfcfw.com/deploy/fd_guba_web2022/work/list.js', timeout=30).text
for pat in [r'https://[^\"\']*gbapi[^\"\']*', r'//[^\"\']*gbapi[^\"\']*', r'https://[^\"\']*webarticlelist[^\"\']*', r'//[^\"\']*webarticlelist[^\"\']*']:
    print('PATTERN', pat)
    found = re.findall(pat, text)
    uniq = []
    for item in found:
        if item not in uniq:
            uniq.append(item)
    for item in uniq[:50]:
        print(item)
    print('-'*100)
