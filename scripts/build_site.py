#!/usr/bin/env python3
"""Render the magazine into the docs directory for GitHub Pages."""

import json
import re
from datetime import date
from hashlib import sha256
from html import escape
from pathlib import Path
from xml.etree import ElementTree
from xml.sax.saxutils import escape as xml_escape

from submission_calendar import CALENDAR_FILE, calendar_calls, deadline_preview, write_calendar

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'site'
OUTPUT = ROOT / 'docs'
DOMAIN = 'https://www.anemonemagazine.com/'
PLACEHOLDER = re.compile(r'{{(\w+)}}')

PAGES = {
    '': ('Anemone Magazine | Literary Magazine for Young Writers', 'An independent literary magazine publishing fiction, nonfiction, poetry, and art by young creators.'),
    'issues': ('Issue archive', 'Read past general and themed editions of Anemone Magazine.'),
    'editors-picks': ('Editor’s Picks', 'Discover selected fiction, poetry, and essays from the Anemone Magazine archive.'),
    'submissions': ('Submission guidelines', 'Submit fiction, nonfiction, poetry, art, or photography to Anemone Magazine.'),
    'upcoming-issues': ('Submission calendar', 'Find Anemone’s submission deadlines, upcoming themes, and staff applications.'),
    'writingworkshops': ('Free Writing Workshops for Young Writers', 'Join Anemone’s free writing workshops or apply to volunteer as a mentor.'),
    'writing-resources': ('Writing resources', 'Find poetry prompts for teens, fiction revision exercises, and a guide to submitting your first short story.'),
    'reach': ('Our reach', 'Explore a country-level map of Anemone Magazine’s contributors and readers.'),
    'masthead': ('Masthead', 'Meet the editors and creative team behind Anemone Magazine.'),
    'faqs': ('Frequently asked questions', 'Find answers to common questions about submitting to Anemone Magazine.'),
    'feedback': ('Feedback', 'Tell the Anemone Magazine editors what’s working well and what we could improve.'),
    'privacy-policy': ('Privacy policy', 'Learn how Anemone Magazine handles contributor information.'),
    'photo-credits': ('Photo credits', 'Meet the photographers whose anemones appear throughout the magazine.'),
}
NAVIGATION = {'issues': 'Issues', 'writingworkshops': 'Workshops', 'writing-resources': 'Resources',
              'masthead': 'Masthead', 'reach': 'Reach'}


def substitute(template, values):
    return PLACEHOLDER.sub(lambda match: values[match[1]], template)


def relative_root(slug):
    return '../' * (slug.count('/') + 1) if slug else './'


def asset_version(filename):
    return sha256((OUTPUT / 'assets' / filename).read_bytes()).hexdigest()[:12]


def metadata(issue):
    label = f'Themed Issue {issue["theme"]}' if 'theme' in issue else 'General issue'
    return f'{label} · {issue["date"]}'


def artwork(filename, root, css_class, *, lazy=False):
    path = f'assets/images/{filename}'
    if not (OUTPUT / path).is_file():
        raise FileNotFoundError(OUTPUT / path)
    loading = ' loading="lazy"' if lazy else ''
    return (f'<img class="{css_class}" src="{root}{escape(path)}" alt="" '
            f'width="960" height="640" decoding="async"{loading}>')


def homepage_messages(messages):
    elements = []
    for day, message in messages.items():
        if not re.fullmatch(r'(?:[0-9]{4}-)?[0-9]{2}-[0-9]{2}', day):
            raise ValueError(f'Homepage message date must be MM-DD or YYYY-MM-DD: {day}')
        try:
            date.fromisoformat(f'2000-{day}' if len(day) == 5 else day)
        except ValueError as error:
            raise ValueError(f'Invalid homepage message date: {day}') from error
        if not isinstance(message, str) or not message.strip():
            raise ValueError(f'Enter a homepage message for {day}')
        elements.append(f'<p class="hero-message" data-hero-message="{day}" hidden>{escape(message.strip())}</p>')
    return '\n      '.join(elements)


def photo_credit_list(photos):
    return '\n      '.join(
        f'<div><dt>{escape(photo["title"])}</dt>'
        f'<dd>Photograph by {escape(photo["photographer"])} · '
        f'<a href="{escape(photo["source"])}">{escape(photo["source_title"])}</a> · '
        f'<a href="{escape(photo["license_url"])}">{escape(photo["license"])}</a></dd></div>'
        for photo in photos.values()
    )


