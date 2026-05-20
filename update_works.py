import os
import json
import requests
import google.generativeai as genai
import html
import re
from datetime import datetime, timedelta

from load_env import load_local_env

load_local_env()

# --- 設定 ---
API_KEY = os.environ.get('YOUTUBE_API_KEY', '')
GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', '')

# プレイリストID
WORKS_PLAYLIST_ID = 'PLH9mX0wDlDAou_YCjcU01Q3pR6cCRQPWS'
RELEASE_PLAYLIST_ID = 'PLH9mX0wDlDAqZ8WMjS1uVJXpH3IiwTHGm'
MV_PLAYLIST_ID = 'PLH9mX0wDlDApen7-p7jxmAkDd1tWV9eeI'
NOCFFIE_RELEASE_PLAYLIST_ID = 'PL8XLHc2sACGrJxGKEbu1mI412aWGcLHTM'

# ファイルパス
CACHE_FILE = 'known_works.json'
MANUAL_WORKS_FILE = 'manual_works.json'
MANUAL_RELEASE_FILE = 'manual_release.json'
INDEX_FILE = 'index.md'
RELEASE_ARTIST_NOCFFIE = 'nocffie'
RELEASE_TAG_FILTER_EXCLUDE = frozenset({'nocffie'})
RELEASE_ARTIST_DEFAULT = 'Kakuly'
SIZE_EXEMPT_TAGS = frozenset({'album', 'ep'})
RELEASE_BUNDLE_AUDIO_DAYS = 14

WORK_TAG_CANONICAL = {
    'mixing': 'Mixing',
    'mix': 'Mixing',
    'mixer': 'Mixing',
    'ミックス': 'Mixing',
    'mastering': 'Mastering',
    'master': 'Mastering',
    'マスタリング': 'Mastering',
    'arrangement': 'Arrangement',
    'arrange': 'Arrangement',
    'arranger': 'Arrangement',
    '編曲': 'Arrangement',
    'music': 'Music',
    'composer': 'Music',
    '作曲': 'Music',
    'lyrics': 'Lyrics',
    'lyric': 'Lyrics',
    '作詞': 'Lyrics',
    'movie': 'Movie',
    'mv': 'MV',
    'remix': 'Remix',
    'audio': 'Audio',
}

ALLOWED_WORK_TAGS = frozenset(WORK_TAG_CANONICAL.values())

WORK_TAG_FALLBACK_PATTERNS = [
    (r'\bremix\b', 'Remix'),
    (r'リミックス', 'Remix'),
    (r'\bmaster(?:ing)?\b', 'Mastering'),
    (r'マスタリング', 'Mastering'),
    (r'編曲', 'Arrangement'),
    (r'\barrang(?:e|ement|er)\b', 'Arrangement'),
    (r'作詞', 'Lyrics'),
    (r'\blyric(?:s|ist)?\b', 'Lyrics'),
    (r'作曲', 'Music'),
    (r'\b(?:compose|composer|songwriter)\b', 'Music'),
    (r'映像制作|video production|music video|pv\b|ＭＶ|mv\b', 'Movie'),
    (r'\bmix(?:er|ing)?\b', 'Mixing'),
    (r'ミックス', 'Mixing'),
]

WORK_TAG_GEMINI_PROMPT = """You assign role tags for music creator Kakuly's portfolio (Works page).

Allowed tags ONLY (exact spelling):
Mixing, Mastering, Arrangement, Music, Lyrics, Movie, Remix

Rules:
- Use Mixing for mix/mixer/ミックス — never use "Mix".
- Use Movie only if Kakuly clearly did video production/editing (映像, MV制作, etc.).
- Do NOT add Movie for ordinary "歌ってみた" covers unless description credits Kakuly for video.
- Do NOT add Remix unless it is a remix credit (リミックス / remix by Kakuly).
- Do NOT add Music/Lyrics unless Kakuly composed or wrote lyrics (not just featured artist).
- Prefer fewer accurate tags over guessing.
- Output comma-separated English tags only, or exactly "None".

Title: {title}
Description: {description}
"""


def normalize_release_artist(artist):
    """Release ページのフィルタ用: nocffie 以外はすべて Kakuly。"""
    name = (artist or '').strip()
    if RELEASE_ARTIST_NOCFFIE.lower() in name.lower():
        return RELEASE_ARTIST_NOCFFIE
    return RELEASE_ARTIST_DEFAULT


