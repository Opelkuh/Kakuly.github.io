import os
import json
import math
import requests
import google.generativeai as genai
import html
import re

# --- 設定 ---
API_KEY = os.environ.get('YOUTUBE_API_KEY', '')
GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', '')

# プレイリストID
WORKS_PLAYLIST_ID = 'PLH9mX0wDlDAou_YCjcU01Q3pR6cCRQPWS'
RELEASE_PLAYLIST_ID = 'PLH9mX0wDlDAqZ8WMjS1uVJXpH3IiwTHGm'
MV_PLAYLIST_ID = 'PLH9mX0wDlDApen7-p7jxmAkDd1tWV9eeI'

# ファイルパス
CACHE_FILE = 'known_works.json'
MANUAL_WORKS_FILE = 'manual_works.json'
MANUAL_RELEASE_FILE = 'manual_release.json'
INDEX_FILE = 'index.md'
RELEASE_ARTIST_NOCFFIE = 'nocffie'
RELEASE_ARTIST_DEFAULT = 'Kakuly'
SIZE_EXEMPT_TAGS = frozenset({'album', 'ep'})


def normalize_release_artist(artist):
    """Release ページのフィルタ用: nocffie 以外はすべて Kakuly。"""
    name = (artist or '').strip()
    if RELEASE_ARTIST_NOCFFIE.lower() in name.lower():
        return RELEASE_ARTIST_NOCFFIE
    return RELEASE_ARTIST_DEFAULT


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
if isinstance(KNOWN_WORKS, list): KNOWN_WORKS = {}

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

def get_tags(video_id, title, description, auto_tag=None):
    if auto_tag: return [auto_tag]
    if video_id in KNOWN_WORKS:
        cached = KNOWN_WORKS[video_id]
        if isinstance(cached, dict) and cached.get("tags"): return cached["tags"]
    tags = []
    if model:
        try:
            prompt = f"Identify Kakuly's role in '{title}' and output English tags only, comma separated. Desc: {description[:200]}"
            response = model.generate_content(prompt)
            result = response.text.strip()
            if result != "None": tags = [t.strip() for t in result.split(',')]
        except: pass
    if not tags:
        l_lower = (title + "\n" + description).lower()
        for pat, val in [('mix', 'Mix'), ('編曲', 'Arrangement'), ('master', 'Mastering'), ('movie', 'Movie'), ('music', 'Music'), ('作曲', 'Music'), ('lyric', 'Lyrics'), ('remix', 'Remix')]:
            if pat in l_lower: tags.append(val)
    
    normalized_tags = []
    for t in tags:
        t_clean = t.strip()
        if not t_clean: continue
        if t_clean.lower() in ['lyric', 'lyrics']: t_clean = 'Lyrics'
        elif t_clean.lower() == 'mv': t_clean = 'MV'
        elif t_clean.lower() == 'audio': t_clean = 'Audio'
        else: t_clean = t_clean.capitalize()
        normalized_tags.append(t_clean)
    
    processed = sorted(list(set(normalized_tags)))
    KNOWN_WORKS[video_id] = {"title": title, "tags": processed}
    save_json(CACHE_FILE, KNOWN_WORKS)
    return processed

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


def view_size_score(view_count):
    return math.log10(max(0, int(view_count or 0)) + 1)


