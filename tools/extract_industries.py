"""Extract the solution content of each EuroDigital industry page into data/industries.json.

Usage: python tools/extract_industries.py <folder with <slug>.html files>
The HTML files are the live pages at https://www.eurodigi.ai/services/industry-specific/<slug>.
"""
import html as htmllib
import json
import os
import re
import sys
from html.parser import HTMLParser

SLUGS = ['real-estate', 'healthcare', 'consultancy', 'saas-company', 'insurance-company', 'banking-system',
         'solar-companies', 'digital-marketing', 'ecommerce', 'education', 'law-firms', 'logistics',
         'restaurants', 'travel-agencies']
# Icons the payment pages use that the source pages do not contain (Lucide, ISC licence).
EXTRA_ICONS = {
    'external-link': '<path d="M15 3h6v6"></path><path d="M10 14 21 3"></path><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"></path>',
    'info': '<circle cx="12" cy="12" r="10"></circle><path d="M12 16v-4"></path><path d="M12 8h.01"></path>',
    'lock': '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"></rect><path d="M7 11V7a5 5 0 0 1 10 0v4"></path>',
    'landmark': '<line x1="3" x2="21" y1="22" y2="22"></line><line x1="6" x2="6" y1="18" y2="11"></line><line x1="10" x2="10" y1="18" y2="11"></line><line x1="14" x2="14" y1="18" y2="11"></line><line x1="18" x2="18" y1="18" y2="11"></line><polygon points="12 2 20 7 4 7"></polygon>',
    'credit-card': '<rect width="20" height="14" x="2" y="5" rx="2"></rect><line x1="2" x2="22" y1="10" y2="10"></line>',
    'shield-check': '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"></path><path d="m9 12 2 2 4-4"></path>',
    'circle-check-big': '<path d="M21.801 10A10 10 0 1 1 17 3.335"></path><path d="m9 11 3 3L22 4"></path>',
}
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}


class Node:
    def __init__(self, tag, attrs, parent=None):
        self.tag, self.attrs, self.parent, self.children = tag, dict(attrs), parent, []

    def text(self):
        return re.sub(r'\s+', ' ', ''.join(c if isinstance(c, str) else c.text() for c in self.children)).strip()

    def iter(self):
        for c in self.children:
            if isinstance(c, Node):
                yield c
                yield from c.iter()

    def find_all(self, tag=None, **attrs):
        return [n for n in self.iter() if (tag is None or n.tag == tag)
                and all(n.attrs.get(k.replace('_', '-')) == v for k, v in attrs.items())]

    def find(self, tag=None, **attrs):
        r = self.find_all(tag, **attrs)
        return r[0] if r else None

    def kids(self, tag=None):
        return [c for c in self.children if isinstance(c, Node) and (tag is None or c.tag == tag)]

    def icon(self):
        svg = self.find('svg')
        m = re.search(r'lucide-([a-z0-9-]+)', (svg.attrs.get('class') or '') if svg else '')
        return m.group(1) if m else None