def release_item_tags(tags):
    """Release の種類タグ行に出さないラベル（nocffie は 1 段目アーティストで絞る）。"""
    return [t for t in tags if t not in RELEASE_TAG_FILTER_EXCLUDE]


def load_json(path):
    if os.path.exists(path):
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data if isinstance(data, (list, dict)) else []
        except: return []
    return []

def save_json(path, data):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

KNOWN_WORKS = load_json(CACHE_FILE)
if isinstance(KNOWN_WORKS, list):
    KNOWN_WORKS = {}


def normalize_work_tag(tag):
    raw = (tag or '').strip()
    if not raw:
        return None
    key = raw.lower().replace('_', ' ')
    if key in WORK_TAG_CANONICAL:
        return WORK_TAG_CANONICAL[key]
    if raw in ALLOWED_WORK_TAGS:
        return raw
    return None


def normalize_work_tags(tags):
    out = []
    for tag in tags or []:
        canonical = normalize_work_tag(tag)
        if canonical and canonical not in out:
            out.append(canonical)
    return sorted(out)


def migrate_known_works_tags(store):
    changed = False
    for _vid, data in store.items():
        if not isinstance(data, dict) or not data.get('tags'):
            continue
        fixed = normalize_work_tags(data['tags'])
        if fixed != data['tags']:
            data['tags'] = fixed
            changed = True
    if changed:
        save_json(CACHE_FILE, store)
    return store


KNOWN_WORKS = migrate_known_works_tags(KNOWN_WORKS)

# Gemini設定
model = None
if GEMINI_API_KEY:
    try:
        genai.configure(api_key=GEMINI_API_KEY)
        for m_name in ['gemini-2.0-flash', 'gemini-1.5-flash']:
            try:
                model = genai.GenerativeModel(model_name=m_name)
                break
            except: continue
    except: model = None

def infer_tags_from_text(title, description):
    text = f"{title}\n{description}"
    tags = []
    for pattern, label in WORK_TAG_FALLBACK_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE) and label not in tags:
            tags.append(label)
    return normalize_work_tags(tags)


def get_tags_from_gemini(title, description):
    if not model:
        return []
    try:
        prompt = WORK_TAG_GEMINI_PROMPT.format(
            title=title[:300],
            description=(description or '')[:500],
        )
        response = model.generate_content(prompt)
        result = (response.text or '').strip()
        if not result or result.lower() == 'none':
            return []
        raw = [t.strip() for t in result.split(',') if t.strip()]
        return normalize_work_tags(raw)
    except Exception:
        return []


def get_tags(video_id, title, description, auto_tag=None):
    if auto_tag:
        return normalize_work_tags([auto_tag]) or [auto_tag]
    if video_id in KNOWN_WORKS:
        cached = KNOWN_WORKS[video_id]
        if isinstance(cached, dict) and cached.get('tags'):
            tags = normalize_work_tags(cached['tags'])
            if tags != cached['tags']:
                cached['tags'] = tags
                save_json(CACHE_FILE, KNOWN_WORKS)
            return tags

    heuristic = infer_tags_from_text(title, description)
    ai_tags = get_tags_from_gemini(title, description)

    if ai_tags and heuristic:
        # AI 優先。ただしヒューリスティックで明確な Mixing/Mastering 等は補完。
        tags = list(ai_tags)
        for tag in heuristic:
            if tag in ('Mixing', 'Mastering', 'Arrangement') and tag not in tags:
                tags.append(tag)
        tags = normalize_work_tags(tags)
    elif ai_tags:
        tags = ai_tags
    else:
        tags = heuristic

    KNOWN_WORKS[video_id] = {'title': title, 'tags': tags}
    save_json(CACHE_FILE, KNOWN_WORKS)
    return tags

def get_video_details(video_ids):
    details = {}
    if not API_KEY or not video_ids: return details
    for i in range(0, len(video_ids), 50):
        subset = ','.join(video_ids[i:i+50])
        url = f"https://www.googleapis.com/youtube/v3/videos?part=snippet,statistics&id={subset}&key={API_KEY}"
        try:
            r = requests.get(url, timeout=10).json()
            for item in r.get('items', []):
                stats = item.get('statistics', {})
                details[item['id']] = {
                    "date": item['snippet']['publishedAt'][:10],
                    "channel": item['snippet']['channelTitle'],
                    "view_count": int(stats.get('viewCount', 0) or 0),
                }
        except: pass
    return details


