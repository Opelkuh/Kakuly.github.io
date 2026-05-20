---
layout: home
title: Home
---
<div class="home-front-band home-full-bleed">
<div class="custom-section hero intro-hero" id="hero">
  <div class="hero-inner hero-stage">
    <div class="hero-logo-slot">
      <button type="button" class="profile-name" id="hero-logo" aria-expanded="false" aria-controls="hero-card">
        Kakuly
      </button>
    </div>

    <div class="hero-card" id="hero-card" hidden>
      <div class="hero-bio-wrap">
        <div class="hero-icon" aria-hidden="true">
          <img src="/assets/img/profile.png" class="profile-icon" alt="">
        </div>
        <div class="hero-bio-content">
          <p class="hero-bio">
            <span class="hero-bio-line hero-bio-name">Kakuly (かくりー)</span>
            <span class="hero-bio-line">2006年生まれ。2020年1月から音楽活動を開始。</span>
            <span class="hero-bio-line">エレクトロポップ／ハイパーポップを中心に、たくさん迷いながら音楽を作っている。</span>
            <span class="hero-bio-line">元気に生きるために音楽を摂取します。いつもありがとう。</span>
          </p>

          <div class="sns-links">
            <a href="https://soundcloud.com/kakuly-uni" target="_blank" rel="noopener" class="sns-link" aria-label="SoundCloud">
              <img src="/assets/img/icon-soundcloud.svg" alt="" class="sns-icon sns-icon-soundcloud" width="28" height="28">
            </a>
            <a href="https://x.com/kakuly_" target="_blank" rel="noopener" class="sns-link" aria-label="X">
              <svg class="sns-icon sns-icon-x" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/></svg>
            </a>
            <a href="https://www.youtube.com/@kakuly" target="_blank" rel="noopener" class="sns-link" aria-label="YouTube">
              <img src="/assets/img/icon-youtube.svg" alt="" class="sns-icon sns-icon-youtube" width="28" height="28">
            </a>
            <a href="https://www.tiktok.com/@kakuly_" target="_blank" rel="noopener" class="sns-link" aria-label="TikTok">
              <img src="/assets/img/icon-tiktok.svg" alt="" class="sns-icon sns-icon-tiktok" width="26" height="26">
            </a>
          </div>

          <div class="hero-contact">
            <h2>CONTACT</h2>
            <p><a href="https://x.com/kakuly_" target="_blank">DM on X</a></p>
            <p>kakuly.work@gmail.com</p>
          </div>
        </div>
      </div>
    </div>
  </div>
</div>