def cover(issue, root, detail=False):
    title = escape(issue['title'])
    if filename := issue.get('cover'):
        cover_path = OUTPUT / 'assets' / 'covers' / filename
        if not cover_path.is_file():
            raise FileNotFoundError(cover_path)
        alt = f'Cover of {title}' if detail else ''
        loading = '' if detail else ' loading="lazy" decoding="async"'
        return f'<div class="cover-stage"><img src="{root}assets/covers/{escape(filename)}" alt="{alt}"{loading}></div>'
    return f'<div class="cover-stage fallback" aria-hidden="true"><span>{title}</span></div>'


def publication_year(issue):
    match = re.search(r'\b([0-9]{4})\s*$', issue['date'])
    return match.group(1) if match else ''


def issue_cards(issues, root, *, filterable=False):
    cards = []
    for issue in issues:
        year = f' data-year="{publication_year(issue)}"' if filterable else ''
        cards.append(
            f'<a class="issue-card" href="{root}{issue["slug"]}/"{year}>'
            f'{cover(issue, root)}<span class="issue-meta">{escape(metadata(issue))}</span>'
            f'<span class="issue-title">{escape(issue["title"])}</span></a>'
        )
    return '\n    '.join(cards)


def google_form_action(form):
    url = form['url']
    if not re.fullmatch(r'https://docs\.google\.com/forms/d/e/[A-Za-z0-9_-]+/viewform', url):
        raise ValueError('Use the full public responder URL for the Google Form')
    return url.removesuffix('/viewform') + '/formResponse'


def newsletter_signup(data):
    form = data['newsletter_google_form']
    email_field = form['email_field']
    if not re.fullmatch(r'entry\.[0-9]+|emailAddress', email_field):
        raise ValueError('Use the Google Forms email field name for newsletter_google_form.email_field')
    action = google_form_action(form)
    # Extend the browser's email check with SMTP length limits and dot placement.
    email_pattern = (
        r'(?=.{1,254}$)(?=[^@]{1,64}@)'
        r'[^.\s@]+(?:\.[^.\s@]+)*@[^.\s@]+(?:\.[^.\s@]+)+'
    )
    return f'''<form class="google-form newsletter-form" data-google-form="newsletter signup" action="{action}" method="post" target="_blank" rel="noopener" aria-labelledby="newsletter">
      <div class="form-fields">
        <label for="newsletter-email">Email address</label>
        <div class="newsletter-fields">
          <input id="newsletter-email" name="{email_field}" type="email" autocomplete="email" pattern="{email_pattern}" aria-describedby="newsletter-status" data-required-message="Enter your email address." data-invalid-message="Enter a valid email address, such as reader@example.com." required>
          <button class="button" type="submit">Subscribe</button>
        </div>
      </div>
      <p class="small form-status" id="newsletter-status" role="status" tabindex="-1"></p>
    </form>'''


def pick_cards(picks, root, heading_level):
    return '\n    '.join(
        f'<a class="pick-card" href="{root}editors-picks/{escape(pick["slug"])}/">'
        f'{artwork(pick["artwork"], root, "pick-image", lazy=True)}'
        f'<div class="pick-copy"><p class="eyebrow">{escape(pick["genre"])}</p>'
        f'<h{heading_level}>{escape(pick["title"])}</h{heading_level}>'
        f'<p class="pick-byline">By {escape(pick["author"])}</p>'
        f'<p>{escape(pick["summary"])}</p></div></a>'
        for pick in picks
    )


def pick_spotlight(pick, root):
    feature = f'{root}editors-picks/{escape(pick["slug"])}/'
    return f'''<section class="wrap section" aria-labelledby="spotlight-title">
  <div class="spotlight-panel">
    <div class="spotlight-copy">
      <p class="eyebrow">Editor’s Pick · {escape(pick['genre'])}</p>
      <h2 id="spotlight-title">{escape(pick['title'])}</h2>
      <p class="pick-byline">By {escape(pick['author'])}</p>
      <blockquote class="spotlight-excerpt" cite="{escape(pick['reader'])}"><p>{escape(pick['excerpt'])}</p></blockquote>
      <div class="actions">
        <a class="button" href="{feature}">Read the feature</a>
        <a class="text-link" href="{feature}#share-pick">Share this pick</a>
      </div>
    </div>
    {artwork(pick['artwork'], root, 'spotlight-image', lazy=True)}
  </div>
</section>'''


def canva_page_link(issue, page_id, root):
    reader = issue.get('reader', '')
    if not reader.startswith('https://www.canva.com/design/') or not re.fullmatch(r'[A-Za-z0-9_-]+', page_id):
        raise ValueError('A Canva page link needs an issue reader URL and a valid page ID')
    return f'{root}{issue["slug"]}/?page={page_id}#reader'