def is_release_size_exempt(work):
    tags_lower = {t.strip().lower() for t in work.get('tags', [])}
    return bool(tags_lower & SIZE_EXEMPT_TAGS)


RELEASE_UNIFORM_SIZE = 'min'


def assign_release_sizes(works):
    """Release は一律サイズ（再生回数では変えない）。"""
    for w in works:
        w['size'] = RELEASE_UNIFORM_SIZE


def verify_thumbnail(video_id):
    for res in ['maxresdefault', 'hqdefault', 'mqdefault', 'default']:
        url = f'https://i.ytimg.com/vi/{video_id}/{res}.jpg'
        try:
            if requests.head(url, timeout=5).status_code == 200: return url
        except: continue
    return f'https://i.ytimg.com/vi/{video_id}/default.jpg'

def get_playlist_items(playlist_id):
    all_items = []
    if not API_KEY or not playlist_id or 'YOUR' in playlist_id: return []
    next_page_token = None
    while True:
        url = f"https://www.googleapis.com/youtube/v3/playlistItems?part=snippet&maxResults=50&playlistId={playlist_id}&key={API_KEY}"
        if next_page_token: url += f"&pageToken={next_page_token}"
        try:
            r = requests.get(url, timeout=10).json()
            items = r.get('items', [])
            all_items.extend(items)
            next_page_token = r.get('nextPageToken')
            if not next_page_token: break
        except: break
    return all_items

def infer_release_media_tag(title):
    text = (title or '').lower()
    if re.search(r'\bmv\b|music video|official video|【mv】|ＭＶ', text, re.I):
        return 'MV'
    return 'Audio'


def process_items(items, auto_tag=None):
    video_ids = [item['snippet']['resourceId']['videoId'] for item in items]
    details = get_video_details(video_ids)
    processed = []
    for item in items:
        v_id = item['snippet']['resourceId']['videoId']
        info = details.get(v_id, {"date": item['snippet']['publishedAt'][:10], "channel": "Unknown"})
        processed.append({
            "title": html.escape(item['snippet']['title']),
            "video_id": v_id,
            "tags": get_tags(v_id, item['snippet']['title'], item['snippet']['description'], auto_tag),
            "date": info['date'],
            "artist": info['channel'],
            "thumbnail": verify_thumbnail(v_id),
            "type": "youtube",
            "view_count": info.get('view_count', 0),
            "size": "min",
        })
    return processed


def process_nocffie_release_items(items):
    """nocffie 用 Release プレイリスト（Works のタグキャッシュは使わない）。"""
    video_ids = [item['snippet']['resourceId']['videoId'] for item in items]
    details = get_video_details(video_ids)
    processed = []
    for item in items:
        v_id = item['snippet']['resourceId']['videoId']
        raw_title = item['snippet']['title']
        info = details.get(v_id, {"date": item['snippet']['publishedAt'][:10], "channel": "Unknown"})
        media_tag = infer_release_media_tag(raw_title)
        processed.append({
            "title": html.escape(raw_title),
            "video_id": v_id,
            "tags": sorted({media_tag}),
            "date": info['date'],
            "artist": RELEASE_ARTIST_NOCFFIE,
            "thumbnail": verify_thumbnail(v_id),
            "type": "youtube",
            "view_count": info.get('view_count', 0),
            "size": "min",
        })
    return processed


def merge_release_youtube_items(*groups):
    by_video = {}
    for group in groups:
        for work in group:
            vid = work.get('video_id')
            if vid:
                by_video[vid] = work
    return list(by_video.values())