<script>
(function () {
  function bindSiteHeaderHeight() {
    function update() {
      var header = document.querySelector('.site-header');
      var height = header ? Math.ceil(header.getBoundingClientRect().height) : 88;
      document.documentElement.style.setProperty('--site-header-height', height + 'px');
    }
    update();
    window.addEventListener('resize', update);
    window.addEventListener('load', update);
    if (typeof ResizeObserver !== 'undefined') {
      var header = document.querySelector('.site-header');
      if (header) new ResizeObserver(update).observe(header);
    }
  }

  function initIntroHero(heroId, logoId, cardId) {
    var hero = document.getElementById(heroId);
    var stage = hero && hero.querySelector('.hero-stage');
    var logo = document.getElementById(logoId);
    var card = document.getElementById(cardId);
    if (!hero || !stage || !logo || !card) return;

  var flipMs = 700;
  var logoFadeMs = 450;
  var logoToCardGapMs = 280;
  var busy = false;

  function setCardOpen(open) {
    if (busy) return;

    if (open) {
      busy = true;
      stage.classList.add('is-logo-fading');
      logo.setAttribute('aria-expanded', 'true');

      window.setTimeout(function () {
        hero.classList.add('is-card-open');
        stage.classList.add('is-card-open');
        card.setAttribute('aria-hidden', 'false');
        card.hidden = false;
        card.classList.remove('is-closing');
        requestAnimationFrame(function () {
          card.classList.add('is-open');
        });

        window.setTimeout(function () {
          busy = false;
        }, flipMs);
      }, logoFadeMs + logoToCardGapMs);

      return;
    }

    busy = true;
    hero.classList.remove('is-card-open');
    stage.classList.remove('is-card-open');
    logo.setAttribute('aria-expanded', 'false');
    card.setAttribute('aria-hidden', 'true');
    card.classList.remove('is-open');
    card.classList.add('is-closing');

    window.setTimeout(function () {
      card.classList.remove('is-closing');
      card.hidden = true;

      window.setTimeout(function () {
        stage.classList.remove('is-logo-fading');
        busy = false;
      }, logoToCardGapMs);
    }, flipMs);
  }

  logo.addEventListener('click', function (e) {
    e.stopPropagation();
    if (
      !hero.classList.contains('is-card-open') &&
      !stage.classList.contains('is-logo-fading') &&
      !logo.classList.contains('is-fleeing')
    ) {
      clearFleeState();
      clearHoverFx();
      setCardOpen(true);
    }
  });

  card.addEventListener('click', function (e) {
    if (!hero.classList.contains('is-card-open')) return;
    if (e.target.closest('a')) return;
    e.stopPropagation();
    setCardOpen(false);
  });

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && hero.classList.contains('is-card-open')) {
      setCardOpen(false);
    }
  });

  var fleeChance = 0.001;
  var fleeMoveMs = 1000;
  var fleeWaitMs = 1100;
  var fleeReturnMs = 850;
  var fleeDirs = ['left', 'right', 'up', 'down'];

  function canPlayLogoFx() {
    return !busy &&
      !hero.classList.contains('is-card-open') &&
      !stage.classList.contains('is-logo-fading') &&
      !logo.classList.contains('is-fleeing');
  }

  function clearFleeState() {
    logo.classList.remove(
      'is-fleeing',
      'flee-left',
      'flee-right',
      'flee-up',
      'flee-down'
    );
    logo.style.transition = '';
    logo.style.opacity = '';
    logo.style.transform = '';
    logo.style.color = '';
    logo.style.webkitTextFillColor = '';
  }

  function returnLogoToCenter() {
    logo.classList.remove('flee-left', 'flee-right', 'flee-up', 'flee-down');
    logo.style.opacity = '0';
    void logo.offsetHeight;

    requestAnimationFrame(function () {
      logo.style.opacity = '1';
      window.setTimeout(clearFleeState, fleeReturnMs);
    });
  }

  function triggerFlee() {
    var dir = fleeDirs[Math.floor(Math.random() * fleeDirs.length)];

    clearHoverFx();
    clearFleeState();
    logo.classList.add('is-fleeing');
    void logo.offsetHeight;

    requestAnimationFrame(function () {
      logo.classList.add('flee-' + dir);
    });

    window.setTimeout(returnLogoToCenter, fleeMoveMs + fleeWaitMs);
  }

  function clearHoverFx() {
    logo.classList.remove('is-logo-shake', 'is-logo-black', 'is-logo-shrink');
  }

  function applyRandomHoverFx() {
    clearHoverFx();
    var roll = Math.random();
    if (roll < 0.1) {
      logo.classList.add('is-logo-shake');
    } else if (roll < 0.4) {
      logo.classList.add('is-logo-shrink');
    } else {
      logo.classList.add('is-logo-black');
    }
  }

  logo.addEventListener('mouseenter', function () {
    if (!canPlayLogoFx()) return;
    if (Math.random() < fleeChance) {
      triggerFlee();
      return;
    }
    applyRandomHoverFx();
  });

  logo.addEventListener('mouseleave', function () {
    if (logo.classList.contains('is-fleeing')) return;
    clearHoverFx();
  });
  }

  function bootIntroHeroes() {
    bindSiteHeaderHeight();
    initIntroHero('hero', 'hero-logo', 'hero-card');
    initIntroHero('nocffie-hero', 'nocffie-logo', 'nocffie-card');
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bootIntroHeroes);
  } else {
    bootIntroHeroes();
  }
})();
</script>