def pick_body(pick, issue, root, graphic):
    title = escape(pick['title'])
    reader = escape(pick['reader'])
    reading_link = reader
    reading_label = 'Read the full piece'
    if page_id := pick.get('canva_page_id'):
        reading_link = escape(canva_page_link(issue, page_id, root))
        reading_label = 'Read in the original issue'
    return f'''<article class="wrap pick-article">
  <header class="page-heading page-heading-art">
    <div class="page-intro">
      <a class="pick-back text-link" href="{root}editors-picks/">All Editor’s Picks</a>
      <p class="eyebrow">{escape(pick['genre'])}</p>
      <h1>{title}</h1>
      <p class="pick-byline">By {escape(pick['author'])}</p>
      <p class="lede">{escape(pick['summary'])}</p>
      <div class="actions">
        <a class="button" href="{reading_link}">{reading_label}</a>
        <a class="text-link" href="{root}{escape(issue['slug'])}/">View {escape(issue['title'])}</a>
        <a class="text-link" href="#share-pick">Share</a>
      </div>
      <p class="pick-issue-page small">Page {pick['page']} in the issue.</p>
    </div>
    {artwork(pick['artwork'], root, 'page-art')}
  </header>
  <div class="content-layout">
    <div class="prose">
      <h2>Excerpt</h2>
      <blockquote class="pick-excerpt" cite="{reader}"><p>{escape(pick['excerpt'])}</p></blockquote>
      <h2>Why we picked it</h2>
      <p>{escape(pick['note'])}</p>
    </div>
    <aside class="aside-panel pick-share" aria-labelledby="share-pick">
      <h2 id="share-pick">Share this piece</h2>
      <img src="{root}{escape(graphic)}" width="1200" height="630" loading="lazy" decoding="async" alt="Anemone Magazine share graphic for {title} by {escape(pick['author'])}">
      <div class="actions">
        <button class="button" type="button" data-copy-link="pick-copy-status" hidden>Copy link</button>
        <a class="text-link" href="{root}{escape(graphic)}" download="anemone-{escape(pick['slug'])}-share.png">Download graphic</a>
      </div>
      <p id="pick-copy-status" class="copy-link-status small" role="status"></p>
    </aside>
  </div>
</article>
<script src="{root}assets/share-link.js" defer></script>'''


def resource_cards(resources, root):
    return '\n    '.join(
        f'<a class="pick-card resource-card" href="{root}writing-resources/{escape(resource["slug"])}/">'
        f'{artwork(resource["artwork"], root, "pick-image", lazy=True)}'
        f'<div class="pick-copy"><p class="eyebrow">{escape(resource["topic"])}</p>'
        f'<h2>{escape(resource["title"])}</h2><p>{escape(resource["summary"])}</p></div></a>'
        for resource in resources
    )


def resource_body(resource, resources, root):
    content = (SOURCE / 'resources' / f'{resource["slug"]}.html').read_text(encoding='utf-8')
    related = '\n        '.join(
        f'<li><a href="{root}writing-resources/{escape(guide["slug"])}/">{escape(guide["title"])}</a></li>'
        for guide in resources if guide['slug'] != resource['slug']
    )
    return f'''<article class="wrap resource-article">
  <p class="resource-print-brand">Anemone Magazine · anemonemagazine.com</p>
  <header class="page-heading page-heading-art">
    <div class="page-intro">
      <a class="pick-back text-link" href="{root}writing-resources/">All writing resources</a>
      <p class="eyebrow">{escape(resource['topic'])}</p>
      <h1>{escape(resource['title'])}</h1>
      <p class="lede">{escape(resource['summary'])}</p>
      <div class="actions resource-actions" hidden>
        <button class="button" type="button" data-copy-link="resource-copy-status" hidden>Copy link</button>
        <button class="button resource-print" type="button">Print guide</button>
      </div>
      <p id="resource-copy-status" class="copy-link-status small" role="status"></p>
    </div>
    {artwork(resource['artwork'], root, 'page-art')}
  </header>
  <div class="content-layout">
    <div class="prose resource-content">
{substitute(content.rstrip(), {'root': root})}
    </div>
    <aside class="aside-panel resource-related">
      <h2>More writing resources</h2>
      <ul>
        {related}
      </ul>
    </aside>
  </div>
</article>
<script src="{root}assets/share-link.js" defer></script>
<script src="{root}assets/writing-resources.js?v={asset_version('writing-resources.js')}" defer></script>'''


