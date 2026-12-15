"""Run after editing prompts.json to refresh the offline app and copyable prompt list."""
import json
from pathlib import Path

root = Path(__file__).resolve().parent
data = json.loads((root / 'prompts.json').read_text(encoding='utf-8'))
if [x['id'] for x in data] != [f'{n:02d}' for n in range(1, 44)]:
    raise ValueError('Keep IDs 01–43 in order. Adding new games also needs a UI update.')
if any(x['demo'] != (x['id'] in {'01','07','19','43'}) for x in data):
    raise ValueError('Playable previews are implemented for 01, 07, 19 and 43.')
html = root / 'index.html'
source = html.read_text(encoding='utf-8')
start = source.index('const cards=') + len('const cards=')
end = source.index(',cast=[...', start)
payload = json.dumps(data, ensure_ascii=False).replace('<', '\\u003c')
docs = root / 'PROMPTS.md'
parts = [docs.read_text(encoding='utf-8').split('## 01　', 1)[0].rstrip()]
for item in data:
    parts.append(('## {id}　{title}\n\n{hook}\n\n**准备**　{setup}\n\n**玩法**　{play}\n\n'
                  '```text\n{prompt}\n```\n\n**拍法**　{film}').format(**item))
    for role, sub in zip(['A','B'], item.get('pair', [])):
        parts.append(f'### 双机 {role} 方\n\n~~~text\n{sub}\n~~~')
docs.write_text('\n\n'.join(parts) + '\n', encoding='utf-8')
html.write_text(source[:start] + payload + source[end:], encoding='utf-8')
