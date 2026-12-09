"""Public GitHub search; never clones or executes repositories."""
import json,os,urllib.parse,urllib.request,urllib.error

def fetch(query,limit=20,timeout=15):
    if not query.strip(): raise ValueError('请输入搜索词')
    url='https://api.github.com/search/repositories?'+urllib.parse.urlencode({'q':query.strip(),'per_page':min(max(int(limit),1),50)})
    headers={'Accept':'application/vnd.github+json','User-Agent':'AI4Robot','X-GitHub-Api-Version':'2022-11-28'}
    token=os.environ.get('GITHUB_TOKEN','').strip()
    if token: headers['Authorization']='Bearer '+token
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=timeout) as r:
            payload=json.loads(r.read(5000000))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'GitHub 请求失败 HTTP {e.code}；可能达到限额或授权无效。') from None
    except (OSError,ValueError): raise RuntimeError('GitHub 网络或响应错误。') from None
    if not isinstance(payload,dict) or not isinstance(payload.get('items'),list): raise RuntimeError('GitHub 返回格式无效')
    return [dict(id=str(x['id']),name=x.get('full_name',''),url=x.get('html_url',''),description=x.get('description') or '',language=x.get('language') or '未知',stars=x.get('stargazers_count',0),updated=x.get('updated_at',''),license=(x.get('license') or {}).get('spdx_id') or '未知') for x in payload['items'] if x.get('id')]