def update_markdown():
    if not API_KEY or 'YOUR' in API_KEY:
        print('WARNING: YOUTUBE_API_KEY not set — skipping works.md / release.md update.')
        return

    print(f"Fetching Works: {WORKS_PLAYLIST_ID}")
    works_yt = process_items(get_playlist_items(WORKS_PLAYLIST_ID))
    print(f"Fetching Release (Audio): {RELEASE_PLAYLIST_ID}")
    release_yt = process_items(get_playlist_items(RELEASE_PLAYLIST_ID), auto_tag="Audio")
    print(f"Fetching Release (MV): {MV_PLAYLIST_ID}")
    mv_yt = process_items(get_playlist_items(MV_PLAYLIST_ID), auto_tag="MV")
    print(f"Fetching Release (nocffie): {NOCFFIE_RELEASE_PLAYLIST_ID}")
    nocffie_yt = process_nocffie_release_items(
        get_playlist_items(NOCFFIE_RELEASE_PLAYLIST_ID)
    )

    def format_manual(data, default_artist="Kakuly"):
        formatted = []
        for d in data:
            formatted.append({
                "title": html.escape(d.get('title', 'Untitled')),
                "video_id": None,
                "tags": d.get('tags', []),
                "date": d.get('date', '2000-01-01'),
                "artist": d.get('artist', default_artist),
                "thumbnail": d.get('img') or d.get('image', ''),
                "url": d.get('url', '#'),
                "type": "manual",
                "size": d.get('size', 'min'),
                "release_group": d.get('release_group', ''),
            })
        return formatted

    works_all = sorted(works_yt + format_manual(load_json(MANUAL_WORKS_FILE)), key=lambda x: x['date'], reverse=True)
    release_yt_all = merge_release_youtube_items(release_yt, mv_yt, nocffie_yt)
    release_all = sorted(
        release_yt_all + format_manual(load_json(MANUAL_RELEASE_FILE)),
        key=lambda x: x['date'],
        reverse=True,
    )
    for work in release_all:
        if work.get('type') == 'youtube' and 'nocffie' in work_tags_lower(work):
            work['artist'] = RELEASE_ARTIST_NOCFFIE
        else:
            work['artist'] = normalize_release_artist(work['artist'])
    assign_release_sizes(release_all)

    pages = [
        {"file": "works.md", "title": "Works", "data": works_all, "permalink": "/works/", "show_artist": False, "release_artist_filter": False},
        {"file": "release.md", "title": "Releases", "data": release_all, "permalink": "/release/", "show_artist": True, "release_artist_filter": True},
    ]

    updated_any = False
    for p in pages:
        if p['file'] == 'release.md' and not release_yt_all:
            print('WARNING: No YouTube release items fetched — skipping release.md update.')
            continue
        if p['file'] == 'works.md' and not works_all:
            print('WARNING: No Works items fetched — skipping works.md update.')
            continue
        content = generate_page_content(
            p['title'],
            p['data'],
            p['permalink'],
            p['show_artist'],
            p.get('release_artist_filter', False),
        )
        with open(p['file'], 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"Updated {p['file']} ({len(p['data'])} items)")
        updated_any = True

    if not updated_any:
        print('WARNING: No markdown files updated.')


def work_key(work):
    if work.get('video_id'):
        return f"yt_{work['video_id']}"
    return f"manual_{work.get('date', '')}_{work.get('title', '')[:48]}"


def work_tags_lower(work):
    return {t.strip().lower() for t in work.get('tags', [])}


def parse_release_date(value):
    try:
        return datetime.strptime((value or '')[:10], '%Y-%m-%d').date()
    except ValueError:
        return None


def is_album_ep_anchor(work):
    if work.get('type') != 'manual':
        return False
    return bool(work_tags_lower(work) & SIZE_EXEMPT_TAGS)


def is_bundle_audio_track(work):
    tags = work_tags_lower(work)
    if 'audio' not in tags:
        return False
    if tags & SIZE_EXEMPT_TAGS:
        return False
    return True


def find_bundle_tracks(anchor, release_all):
    anchor_date = parse_release_date(anchor.get('date'))
    if not anchor_date:
        return []
    artist = normalize_release_artist(anchor.get('artist'))
    window_end = anchor_date + timedelta(days=RELEASE_BUNDLE_AUDIO_DAYS)
    window_start = anchor_date - timedelta(days=1)
    tracks = []
    for work in release_all:
        if work is anchor or not is_bundle_audio_track(work):
            continue
        if normalize_release_artist(work.get('artist')) != artist:
            continue
        work_date = parse_release_date(work.get('date'))
        if not work_date or work_date < window_start or work_date > window_end:
            continue
        tracks.append(work)
    tracks.sort(key=lambda w: w.get('date', ''), reverse=True)
    return tracks


def build_release_display(release_all):
    anchors = [w for w in release_all if is_album_ep_anchor(w)]
    bundled_track_keys = set()
    bundle_by_anchor_key = {}

    for anchor in anchors:
        tracks = find_bundle_tracks(anchor, release_all)
        if not tracks:
            continue
        key = work_key(anchor)
        bundle_by_anchor_key[key] = {'anchor': anchor, 'tracks': tracks}
        bundled_track_keys.update(work_key(t) for t in tracks)

    display = []
    for work in release_all:
        key = work_key(work)
        if key in bundled_track_keys:
            continue
        bundle = bundle_by_anchor_key.get(key)
        if bundle:
            display.append(('bundle', bundle))
            continue
        display.append(('item', work))
    return display