def assign_release_sizes(works):
    """Album / EP は manual の size を維持。YouTube は再生回数で min / mid / max。"""
    eligible = [
        w for w in works
        if not is_release_size_exempt(w) and w.get('type') == 'youtube' and w.get('video_id')
    ]
    if not eligible:
        return

    scores = [view_size_score(w.get('view_count', 0)) for w in eligible]
    if max(scores) <= 0:
        for w in eligible:
            w['size'] = 'min'
        return

    sorted_scores = sorted(scores)
    n = len(sorted_scores)

    def at_percentile(p):
        if n == 1:
            return sorted_scores[0]
        idx = min(n - 1, max(0, int(round(p * (n - 1)))))
        return sorted_scores[idx]

    mid_cut = at_percentile(0.62)
    max_cut = at_percentile(0.86)

    for w in eligible:
        score = view_size_score(w.get('view_count', 0))
        if score >= max_cut and max_cut > mid_cut:
            w['size'] = 'max'
        elif score >= mid_cut and mid_cut > 0:
            w['size'] = 'mid'
        else:
            w['size'] = 'min'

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
                "size": d.get('size', 'min')
            })
        return formatted

    works_all = sorted(works_yt + format_manual(load_json(MANUAL_WORKS_FILE)), key=lambda x: x['date'], reverse=True)
    release_all = sorted(release_yt + mv_yt + format_manual(load_json(MANUAL_RELEASE_FILE)), key=lambda x: x['date'], reverse=True)
    for work in release_all:
        work['artist'] = normalize_release_artist(work['artist'])
    assign_release_sizes(release_all)

    yt_count = len(release_yt) + len(mv_yt)
    if yt_count == 0:
        print('WARNING: No YouTube release items fetched — skipping markdown update.')
        return

    pages = [
        {"file": "works.md", "title": "Works", "data": works_all, "permalink": "/works/", "show_artist": False, "release_artist_filter": False},
        {"file": "release.md", "title": "Releases", "data": release_all, "permalink": "/release/", "show_artist": True, "release_artist_filter": True}
    ]

    for p in pages:
        content = generate_page_content(
            p['title'],
            p['data'],
            p['permalink'],
            p['show_artist'],
            p.get('release_artist_filter', False),
        )
        with open(p['file'], 'w', encoding='utf-8') as f: f.write(content)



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
    for work in works_data:
        tags_attr = ",".join(work['tags'])
        size_class = f"size-{work['size']}"
        date_attr = work.get('date', '')
        content += f'<div class="video-item {size_class}" data-tags="{tags_attr}" data-artist="{work["artist"]}" data-release-date="{date_attr}">\n'
        if work['type'] == 'youtube':
            content += f'  <a href="https://www.youtube.com/watch?v={work["video_id"]}" target="_blank" class="video-link">\n'
            content += f'    <img src="{work["thumbnail"]}" data-video-id="{work["video_id"]}" data-error-attempt="0" alt="{work["title"]}" class="video-thumbnail" loading="lazy" onerror="handleImageError(this, \'{work["video_id"]}\')">\n'
            content += f'  </a>\n'
        else:
            content += f'  <a href="{work["url"]}" target="_blank" class="video-link">\n'
            content += f'    <img src="{work["thumbnail"]}" alt="{work["title"]}" class="video-thumbnail" loading="lazy">\n'
            content += f'  </a>\n'
        content += f"  <h3 class='video-title'>{work['title']}</h3>\n"
        if not release_artist_filter:
            content += f"  <p class='video-artist'>{work['artist']}</p>\n"
        content += f"  <p style='font-size:0.7rem; opacity:0.5; margin: 4px 0;'>{work['date']}</p>\n"
        if work['tags']:
            content += '  <div class="tag-container">\n'
            for tag in work['tags']: content += f'    <span class="work-tag">{tag}</span>\n'
            content += '  </div>\n'
        content += '</div>\n\n'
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
    scatter_init_js = 'initReleaseScatter();' if release_artist_filter else 'initWorksGrid();'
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
  const items = Array.from(grid.querySelectorAll('.video-item'));
  if (typeof initReleaseScatter === 'function') {scatter_init_js}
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

  items.forEach(item => {{
    const artistData = item.dataset.artist || "Unknown";
    const tagsData = item.dataset.tags || "";
    const rawArtist = artistData.split(',')[0].trim() || "Unknown";
    const firstArtist = releaseArtistFilter ? normalizeReleaseArtist(rawArtist) : rawArtist;
    artists.add(firstArtist);
    item.setAttribute('data-filter-artist', firstArtist);
    item.dataset.searchText = buildItemSearchText(item);
    tagsData.split(',').filter(t => t).forEach(t => tags.add(t));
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
    if (typeof updateReleaseYearMarkers === 'function') updateReleaseYearMarkers();
  }}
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
