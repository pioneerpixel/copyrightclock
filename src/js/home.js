// Home page behaviour: picks the Public Domain Day year and ticks the
// countdown. Pure date logic comes from ./clock.js; all text is set with
// textContent, links are built with createElement, and the fetched year
// fragment is the only HTML the page inserts.
import {
  chooseView,
  formatCountdown,
  formatCountdownSpoken,
  parseZone,
  previousYears,
  publishedYearFor,
  timeLeft,
  ymd,
} from './clock.js';

const config = JSON.parse(document.getElementById('site-config').textContent);
let zone = parseZone(location.search);

const heading = document.getElementById('heading');
const countdown = document.getElementById('countdown');
const countdownSr = document.getElementById('countdown-sr');
const tzNote = document.getElementById('tz-note');
const tzToggle = document.getElementById('tz-toggle');
const intro = document.getElementById('intro');
const status = document.getElementById('status');
const list = document.getElementById('list');
const previous = document.getElementById('previous');
const previousList = document.getElementById('previous-list');

const tzName = Intl.DateTimeFormat().resolvedOptions().timeZone || 'local time';

const fragmentCache = new Map();
let lastView = null;
let lastSr = '';
let renderId = 0;

function setToggle() {
  if (zone === 'utc') {
    tzToggle.textContent = 'Count down to midnight in my time zone instead';
    tzToggle.href = '?tz=local';
  } else {
    tzToggle.textContent = 'Use UTC instead';
    tzToggle.href = './';
  }
  tzToggle.removeAttribute('hidden');
}

async function fetchFragment(year) {
  if (fragmentCache.has(year)) {
    return fragmentCache.get(year);
  }
  try {
    const response = await fetch(`fragments/${year}.html`, { cache: 'no-cache' });
    if (!response.ok) {
      return null;
    }
    const html = await response.text();
    fragmentCache.set(year, html);
    return html;
  } catch {
    return null;
  }
}

async function showFragment(year) {
  const html = await fetchFragment(year);
  if (html === null) {
    status.textContent = `Couldn't load fragments/${year}.html. Try reloading.`;
    return '';
  }
  return html;
}

// Days are the headline and the ticking time is secondary, so each gets its
// own element. The combined text stays "7 days 04:59:59".
function showCountdown(text) {
  if (countdown.children.length === 0) {
    const days = document.createElement('span');
    days.className = 'days';
    const time = document.createElement('span');
    time.className = 'time';
    countdown.replaceChildren(days, ' ', time);
  }
  const cut = text.lastIndexOf(' ');
  countdown.firstElementChild.textContent = text.slice(0, cut);
  countdown.lastElementChild.textContent = text.slice(cut + 1);
}

function renderPrevious() {
  const years = previousYears(new Date(), config.years, zone);
  previousList.textContent = '';
  for (const y of years) {
    const li = document.createElement('li');
    const a = document.createElement('a');
    a.href = `${y}/`;
    a.textContent = `${y}`;
    li.appendChild(a);
    previousList.appendChild(li);
  }
  if (years.length === 0) {
    previous.hidden = true;
  } else {
    previous.removeAttribute('hidden');
  }
}

async function render(view) {
  const id = ++renderId;
  lastView = view;
  status.textContent = '';
  const targetYear = view.target ? ymd(view.target, zone).y : null;
  let fragmentYear = null;

  if (view.mode === 'today') {
    heading.textContent = `Happy Public Domain Day ${view.year}!`;
    intro.textContent = 'These works joined the US public domain today.';
    fragmentYear = view.year;
  } else if (view.year) {
    heading.textContent = `Public Domain Day ${view.year}`;
    intro.textContent =
      config.intros[view.year] ??
      `On January 1, ${view.year}, these US works published in ${publishedYearFor(view.year)} enter the public domain.`;
    fragmentYear = view.year;
  } else {
    heading.textContent = `Public Domain Day ${targetYear}`;
    const progress = `The ${targetYear} list is in progress.`;
    if (view.recent) {
      intro.textContent = `${progress} The works below joined the US public domain on January 1, ${view.recent}.`;
      fragmentYear = view.recent;
    } else {
      intro.textContent = progress;
      list.textContent = '';
      list.removeAttribute('aria-busy');
    }
  }

  if (view.mode === 'today') {
    tzNote.textContent = zone === 'utc'
      ? 'Celebrating January 1 in UTC.'
      : `Celebrating January 1 in your time zone (${tzName}).`;
  } else if (view.target) {
    if (zone === 'utc') {
      tzNote.textContent = `Counting down to midnight UTC. That's ${view.target.toLocaleString(undefined, { dateStyle: 'long', timeStyle: 'short' })} where you are (${tzName}).`;
    } else {
      tzNote.textContent = `Counting down to midnight in your time zone (${tzName}).`;
    }
  } else {
    tzNote.textContent = '';
  }

  renderPrevious();
  document.title = heading.textContent;
  document.querySelector('.hero').classList.remove('loading');

  // Last, because it waits for the network and everything above shouldn't.
  // aria-busy also holds the list's space, so nothing below it jumps.
  if (fragmentYear !== null) {
    list.setAttribute('aria-busy', 'true');
    const html = await showFragment(fragmentYear);
    if (id === renderId) {
      list.innerHTML = html;
      list.removeAttribute('aria-busy');
    }
  }
}

function tick() {
  const now = new Date();
  const view = chooseView(now, config.years, zone);
  // The target too: without a list, the year stays null from one year to the next.
  if (
    lastView === null ||
    lastView.mode !== view.mode ||
    lastView.year !== view.year ||
    lastView.target?.getTime() !== view.target?.getTime()
  ) {
    void render(view);
  }
  if (view.target) {
    const t = timeLeft(now, view.target);
    showCountdown(formatCountdown(t));
    const spoken = `${formatCountdownSpoken(t)} until Public Domain Day ${ymd(view.target, zone).y}.`;
    if (spoken !== lastSr) {
      countdownSr.textContent = spoken;
      lastSr = spoken;
    }
  } else {
    countdown.textContent = '';
    countdownSr.textContent = '';
    lastSr = '';
  }
}

setToggle();
tick();
setInterval(tick, 1000);