def reach_audiences(root):
    data = json.loads((SOURCE / 'reach.json').read_text(encoding='utf-8'))
    provider = data.get('map_provider', 'svg')
    if provider not in {'svg', 'google'}:
        raise ValueError('Set map_provider in site/reach.json to svg or google')
    google_key = data.get('google_maps_api_key', '').strip() if provider == 'google' else ''
    asset = 'assets/world-countries.svg'
    map_svg = ElementTree.parse(OUTPUT / asset).getroot()
    by_id = {element.get('id'): element for element in map_svg.iter() if 'id' in element.attrib}
    names = {
        key.removeprefix('country-'): element.findtext('{*}title')
        for key, element in by_id.items() if key.startswith('country-')
    }
    panels = []
    if google_key:
        geometry = 'world-countries.geojson'
        markup = f'''<div class="reach-google-map" role="region" aria-label="Interactive reach map" hidden
      data-google-maps-key="{escape(google_key)}" data-boundaries="{root}assets/{geometry}?v={asset_version(geometry)}"></div>
    <script src="{root}assets/reach-google.js?v={asset_version('reach-google.js')}" defer></script>'''
        panels.append(markup)
    for audience, title in [('contributors', 'Contributor countries'), ('readers', 'Reader countries')]:
        detail = data[audience]
        codes = set(detail['countries'])
        if missing := codes - names.keys():
            raise ValueError(f'Unknown {audience} country codes: {", ".join(sorted(missing))}')
        ordered = sorted(codes, key=names.get)
        highlights = ''.join(f'<use href="{root}{asset}#country-{code}"/>' for code in ordered)
        markers = ''.join(f'<use href="{root}{asset}#marker-{code}"/>' for code in ordered if f'marker-{code}' in by_id)
        countries = ''
        if ordered:
            items = ''.join(f'<li>{escape(names[code])}</li>' for code in ordered)
            countries = f'\n      <ul class="reach-countries" aria-label="Countries shown">{items}</ul>'
        codes_attr = f' data-country-codes="{" ".join(ordered)}"' if google_key else ''
        panels.append(f'''<section class="reach-panel reach-{audience}" aria-labelledby="{audience}-title"{codes_attr}>
      <svg class="reach-map" viewBox="{map_svg.attrib['viewBox']}" aria-hidden="true" fill-rule="evenodd">
        <use class="map-grid" href="{root}{asset}#world-graticule"/>
        <use class="map-land" href="{root}{asset}#world-land"/>
        <g class="map-highlight">{highlights}{markers}</g>
      </svg>
      <div class="reach-details">
        <h2 id="{audience}-title">{title}</h2>
        <p>{escape(detail['note'])}</p>{countries}
      </div>
    </section>''')
    return '\n    '.join(panels)


def team_cards(people, root):
    cards = []
    for person in people:
        if filename := person.get('portrait'):
            portrait = f'<img src="{root}assets/team/{escape(filename)}" alt="" loading="lazy" decoding="async" width="320" height="320">'
        else:
            initials = ''.join(part[0] for part in person['name'].split())
            portrait = f'<span aria-hidden="true">{escape(initials)}</span>'
        cards.append(
            f'<article class="person"><div class="person-photo">{portrait}</div><p class="role">{escape(person["role"])}</p>'
            f'<h3>{escape(person["name"])}</h3><p>{escape(person["bio"])}</p></article>'
        )
    return '\n    '.join(cards)


def issue_navigation(series, issues, index):
    neighbors = []
    if index > 0:
        neighbors.append(('Newer issue', issues[index - 1]))
    if index + 1 < len(issues):
        neighbors.append(('Older issue', issues[index + 1]))
    if not neighbors:
        return ''
    links = '\n    '.join(
        f'<a href="../{escape(issue["slug"])}/">'
        f'<span class="small">{label} · {escape(issue["date"])}</span>'
        f'<span class="issue-neighbor-title">{escape(issue["title"])}</span></a>'
        for label, issue in neighbors
    )
    return f'''
<nav class="wrap section" aria-label="More {series} issues">
  <div class="issue-neighbors">
    {links}
  </div>
</nav>'''


