"""Build one payment page per industry: payment/<slug>/index.html.

Content comes from data/industries.json (extracted from the live industry pages by
tools/extract_industries.py), prices from config/pricing.json. The site header, footer and
closing call-to-action are copied from index.html so every page matches the catalogue.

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
COUNTRIES = ['United Arab Emirates', 'Saudi Arabia', 'Qatar', 'Oman', 'Kuwait', 'Bahrain', 'India', 'Other']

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
    """Setup + monthly per solution and monthly per add-on, with per-industry overrides."""
    over = pricing.get('industries', {}).get(ind['slug'], {})
    sols = []
    for n, s in enumerate(ind['solutions'], 1):
        kind = KIND_BY_ICON.get(s['icon'], 'calling-agent')
        p = dict(pricing['defaults']['solutions'][kind])
        p.update(over.get('solutions', {}).get(str(n), {}))
        sols.append({'id': s['id'], 'name': s['name'], 'setup': p['setup'], 'monthly': p['monthly']})
    addons = [{'id': a['id'], 'name': a['name'],
               'monthly': over.get('addons', {}).get(str(n), pricing['defaults']['addonMonthly'])}
              for n, a in enumerate(ind['addons'], 1)]
    return sols, addons


def split_shell(index):
    """(head, header, footer) of index.html around its <main> content."""
    m = re.search(r'<main [^>]*>', index)
    end = index.index('</main>')
    return index[:index.index('</head>')], index[index.index('<body>'):m.end()], index[end:]


def head_for(head, ind, url):
    title = f"Buy {ind['name']} AI Solutions | EuroDigital"
    desc = f"Choose and pay for EuroDigital's AI solutions for {ind['name'].lower()}: {', '.join(s['name'].lower() for s in ind['solutions'])}."
    head = re.sub(r'<title>.*?</title>', f'<title>{e(title)}</title>', head, flags=re.S)
    head = re.sub(r'(<meta (?:name="description"|property="og:description"|name="twitter:description") content=")[^"]*', lambda m: m.group(1) + e(desc), head)
    head = re.sub(r'(<meta (?:property="og:title"|name="twitter:title") content=")[^"]*', lambda m: m.group(1) + e(title), head)
    head = re.sub(r'(<link rel="canonical" href=")[^"]*|(<meta property="og:url" content=")[^"]*', lambda m: (m.group(1) or m.group(2)) + url, head)
    head = head.replace('content="index, follow, max-image-preview:large, max-snippet:-1"', 'content="noindex, follow"')
    return head + '<link rel="stylesheet" href="/assets/payment.css"/>'


def chip_list(items, cls):
    return ''.join(f'<li class="{cls}">{icon("check", "pay-icon-sm")}{e(t)}</li>' for t in items)


def solution_card(s, price, cur):
    feats = ''.join(f'<li>{icon("circle-check", "pay-icon-sm pay-tick")}<span>{e(f)}</span></li>' for f in s['features'])
    deliv = ''.join(f'<li>{e(d)}</li>' for d in s['deliverables'])
    flow = ''.join(f'<li><span class="pay-flow-n">{n}</span><span>{e(f)}</span></li>' for n, f in enumerate(s['flow'], 1))
    return f'''
<div class="pay-option" data-option="{e(s['id'])}">
  <label class="pay-option-main">
    <input type="checkbox" name="solution" value="{e(s['id'])}" class="pay-check"/>
    <span class="pay-checkbox" aria-hidden="true">{icon("check", "pay-icon-sm")}</span>
    <span class="pay-sol-icon">{icon(s['icon'])}</span>
    <span class="pay-option-text">
      <span class="pay-eyebrow">Solution {e(s['number'])}</span>
      <span class="pay-option-title">{e(s['name'])}</span>
      <span class="pay-option-tagline">{e(s['tagline'])}</span>
      <span class="pay-option-desc">{e(s['description'])}</span>
    </span>
    <span class="pay-price">
      <span class="pay-price-main">{money(price['monthly'], cur)}<small>/month</small></span>
      <span class="pay-price-sub">+ {money(price['setup'], cur)} one-time setup</span>
    </span>
  </label>
  <details class="pay-details">
    <summary>What's included {icon("chevron-down", "pay-icon-sm pay-chev")}</summary>
    <div class="pay-details-grid">
      <div><p class="pay-mini-label">What it does</p><ul class="pay-feature-list">{feats}</ul></div>
      <div>
        <p class="pay-mini-label">You get</p><ul class="pay-bullets">{deliv}</ul>
        <p class="pay-mini-label">How it flows</p><ol class="pay-flow">{flow}</ol>
      </div>
    </div>
  </details>
</div>'''


def addon_card(a, price, cur):
    return f'''
<label class="pay-addon">
  <input type="checkbox" name="addon" value="{e(a['id'])}" class="pay-check"/>
  <span class="pay-checkbox" aria-hidden="true">{icon("check", "pay-icon-sm")}</span>
  <span class="pay-addon-text"><span class="pay-addon-title">{e(a['name'])}</span><span class="pay-addon-desc">{e(a['description'])}</span></span>
  <span class="pay-addon-price">+ {money(price, cur)}<small>/month</small></span>
</label>'''


def field(name, label, type_='text', autocomplete='', required=True, extra='', full=False):
    req = ' required' if required else ''
    opt = '' if required else ' <span class="pay-optional">(optional)</span>'
    return (f'<div class="pay-field{" pay-field-full" if full else ""}"><label for="f-{name}">{e(label)}{opt}</label>'
            f'<input id="f-{name}" name="{name}" type="{type_}" autocomplete="{autocomplete}"{req}{extra}/>'
            f'<p class="pay-error" id="f-{name}-error" hidden></p></div>')


def page_body(ind, pricing):
    cur = pricing['currency']
    sols, addons = prices_for(ind, pricing)
    checkout = pricing['checkout']
    demo = checkout.get('mode', 'demo') != 'endpoint'
    bank = checkout.get('bankTransfer', {})
    data = {
        'industry': {'slug': ind['slug'], 'name': ind['name']},
        'currency': cur, 'vatPercent': pricing['vatPercent'],
        'annualDiscountPercent': pricing['annualDiscountPercent'],
        'bundleDiscountPercent': pricing['bundleDiscountPercent'],
        'solutions': sols, 'addons': addons,
        'checkout': {'mode': 'demo' if demo else 'endpoint', 'endpoint': checkout.get('endpoint', '')},
    }
    banner = ('<div class="pay-placeholder" role="note">Prices on this page are placeholders. '
              'Set real prices in <code>config/pricing.json</code> and rebuild before taking payments.</div>'
              if pricing.get('placeholderPrices') else '')
    sol_cards = ''.join(solution_card(s, p, cur) for s, p in zip(ind['solutions'], sols))
    addon_cards = ''.join(addon_card(a, p['monthly'], cur) for a, p in zip(ind['addons'], addons))
    countries = ''.join(f'<option{" selected" if c == COUNTRIES[0] else ""}>{e(c)}</option>' for c in COUNTRIES)
    included = ''.join(f'<li>{icon("circle-check", "pay-icon-sm pay-tick")}<span>{e(t)}</span></li>' for t in ind['included'])
    steps = ''.join(f'<li class="pay-step"><p class="pay-eyebrow">Step {n}</p><h3>{e(s["title"])}</h3><p>{e(s["text"])}</p></li>'
                    for n, s in enumerate(ind['steps'], 1))
    faqs = ''.join(f'<details class="pay-faq"><summary>{e(f["q"])}{icon("chevron-down", "pay-icon-sm pay-chev")}</summary><p>{e(f["a"])}</p></details>'
                   for f in ind['faqs'])
    integrations = ''.join(f'<li>{icon(i["icon"], "pay-icon-sm")}{e(i["name"])}</li>' for i in ind['integrations'])

    card_panel = f'''
      <div class="pay-method-panel" data-panel="card">
        <p class="pay-demo-note">{icon("info", "pay-icon-sm")}<span><strong>Demo mode.</strong> Nothing is charged, stored or sent. Use test card <code>4242 4242 4242 4242</code>, any future date and any CVC.</span></p>
        <div class="pay-fields">
          {field("cardName", "Name on card", autocomplete="cc-name", full=True)}
          {field("cardNumber", "Card number", "text", "cc-number", extra=' inputmode="numeric" placeholder="1234 1234 1234 1234" maxlength="23"', full=True)}
          {field("cardExpiry", "Expiry (MM/YY)", "text", "cc-exp", extra=' inputmode="numeric" placeholder="MM/YY" maxlength="5"')}
          {field("cardCvc", "CVC", "text", "cc-csc", extra=' inputmode="numeric" placeholder="123" maxlength="4"')}
        </div>
      </div>''' if demo else f'''
      <div class="pay-method-panel" data-panel="card">
        <p class="pay-demo-note">{icon("lock", "pay-icon-sm")}<span>You'll enter your card on our payment provider's secure page after you click Pay.</span></p>
      </div>'''
    bank_radio = (f'<label class="pay-method"><input type="radio" name="method" value="bank"/>{icon("landmark", "pay-icon-sm")}<span>Bank transfer</span></label>'
                  if bank.get('enabled') else '')
    bank_panel = (f'<div class="pay-method-panel" data-panel="bank" hidden><p class="pay-demo-note">{icon("info", "pay-icon-sm")}<span>{e(bank.get("note", ""))}</span></p></div>'
                  if bank.get('enabled') else '')

    return f'''
{banner}
<section class="pay-hero">
  <div class="pay-container">
    <nav aria-label="Breadcrumb" class="pay-breadcrumb"><ol>
      <li><a href="{ORIGIN}/">Home</a>{icon("chevron-right", "pay-icon-sm")}</li>
      <li><a href="{ORIGIN}/services">Services</a>{icon("chevron-right", "pay-icon-sm")}</li>
      <li><a href="/">Industry-Specific AI</a>{icon("chevron-right", "pay-icon-sm")}</li>
      <li aria-current="page">{e(ind['name'])}</li>
    </ol><a class="pay-back" href="/">{icon("arrow-left", "pay-icon-sm")}All industries</a></nav>
    <div class="pay-hero-grid">
      <div>
        <p class="pay-hero-eyebrow">{e(ind['eyebrow'])} · Checkout</p>
        <h1>{e(ind['headline'])}</h1>
        <p class="pay-hero-text">{e(ind['description'])}</p>
        <ul class="pay-chips">{chip_list(ind['highlights'], 'pay-chip')}</ul>
        <a class="pay-hero-link" href="{e(ind['source'])}" target="_blank" rel="noopener">Read the full {e(ind['name'])} page{icon("external-link", "pay-icon-sm")}</a>
      </div>
      <div class="pay-hero-media"><img src="{e(ind['image'])}" alt="{e(ind['name'])}"/><div class="pay-hero-problem">
        <p class="pay-mini-label">{e(ind['problemHeading'])}</p>
        <ul>{''.join(f'<li>{icon(p["icon"], "pay-icon-sm")}<span>{e(p["text"])}</span></li>' for p in ind['problems'])}</ul>
      </div></div>
    </div>
  </div>
</section>

<section class="pay-body" id="checkout">
  <div class="pay-container pay-grid" id="pay-checkout">
    <form id="pay-form" class="pay-form" novalidate>
      <fieldset class="pay-card">
        <legend class="pay-legend"><span class="pay-step-n">1</span>Choose your solutions</legend>
        <p class="pay-hint">{e(ind['solutionsHeading'])}. Pick one or more; take all three and save {pricing['bundleDiscountPercent']}% on monthly fees.</p>
        <div class="pay-options">{sol_cards}</div>
        <p class="pay-error" id="solution-error" hidden></p>
      </fieldset>

      <fieldset class="pay-card">
        <legend class="pay-legend"><span class="pay-step-n">2</span>{e(ind['addonsHeading'])} <span class="pay-optional">(optional add-ons)</span></legend>
        <div class="pay-addons">{addon_cards}</div>
      </fieldset>

      <fieldset class="pay-card">
        <legend class="pay-legend"><span class="pay-step-n">3</span>Billing</legend>
        <div class="pay-cycle">
          <label class="pay-cycle-opt"><input type="radio" name="cycle" value="monthly" checked/><span><strong>Monthly</strong><small>Pay month to month</small></span></label>
          <label class="pay-cycle-opt"><input type="radio" name="cycle" value="annual"/><span><strong>Annual <em class="pay-save">Save {pricing['annualDiscountPercent']}%</em></strong><small>Billed once a year</small></span></label>
        </div>
      </fieldset>

      <fieldset class="pay-card">
        <legend class="pay-legend"><span class="pay-step-n">4</span>Your details</legend>
        <div class="pay-fields">
          {field("fullName", "Full name", autocomplete="name")}
          {field("company", "Company", autocomplete="organization")}
          {field("email", "Work email", "email", "email")}
          {field("phone", "Phone", "tel", "tel", extra=' placeholder="+971 5X XXX XXXX"')}
          <div class="pay-field"><label for="f-country">Country</label><select id="f-country" name="country" autocomplete="country-name">{countries}</select></div>
          {field("trn", "VAT / TRN number", autocomplete="off", required=False)}
          <div class="pay-field pay-field-full"><label for="f-notes">Anything we should know? <span class="pay-optional">(optional)</span></label><textarea id="f-notes" name="notes" rows="3" placeholder="Your CRM, call volumes, languages, go-live date..."></textarea></div>
        </div>
      </fieldset>

      <fieldset class="pay-card">
        <legend class="pay-legend"><span class="pay-step-n">5</span>Payment</legend>
        <div class="pay-methods">
          <label class="pay-method"><input type="radio" name="method" value="card" checked/>{icon("credit-card", "pay-icon-sm")}<span>Card</span></label>
          {bank_radio}
        </div>
        {card_panel}
        {bank_panel}
        <label class="pay-terms"><input type="checkbox" name="terms" id="f-terms" required/><span>I agree to EuroDigital's <a href="{ORIGIN}/terms" target="_blank" rel="noopener">Terms</a> and <a href="{ORIGIN}/privacy" target="_blank" rel="noopener">Privacy Policy</a>.</span></label>
        <p class="pay-error" id="f-terms-error" hidden></p>
      </fieldset>
    </form>

    <aside class="pay-summary" aria-labelledby="pay-summary-title">
      <div class="pay-card pay-summary-card">
        <div class="pay-summary-head"><img src="{e(ind['image'])}" alt=""/><div><p class="pay-eyebrow">{e(ind['name'])}</p><h2 id="pay-summary-title">Order summary</h2></div></div>
        <div id="pay-lines" class="pay-lines" aria-live="polite"></div>
        <dl id="pay-totals" class="pay-totals"></dl>
        <p class="pay-error" id="pay-form-error" role="alert" hidden></p>
        <button type="submit" form="pay-form" id="pay-submit" class="pay-submit">{icon("lock", "pay-icon-sm")}<span>Pay</span></button>
        <p class="pay-secure">{icon("shield-check", "pay-icon-sm")}Prices exclude VAT until the total. You can change or add solutions later with your account manager.</p>
      </div>
      <div class="pay-card pay-included">
        <p class="pay-mini-label">{e(ind['includedHeading'])}</p>
        <ul class="pay-feature-list">{included}</ul>
        <p class="pay-mini-label">{e(ind['integrationsHeading'])}</p>
        <ul class="pay-integrations">{integrations}</ul>
      </div>
    </aside>
  </div>

  <div class="pay-container pay-success" id="pay-success" hidden tabindex="-1"></div>
</section>

<section class="pay-after">
  <div class="pay-container">
    <p class="pay-eyebrow">After you pay</p>
    <h2>{e(ind['stepsHeading'])}</h2>
    <ol class="pay-steps">{steps}</ol>
    <div class="pay-faqs"><h2>{e(ind['faqsHeading'])}</h2>{faqs}</div>
  </div>
</section>
<script type="application/json" id="pay-data">{json.dumps(data, ensure_ascii=False).replace("</", "<\\/")}</script>
'''


def main():
    index_path = os.path.join(ROOT, 'index.html')
    index = load('index.html')
    pricing = load('config/pricing.json')
    industries = load('data/industries.json')['industries']
    head, header, footer = split_shell(index)
    footer = footer.replace('<script src="/assets/page.js"></script>',
                            '<script src="/assets/page.js"></script><script src="/assets/payment.js"></script>')
    for ind in industries:
        url = f'/payment/{ind["slug"]}/'
        out = os.path.join(ROOT, 'payment', ind['slug'])
        os.makedirs(out, exist_ok=True)
        doc = head_for(head, ind, ORIGIN + url) + '</head>' + header + page_body(ind, pricing) + footer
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