<style>
  .home > .page-heading { display: none !important; }

  .home {
    width: 100%;
    max-width: none;
    overflow: visible;
  }

  .home-full-bleed {
    position: relative;
    width: 100%;
    max-width: none;
    margin: 0;
    overflow: visible;
    box-sizing: border-box;
  }

  .home-front-band {
    isolation: isolate;
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    text-decoration-color: #ffffff !important;
  }

  .home-front-band::before {
    content: '';
    position: absolute;
    inset: 0;
    z-index: 0;
    background-image: url('/assets/img/header_kakuly.jpg');
    background-size: cover;
    background-position: center top;
    background-repeat: no-repeat;
    pointer-events: none;
  }

  .home-front-band::after {
    content: '';
    position: absolute;
    inset: 0;
    background: rgba(0, 0, 0, 0.5);
    z-index: 0;
    pointer-events: none;
  }

  .home-front-band > *,
  .home-nocffie-band > * {
    position: relative;
    z-index: 1;
  }

  .intro-hero {
    position: relative;
    z-index: 1;
    overflow: visible;
    width: 100%;
    margin: 0;
    padding: 0;
    background: none;
    color: inherit;
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
  }

  #hero.intro-hero,
  #nocffie-hero.intro-hero {
    min-height: calc(100vh - var(--site-header-height, 5.5rem));
  }

  @supports (height: 100svh) {
    #hero.intro-hero,
    #nocffie-hero.intro-hero {
      min-height: calc(100svh - var(--site-header-height, 5.5rem));
    }
  }

  .hero-inner {
    position: relative;
    z-index: 1;
    width: min(1320px, 94vw);
    margin: 0 auto;
    padding: clamp(8px, 2vh, 24px) clamp(16px, 3vw, 48px);
    text-shadow: none;
    text-align: center;
    box-sizing: border-box;
    flex: 1 1 auto;
    min-height: 0;
    max-width: none;
  }

  .hero-stage {
    display: grid;
    grid-template-columns: 1fr;
    grid-template-rows: 1fr;
    place-items: center;
    align-content: center;
    min-height: 0;
    width: 100%;
    position: relative;
    overflow: visible;
    perspective: 1400px;
  }

  .hero-logo-slot,
  .hero-card {
    grid-area: 1 / 1;
    justify-self: center;
    align-self: center;
  }

  .hero-logo-slot {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 100%;
    overflow: visible;
    opacity: 1;
    visibility: visible;
    transition: opacity 0.45s ease;
    z-index: 2;
  }

  .hero-stage.is-logo-fading .hero-logo-slot {
    opacity: 0;
    visibility: hidden;
    pointer-events: none;
    transition: opacity 0.45s ease, visibility 0s linear 0.45s;
  }

  .hero-card {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 100%;
    max-width: 100%;
    opacity: 0;
    transform: rotateY(-88deg) translateY(var(--hero-card-nudge, 0));
    transform-style: preserve-3d;
    transition:
      transform 0.7s cubic-bezier(0.34, 1.15, 0.64, 1),
      opacity 0.45s ease;
    pointer-events: none;
    z-index: 3;
  }

  .hero-card.is-open {
    opacity: 1;
    transform: rotateY(0deg) translateY(var(--hero-card-nudge, 0));
    pointer-events: auto;
  }

  .hero-card.is-closing {
    opacity: 0;
    transform: rotateY(88deg) translateY(var(--hero-card-nudge, 0));
    pointer-events: none;
  }

  /* カードはロゴより背が高いので、開いたときに上へ伸びて見える分を少し下げる */
  #nocffie-hero .hero-card {
    --hero-card-nudge: 0.65em;
  }

  .hero-bio-wrap a {
    cursor: pointer;
    position: relative;
    z-index: 11;
  }

  @media (prefers-reduced-motion: reduce) {
    .hero-card {
      transform: none;
      transition: opacity 0.35s ease;
    }

    .hero-card.is-open,
    .hero-card.is-closing {
      transform: none;
    }
  }

  @keyframes logo-shake {
    0%, 100% { transform: translate(0, 0); }
    20% { transform: translate(-4px, 2px); }
    40% { transform: translate(4px, -2px); }
    60% { transform: translate(-3px, -3px); }
    80% { transform: translate(3px, 2px); }
  }

  .profile-name {
    font-family: 'Outfit', var(--font-sans) !important;
    font-size: clamp(6.25rem, 16vw, 11rem) !important;
    font-weight: 800 !important;
    line-height: 0.88 !important;
    letter-spacing: -0.045em !important;
    margin: 0 !important;
    padding: 0;
    width: max-content;
    max-width: 100%;
    text-align: center;
    text-transform: none !important;
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    text-shadow: none !important;
    appearance: none;
    -webkit-appearance: none;
    background: transparent;
    border: 0;
    cursor: pointer;
    transform-origin: center center;
    transition: color 0.2s ease, -webkit-text-fill-color 0.2s ease, transform 0.2s ease;
  }

  .profile-name.is-logo-shake {
    animation: logo-shake 0.26s linear infinite;
  }

  .profile-name.is-logo-black {
    color: #4a4a4a !important;
    -webkit-text-fill-color: #4a4a4a !important;
  }

  .profile-name.is-logo-shrink {
    transform: scale(0.92);
  }

  .profile-name.is-fleeing {
    position: relative;
    z-index: 200;
    pointer-events: none;
    color: #4a4a4a !important;
    -webkit-text-fill-color: #4a4a4a !important;
    animation: none !important;
    transform: translate(0, 0) scale(0.92);
    transition:
      transform 1s cubic-bezier(0.33, 0.12, 0.15, 1),
      opacity 0.5s ease,
      color 0.35s ease;
  }

  .profile-name.is-fleeing.flee-left {
    transform: translateX(-90vw) scale(0.92);
  }

  .profile-name.is-fleeing.flee-right {
    transform: translateX(90vw) scale(0.92);
  }

  .profile-name.is-fleeing.flee-up {
    transform: translateY(-90vh) scale(0.92);
  }

  .profile-name.is-fleeing.flee-down {
    transform: translateY(90vh) scale(0.92);
  }

  @media (prefers-reduced-motion: reduce) {
    .profile-name.is-logo-shake {
      animation: none;
    }

    .profile-name.is-logo-shrink {
      transform: scale(0.96);
    }

    .profile-name.is-fleeing,
    .profile-name.is-fleeing.flee-left,
    .profile-name.is-fleeing.flee-right,
    .profile-name.is-fleeing.flee-up,
    .profile-name.is-fleeing.flee-down {
      transition: opacity 0.4s ease !important;
      transform: translate(0, 0) !important;
    }

    #hero-logo.profile-name.is-fleeing,
    #hero-logo.profile-name.is-fleeing.flee-left {
      transition: transform 1s cubic-bezier(0.33, 0.12, 0.15, 1), opacity 0.5s ease, color 0.35s ease !important;
      transform: translateX(-90vw) scale(0.92) !important;
    }

    #hero-logo.profile-name.is-fleeing.flee-right {
      transition: transform 1s cubic-bezier(0.33, 0.12, 0.15, 1), opacity 0.5s ease, color 0.35s ease !important;
      transform: translateX(90vw) scale(0.92) !important;
    }

    #hero-logo.profile-name.is-fleeing.flee-up {
      transition: transform 1s cubic-bezier(0.33, 0.12, 0.15, 1), opacity 0.5s ease, color 0.35s ease !important;
      transform: translateY(-90vh) scale(0.92) !important;
    }

    #hero-logo.profile-name.is-fleeing.flee-down {
      transition: transform 1s cubic-bezier(0.33, 0.12, 0.15, 1), opacity 0.5s ease, color 0.35s ease !important;
      transform: translateY(90vh) scale(0.92) !important;
    }
  }

  .hero-bio-content {
    grid-area: 1 / 1;
    z-index: 2;
    box-sizing: border-box;
    width: max-content;
    max-width: none;
    padding: 1.85rem 2.15rem 1.85rem 2rem;
    display: flex;
    flex-direction: column;
    gap: clamp(18px, 2.8vw, 32px);
    text-align: left;
  }

  .hero-bio-wrap {
    display: inline-grid;
    grid-template-columns: max-content;
    grid-template-rows: max-content;
    width: max-content;
    min-width: min(680px, 92vw);
    max-width: min(1320px, 94vw);
    margin: 0;
    position: relative;
    overflow: hidden;
    border-radius: max(14px, 0.65em);
    cursor: pointer;
    transform-style: preserve-3d;
    backface-visibility: hidden;
  }

  .hero-bio-wrap::after {
    content: '';
    position: absolute;
    inset: 0;
    z-index: 10;
    border-radius: inherit;
    background: rgba(255, 255, 255, 0);
    pointer-events: none;
    transition: background 0.25s ease;
  }

  .hero-bio-wrap:hover::after {
    background: rgba(255, 255, 255, 0.125);
  }

  .hero-bio {
    margin: 0;
    padding: 0;
    font-weight: 400 !important;
    font-size: clamp(1.2rem, 2.4vw, 1.5rem) !important;
    display: flex;
    flex-direction: column;
    gap: 0.45em;
    max-width: none;
    width: max-content;
  }

  .hero-icon {
    grid-area: 1 / 1;
    place-self: stretch;
    position: relative;
    z-index: 1;
    width: 100%;
    height: 100%;
    min-width: 100%;
    min-height: 100%;
    overflow: hidden;
    border-radius: max(14px, 0.65em);
    opacity: 0.5;
  }

  .hero-icon::after {
    content: '';
    position: absolute;
    inset: 0;
    background: rgba(0, 0, 0, 0.5);
    z-index: 1;
    pointer-events: none;
    border-radius: inherit;
  }

  .hero-contact {
    margin: 0;
  }

  .hero-bio-line {
    display: block;
    line-height: 1.55;
    white-space: nowrap;
  }

  .hero-bio-name {
    margin-bottom: 0.4em;
  }

  .hero-contact h2 {
    font-size: 0.75rem !important;
    letter-spacing: 0.22em !important;
    font-weight: 600 !important;
    margin: 0 0 12px !important;
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
  }

  .hero-contact p {
    margin: 0 0 8px;
    font-size: clamp(1rem, 1.8vw, 1.125rem);
  }

  .profile-icon {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    display: block;
    object-fit: cover;
    object-position: 50% 62%;
    z-index: 0;
  }

  .intro-hero a {
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
  }

  .sns-links {
    display: flex;
    align-items: center;
    gap: clamp(20px, 3vw, 36px) !important;
    margin: 0;
  }

  .sns-link {
    display: inline-flex;
    color: #ffffff;
    opacity: 0.8;
    transition: opacity 0.25s ease, transform 0.25s ease;
  }

  .sns-link:hover {
    opacity: 1;
    transform: translateY(-2px);
  }

  .sns-icon {
    display: block;
    width: 28px;
    height: 28px;
  }

  .sns-icon-soundcloud,
  .sns-icon-youtube {
    width: 28px;
    height: 28px;
  }

  .sns-icon-x,
  .sns-icon-tiktok {
    width: 26px;
    height: 26px;
  }

  .sns-links img.sns-icon {
    display: block;
  }

  @media (min-width: 1200px) {
    .profile-name {
      font-size: clamp(10rem, 14vw, 12rem) !important;
    }
    .hero-bio {
      font-size: 1.5rem !important;
    }
  }

  .home-nocffie-band {
    position: relative;
    isolation: isolate;
    min-height: 100vh;
    min-height: 100svh;
    padding-bottom: clamp(48px, 8vh, 96px);
    background-color: #0a0a0a;
    color: #ffffff !important;
    -webkit-text-fill-color: #ffffff !important;
    text-decoration-color: #ffffff !important;
  }

  .home-nocffie-band::before {
    content: '';
    position: absolute;
    inset: 0;
    z-index: 0;
    background-image: url('/assets/img/nocffie-header02.png');
    background-size: cover;
    background-position: center top;
    background-repeat: no-repeat;
    pointer-events: none;
  }

  .home-nocffie-band::after {
    content: '';
    position: absolute;
    inset: 0;
    background: rgba(0, 0, 0, 0.5);
    z-index: 0;
    pointer-events: none;
  }

  .home-nocffie-band .home-end-divider {
    position: relative;
    z-index: 1;
    width: 50%;
    margin: clamp(32px, 6vh, 56px) auto clamp(24px, 4vh, 48px);
    border: none;
    border-top: 1px solid rgba(255, 255, 255, 0.3);
    opacity: 0.3;
  }

  @media (max-width: 860px) {
    .profile-name {
      font-size: clamp(3.75rem, 22vw, 5.5rem) !important;
      line-height: 0.9 !important;
    }
    .hero-bio-wrap {
      display: inline-grid;
      min-width: min(320px, 92vw);
      max-width: calc(100vw - 2.5rem);
    }

    .hero-bio-content {
      padding: 1.45rem 1.7rem 1.45rem 1.55rem;
      gap: 0.85rem;
    }

    .hero-bio {
      font-size: clamp(0.95rem, 2.6vw, 1.15rem) !important;
    }
  }