def issue_body(issue, default_artwork):
    title = escape(issue['title'])
    default_intro = 'A digital reader is currently unavailable for this issue.'
    action = '<a class="text-link" href="mailto:anemone.magazin@gmail.com">Ask the editors about this issue</a>'
    description = f'<p class="lede">{escape(issue.get("intro", default_intro))}</p>'
    contents = ''
    if groups := issue.get('contents'):
        sections = []
        for group, pieces in groups.items():
            entries = ''.join(f'<li>{escape(piece)} <span>{escape(author)}</span></li>' for piece, author in pieces)
            sections.append(f'<section><h3>{escape(group)}</h3><ul>{entries}</ul></section>')
        note = issue.get('contents_note')
        note_html = f'<p>{escape(note)}</p>' if note else ''
        contents = ('\n    <div id="contents" class="prose issue-contents"><h2>In this issue</h2>'
                    + note_html + ''.join(sections) + '</div>')
    return f'''<article class="wrap issue-detail" data-issue-slug="{escape(issue['slug'])}">
  <div class="issue-detail-copy">
    <a class="back text-link" href="../issues/">All issues</a>
    <p class="eyebrow">{escape(metadata(issue))}</p>
    <h1>{title}</h1>
    {description}
    <div class="actions">{action}</div>{contents}
  </div>
  <figure class="issue-cover">{cover(issue, '../', detail=True)}</figure>
  {artwork(issue.get('artwork', default_artwork), '../', 'issue-art', lazy=True)}
</article>'''


def issue_reader(issue, root):
    reader = issue['reader']
    if not reader.startswith('https://'):
        raise ValueError(f'{issue["slug"]} needs an HTTPS URL for its embedded reader')
    title = escape(issue['title'])
    frame = f'''<iframe id="reader" class="embedded-issue-reader" src="{escape(reader)}" title="Read {title} of Anemone Magazine"
    sandbox="allow-scripts allow-same-origin" allowfullscreen></iframe>'''
    if reader.startswith('https://www.canva.com/design/'):
        frame += f'\n  <script src="{root}assets/canva-reader.js?v={asset_version("canva-reader.js")}"></script>'
    return frame


def embedded_issue_body(issue, root):
    credit = issue.get('cover_credit')
    credit_html = f'\n  <p class="small embedded-issue-credit">{escape(credit)}</p>' if credit else ''
    image = ''
    if filename := issue.get('artwork'):
        image = '\n    ' + artwork(filename, root, 'reader-art')
    return f'''<article class="wrap section embedded-issue" data-issue-slug="{escape(issue['slug'])}">
  <header class="embedded-issue-heading">
    <div>
      <a class="text-link pick-back" href="{root}issues/">All issues</a>
      <p class="eyebrow">{escape(metadata(issue))}</p>
      <h1>{escape(issue['title'])}</h1>
    </div>{image}
  </header>
  {issue_reader(issue, root)}{credit_html}
</article>'''


def issue_contents_link(piece, author):
    return (f'<li><a href="#{escape(piece["slug"])}">{escape(piece["title"])}</a>'
            f' <span>{escape(author)}</span></li>')


def issue_story(piece):
    slug = escape(piece['slug'])
    paragraphs = '\n      '.join(f'<p>{escape(text)}</p>' for text in piece['paragraphs'])
    return f'''<article class="prose issue-story" id="{slug}" aria-labelledby="{slug}-title">
      <p class="eyebrow">{escape(piece['genre'])}</p>
      <h3 id="{slug}-title">{escape(piece['title'])}</h3>
      <p class="issue-edition-byline">By {escape(piece['author'])}</p>
      {paragraphs}
      <footer class="issue-story-bio">
        <p><strong>About the author</strong></p>
        <p>{escape(piece['bio'])}</p>
      </footer>
    </article>'''


def issue_artwork_piece(piece, author, asset_dir, root):
    image = f'{asset_dir}/{piece["image"]}'
    if not (OUTPUT / image).is_file():
        raise FileNotFoundError(OUTPUT / image)
    url = escape(root + image)
    title = escape(piece['title'])
    return f'''<figure id="{escape(piece['slug'])}">
        <a href="{url}" aria-label="View {title} at full size">
          <img src="{url}" width="{piece['width']}" height="{piece['height']}" alt="{escape(piece['alt'])}" loading="lazy" decoding="async">
        </a>
        <figcaption><strong>{title}</strong> <span>by {escape(author)}</span></figcaption>
      </figure>'''


def issue_art_collection(collection, asset_dir, root):
    slug = escape(collection['slug'])
    figures = '\n      '.join(
        issue_artwork_piece(piece, collection['author'], asset_dir, root) for piece in collection['pieces']
    )
    return f'''<section class="issue-art-collection" id="{slug}" aria-labelledby="{slug}-title">
      <h3 id="{slug}-title">{escape(collection['author'])}</h3>
      <p class="prose">{escape(collection['bio'])}</p>
      <div class="issue-art-grid">
        {figures}
      </div>
    </section>'''