def render_video_item_html(
    work,
    release_artist_filter=False,
    extra_class='',
    bundle_anchor=False,
    bundle_hint='',
):
    display_tags = release_item_tags(work['tags']) if release_artist_filter else work['tags']
    tags_attr = ','.join(display_tags)
    size_class = f"size-{work['size']}"
    date_attr = work.get('date', '')
    extra = f' {extra_class}' if extra_class else ''
    content = (
        f'<div class="video-item {size_class}{extra}" data-tags="{tags_attr}" '
        f'data-artist="{work["artist"]}" data-release-date="{date_attr}">\n'
    )
    if work['type'] == 'youtube':
        content += f'  <a href="https://www.youtube.com/watch?v={work["video_id"]}" target="_blank" class="video-link">\n'
        content += (
            f'    <img src="{work["thumbnail"]}" data-video-id="{work["video_id"]}" '
            f'data-error-attempt="0" alt="{work["title"]}" class="video-thumbnail" loading="lazy" '
            f'onerror="handleImageError(this, \'{work["video_id"]}\')">\n'
        )
        content += '  </a>\n'
    elif bundle_anchor:
        content += '  <div class="release-bundle-cover">\n'
        content += '    <button type="button" class="video-link release-bundle-toggle" aria-expanded="false">\n'
        content += (
            f'      <img src="{work["thumbnail"]}" alt="{work["title"]}" '
            f'class="video-thumbnail" loading="lazy">\n'
        )
        content += '    </button>\n'
        if bundle_hint:
            content += f'    <p class="release-bundle-hint">{bundle_hint}</p>\n'
        content += '  </div>\n'
        content += (
            f'  <a href="{work["url"]}" class="release-bundle-store" target="_blank" rel="noopener">'
            f'配信ページ ↗</a>\n'
        )
    else:
        content += f'  <a href="{work["url"]}" target="_blank" class="video-link">\n'
        content += (
            f'    <img src="{work["thumbnail"]}" alt="{work["title"]}" '
            f'class="video-thumbnail" loading="lazy">\n'
        )
        content += '  </a>\n'
    content += f"  <h3 class='video-title'>{work['title']}</h3>\n"
    if not release_artist_filter:
        content += f"  <p class='video-artist'>{work['artist']}</p>\n"
    content += f"  <p style='font-size:0.7rem; opacity:0.5; margin: 4px 0;'>{work['date']}</p>\n"
    if display_tags:
        content += '  <div class="tag-container">\n'
        for tag in display_tags:
            content += f'    <span class="work-tag">{tag}</span>\n'
        content += '  </div>\n'
    content += '</div>\n\n'
    return content


def render_release_bundle_html(bundle, release_artist_filter=False):
    anchor = bundle['anchor']
    tracks = bundle['tracks']
    group = anchor.get('release_group') or work_key(anchor)
    tags_attr = ','.join(release_item_tags(anchor['tags']))
    date_attr = anchor.get('date', '')
    track_count = len(tracks)

    content = (
        f'<div class="release-bundle" data-release-group="{html.escape(group, quote=True)}" '
        f'data-tags="{tags_attr}" data-artist="{anchor["artist"]}" '
        f'data-release-date="{date_attr}" data-track-count="{track_count}">\n'
    )
    hint = f'タップで全{track_count}曲を表示'
    content += render_video_item_html(
        anchor,
        release_artist_filter,
        extra_class='release-bundle-anchor',
        bundle_anchor=True,
        bundle_hint=hint,
    )
    content += (
        f'  <div class="release-bundle-tracks-outer" id="release-bundle-tracks-'
        f'{html.escape(group, quote=True)}" aria-hidden="true">\n'
        '    <div class="release-bundle-tracks-inner">\n'
        '      <div class="release-bundle-tracks">\n'
    )
    for track in tracks:
        for line in render_video_item_html(track, release_artist_filter).splitlines(True):
            content += '      ' + line
    content += '      </div>\n    </div>\n  </div>\n'
    content += '</div>\n\n'
    return content