</style>

{% include iris.html %}

<!-- NEWS_START -->
{% include news-section.html %}
<!-- NEWS_END -->

</div>

<div class="home-nocffie-band home-full-bleed" aria-label="nocffie">
  <div class="custom-section nocffie-hero intro-hero" id="nocffie-hero">
    <div class="hero-inner hero-stage">
      <div class="hero-logo-slot">
        <button type="button" class="profile-name nocffie-logo" id="nocffie-logo" aria-expanded="false" aria-controls="nocffie-card">
          nocffie
        </button>
      </div>

      <div class="hero-card" id="nocffie-card" hidden>
        <div class="hero-bio-wrap">
          <div class="hero-icon" aria-hidden="true">
            <img src="/assets/img/nocffie-icon.png" class="profile-icon" alt="">
          </div>
          <div class="hero-bio-content">
            <p class="hero-bio">
              <span class="hero-bio-line hero-bio-name">nocffie (ノクフィー)</span>
              <span class="hero-bio-line">Kakuly(composer)とtato(vocal)からなるduo音楽ユニット。</span>
              <span class="hero-bio-line">2026年3月から活動を開始。</span>
              <span class="hero-bio-line">貴方の人生に寄り添えるように、ぬいぐるみのような温かい音楽を作ります。</span>
            </p>

            <div class="sns-links">
              <a href="https://soundcloud.com/nocffie" target="_blank" rel="noopener" class="sns-link" aria-label="SoundCloud">
                <img src="/assets/img/icon-soundcloud.svg" alt="" class="sns-icon sns-icon-soundcloud" width="28" height="28">
              </a>
              <a href="https://x.com/nocffie" target="_blank" rel="noopener" class="sns-link" aria-label="X">
                <svg class="sns-icon sns-icon-x" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/></svg>
              </a>
              <a href="https://www.youtube.com/@nocffie" target="_blank" rel="noopener" class="sns-link" aria-label="YouTube">
                <img src="/assets/img/icon-youtube.svg" alt="" class="sns-icon sns-icon-youtube" width="28" height="28">
              </a>
            </div>

            <div class="hero-contact">
              <h2>CONTACT</h2>
              <p><a href="mailto:nocffie@gmail.com">nocffie@gmail.com</a></p>
              <p><a href="mailto:kakuly.work@gmail.com">kakuly.work@gmail.com</a></p>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
  <hr class="home-end-divider" aria-hidden="true">
</div>