def issue_edition_body(issue, root):
    edition = json.loads((SOURCE / 'issues' / issue['edition']).read_text(encoding='utf-8'))
    asset_dir = f'assets/issues/{issue["slug"]}'
    template = (SOURCE / 'issue-edition.html').read_text(encoding='utf-8')
    return substitute(template, {
        'root': root,
        'issue_slug': escape(issue['slug']),
        'issue_title': escape(issue['title']),
        'issue_metadata': escape(metadata(issue)),
        'issue_intro': escape(issue['intro']),
        'issue_artwork': artwork(issue['artwork'], root, 'reader-art'),
        'issue_cover': cover(issue, root, detail=True),
        'edition_version': asset_version('issue-edition.js'),
        'writing_links': ''.join(issue_contents_link(piece, piece['author']) for piece in edition['writing']),
        'art_links': ''.join(
            issue_contents_link(piece, collection['author'])
            for collection in edition['art'] for piece in collection['pieces']
        ),
        'writing': '\n    '.join(issue_story(piece) for piece in edition['writing']),
        'art': '\n    '.join(issue_art_collection(collection, asset_dir, root) for collection in edition['art']),
    })


def issue_reading_guide(issue, root, graphic):
    guide = issue['reading_guide']
    features = []
    for piece in guide['featured_pieces']:
        title = escape(piece['title'])
        author = escape(piece['author'])
        url = escape(canva_page_link(issue, piece['canva_page_id'], root))
        features.append(f'''<article class="reading-guide-feature">
        <h3>{title}</h3>
        <p class="reading-guide-byline">{author}</p>
        <p>{escape(piece['featured_note'])}</p>
        <a class="text-link" href="{url}" aria-label="Read {title} in this issue">Read this piece</a>
      </article>''')

    template = (SOURCE / 'issue-reading.html').read_text(encoding='utf-8')
    return substitute(template, {
        'root': root,
        'issue_slug': escape(issue['slug']),
        'issue_title': escape(issue['title']),
        'issue_metadata': escape(metadata(issue)),
        'issue_subtitle': escape(guide['subtitle']),
        'issue_intro': escape(guide['intro']),
        'issue_reader': issue_reader(issue, root),
        'issue_features': '\n      '.join(features),
        'issue_share_graphic': escape(graphic),
    })


def migration_redirect(destination, message):
    return f'''<header class="page-heading wrap">
  <h1>{message}</h1>
  <p><a class="text-link" href="../{destination}">Continue</a></p>
</header>'''


def write_page(path, html):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding='utf-8')