def generate_page_content(title, works_data, permalink, show_artist, release_artist_filter=False):
    content = f"---\nlayout: page\ntitle: {title}\npermalink: {permalink}\n---\n\n"
    content += '<div id="filter-container" class="filter-wrapper">\n'
    if show_artist:
        content += '  <div id="artist-filter"></div>\n'
    content += '  <div class="filter-tags-row">\n'
    content += '    <div id="tag-filter"></div>\n'
    content += '    <div class="video-search-wrap">\n'
    content += '      <label class="video-search" for="video-search">\n'
    content += '        <svg class="video-search-icon" viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="M19 19l-5-5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>\n'
    content += '        <input type="search" id="video-search" class="video-search-input" autocomplete="off" enterkeyhint="search" aria-label="検索">\n'
    content += '      </label>\n'
    content += '    </div>\n'
    content += '  </div>\n'
    content += '</div>\n\n'
    grid_class = 'video-grid release-scatter' if release_artist_filter else 'video-grid works-scatter'
    canvas_class = 'release-canvas' if release_artist_filter else 'works-canvas'
    content += f'<div class="{canvas_class}">\n'
    content += f'<div class="{grid_class}" id="video-grid">\n\n'
    if release_artist_filter:
        display = build_release_display(works_data)
        for kind, payload in display:
            if kind == 'bundle':
                content += render_release_bundle_html(payload, release_artist_filter)
            else:
                content += render_video_item_html(payload, release_artist_filter)
    else:
        for work in works_data:
            content += render_video_item_html(work, release_artist_filter)
    content += '</div>\n\n</div>\n\n'
    content += '{% include video-grid-styles.html %}\n'
    if release_artist_filter:
        content += '{% include release-scatter.html %}\n'
    else:
        content += '{% include works-grid.html %}\n'
    content += '{% include iris.html %}\n'
    content += page_filter_script(release_artist_filter)
    return content


