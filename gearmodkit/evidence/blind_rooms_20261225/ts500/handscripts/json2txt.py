# saved Firecrawl JSON -> plain text of the page (markdown, session ids removed) for `sources attach`
import json, re, sys
d = json.load(open(sys.argv[1])); t = re.sub(r'PHPSESSID=[0-9a-f]+(&amp;|&)?', '', d['markdown']); t = t.replace('\\[','[').replace('\\]',']').replace('\\#','#')
open(sys.argv[2], 'w').write(f"{d['metadata']['sourceURL']}\n{t}\n")
