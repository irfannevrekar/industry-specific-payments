"""Build one payment page per industry: payment/<slug>/index.html.

Each page is the site header, three price cards (one per solution on the industry's
eurodigi.ai page) and the site footer. Card content comes from data/industries.json
(extracted from the live industry pages by tools/extract_industries.py), prices from
config/pricing.json and each card's Pay Now link from config/stripe-links.json.
The header and footer are copied from index.html so every page matches the catalogue.

It also points each catalogue card on index.html at its payment page.

Usage: python tools/build_payment_pages.py
"""
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIGIN = 'https://www.eurodigi.ai'
KIND_BY_ICON = {'phone-call': 'calling-agent', 'megaphone': 'lead-generation', 'message-square': 'omnichannel'}

e = lambda s: html.escape(str(s), quote=True)


def load(path):
    with open(os.path.join(ROOT, path), encoding='utf-8') as f:
        return json.load(f) if path.endswith('.json') else f.read()


ICONS = load('data/icons.json')


def icon(name, cls='pay-icon'):
    body = ICONS.get(name) or ICONS['circle-check']
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" '
            f'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
            f'class="{cls}" aria-hidden="true">{body}</svg>')


def money(amount, currency):
    return f'{currency} {amount:,.0f}'


def prices_for(ind, pricing):
    """Setup + monthly price per solution, with per-industry overrides."""
    over = pricing.get('industries', {}).get(ind['slug'], {})
    prices = []
    for n, s in enumerate(ind['solutions'], 1):
        kind = KIND_BY_ICON.get(s['icon'], 'calling-agent')
        p = dict(pricing['defaults']['solutions'][kind])
        p.update(over.get('solutions', {}).get(str(n), {}))
        prices.append(p)
    return prices


def stripe_links():
    """{slug: [url, url, url]} from config/stripe-links.json; empty string = no link yet."""
    cfg = load('config/stripe-links.json')
    links = {}
    for slug, entry in cfg.items():
        if slug.startswith('_'):
            continue
        urls = []
        for s in entry['solutions']:
            url = (s.get('url') or '').strip()
            if url and not url.startswith('https://'):
                raise SystemExit(f'config/stripe-links.json: {slug} solution {s["solution"]}: link must start with https://')
            if url and not re.match(r'https://(buy|checkout)\.stripe\.com/', url):
                print(f'warning: {slug} solution {s["solution"]}: {url} is not a Stripe link')
            urls.append(url)
        links[slug] = urls
    return links


def split_shell(index):
    """(head, header, footer) of index.html around its <main> content."""
    m = re.search(r'<main [^>]*>', index)
    end = index.index('</main>')
    return index[:index.index('</head>')], index[index.index('<body>'):m.end()], index[end:]


def head_for(head, ind, url):
    title = f"Buy {ind['name']} AI Solutions | EuroDigital"
    desc = f"Prices for EuroDigital's AI solutions for {ind['name'].lower()}: {', '.join(s['name'].lower() for s in ind['solutions'])}."
    head = re.sub(r'<title>.*?</title>', f'<title>{e(title)}</title>', head, flags=re.S)
    head = re.sub(r'(<meta (?:name="description"|property="og:description"|name="twitter:description") content=")[^"]*', lambda m: m.group(1) + e(desc), head)
    head = re.sub(r'(<meta (?:property="og:title"|name="twitter:title") content=")[^"]*', lambda m: m.group(1) + e(title), head)
    head = re.sub(r'(<link rel="canonical" href=")[^"]*|(<meta property="og:url" content=")[^"]*', lambda m: (m.group(1) or m.group(2)) + url, head)
    head = head.replace('content="index, follow, max-image-preview:large, max-snippet:-1"', 'content="noindex, follow"')
    return head + '<link rel="stylesheet" href="/assets/payment.css"/>'


def pay_button(url, name):
    label = f'aria-label="Pay now for {e(name)}"'
    if url:
        return f'<a class="pay-price-btn" href="{e(url)}" data-stripe-link="true" {label}>{icon("credit-card", "pay-icon-sm")}Pay Now</a>'
    # no Stripe link yet: the button shows but goes nowhere
    return (f'<a class="pay-price-btn" role="link" aria-disabled="true" data-stripe-link="pending" {label}>'
            f'{icon("credit-card", "pay-icon-sm")}Pay Now</a><p class="pay-price-pending">Payment link coming soon</p>')


def page_body(ind, pricing, links):
    """Three price cards, one per solution, each with a Pay Now button."""
    cur = pricing['currency']
    cards = []
    for n, (s, p) in enumerate(zip(ind['solutions'], prices_for(ind, pricing)), 1):
        url = links[n - 1] if n - 1 < len(links) else ''
        feats = ''.join(f'<li>{icon("circle-check", "pay-icon-sm pay-tick")}<span>{e(f)}</span></li>' for f in s['features'])
        deliv = ''.join(f'<li>{e(d)}</li>' for d in s['deliverables'])
        cards.append(f'''
    <article class="pay-price-card" id="price-{n}">
      <div class="pay-price-card-top"><span class="pay-sol-icon">{icon(s['icon'])}</span><span class="pay-eyebrow">Solution {e(s['number'])}</span></div>
      <h3>{e(s['name'])}</h3>
      <p class="pay-price-card-tagline">{e(s['tagline'])}</p>
      <p class="pay-price-amount"><span class="pay-price-cur">{e(cur)}</span>{p['monthly']:,.0f}<span class="pay-price-per">/month</span></p>
      <p class="pay-price-setup">+ {money(p['setup'], cur)} one-time setup</p>
      {pay_button(url, s['name'])}
      <ul class="pay-feature-list pay-price-features">{feats}</ul>
      <p class="pay-mini-label">You get</p>
      <ul class="pay-bullets">{deliv}</ul>
    </article>''')
    return f'''
<section class="pay-pricing" id="pricing" aria-labelledby="pricing-title">
  <div class="pay-container">
    <div class="pay-pricing-head">
      <p class="pay-eyebrow">{e(ind['name'])} pricing</p>
      <h2 id="pricing-title">{e(ind['solutionsHeading'])}</h2>
      <p>Monthly prices in {e(cur)}, plus a one-time setup fee. Prices exclude {pricing['vatPercent']}% VAT.</p>
    </div>
    <div class="pay-price-grid">{''.join(cards)}
    </div>
  </div>
</section>
'''


def main():
    index_path = os.path.join(ROOT, 'index.html')
    index = load('index.html')
    pricing = load('config/pricing.json')
    industries = load('data/industries.json')['industries']
    head, header, footer = split_shell(index)
    links = stripe_links()
    for ind in industries:
        url = f'/payment/{ind["slug"]}/'
        out = os.path.join(ROOT, 'payment', ind['slug'])
        os.makedirs(out, exist_ok=True)
        doc = head_for(head, ind, ORIGIN + url) + '</head>' + header + page_body(ind, pricing, links.get(ind['slug'], [])) + footer
        with open(os.path.join(out, 'index.html'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(doc)
    # catalogue cards -> payment pages
    new_index = re.sub(r'href="(?:/|https://www\.eurodigi\.ai/)services/industry-specific/([a-z-]+)"',
                       r'href="/payment/\1/"', index)
    if new_index != index:
        with open(index_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(new_index)
    print(f'built {len(industries)} payment pages; catalogue links -> /payment/<slug>/: '
          f'{len(re.findall(r"href=\"/payment/", new_index))}')


if __name__ == '__main__':
    main()