def page_filter_script(release_artist_filter=False):
    release_filter_js = 'true' if release_artist_filter else 'false'
    scatter_init_fn = 'initReleaseScatter' if release_artist_filter else 'initWorksGrid'
    bundle_apply_js = """
    document.querySelectorAll('.release-bundle').forEach(bundle => {
      const bundleItems = Array.from(bundle.querySelectorAll('.video-item'));
      const anyVisible = bundleItems.some(item => !item.classList.contains('sort-hide'));
      bundle.classList.toggle('sort-hide', !anyVisible);
    });
""" if release_artist_filter else ''
    return f"""
<script>
function handleImageError(img, videoId) {{
  const attempt = parseInt(img.getAttribute('data-error-attempt') || "0");
  if (attempt === 0) {{ img.setAttribute('data-error-attempt', "1"); img.src = 'https://i.ytimg.com/vi/' + videoId + '/hqdefault.jpg'; }}
  else if (attempt === 1) {{ img.setAttribute('data-error-attempt', "2"); img.src = 'https://i.ytimg.com/vi/' + videoId + '/mqdefault.jpg'; }}
}}

document.addEventListener('DOMContentLoaded', () => {{
  if (typeof startIris === 'function') startIris();
  const grid = document.getElementById('video-grid');
  if (!grid) return;
  if (typeof {scatter_init_fn} === 'function') {scatter_init_fn}();

  const items = Array.from(grid.querySelectorAll('.video-item')).filter(function (item) {{
    return !item.closest('.release-bundle-tracks');
  }});
  const artistFilter = document.getElementById('artist-filter');
  const tagFilter = document.getElementById('tag-filter');
  const searchInput = document.getElementById('video-search');
  const releaseArtistFilter = {release_filter_js};
  let activeArtist = 'All';
  let activeTags = new Set();
  let searchQuery = '';
  const artists = new Set(['All']);
  const tags = new Set();

  function normalizeReleaseArtist(name) {{
    const value = (name || '').trim();
    return value.toLowerCase().includes('nocffie') ? 'nocffie' : 'Kakuly';
  }}

  function buildItemSearchText(item) {{
    const parts = [
      item.dataset.artist || '',
      item.dataset.tags || '',
      item.dataset.releaseDate || '',
      item.textContent || ''
    ];
    return parts.join(' ').replace(/\\s+/g, ' ').trim().toLowerCase();
  }}

  function addTagFilterTag(t) {{
    if (!t) return;
    if (releaseArtistFilter && t === 'nocffie') return;
    tags.add(t);
  }}

  if (releaseArtistFilter) {{
    grid.querySelectorAll('.release-bundle').forEach(function (bundle) {{
      (bundle.dataset.tags || '').split(',').filter(function (t) {{ return t; }}).forEach(addTagFilterTag);
    }});
  }}

  items.forEach(item => {{
    const artistData = item.dataset.artist || "Unknown";
    const tagsData = item.dataset.tags || "";
    const rawArtist = artistData.split(',')[0].trim() || "Unknown";
    const firstArtist = releaseArtistFilter ? normalizeReleaseArtist(rawArtist) : rawArtist;
    artists.add(firstArtist);
    item.setAttribute('data-filter-artist', firstArtist);
    item.dataset.searchText = buildItemSearchText(item);
    tagsData.split(',').filter(t => t).forEach(addTagFilterTag);
  }});

  if (searchInput) {{
    searchInput.addEventListener('input', () => {{
      searchQuery = searchInput.value.trim().toLowerCase();
      apply();
    }});
  }}
  function createBtn(text, container, onClick, isAll=false) {{
    if (!container) return;
    const btn = document.createElement('button');
    btn.className = 'filter-btn' + (isAll ? ' active' : '');
    btn.textContent = text;
    btn.onclick = () => onClick(btn, text);
    container.appendChild(btn);
  }}
  if (artistFilter) {{
    const artistButtons = releaseArtistFilter
      ? ['All', 'Kakuly', 'nocffie']
      : Array.from(artists).sort();
    artistButtons.forEach(a => createBtn(a, artistFilter, (btn, val) => {{
      artistFilter.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active'); activeArtist = val; apply();
    }}, a === 'All'));
  }}
  if (tagFilter) {{
    Array.from(tags).sort().forEach(t => createBtn(t, tagFilter, (btn, val) => {{
      btn.classList.toggle('active');
      if (activeTags.has(val)) activeTags.delete(val); else activeTags.add(val);
      apply();
    }}));
  }}
  function apply() {{
    const q = searchQuery;
    items.forEach(item => {{
      const itemTags = item.dataset.tags ? item.dataset.tags.split(',') : [];
      const aMatch = activeArtist === 'All' || item.getAttribute('data-filter-artist') === activeArtist;
      const tMatch = activeTags.size === 0 || Array.from(activeTags).some(t => itemTags.includes(t));
      const sMatch = !q || (item.dataset.searchText || '').includes(q);
      if (aMatch && tMatch && sMatch) {{
        item.classList.remove('sort-hide');
      }} else {{
        item.classList.add('sort-hide');
      }}
    }});
{bundle_apply_js}
    if (typeof updateReleaseYearMarkers === 'function') updateReleaseYearMarkers();
  }}

  apply();
}});
</script>
"""


def page_includes_footer(release_artist_filter=False):
    footer = '\n{% include video-grid-styles.html %}\n'
    if release_artist_filter:
        footer += '{% include release-scatter.html %}\n'
    footer += '{% include iris.html %}\n'
    footer += page_filter_script(release_artist_filter)
    return footer


def repair_markdown_page(path, release_artist_filter=False):
    """古いインラインCSS/JSを除去し、_includes ベースのフッターに差し替える。"""
    with open(path, 'r', encoding='utf-8') as f:
        text = f.read()

    markers = ('<div id="iris-in">', '\n<style>\n/* --- 既存')
    cut = -1
    for marker in markers:
        idx = text.find(marker)
        if idx != -1:
            cut = idx
            break
    if cut == -1:
        print(f'SKIP {path}: legacy footer not found')
        return False

    head = text[:cut].rstrip()
    head = head.replace(
        '<div class="video-grid" id="video-grid">',
        '<div class="release-canvas">\n<div class="video-grid release-scatter" id="video-grid">'
        if release_artist_filter
        else '<div class="video-grid" id="video-grid">',
    )
    if release_artist_filter and '<div class="release-canvas">' in head:
        tail = head.rstrip()
        if tail.endswith('</div>') and not tail.endswith('</div>\n\n</div>'):
            # grid の </div> のあとに canvas を閉じる
            head = tail + '\n\n</div>\n'

    new_text = head + page_includes_footer(release_artist_filter)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(new_text)
    print(f'Repaired {path}')
    return True


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == '--repair':
        repair_markdown_page('release.md', release_artist_filter=True)
        repair_markdown_page('works.md', release_artist_filter=False)
    else:
        update_markdown()