def build():
    data = json.loads((SOURCE / 'magazine.json').read_text(encoding='utf-8'))
    analytics_id = data.get('analytics_measurement_id') or ''
    if analytics_id and not re.fullmatch(r'G-[A-Z0-9]+', analytics_id):
        raise ValueError('Set analytics_measurement_id to a Google Analytics 4 Measurement ID beginning with G-')
    analytics_version = asset_version('analytics.js') if analytics_id else ''
    feedback_form = data['feedback_google_form']
    feedback_action = google_form_action(feedback_form)
    feedback_field = feedback_form['response_field']
    if not re.fullmatch(r'entry\.[0-9]+', feedback_field):
        raise ValueError('Use the Google Forms question name for feedback_google_form.response_field')
    google_form_version = asset_version('google-form.js')
    picks = json.loads((SOURCE / 'editors-picks.json').read_text(encoding='utf-8'))
    spotlight = next(iter(picks), None)
    if spotlight_slug := data.get('spotlight_pick'):
        spotlight = {pick['slug']: pick for pick in picks}[spotlight_slug]
    more_picks = [pick for pick in picks if pick != spotlight][:3]
    issues = {issue['slug']: issue for issue in data['issues']}
    newsletter = {
        'signup_form': data['newsletter_google_form']['url'],
        'email_field': data['newsletter_google_form']['email_field'],
        'pick': {key: spotlight[key] for key in ('slug', 'title', 'author', 'summary')} if spotlight else None,
        'issues': [
            {'slug': issue['slug'], 'title': issue['title'], 'date': issue['date'],
             'readable': bool(issue.get('reader') or issue.get('contents'))}
            for issue in issues.values()
        ],
    }
    write_page(OUTPUT / 'newsletter.json', json.dumps(newsletter, ensure_ascii=False, indent=2) + '\n')
    resources = json.loads((SOURCE / 'writing-resources.json').read_text(encoding='utf-8'))
    schedule = json.loads((SOURCE / 'submission-calendar.json').read_text(encoding='utf-8'))
    calls = calendar_calls(schedule['calls'], data['instagram'])
    has_calendar = write_calendar(schedule, OUTPUT, DOMAIN)
    layout = (SOURCE / 'layout.html').read_text(encoding='utf-8')
    photos = json.loads((SOURCE / 'photo-credits.json').read_text(encoding='utf-8'))
    issue_series = {
        'general': [issue for issue in issues.values() if 'theme' not in issue],
        'themed': [issue for issue in issues.values() if 'theme' in issue],
    }
    years = sorted({publication_year(issue) for issue in issues.values()} - {''}, reverse=True)
    page_artwork = dict(data['page_artwork'])
    page_artwork.update({f'editors-picks/{pick["slug"]}': pick['artwork'] for pick in picks})
    page_artwork.update({f'writing-resources/{resource["slug"]}': resource['artwork'] for resource in resources})
    external_links = {key: escape(value) for key, value in data.items() if isinstance(value, str)}
    stylesheet_version = asset_version('site.css')
    urls = []

    def render(slug, title, desc, body, *, redirect=None, page_missing=False, share_image=None):
        root = relative_root(slug)
        url = f'{DOMAIN}{slug}/' if slug else DOMAIN
        head = f'<link rel="canonical" href="{url}">\n  <meta property="og:url" content="{url}">'
        if redirect is not None:
            head = f'<meta http-equiv="refresh" content="0; url={root}{redirect}">\n  <meta name="robots" content="noindex">'
        elif page_missing:
            root = '/'
            head = '<meta name="robots" content="noindex">'
            head += '''
  <script>
    if (location.hostname === 'audrikaoc.github.io') {
      document.addEventListener('DOMContentLoaded', () => {
        for (const element of document.querySelectorAll('[href^="/"], [src^="/"]')) {
          const attribute = element.hasAttribute('href') ? 'href' : 'src';
          element.setAttribute(attribute, '/anemonemagazine' + element.getAttribute(attribute));
        }
      });
    }
  </script>'''
        else:
            urls.append(url)
        if share_image:
            head += '\n  <meta name="twitter:card" content="summary_large_image">'
        navigation = ''
        for target, label in NAVIGATION.items():
            current = ' aria-current="page"' if target == slug else ''
            navigation += f'<li><a href="{root}{target}/"{current}>{label}</a></li>'
        issue = issues.get(slug, {})
        image_file = page_artwork.get(slug, issue.get('artwork', 'japanese-anemones.jpg'))
        image = f'assets/images/{image_file}'
        if cover_file := issue.get('cover'):
            image = f'assets/covers/{cover_file}'
        analytics_script = ''
        if analytics_id and redirect is None and not page_missing:
            analytics_script = (f'  <script src="{root}assets/analytics.js?v={analytics_version}" '
                                f'data-measurement-id="{analytics_id}" defer></script>\n')
        context = {
            **external_links,
            'root': root,
            'title': escape(f'{title} | Anemone Magazine' if slug else title),
            'description': escape(desc),
            'head': head,
            'social_image': DOMAIN + (share_image or image),
            'stylesheet_version': stylesheet_version,
            'navigation': navigation,
            'submission_current': ' aria-current="page"' if slug == 'submissions' else '',
            'analytics_script': analytics_script,
            'body': body,
        }
        html = substitute(substitute(layout, context), context)
        path = OUTPUT / ('404.html' if page_missing else (f'{slug}/index.html' if slug else 'index.html'))
        write_page(path, html)

    for slug, (title, desc) in PAGES.items():
        root = relative_root(slug)
        template = (SOURCE / 'pages' / f'{slug or "home"}.html').read_text(encoding='utf-8')
        download = ''
        if slug == 'upcoming-issues' and has_calendar:
            download = f'\n      <a class="button" href="{root}{CALENDAR_FILE}" download>Download deadlines (.ics)</a>'
        selections = ''
        if not slug:
            selections = pick_cards(more_picks, root, 3)
        elif slug == 'editors-picks':
            selections = pick_cards(picks, root, 2)
        keys = {
            **external_links,
            'root': root,
            'featured_issues': issue_cards((issues[key] for key in data['featured']), root) if not slug else '',
            'general_issues': issue_cards(issue_series['general'], root, filterable=True) if slug == 'issues' else '',
            'themed_issues': issue_cards(issue_series['themed'], root, filterable=True) if slug == 'issues' else '',
            'archive_years': '\n        '.join(f'<option>{escape(year)}</option>' for year in years),
            'team': team_cards(data['team'], root) if slug == 'masthead' else '',
            'reach_audiences': reach_audiences(root) if slug == 'reach' else '',
            'page_artwork': artwork(page_artwork[slug], root, 'page-art') if slug in page_artwork else '',
            'hero_gallery_version': asset_version('hero-gallery.js') if not slug else '',
            'homepage_messages': homepage_messages(data.get('homepage_messages', {})) if not slug else '',
            'mission_artwork': artwork('wood-anemone.jpg', root, 'mission-art', lazy=True) if not slug else '',
            'deadline_preview': deadline_preview(schedule['calls'], root) if not slug else '',
            'newsletter_signup_form': newsletter_signup(data) if not slug else '',
            'google_form_version': google_form_version,
            'feedback_action': feedback_action,
            'feedback_field': feedback_field,
            'calendar_calls': calls,
            'calendar_download': download,
            'pick_spotlight': pick_spotlight(spotlight, root) if not slug and spotlight else '',
            'more_picks_visibility': '' if more_picks else ' hidden',
            'editors_picks': selections,
            'writing_resources': resource_cards(resources, root) if slug == 'writing-resources' else '',
            'photo_credits': photo_credit_list(photos) if slug == 'photo-credits' else '',
        }
        render(slug, title, desc, substitute(template, keys))

    for series, editions in issue_series.items():
        for index, issue in enumerate(editions):
            graphic = None
            if guide := issue.get('reading_guide'):
                graphic = f'assets/share/{issue["slug"]}.png'
                if not (OUTPUT / graphic).is_file():
                    raise FileNotFoundError(OUTPUT / graphic)
                body = issue_reading_guide(issue, relative_root(issue['slug']), graphic)
                description = guide['intro']
            elif issue.get('edition'):
                body = issue_edition_body(issue, relative_root(issue['slug']))
                description = issue['intro']
            elif issue.get('reader'):
                body = embedded_issue_body(issue, relative_root(issue['slug']))
                description = f'Read {issue["title"]}, the {issue["date"]} edition of Anemone Magazine.'
            else:
                body = issue_body(issue, page_artwork['issues'])
                description = f'{metadata(issue)} from Anemone Magazine.'
            body += issue_navigation(series, editions, index)
            render(issue['slug'], issue['title'], description, body, share_image=graphic)

    for pick in picks:
        slug = f'editors-picks/{pick["slug"]}'
        graphic = f'assets/share/{pick["slug"]}.png'
        if not (OUTPUT / graphic).is_file():
            raise FileNotFoundError(OUTPUT / graphic)
        render(slug, f'{pick["title"]} by {pick["author"]}', pick['summary'],
               pick_body(pick, issues[pick['issue']], relative_root(slug), graphic), share_image=graphic)

    for resource in resources:
        slug = f'writing-resources/{resource["slug"]}'
        render(slug, resource['title'], resource['summary'], resource_body(resource, resources, relative_root(slug)))

    for slug, (destination, message) in {
        'home': ('', 'Anemone Magazine'),
        'questions': ('faqs/', 'Questions for the editors'),
        'new-page': ('issue-1/#ishika-c', 'Art from Issue 1'),
        'new-page-1': ('issue-1/#light-dancer', 'Light Dancer'),
        'new-page-2': ('issue-1/#decorated-cows', 'Decorated Cows'),
        'new-page-3': ('issue-1/#crack', 'CRACK'),
        'new-page-4': ('issues/', 'The issue archive'),
        'store': ('issues/', 'The issue archive'),
    }.items():
        render(slug, message, 'This page has moved.', migration_redirect(destination, message), redirect=destination)

    missing = substitute((SOURCE / 'pages' / '404.html').read_text(encoding='utf-8'), {
        'root': '/',
        'page_artwork': artwork(page_artwork['404'], '/', 'page-art'),
    })
    render('404', 'Page missing', 'Find your way back to Anemone Magazine.', missing, page_missing=True)
    write_page(OUTPUT / '.nojekyll', '')
    locations = '\n'.join(f'  <url><loc>{xml_escape(url)}</loc></url>' for url in sorted(urls))
    write_page(OUTPUT / 'sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?>\n'
               f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{locations}\n</urlset>\n')
    write_page(OUTPUT / 'robots.txt', f'User-agent: *\nAllow: /\nSitemap: {DOMAIN}sitemap.xml\n')


if __name__ == '__main__':
    build()