class Tree(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node('root', {})
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        n = Node(tag, attrs, self.cur)
        self.cur.children.append(n)
        if tag not in VOID:
            self.cur = n

    def handle_endtag(self, tag):
        n = self.cur
        while n is not self.root and n.tag != tag:
            n = n.parent
        if n is not self.root:
            self.cur = n.parent

    def handle_data(self, data):
        self.cur.children.append(data)


def heading(block):
    """(eyebrow, title) of a section block: the <p> and <h2> at its top."""
    h2 = block.find('h2')
    p = h2.parent.find('p') if h2 else None
    return (p.text() if p and p is not h2 else None), (h2.text() if h2 else None)


def extract(slug, raw):
    t = Tree()
    t.feed(raw)
    root = t.root
    agent = lambda i: root.find(data_agent_id=i)
    title = root.find('title').text()
    meta = root.find('meta', name='description')

    ov = agent('overview')
    ov_ps = ov.find_all('p')
    out = {
        'slug': slug,
        'source': f'https://www.eurodigi.ai/services/industry-specific/{slug}',
        'pageTitle': title,
        'metaDescription': meta.attrs.get('content') if meta else None,
        'eyebrow': ov_ps[0].text(),
        'headline': ov.find('h1').text(),
        'description': ov_ps[1].text(),
        'highlights': [li.text() for li in ov.find('ul').kids('li')],
    }

    pr = agent('problems')
    out['problemEyebrow'], out['problemHeading'] = heading(pr)
    out['problems'] = [{'icon': d.icon(), 'text': d.find('p').text()}
                       for d in pr.kids()[1].kids()]

    sol = agent('solutions')
    out['solutionsEyebrow'], out['solutionsHeading'] = heading(sol)
    out['solutions'] = []
    for i, art in enumerate(sol.find_all('article'), 1):
        h3 = art.find('h3')
        num_p = h3.parent.find('p')
        info = h3.parent.parent  # icon + number/name row
        col = info.parent        # left column
        ps = [p for p in col.kids('p')]
        lists = {p.text(): p for p in art.find_all('p')}
        def list_after(label, tag):
            p = lists.get(label)
            if not p:
                return []
            sib = p.parent.kids(tag)
            return [li.text() if not li.find_all('span') else li.find_all('span')[-1].text() for li in sib[0].kids('li')] if sib else []
        out['solutions'].append({
            'id': f'{slug}-solution-{i}',
            'number': re.sub(r'\D', '', num_p.text()).zfill(2),
            'icon': info.icon(),
            'name': h3.text(),
            'tagline': ps[0].text() if len(ps) > 0 else '',
            'description': ps[1].text() if len(ps) > 1 else '',
            'features': list_after('What it does', 'ul'),
            'deliverables': list_after('You get', 'ul'),
            'flow': list_after('How it flows', 'ol'),
        })

    ba = agent('before-after')
    out['beforeAfterEyebrow'], out['beforeAfterHeading'] = heading(ba)
    rows = ba.kids()[1].kids()[1].kids()
    out['beforeAfter'] = [{'before': r.kids()[0].text(), 'after': r.kids()[1].text()} for r in rows]

    ad = agent('addons')
    out['addonsEyebrow'], out['addonsHeading'] = heading(ad)
    out['addons'] = [{'id': f'{slug}-addon-{i}', 'name': d.find('h3').text(), 'description': d.find('p').text()}
                     for i, d in enumerate(ad.kids()[1].kids(), 1)]

    inc = agent('included')
    out['includedHeading'] = inc.find('h2').text()
    out['included'] = [li.text() for li in inc.find('ul').kids('li')]

    ig = agent('integrations')
    out['integrationsHeading'] = ig.find('h2').text()
    out['integrations'] = [{'icon': d.icon(), 'name': d.text()} for d in ig.kids('div')[0].kids()]

    gs = agent('getting-started')
    out['stepsEyebrow'], out['stepsHeading'] = heading(gs)
    out['steps'] = [{'title': d.find('h3').text(), 'text': d.find_all('p')[-1].text()} for d in gs.kids()[1].kids()]

    fq = agent('faqs')
    out['faqsHeading'] = fq.find('h2').text()
    out['faqs'] = [{'q': d.find('h3').text(), 'a': d.find('p').text()} for d in fq.kids()[1].kids()]

    bd = agent('book-demo')
    out['ctaHeading'] = bd.find('h2').text()
    out['ctaText'] = bd.find('p').text()
    return out


def icons(raw):
    found = {}
    for m in re.finditer(r'<svg[^>]*class="lucide lucide-([a-z0-9-]+)[^"]*"[^>]*>(.*?)</svg>', raw, re.S):
        found.setdefault(m.group(1), m.group(2))
    return found


def main(src):
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    index = open(os.path.join(here, 'index.html'), encoding='utf-8').read()
    industries, all_icons = [], {**EXTRA_ICONS, **icons(index)}
    for slug in SLUGS:
        raw = open(os.path.join(src, slug + '.html'), encoding='utf-8').read()
        all_icons.update({k: v for k, v in icons(raw).items() if k not in all_icons})
        industries.append(extract(slug, raw))
    # catalogue name, blurb and image come from the catalogue page itself
    for card in re.finditer(r'<img src="([^"]+)" alt="([^"]+)" class="w-full h-64[^"]*"[^>]*/><h3[^>]*><a[^>]*href="[^"]*(?:industry-specific|payment)/([a-z-]+)/?"[^>]*>([^<]+)</a></h3><p[^>]*>([^<]+)</p>', index):
        ind = next(i for i in industries if i['slug'] == card.group(3))
        ind['name'] = htmllib.unescape(card.group(4))
        ind['image'] = card.group(1)
        ind['catalogueBlurb'] = htmllib.unescape(card.group(5))
    missing = [i['slug'] for i in industries if 'name' not in i]
    assert not missing, missing
    os.makedirs(os.path.join(here, 'data'), exist_ok=True)
    with open(os.path.join(here, 'data', 'industries.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump({'source': 'https://www.eurodigi.ai/services/industry-specific', 'industries': industries}, f, ensure_ascii=False, indent=1)
    with open(os.path.join(here, 'data', 'icons.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(all_icons, f, ensure_ascii=False, indent=1)
    for i in industries:
        print(f"{i['slug']:18} sol={len(i['solutions'])} feats={[len(s['features']) for s in i['solutions']]} "
              f"deliv={[len(s['deliverables']) for s in i['solutions']]} flow={[len(s['flow']) for s in i['solutions']]} "
              f"addons={len(i['addons'])} ba={len(i['beforeAfter'])} faqs={len(i['faqs'])} steps={len(i['steps'])} "
              f"incl={len(i['included'])} integ={len(i['integrations'])} icons={[s['icon'] for s in i['solutions']]}")
    print('icons:', len(all_icons))


if __name__ == '__main__':
    main(sys.argv[1])
